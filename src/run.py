"""Run the pipeline variants and save every call and answer in results/.

uv run python src/run.py smoke                 # one large and one small call, prints energy
uv run python src/run.py pilot                 # 5 questions x 5 variants
uv run python src/run.py baseline [--limit 5]  # baseline over data/questions.csv
uv run python src/run.py hard                  # the 10 harder questions x 5 variants
uv run python src/run.py full                  # all questions x 5 variants x 3 runs
uv run python src/run.py full --resume         # continue a run that stopped partway
"""

import argparse
import csv
import datetime as dt
import json
from pathlib import Path

import config
import corpus
import meter
import resume
from pipeline import Index
from variants import VARIANTS, Run

ANSWER_SETS = ("baseline", "pilot", "hard", "full")
QUESTION_FIELDS = ["id", "question", "reference_answer", "difficulty", "paraphrase_of"]


def load_questions(path: Path = config.QUESTIONS_CSV) -> list[dict]:
    """Read the questions and check the rules the later cache variant depends on."""
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != QUESTION_FIELDS:
            raise SystemExit(f"{path.name} must have the columns {','.join(QUESTION_FIELDS)}")
        rows = list(reader)
    seen: set[str] = set()
    for row in rows:
        where = f"{path.name}, question {row['id']!r}"
        if not row["id"] or row["id"] in seen:
            raise SystemExit(f"{where}: ids must be present and unique")
        if not row["question"] or not row["reference_answer"]:
            raise SystemExit(f"{where}: question and reference_answer are required")
        if row["difficulty"] not in ("easy", "hard"):
            raise SystemExit(f"{where}: difficulty must be easy or hard")
        if row["paraphrase_of"] and row["paraphrase_of"] not in seen:
            raise SystemExit(f"{where}: a paraphrase must come after its original")
        seen.add(row["id"])
    if not rows:
        raise SystemExit(f"{path.name} has no questions yet")
    return rows


def new_run_id() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def smoke() -> None:
    client = meter.make_client()
    log = config.RESULTS_DIR / "smoke.csv"
    run_id = new_run_id()
    for model in (config.LARGE_MODEL, config.SMALL_MODEL, config.JUDGE_MODEL):
        answer, row = meter.metered_chat(
            client,
            log_path=log,
            run_id=run_id,
            variant="smoke",
            question_id="smoke",
            call_purpose="generate",
            model=model,
            messages=[{"role": "user", "content": "In one sentence, what is the EU AI Act?"}],
        )
        low, high = float(row["energy_kwh_min"]) * 1000, float(row["energy_kwh_max"]) * 1000
        print(
            f"{row['model_returned']}: {row['output_tokens']} output tokens, "
            f"{low:.4f} to {high:.4f} Wh, ${row['cost_usd']}\n  {answer}"
        )


def pilot_questions(questions: list[dict], size: int = 5) -> list[dict]:
    """The first few questions plus one paraphrase and its original, so the cache can hit."""
    paraphrase = next((q for q in questions if q["paraphrase_of"]), None)
    if paraphrase is None:
        return questions[:size]
    original = next(q for q in questions if q["id"] == paraphrase["paraphrase_of"])
    others = [q for q in questions if not q["paraphrase_of"] and q is not original]
    return [original, *others[: size - 2], paraphrase]


def prepare_outputs(paths: list[Path], overwrite: bool) -> None:
    existing = [path.name for path in paths if path.exists()]
    if existing and not overwrite:
        raise SystemExit(
            f"{', '.join(existing)} already exists. "
            "Pass --resume to continue or --overwrite to replace."
        )
    for path in paths:
        path.unlink(missing_ok=True)
        path.parent.mkdir(parents=True, exist_ok=True)


def run_variants(
    name: str,
    questions: list[dict],
    variants: tuple[str, ...],
    repeats: int,
    overwrite: bool,
    resuming: bool = False,
) -> None:
    index = Index.load()
    log = config.RESULTS_DIR / f"{name}.csv"
    answers = config.RESULTS_DIR / f"{name}_answers.jsonl"
    client = meter.make_client()
    # Embedded once, locally; every variant uses the same question vectors.
    vectors = corpus.embed_texts([q["question"] for q in questions], "search_query")
    saved = {}
    if resuming:
        saved = {resume.key(record): record for record in resume.saved_records(answers)}
    else:
        prepare_outputs([log, answers], overwrite)

    stamps = {run_id.rsplit("-", 1)[0] for run_id, _, _ in saved}
    stamp = stamps.pop() if stamps else new_run_id()
    planned = {
        (f"{stamp}-{repeat}", variant, question["id"])
        for repeat in range(1, repeats + 1)
        for question in questions
        for variant in variants
    }
    if not saved.keys() <= planned:
        raise SystemExit(
            f"{answers.name} does not match this run: check --limit and the questions file."
        )
    if resuming:
        dropped = resume.discard_unfinished(log, set(saved))
        print(f"Resuming: {len(saved)} answers saved, {dropped} unfinished calls set aside.")
    total = len(planned)
    done = len(saved)
    for repeat in range(1, repeats + 1):
        run = Run(client, index, log, f"{stamp}-{repeat}")  # a new run has an empty cache
        for position, (question, vector) in enumerate(zip(questions, vectors)):
            # Variants take turns, and turns going first, so time of day affects all equally.
            shift = (position + repeat) % len(variants)
            for variant in variants[shift:] + variants[:shift]:
                if earlier := saved.get((run.run_id, variant, question["id"])):
                    # Put back what the cache held when the run stopped.
                    if variant == "cache" and not earlier["cached_from"]:
                        run.cache.add(vector, earlier)
                    continue
                record = run.answer(variant, question, vector)
                with answers.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                done += 1
                print(f"{done}/{total} run {repeat} {question['id']} {variant}")
    with log.open(newline="", encoding="utf-8") as handle:
        cost = sum(float(row["cost_usd"]) for row in csv.DictReader(handle))
    print(f"Done. ${cost:.4f}. Next: uv run python src/judge.py {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["smoke", *ANSWER_SETS])
    parser.add_argument("--limit", type=int, help="only the first N questions (not for pilot)")
    existing = parser.add_mutually_exclusive_group()
    existing.add_argument("--overwrite", action="store_true", help="replace earlier results")
    existing.add_argument("--resume", action="store_true", help="continue a stopped run")
    args = parser.parse_args()
    mode = (args.overwrite, args.resume)
    if args.command == "smoke":
        smoke()
    elif args.command == "pilot":
        run_variants("pilot", pilot_questions(load_questions()), VARIANTS, 1, *mode)
    elif args.command == "hard":
        questions = load_questions(config.HARD_QUESTIONS_CSV)[: args.limit]
        run_variants("hard", questions, VARIANTS, 1, *mode)
    elif args.command == "baseline":
        run_variants(
            "baseline", load_questions()[: args.limit], ("baseline",), 1, *mode
        )
    else:
        run_variants(
            "full", load_questions()[: args.limit], VARIANTS, config.REPEATS, *mode
        )
