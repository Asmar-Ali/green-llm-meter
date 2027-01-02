"""Charts from the saved results.

uv run python src/analyse.py        # results/pilot_chart.png from the pilot and hard runs
uv run python src/analyse.py full   # tables and both charts from the full run
"""

import argparse

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

import config

CHART = config.RESULTS_DIR / "pilot_chart.png"

BLUE, INK, GREY, GRID, AXIS = "#257de0", "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def summarise(name: str) -> pd.DataFrame:
    """Energy per answer (all calls, router included) and mean judge score, by variant."""
    calls = pd.read_csv(config.RESULTS_DIR / f"{name}.csv")
    scores = pd.read_csv(config.RESULTS_DIR / f"{name}_scores.csv")
    calls["wh"] = (calls.energy_kwh_min + calls.energy_kwh_max) / 2 * 1000
    table = pd.DataFrame(
        {
            "answers": scores.groupby("variant").size(),
            "quality": scores.groupby("variant").quality_score.mean(),
            "wh": calls.groupby("variant").wh.sum(),
            "cache_hits": calls[calls.cache_hit == "yes"].groupby("variant").size(),
        }
    ).fillna({"cache_hits": 0})
    table["wh"] /= table.answers
    return table


def draw_panel(axis, table: pd.DataFrame, title: str, labels: list[tuple]) -> None:
    """One dot per variant. Each label names the variants it covers and where its text goes."""
    axis.set_title(title, loc="left", fontsize=13, color=INK, fontweight="bold", pad=8)
    for variant, row in table.iterrows():
        baseline = variant == "baseline"
        axis.scatter(
            row.wh, row.quality, s=110, zorder=3 if baseline else 4,
            color=GREY if baseline else BLUE, edgecolor="white", linewidth=1.5,
        )  # fmt: skip
    for variants, text, x, y in labels:
        points = table.loc[variants]
        low, high = points.wh.min(), points.wh.max()
        energy = f"{low:.1f} Wh" if f"{low:.1f}" == f"{high:.1f}" else f"{low:.1f}–{high:.1f} Wh"
        score = " / ".join(sorted({f"{q:.1f}" for q in points.quality}))
        label = {"ha": "center", "va": "top", "fontsize": 10.5, "color": INK, "linespacing": 1.45}
        text = axis.text(x, y, f"{text}\n{energy}  ·  quality {score}", **label)
        for row in points.itertuples():  # one leader line to every dot the label covers
            axis.annotate(
                "", xy=(row.wh, row.quality), xytext=(0.5, 1), textcoords=text,
                arrowprops={"arrowstyle": "-", "color": AXIS, "shrinkA": 3, "shrinkB": 7},
            )  # fmt: skip
    axis.set_xlim(0, 4.3)
    axis.set_ylim(0.7, 5.35)
    axis.set_yticks([1, 2, 3, 4, 5])
    axis.set_ylabel("Answer quality (1–5)", color=GREY, fontsize=10.5)
    axis.grid(color=GRID, linewidth=0.8)
    axis.tick_params(colors=GREY, length=0, labelbottom=True)
    for side, spine in axis.spines.items():
        spine.set_visible(side == "bottom")
        spine.set_color(AXIS)


def pilot_chart() -> None:
    easy, hard = summarise("pilot"), summarise("hard")
    figure, (top, bottom) = plt.subplots(2, 1, figsize=(13, 9), sharex=True)
    figure.subplots_adjust(left=0.065, right=0.98, top=0.855, bottom=0.14, hspace=0.3)

    draw_panel(
        top, easy, f"Easy questions ({int(easy.answers.iloc[0])}): the answer is in one passage",
        [
            (["routing"], "Routing: small model for easy questions", 0.55, 3.35),
            (["output_limit"], "Short answers: 3 sentences at most", 0.9, 4.45),
            (["trimming"], "Trimming: 3 passages instead of 8", 1.45, 2.4),
            (
                ["baseline", "cache"],
                "Baseline (large model, 8 passages), and\n"
                f"cache: {int(easy.cache_hits['cache'])} answer reused for a repeated question",
                2.75, 3.95,
            ),
        ],
    )  # fmt: skip
    draw_panel(
        bottom, hard, f"Hard questions ({int(hard.answers.iloc[0])}): several parts of the law",
        [
            (["output_limit"], "Short answers: 3 sentences at most", 1.0, 3.9),
            (["trimming"], "Trimming: 3 passages instead of 8", 2.4, 2.75),
            (
                ["baseline", "routing", "cache"],
                "Baseline, routing and cache\n"
                "All used the large model: routing judged every\n"
                "question hard, and no question was repeated",
                3.5, 3.6,
            ),
        ],
    )  # fmt: skip
    bottom.set_xlabel("Estimated energy per answer (watt-hours)", color=GREY, fontsize=10.5)

    figure.text(0.065, 0.965, "PILOT: energy per answer and answer quality",
                fontsize=17, fontweight="bold", color=INK)  # fmt: skip
    figure.text(0.065, 0.925,
                "Five versions of one question-answering system about the EU AI Act. "
                "Further left uses less energy; higher means better answers.",
                fontsize=11.5, color=GREY)  # fmt: skip
    figure.text(
        0.065, 0.02,
        "Energy is estimated, not measured (EcoLogits, middle of a range of roughly ±30% or "
        "more; based on model and answer length, not on the text sent in).\n"
        "Quality is scored by an AI judge against reference answers. One run per question. "
        "Hard questions were chosen so that 8 passages hold everything needed.",
        fontsize=9.5, color=GREY, linespacing=1.6,
    )  # fmt: skip
    figure.savefig(CHART, dpi=160)
    plt.close(figure)
    for name, table in (("easy", easy), ("hard", hard)):
        print(f"{name}\n{table.round(2).to_string()}")
    print(f"Wrote {CHART}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", nargs="?", choices=["pilot", "full"], default="pilot")
    if parser.parse_args().name == "full":
        import analyse_full

        analyse_full.full_analysis()
    else:
        pilot_chart()
