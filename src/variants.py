"""The five versions of the pipeline. Each one changes a single thing from the baseline."""

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

import config
import meter
from pipeline import SYSTEM_PROMPT, Index, build_messages

VARIANTS = ("baseline", "routing", "trimming", "cache", "output_limit")

ROUTER_PROMPT = (
    "You sort questions about the EU AI Act by difficulty. "
    "easy: one fact or one passage answers it. "
    "hard: it needs several passages combined, or reasoning about a specific situation. "
    "Reply with one word: easy or hard."
)


@dataclass
class SemanticCache:
    """Answers given earlier in the same run. Start every run with a new one."""

    entries: list[tuple[np.ndarray, dict]] = field(default_factory=list)

    def find(self, vector: np.ndarray) -> dict | None:
        if not self.entries:
            return None
        scores = [float(vector @ stored) for stored, _ in self.entries]
        best = int(np.argmax(scores))
        return self.entries[best][1] if scores[best] >= config.CACHE_THRESHOLD else None

    def add(self, vector: np.ndarray, record: dict) -> None:
        self.entries.append((vector, record))


@dataclass
class Run:
    client: object
    index: Index
    log_path: Path
    run_id: str
    cache: SemanticCache = field(default_factory=SemanticCache)

    def answer(self, variant: str, question: dict, vector: np.ndarray) -> dict:
        """Answer one question with one variant. Every call is logged by the meter."""
        if variant not in VARIANTS:
            raise ValueError(f"unknown variant {variant!r}")
        common = {"run_id": self.run_id, "variant": variant, "question_id": question["id"]}

        if variant == "cache" and (stored := self.cache.find(vector)):
            meter.log_cache_hit(self.log_path, model=stored["model"], **common)
            return stored | common | {"cached_from": stored["question_id"]}

        model, route = config.LARGE_MODEL, ""
        if variant == "routing":
            route = self.route(question["question"], common)
            model = config.SMALL_MODEL if route == "easy" else config.LARGE_MODEL

        limited = variant == "output_limit"
        system = f"{SYSTEM_PROMPT} {config.OUTPUT_LIMIT_PROMPT}" if limited else SYSTEM_PROMPT
        chunks = self.index.search(
            vector, config.TRIMMED_TOP_K if variant == "trimming" else config.TOP_K
        )
        text, _ = meter.metered_chat(
            self.client,
            log_path=self.log_path,
            call_purpose="generate",
            model=model,
            system=system,
            messages=build_messages(question["question"], chunks),
            max_tokens=config.OUTPUT_LIMIT_TOKENS if limited else config.MAX_TOKENS,
            **common,
        )
        record = common | {
            "model": model,
            "route": route,
            "cached_from": "",
            "chunk_ids": [chunk["id"] for chunk in chunks],
            "answer": text,
        }
        if variant == "cache":
            self.cache.add(vector, record)
        return record

    def route(self, question: str, common: dict) -> str:
        """The router sees only the question, never the hand-written difficulty label."""
        reply, _ = meter.metered_chat(
            self.client,
            log_path=self.log_path,
            call_purpose="route",
            model=config.SMALL_MODEL,
            system=ROUTER_PROMPT,
            messages=[{"role": "user", "content": question}],
            **common,
        )
        # Anything unclear goes to the large model.
        return "easy" if reply.strip().lower().strip(".") == "easy" else "hard"
