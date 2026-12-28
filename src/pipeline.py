"""Retrieve the closest chunks, build the prompt, generate an answer."""

import numpy as np

import config
import corpus

SYSTEM_PROMPT = (
    "You answer questions about the EU AI Act (Regulation (EU) 2024/1689, as amended). "
    "Use only the excerpts provided. Name the Article, Annex or Recital you rely on. "
    "If the excerpts do not contain the answer, say so."
)


class Index:
    def __init__(self, chunks: list[dict], vectors: np.ndarray):
        if len(chunks) != len(vectors):
            raise ValueError("chunks and vectors differ in length")
        self.chunks = chunks
        self.vectors = vectors

    @classmethod
    def load(cls) -> "Index":
        if not corpus.EMBEDDINGS.exists():
            raise SystemExit("No embeddings yet. Run: uv run python src/corpus.py embed")
        data = np.load(corpus.EMBEDDINGS)
        if str(data["chunks_sha256"]) != corpus.sha256(corpus.CHUNKS.read_bytes()):
            raise SystemExit("chunks.jsonl changed since it was embedded. Run the embed step again.")
        if str(data["model"]) != config.EMBEDDING_MODEL:
            raise SystemExit("Embeddings were made with another model. Run the embed step again.")
        return cls(corpus.load_chunks(), data["vectors"])

    def search(self, query_vector: np.ndarray, k: int) -> list[dict]:
        scores = self.vectors @ query_vector
        return [self.chunks[i] for i in np.argsort(-scores, kind="stable")[:k]]


def build_messages(question: str, chunks: list[dict]) -> list[dict]:
    excerpts = "\n\n---\n\n".join(chunk["text"] for chunk in chunks)
    return [{"role": "user", "content": f"Excerpts:\n\n{excerpts}\n\nQuestion: {question}"}]
