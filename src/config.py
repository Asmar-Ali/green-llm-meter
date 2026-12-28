"""Every setting that affects a result lives here, so a run can be described by this file."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS_DIR = ROOT / "data" / "corpus"
QUESTIONS_CSV = ROOT / "data" / "questions.csv"
HARD_QUESTIONS_CSV = ROOT / "data" / "questions_hard.csv"
RESULTS_DIR = ROOT / "results"

# Models. All three chat models are in EcoLogits 0.12.0's model list.
LARGE_MODEL = "claude-opus-5-5"  # cheapest Opus; Opus 5.6 costs the same but EcoLogits lacks it
SMALL_MODEL = "claude-haiku-5-5"  # easy questions and the router
JUDGE_MODEL = "claude-sonnet-5-5"  # not the large generation model
EMBEDDING_MODEL = "BAAI/bge-base-en-v1.5"  # runs locally; Anthropic has no embeddings API
EMBEDDING_PREFIXES = {
    "search_document": "",
    "search_query": "Represent this sentence for searching relevant passages: ",
}
EMBEDDING_CACHE = ROOT / ".cache" / "fastembed"

# Sent with every chat call. These models reject temperature, and Opus 5.5 cannot turn
# thinking off, so effort is the only control. Thinking tokens count as output tokens.
EFFORT = "low"
MAX_TOKENS = 16000  # required by the API; far above any baseline answer

# Set explicitly so the carbon figures do not depend on a library default.
ELECTRICITY_MIX_ZONE = "USA"

TOP_K = 8
REPEATS = 3

# One setting per variant; everything else stays as in the baseline.
TRIMMED_TOP_K = 3
CACHE_THRESHOLD = 0.92  # on data/cache_tuning.csv: no false hits, 3 of 5 repeats found
OUTPUT_LIMIT_PROMPT = "Answer in at most 3 sentences."
OUTPUT_LIMIT_TOKENS = 1000  # includes thinking tokens, so it is well above 3 sentences

MAX_CHUNK_WORDS = 300  # longer paragraphs are split; the embedding model reads 512 tokens
MAX_REPEATED_WORDS = 60  # an introduction up to this long is repeated with each point

# USD per 1M tokens. cache_write is the 5-minute rate; Haiku 5.5 rates are for prompts
# up to 100k tokens. Source: https://platform.claude.com/docs/en/about-claude/pricing
PRICES_AS_OF = "2026-12-23"
PRICES = {
    LARGE_MODEL: {"input": 4.00, "cached_input": 0.20, "cache_write": 5.00, "output": 20.00},
    SMALL_MODEL: {"input": 0.10, "cached_input": 0.01, "cache_write": 0.125, "output": 0.50},
    JUDGE_MODEL: {"input": 2.00, "cached_input": 0.10, "cache_write": 2.50, "output": 10.00},
}

# Official Publications Office copies of the EUR-Lex texts.
SOURCES = {
    # Original Official Journal text: used for the recitals only.
    "original": {
        "celex": "32024R1689",
        "file": "32024R1689.xhtml",
    },
    # Consolidated text including amendments by Regulation (EU) 2026/1744:
    # used for articles and annexes. Consolidated texts carry no recitals.
    "consolidated": {
        "celex": "02024R1689-20260727",
        "file": "02024R1689-20260727.xhtml",
    },
}
