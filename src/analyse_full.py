"""The full run: summary tables and the two charts.

uv run python src/analyse.py full
"""

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

import config
import resume
from run import load_questions
from variants import VARIANTS

CORRECT = 4  # a score of 4 or 5 counts as a correct answer; fixed before seeing results
LABELS = {
    "baseline": "Baseline",
    "routing": "Routing",
    "trimming": "Trimming",
    "cache": "Cache",
    "output_limit": "Short answers",
}
MARKS = {
    "baseline": ("#666666", "o"),
    "routing": ("#257de0", "s"),
    "trimming": ("#d9730d", "^"),
    "cache": ("#0f8a5f", "D"),
    "output_limit": ("#8a4fbf", "v"),
}


def load(questions: list[dict], repeats: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per answer and one per call. Stops unless every answer is there and judged."""
    records = resume.saved_records(config.RESULTS_DIR / "full_answers.jsonl")
    scores = resume.saved_rows(config.RESULTS_DIR / "full_scores.csv")
    expected = len(questions) * len(VARIANTS) * repeats
    keys = {resume.key(record) for record in records}
    if len(records) != expected or len(keys) != expected:
        raise SystemExit(
            f"The full run has {len(keys)} of {expected} answers. "
            "Run: uv run python src/run.py full --resume"
        )
    if len(scores) != expected or {resume.key(row) for row in scores} != keys:
        raise SystemExit(
            f"{len(scores)} of {expected} answers are judged. "
            "Run: uv run python src/judge.py full --resume"
        )
    calls = pd.read_csv(config.RESULTS_DIR / "full.csv")
    calls["wh"] = (calls.energy_kwh_min + calls.energy_kwh_max) / 2 * 1000
    calls["gco2"] = (calls.gwp_kgco2eq_min + calls.gwp_kgco2eq_max) / 2 * 1000

    scored = pd.DataFrame(scores)
    scored["quality"] = pd.to_numeric(scored.quality_score.replace("", None))
    totals = calls.groupby(list(resume.KEY), as_index=False)[
        ["wh", "gco2", "input_tokens", "output_tokens", "cost_usd", "latency_ms"]
    ].sum()
    answers = pd.DataFrame(records)[[*resume.KEY, "route", "cached_from"]]
    answers = answers.merge(scored[[*resume.KEY, "quality"]], on=list(resume.KEY))
    answers = answers.merge(totals, on=list(resume.KEY), how="left", validate="one_to_one")
    if answers.wh.isna().any():
        raise SystemExit("Some answers have no row in full.csv.")
    return answers, calls


def summarise_runs(answers: pd.DataFrame) -> pd.DataFrame:
    """Each run gives one value per variant. Report the median run, and the range for energy."""
    answers = answers.assign(correct=answers.quality >= CORRECT)
    groups = answers.groupby(["variant", "run_id"])
    per_run = groups[
        ["wh", "gco2", "input_tokens", "output_tokens", "cost_usd", "latency_ms", "quality"]
    ].mean()
    correct = groups.correct.sum()
    per_run["correct_share"] = groups.correct.mean()
    per_run["wh_per_correct"] = groups.wh.sum() / correct.where(correct > 0)
    table = per_run.groupby("variant").median()
    table["wh_low"] = per_run.wh.groupby("variant").min()
    table["wh_high"] = per_run.wh.groupby("variant").max()
    return table.loc[list(VARIANTS)]


def paired(answers: pd.DataFrame) -> pd.DataFrame:
    """Each variant against the baseline, question by question, averaged over the runs."""
    means = answers.groupby(["question_id", "variant"])[["quality", "wh"]].mean()
    base = means.xs("baseline", level="variant")
    rows = {}
    for variant in VARIANTS[1:]:
        other = means.xs(variant, level="variant")
        quality = (other.quality - base.quality).dropna()
        rows[variant] = {
            "better": int((quality > 0).sum()),
            "same": int((quality == 0).sum()),
            "worse": int((quality < 0).sum()),
            "quality_change": quality.mean(),
            "energy_change": (other.wh / base.wh - 1).median(),
        }
    return pd.DataFrame.from_dict(rows, orient="index")


def checks(answers: pd.DataFrame, calls: pd.DataFrame, questions: list[dict]) -> list[str]:
    """What each variant did: router choices, cache hits, cut-off and refused answers."""
    by_id = {question["id"]: question for question in questions}

    def original(question_id: str) -> str:
        return by_id[question_id]["paraphrase_of"] or question_id

    routed = answers[answers.variant == "routing"]
    lines = []
    for label in ("easy", "hard"):
        ids = [q["id"] for q in questions if q["difficulty"] == label]
        chosen = routed[routed.question_id.isin(ids)].route
        if len(chosen):
            lines.append(
                f"Router: {int((chosen == label).sum())} of {len(chosen)} routing answers to "
                f"questions labelled {label} were judged {label} (all runs)."
            )
    hits = answers[(answers.variant == "cache") & (answers.cached_from != "")]
    false = sum(original(h.question_id) != original(h.cached_from) for h in hits.itertuples())
    paraphrases = sum(bool(q["paraphrase_of"]) for q in questions) * answers.run_id.nunique()
    lines.append(
        f"Cache: {len(hits)} hits ({false} false) with {paraphrases} paraphrases asked."
    )
    generated = calls[calls.call_purpose == "generate"]
    for reason, text in (("max_tokens", "cut off by the token cap"), ("refusal", "refused")):
        counts = generated[generated.finish_reason == reason].groupby("variant").size()
        detail = ", ".join(f"{LABELS[v]} {n}" for v, n in counts.items()) or "none"
        lines.append(f"Answers {text}: {detail}.")
    lines.append(f"Answers without a readable judge score: {int(answers.quality.isna().sum())}.")
    return lines


def report(table: pd.DataFrame, pairs: pd.DataFrame, notes: list[str], counts: str) -> str:
    base = table.wh["baseline"]
    lines = [
        "# Full run",
        "",
        f"{counts} Each figure is the median of the runs. Energy and carbon are estimates "
        "(middle of the EcoLogits range); the Wh range is lowest to highest run. "
        f"Router calls are included; judge calls are not. Correct means a score of {CORRECT} "
        "or more.",
        "",
        "| Version | Wh per answer (range) | vs baseline | Wh per correct answer | gCO2e "
        "| Quality (1–5) | Correct | Input tokens | Output tokens | List price USD | Latency s |",
        "|---" * 11 + "|",
    ]
    for variant, row in table.iterrows():
        saving = "–" if variant == "baseline" else f"{row.wh / base - 1:+.0%}"
        per_correct = "–" if pd.isna(row.wh_per_correct) else f"{row.wh_per_correct:.3f}"
        lines.append(
            f"| {LABELS[variant]} | {row.wh:.3f} ({row.wh_low:.3f}–{row.wh_high:.3f}) "
            f"| {saving} | {per_correct} | {row.gco2:.3f} | {row.quality:.2f} "
            f"| {row.correct_share:.0%} | {row.input_tokens:.0f} | {row.output_tokens:.0f} "
            f"| {row.cost_usd:.5f} | {row.latency_ms / 1000:.1f} |"
        )
    lines += [
        "",
        "## Against the baseline, question by question",
        "",
        "| Version | Quality better | same | worse | Mean quality change | Median energy change |",
        "|---" * 6 + "|",
    ]
    for variant, row in pairs.iterrows():
        lines.append(
            f"| {LABELS[variant]} | {row.better:.0f} | {row.same:.0f} | {row.worse:.0f} "
            f"| {row.quality_change:+.2f} | {row.energy_change:+.0%} |"
        )
    lines += ["", "## Checks", ""] + [f"- {note}" for note in notes]
    return "\n".join(lines) + "\n"


def style(axis) -> None:
    axis.grid(axis="y", color="#e7e7e7", linewidth=0.8)
    axis.set_axisbelow(True)
    axis.tick_params(length=0)
    for side, spine in axis.spines.items():
        spine.set_visible(side == "bottom")


def bar_chart(table: pd.DataFrame, path) -> None:
    """Energy per answer with quality on each bar, and input tokens in a second panel."""
    figure, (top, bottom) = plt.subplots(
        2, 1, figsize=(10, 7.5), sharex=True, height_ratios=(2, 1), layout="constrained"
    )
    names = [LABELS[v] for v in table.index]
    colors = [MARKS[v][0] for v in table.index]
    spread = [table.wh - table.wh_low, table.wh_high - table.wh]
    bars = top.bar(names, table.wh, color=colors, yerr=spread, capsize=4)
    top.bar_label(bars, labels=[f"quality {q:.2f}" for q in table.quality], padding=4)
    top.set_ylim(0, table.wh_high.max() * 1.15)
    top.set_ylabel("Estimated Wh per answer")
    top.set_title("Energy per answer (line: lowest to highest run)", loc="left")
    tokens = bottom.bar(names, table.input_tokens, color=colors)
    bottom.bar_label(tokens, fmt="{:,.0f}", padding=2)
    bottom.set_ylim(0, table.input_tokens.max() * 1.2)
    bottom.set_title("Input tokens per answer (not in the energy estimate)", loc="left")
    style(top)
    style(bottom)
    figure.savefig(path, dpi=160)
    plt.close(figure)


def scatter_chart(table: pd.DataFrame, path) -> None:
    """Energy against quality, one dot per variant. Better variants sit top left."""
    figure, axis = plt.subplots(figsize=(10, 6), layout="constrained")
    for variant, row in table.iterrows():
        color, marker = MARKS[variant]
        label = f"{LABELS[variant]}: {row.wh:.2f} Wh, quality {row.quality:.2f}"
        axis.scatter(row.wh, row.quality, s=130, color=color, marker=marker,
                     alpha=0.8, label=label)  # fmt: skip
    axis.set_xlim(0, table.wh.max() * 1.15)
    axis.set_ylim(1, 5.2)
    axis.set_yticks([1, 2, 3, 4, 5])
    axis.set_xlabel("Estimated energy per answer (watt-hours)")
    axis.set_ylabel("Answer quality (1–5, AI judge)")
    axis.set_title("Energy and answer quality: further left and higher is better", loc="left")
    axis.legend(loc="lower left", frameon=False)
    style(axis)
    figure.savefig(path, dpi=160)
    plt.close(figure)


def full_analysis(questions: list[dict] | None = None, repeats: int = config.REPEATS) -> None:
    questions = questions or load_questions()
    answers, calls = load(questions, repeats)
    table = summarise_runs(answers)
    counts = f"{len(questions)} questions, {len(VARIANTS)} versions, {repeats} runs."
    text = report(table, paired(answers), checks(answers, calls, questions), counts)
    summary = config.RESULTS_DIR / "full_summary.md"
    summary.write_text(text, encoding="utf-8")
    bar_chart(table, config.RESULTS_DIR / "full_energy.png")
    scatter_chart(table, config.RESULTS_DIR / "full_scatter.png")
    print(text)
    print(f"Wrote {summary.name}, full_energy.png and full_scatter.png in {config.RESULTS_DIR}")
