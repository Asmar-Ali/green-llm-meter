"""The results page, from the full run and the harder questions.

uv run python src/page.py   # results/preview.html (run src/analyse.py full first for the charts)
"""

import base64
import html
import json

import pandas as pd

import analyse
import analyse_full
import config
from run import load_questions

PAGE = config.RESULTS_DIR / "preview.html"
REPO = "https://github.com/Asmar-Ali/green-llm-meter"

VARIANTS = {
    "baseline": ("Baseline", "Large model, 8 passages"),
    "routing": ("Routing", "Small model for questions judged easy"),
    "trimming": ("Trimming", "3 passages instead of 8"),
    "cache": ("Cache", "Reuses the answer to a similar question"),
    "output_limit": ("Short answers", "3 sentences at most"),
}
QUESTIONS = {"full": config.QUESTIONS_CSV, "hard": config.HARD_QUESTIONS_CSV}

STYLE = """
body { font: 16px/1.55 system-ui, sans-serif; color: #191919; background: #fff;
       max-width: 62rem; margin: 2rem auto; padding: 0 1rem; overflow-wrap: break-word; }
h1 { font-size: 1.6rem; margin-bottom: .3rem; } h2 { font-size: 1.15rem; margin-top: 2.2rem; }
.note { background: #f4f4f4; border-left: 4px solid #666; padding: .7rem 1rem; }
img { width: 100%; height: auto; margin-top: 1.5rem; }
.finding { font-size: 1.2rem; line-height: 1.45; }
.scroll { overflow-x: auto; }
.whole { white-space: nowrap; }
table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
th, td { text-align: right; padding: .45rem .6rem; border-bottom: 1px solid #e7e7e7; }
th:first-child, td:first-child { text-align: left; }
td { vertical-align: top; } th[scope=row] { font-weight: normal; }
small { color: #666; display: block; }
details { border-bottom: 1px solid #e7e7e7; padding: .45rem 0; }
summary { cursor: pointer; }
.answer { white-space: pre-wrap; background: #f8f8f8; padding: .7rem; margin: .3rem 0 .9rem; }
"""


def saving(wh: float, base: float) -> str:
    return f"{(wh / base - 1) * 100:+.0f}%".replace("-", "−")


def html_table(headings: list[str], rows: dict[str, list[str]]) -> str:
    """One row per variant, with its name and the one change it makes in the first column."""
    body = ""
    for variant, cells in rows.items():
        label, change = VARIANTS[variant]
        body += f"<tr><th scope='row'>{label}<small>{change}</small></th>"
        body += "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"
    head = "".join(f"<th scope='col'>{heading}</th>" for heading in ["Version", *headings])
    return f"<div class='scroll'><table><tr>{head}</tr>{body}</table></div>"


def full_table(table: pd.DataFrame) -> str:
    base = table.wh["baseline"]
    rows = {
        variant: [
            f"{row.wh:.2f}",
            "–" if variant == "baseline" else saving(row.wh, base),
            f"{row.gco2:.2f}",
            f"{row.quality:.2f}",
            f"{row.correct_share:.0%}",
            f"${row.cost_usd:.4f}",
            f"{row.latency_ms / 1000:.1f}",
        ]
        for variant, row in table.iterrows()
    }
    headings = ["Wh per answer", "Energy vs baseline", "gCO2e", "Quality <span class='whole'>(1–5)</span>",
                "Scored 4 or 5", "List price", "Seconds"]  # fmt: skip
    return html_table(headings, rows)


def hard_table(table: pd.DataFrame) -> str:
    base = table.wh["baseline"]
    rows = {
        variant: [
            f"{table.wh[variant]:.2f}",
            "–" if variant == "baseline" else saving(table.wh[variant], base),
            f"{table.quality[variant]:.1f}",
        ]
        for variant in VARIANTS
    }
    return html_table(["Wh per answer", "Energy vs baseline", "Quality <span class='whole'>(1–5)</span>"], rows)


def image(name: str, alt: str) -> str:
    data = base64.b64encode((config.RESULTS_DIR / name).read_bytes()).decode()
    return f'<img src="data:image/png;base64,{data}" alt="{alt}">'


