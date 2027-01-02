"""A hand check of the judge: 10 answers from the full run, 2 per variant.

uv run python src/manual_check.py sheet     # write results/manual_check.md to fill in
uv run python src/manual_check.py compare   # after filling it in, compare with the judge

For each variant, one answer the judge gave 5 and one it gave less, so low scores get
checked too. The agreement figures therefore describe this sample, not the whole run.
"""

import argparse
import random
import re

import config
import resume
from run import load_questions
from variants import VARIANTS

SEED = 20270101
SEEN_BEFORE = {"q33", "q35"}  # their low scores were discussed before this check was made


def select(records: list[dict], scores: dict[tuple, str]) -> list[dict]:
    """The same 10 answers, in the same shuffled order, every time."""
    picker = random.Random(SEED)
    chosen, used = [], set(SEEN_BEFORE)

    def candidates(variant: str, top: bool) -> list[dict]:
        return [
            record
            for record in records
            if record["variant"] == variant
            and record["question_id"] not in used
            and scores.get(resume.key(record))
            and (scores[resume.key(record)] == "5") == top
        ]

    # Low scores are rare, so the variants with the fewest questions to pick from go first.
    scarcest = sorted(VARIANTS, key=lambda v: len({r["question_id"] for r in candidates(v, False)}))
    for top in (False, True):
        for variant in scarcest:
            pool = candidates(variant, top)
            if not pool:
                raise SystemExit(f"No {variant} answer left to pick for the check.")
            record = picker.choice(pool)
            used.add(record["question_id"])
            chosen.append(record)
    picker.shuffle(chosen)
    return chosen


def load() -> tuple[list[dict], dict[tuple, str]]:
    records = resume.saved_records(config.RESULTS_DIR / "full_answers.jsonl")
    rows = resume.saved_rows(config.RESULTS_DIR / "full_scores.csv")
    scores = {resume.key(row): row["quality_score"] for row in rows}
    return select(records, scores), scores


def write_sheet() -> None:
    path = config.RESULTS_DIR / "manual_check.md"
    if path.exists():
        raise SystemExit(f"{path.name} already exists. Delete it to start again.")
    chosen, _ = load()
    questions = {question["id"]: question for question in load_questions()}
    parts = [
        "# Manual check of the judge",
        "Write a number from 1 to 5 after each `My score:`. Grade each answer against the "
        "reference answer before comparing.",
        "- 5: correct and complete\n- 4: correct, with a minor omission or imprecision\n"
        "- 3: partly correct, or an important part is missing\n- 2: mostly wrong\n"
        "- 1: wrong, or no answer given",
        "Do not reward length. Extra detail that does not contradict the reference is neither "
        "good nor bad.",
    ]
    for number, record in enumerate(chosen, start=1):
        question = questions[record["question_id"]]
        quoted = "\n".join(f"> {line}".rstrip() for line in record["answer"].split("\n"))
        parts += [
            f"## Answer {number}",
            f"**Question:** {question['question']}",
            f"**Reference answer:** {question['reference_answer']}",
            quoted,
            "My score:",
        ]
    path.write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    print(f"Wrote {path}")


def compare() -> None:
    text = (config.RESULTS_DIR / "manual_check.md").read_text(encoding="utf-8")
    mine = [line.strip() for line in re.findall(r"^My score:(.*)$", text, re.MULTILINE)]
    chosen, scores = load()
    if len(mine) != len(chosen) or any(score not in set("12345") for score in mine):
        raise SystemExit("Every 'My score:' line needs one number from 1 to 5.")
    pairs = [(int(score), int(scores[resume.key(r)])) for score, r in zip(mine, chosen)]
    for number, ((own, judged), record) in enumerate(zip(pairs, chosen), start=1):
        print(
            f"{number:>2}  {record['variant']:<12} {record['question_id']}  "
            f"you {own}  judge {judged}"
        )
    total = len(pairs)
    print(f"Same score: {sum(a == b for a, b in pairs)} of {total}")
    print(f"Within one point: {sum(abs(a - b) <= 1 for a, b in pairs)} of {total}")
    verdicts = sum((a >= 4) == (b >= 4) for a, b in pairs)
    print(f"Same verdict on correct (4 or more): {verdicts} of {total}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["sheet", "compare"])
    {"sheet": write_sheet, "compare": compare}[parser.parse_args().step]()
