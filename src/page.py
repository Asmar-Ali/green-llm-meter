"""A local preview of the results page, from the pilot and hard runs.

uv run python src/page.py   # results/preview.html (run src/analyse.py first for the chart)
"""

import base64
import html
import json

import pandas as pd

import analyse
import config

PAGE = config.RESULTS_DIR / "preview.html"

VARIANTS = {
    "baseline": ("Baseline", "Large model, 8 passages"),
    "routing": ("Routing", "Small model for questions judged easy"),
    "trimming": ("Trimming", "3 passages instead of 8"),
    "cache": ("Cache", "Reuses the answer to a similar question"),
    "output_limit": ("Short answers", "3 sentences at most"),
}
RUNS = {
    "pilot": ("Easy questions", config.QUESTIONS_CSV),
    "hard": ("Hard questions", config.HARD_QUESTIONS_CSV),
}

STYLE = """
body { font: 16px/1.55 system-ui, sans-serif; color: #191919; background: #fff;
       max-width: 62rem; margin: 2rem auto; padding: 0 1rem; }
h1 { font-size: 1.6rem; margin-bottom: .3rem; } h2 { font-size: 1.15rem; margin-top: 2.2rem; }
.note { background: #f4f4f4; border-left: 4px solid #666; padding: .7rem 1rem; }
img { width: 100%; height: auto; }
.scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
th, td { text-align: right; padding: .45rem .6rem; border-bottom: 1px solid #e7e7e7; }
th:first-child, td:first-child { text-align: left; }
small { color: #666; display: block; }
details { border-bottom: 1px solid #e7e7e7; padding: .45rem 0; }
summary { cursor: pointer; }
.answer { white-space: pre-wrap; background: #f8f8f8; padding: .7rem; margin: .3rem 0 .9rem; }
"""


def summary_table(name: str) -> str:
    table = analyse.summarise(name)
    calls = pd.read_csv(config.RESULTS_DIR / f"{name}.csv")
    cost = calls.groupby("variant").cost_usd.sum() / table.answers
    base = table.wh["baseline"]
    rows = []
    for variant, (label, change) in VARIANTS.items():
        row = table.loc[variant]
        saving = "–" if variant == "baseline" else f"{(row.wh / base - 1) * 100:+.0f}%"
        rows.append(
            f"<tr><td>{label}<small>{change}</small></td><td>{row.wh:.2f}</td>"
            f"<td>{saving}</td><td>{row.quality:.1f}</td><td>${cost[variant]:.4f}</td></tr>"
        )
    return (
        "<div class='scroll'><table><tr><th>Version</th><th>Wh per answer</th>"
        "<th>Energy vs baseline</th><th>Quality (1–5)</th><th>Cost per answer</th></tr>"
        + "".join(rows)
        + "</table></div>"
    )


def answers(name: str) -> str:
    questions = pd.read_csv(RUNS[name][1]).set_index("id")
    scores = pd.read_csv(config.RESULTS_DIR / f"{name}_scores.csv")
    score = scores.set_index(["variant", "question_id"]).quality_score
    lines = (config.RESULTS_DIR / f"{name}_answers.jsonl").read_text().splitlines()
    saved = {(a["variant"], a["question_id"]): a for a in map(json.loads, lines)}
    blocks = []
    for question_id in dict.fromkeys(question for _, question in saved):
        question = questions.loc[question_id]
        parts = [
            f"<p><b>Reference answer</b></p>"
            f"<div class='answer'>{html.escape(question.reference_answer)}</div>"
        ]
        for variant, (label, _) in VARIANTS.items():
            answer = saved[variant, question_id]
            parts.append(
                f"<p><b>{label}</b> · quality {score[variant, question_id]} · "
                f"{html.escape(answer['model'])}</p>"
                f"<div class='answer'>{html.escape(answer['answer'])}</div>"
            )
        blocks.append(
            f"<details><summary>{html.escape(question.question)}</summary>{''.join(parts)}</details>"
        )
    return "".join(blocks)


def main() -> None:
    chart = base64.b64encode(analyse.CHART.read_bytes()).decode()
    sections = "".join(
        f"<h2>{title}</h2>{summary_table(name)}<p>Read the answers:</p>{answers(name)}"
        for name, (title, _) in RUNS.items()
    )
    PAGE.write_text(
        f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Green LLM Pipeline Meter: preliminary results</title>
<style>{STYLE}</style>
</head>
<body>
<h1>Green LLM Pipeline Meter</h1>
<p>Five versions of one question-answering system about the EU AI Act: how much energy
and money does each use, and how good are the answers?</p>
<p class="note"><b>Preliminary.</b> Pilot data only: 5 easy and 10 hard questions, one run each.
The full run has not been done.</p>
<img src="data:image/png;base64,{chart}"
     alt="Energy per answer against answer quality for the five versions; figures in the tables below">
{sections}
<h2>Limits</h2>
<ul>
<li>Energy is estimated with EcoLogits, not measured. The tables show the middle of its range.</li>
<li>The estimate depends on model size (assumed, not published) and answer length.
Text sent in is not counted.</li>
<li>Calls went through Claude Code, which adds text of its own to every request.</li>
<li>Cost is the API list price without caching, not money spent.</li>
<li>An AI judge scored the answers, and it comes from the same provider as the models.</li>
<li>Hard questions were chosen so that 8 passages hold everything needed. This favours the
baseline over trimming.</li>
<li>Routing judged every hard question hard, so the small model is untested on them.</li>
<li>No hard question was repeated, so the cache had nothing to reuse. Its difference from
the baseline is variation between runs.</li>
</ul>
<p><small>EU AI Act text: EUR-Lex, © European Union.</small></p>
</body>
</html>
""",
        encoding="utf-8",
    )
    print(f"Wrote {PAGE}")


if __name__ == "__main__":
    main()
