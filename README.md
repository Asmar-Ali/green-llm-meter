# Green LLM Pipeline Meter

How much energy, carbon and money do different versions of one RAG pipeline use, and how good are their answers?

## Results

50 questions, 5 variants, 3 runs: 750 answers. Each figure is the median of the three runs. Energy and carbon are estimates, not measurements.

| Variant | Wh per answer | vs baseline | gCO2e | Quality (1–5) |
|---|---|---|---|---|
| `baseline` | 2.31 | – | 0.92 | 4.94 |
| `output_limit` | 0.84 | -64% | 0.34 | 4.94 |
| `routing` | 1.24 | -46% | 0.49 | 4.98 |
| `trimming` | 2.01 | -13% | 0.80 | 4.80 |
| `cache` | 2.22 | -4% | 0.88 | 4.96 |

![Energy and input tokens per answer](results/full_energy.png)

- **Short answers saved the most**, with almost no change in quality.
- **Routing** sent 81 of 150 questions to the small model, although all were labelled easy. Its saving depends heavily on assumed model sizes.
- **Trimming** was the only variant with scores below 4. On the 10 harder questions (one run), its quality fell to 3.4, against 4.9 for the others.
- **The cache** caught 9 of 30 paraphrases, with no false hits.

Full tables: [results/full_summary.md](results/full_summary.md). Read them with the [limits of the meter](#limits-of-the-meter).

Quality is scored by an AI judge. In a hand check of 10 answers, the scores matched the judge's on 9 and differed by one point on the other. The check was not blind, and the judge had given all 10 answers a 4 or 5, so it does not show whether the judge catches wrong answers. See [results/manual_check.md](results/manual_check.md).

## Run it

Needs [uv](https://docs.astral.sh/uv/) and [Claude Code](https://code.claude.com/docs) signed in with your own Pro or Max plan. No API key.

```sh
uv sync
claude auth status                 # should show your Pro or Max plan
uv run pytest                      # offline, spends nothing
uv run python src/corpus.py embed  # local model, spends nothing
uv run python src/run.py smoke     # one call per model, prints energy
uv run python src/run.py pilot     # 5 questions x 5 variants
uv run python src/judge.py pilot   # scores the saved answers from 1 to 5
uv run python src/run.py hard      # 10 harder questions x 5 variants
uv run python src/judge.py hard
uv run python src/analyse.py       # chart from the pilot and hard runs
uv run python src/run.py full      # 50 questions x 5 variants x 3 runs
uv run python src/judge.py full
uv run python src/analyse.py full  # tables and both charts
```

If a run or judging stops partway (the plan limit, say), add `--resume` to the same command, with the same `--limit` if you used one. Calls that never produced a result are moved to a `_discarded.csv` file and left out of the totals. Do not change questions or settings before resuming.

Model calls go through `claude -p` and count against the plan's usage limits. Keys, tokens and profiles in the shell are not passed on. A run stops if the limit is reached or extra usage starts billing. `cost_usd` in the logs is the API list price, not money spent.

## Setup

| Role | Model |
|---|---|
| Generation (large) | `claude-opus-5-5` |
| Generation (small) and router | `claude-haiku-5-5` |
| Judge | `claude-sonnet-5-5` |
| Embeddings (local) | `BAAI/bge-base-en-v1.5` |

EcoLogits 0.12.0, electricity mix `USA`, effort `low`. Prices are dated in `src/config.py`.

These models do not accept `temperature`, so repeated runs can differ. Thinking cannot be turned off on the large model; thinking tokens count as output and are logged.

No refusal fallback is set, so every answer comes from the model in the log. A refusal shows as `finish_reason=refusal`.

## Variants

| Variant | The one change |
|---|---|
| `baseline` | Large model, top 8 chunks |
| `routing` | The small model labels the question easy or hard; easy questions go to the small model |
| `trimming` | Top 3 chunks |
| `cache` | Reuses an answer from the same run when question similarity is at least 0.92 |
| `output_limit` | "Answer in at most 3 sentences", capped at 1,000 tokens |

## Questions

`data/questions.csv` has 40 questions and 10 paraphrases. `data/questions_hard.csv` has 10 harder questions that each need several provisions or apply the rules to a situation. `data/questions_draft.md` shows the source text for each answer.

The 10 harder questions follow the same rule: 8 passages hold everything needed, often more than 3 do. That favours the baseline over trimming.

The first 40 questions are deliberately easy: each is answered by one passage, and questions whose passage was not in the top 8 search results were left out. The scores therefore say how the variants compare, not how well this pipeline answers questions about the Act in general. Routing in particular is only tested on questions that suit the small model.

## Corpus

The EU AI Act, from the Publications Office of the EU. Source: EUR-Lex, © European Union.

- Recitals come from the original Official Journal text (CELEX 32024R1689).
- Articles and annexes come from the consolidated text of 27 July 2026 (CELEX 02024R1689-20260727), which includes the amendments made by Regulation (EU) 2026/1744. Consolidated texts have no legal effect.

File hashes are in `data/corpus/sources.json`. `uv run python src/corpus.py split` rebuilds the chunks.

## Limits of the meter

- Calls go through Claude Code, which adds text of its own to every request. Input tokens are higher than a direct API call would report, by a similar amount on each call.
- Latency is measured through Claude Code. EcoLogits cannot wrap these calls, so its estimate is computed with the same function its Anthropic wrapper uses.
- EcoLogits estimates energy from output tokens and model size. Input tokens are not modelled, so they are reported separately.
- Anthropic does not publish model sizes. EcoLogits assumes them, so the ratio between the large and small model is mostly that assumption.
- Energy and carbon are ranges, not readings.
- The judge and both generators come from one provider, so the judge may share their blind spots.

## Licence

[MIT](LICENSE), for this project's own work. It does not cover the EU AI Act text in `data/corpus`, or quotations from it elsewhere, which is © European Union and stays under [EUR-Lex's reuse terms](https://eur-lex.europa.eu/content/legal-notice/legal-notice.html).