def answers(name: str) -> str:
    """Every question with the five answers from the first run."""
    questions = pd.read_csv(QUESTIONS[name]).set_index("id")
    scores = pd.read_csv(config.RESULTS_DIR / f"{name}_scores.csv")
    score = scores.set_index(["run_id", "variant", "question_id"]).quality_score
    lines = (config.RESULTS_DIR / f"{name}_answers.jsonl").read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines]
    first = min(record["run_id"] for record in records)
    saved = {(r["variant"], r["question_id"]): r for r in records if r["run_id"] == first}
    blocks = []
    for question_id in questions.index:
        question = questions.loc[question_id]
        parts = [
            f"<p><b>Reference answer</b></p>"
            f"<div class='answer'>{html.escape(question.reference_answer)}</div>"
        ]
        for variant, (label, _) in VARIANTS.items():
            answer = saved[variant, question_id]
            value = score[first, variant, question_id]
            quality = "no readable score" if pd.isna(value) else f"quality {value:.0f}"
            reused = " · reused from the cache" if answer["cached_from"] else ""
            parts.append(
                f"<p><b>{label}</b> · {quality} · {html.escape(answer['model'])}{reused}</p>"
                f"<div class='answer'>{html.escape(answer['answer'])}</div>"
            )
        blocks.append(
            f"<details><summary>{html.escape(question.question)}</summary>{''.join(parts)}</details>"
        )
    return "".join(blocks)


def main() -> None:
    questions = load_questions()
    records, _ = analyse_full.load(questions, config.REPEATS)
    full = analyse_full.summarise_runs(records)
    routed = records[records.variant == "routing"]
    hits = (records[records.variant == "cache"].cached_from != "").sum()
    paraphrases = sum(bool(q["paraphrase_of"]) for q in questions) * config.REPEATS
    hard = analyse.summarise("hard")
    short = 1 - full.wh["output_limit"] / full.wh["baseline"]
    PAGE.write_text(
        f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Green LLM Pipeline Meter: results</title>
<style>{STYLE}</style>
</head>
<body>
<h1>Green LLM Pipeline Meter</h1>
<p>Five versions of one question-answering system about the EU AI Act: how much energy, carbon
and money does each use, and how good are the answers?</p>
<p class="finding"><b>Asking for at most 3 sentences cut estimated energy by {short:.0%}, with
almost no change in answer quality.</b></p>
<p class="note">Energy and carbon are estimates, not measurements. They depend on assumed model
sizes. See the <a href="#limits">limits</a>.</p>

<h2>Main test</h2>
<p>{len(questions)} questions, {len(VARIANTS)} versions, {config.REPEATS} runs: {len(records)}
answers. Each figure is the median of the runs.</p>
{full_table(full)}
{image("full_energy.png", "Bar charts of estimated energy and of input tokens per answer for the five versions; energy figures are in the table above")}
<ul>
<li><b>Short answers</b> saved the most energy and were the fastest.</li>
<li><b>Routing</b> saves energy only when the router recognises an easy question.
Every question was labelled easy, but only
{(routed.route == "easy").sum()} of {len(routed)} answers came from the small model.</li>
<li><b>Trimming</b> was the only version with answers scored below 4.</li>
<li><b>The cache</b> saved little because it recognised only {hits} of {paraphrases}
reworded questions.</li>
</ul>
{image("full_scatter.png", "Estimated energy per answer against answer quality for the five versions; figures are in the table above")}

<h2>Harder questions</h2>
<p>10 questions that need several parts of the Act, or apply it to a situation. One run only, so
small differences mean little.</p>
{hard_table(hard)}
<ul>
<li><b>Short answers</b> still saved the most, at the same quality as the baseline.</li>
<li><b>Trimming</b> lost the most quality: 3 passages were often not enough.</li>
<li><b>Routing</b> sent every question to the large model, so it had almost nothing to save.</li>
<li><b>The cache</b> had no repeated questions to reuse. Its difference from the baseline is
variation between answers.</li>
</ul>

<h2 id="limits">Limits</h2>
<ul>
<li>Energy is estimated with EcoLogits, and the tables show the middle of its range. Carbon assumes
the average US electricity mix.</li>
<li>The estimate depends on answer length and model size. Anthropic does not publish model sizes, so
the saving from routing depends heavily on an assumption.</li>
<li>Text sent to the model is not counted, so the estimate cannot show the full effect of
trimming.</li>
<li>The main questions are deliberately easy. The scores compare the versions; they do not show how
well the system answers questions about the Act in general.</li>
<li>The harder questions were chosen so that 8 passages hold everything needed. This favours the
baseline over trimming.</li>
<li>An AI judge scored the answers, and it comes from the same provider as the models. In a hand
check of 10 answers, 9 scores matched and one differed by a point. The check was not blind, and
the judge had given all 10 a 4 or 5, so it does not show whether the judge catches wrong
answers.</li>
<li>Calls went through Claude Code, which adds text of its own to every request.</li>
<li>List price is the API price without caching, not money spent.</li>
</ul>

<h2>Read the answers</h2>
<p>These are the answers from the first run. All runs, the code and the logs are
<a href="{REPO}">on GitHub</a>.</p>
<h3>Main test</h3>
{answers("full")}
<h3>Harder questions</h3>
{answers("hard")}
<p><small>By Asmar Ali. EU AI Act text: EUR-Lex, © European Union.</small></p>
</body>
</html>
""",
        encoding="utf-8",
    )
    print(f"Wrote {PAGE}")


if __name__ == "__main__":
    main()
