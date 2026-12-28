"""The meter: one log row for every chat call, with tokens, cost, energy and carbon.

cost_usd is what the call would cost at API list price with no prompt caching. Nothing is
charged: the calls count against a subscription (see subscription.py).
"""

import csv
import datetime as dt
from pathlib import Path

from ecologits import __version__ as ecologits_version

import config
import subscription

LOG_FIELDS = [
    "run_id",
    "timestamp",
    "variant",
    "question_id",
    "call_purpose",
    "model_requested",
    "model_returned",
    "input_tokens",
    "cached_input_tokens",
    "cache_write_tokens",
    "output_tokens",
    "reasoning_tokens",
    "finish_reason",
    "latency_ms",
    "cost_usd",
    "energy_kwh_min",
    "energy_kwh_max",
    "gwp_kgco2eq_min",
    "gwp_kgco2eq_max",
    "ecologits_version",
    "mix_zone",
    "impacts_error",
    "impacts_warnings",
    "cache_hit",
    "retries",
    "quality_score",
]


class ImpactsError(RuntimeError):
    """EcoLogits gave no estimate. The row is already logged; the run should stop."""


def make_client() -> subscription.SubscriptionClient:
    subscription.check_sign_in()
    return subscription.SubscriptionClient()


def cost_usd(model: str, input_tokens: int, cached: int, written: int, output_tokens: int) -> float:
    price = config.PRICES[model]
    uncached = max(input_tokens - cached - written, 0)
    return (
        uncached * price["input"]
        + cached * price["cached_input"]
        + written * price["cache_write"]
        + output_tokens * price["output"]
    ) / 1_000_000


def _bounds(impact) -> tuple[float, float]:
    value = impact.value
    return (value.min, value.max) if hasattr(value, "min") else (value, value)


def impact_columns(response) -> dict:
    impacts = getattr(response, "impacts", None)
    if impacts is None:
        return {"impacts_error": "no impacts attached to the response"}
    columns = {
        # Closed models always carry "architecture not released" warnings, so warnings are
        # recorded separately and do not stop a run.
        "impacts_warnings": ";".join(w.code for w in impacts.warnings or []),
        "impacts_error": ";".join(e.code for e in impacts.errors or []),
    }
    if impacts.energy is None or impacts.gwp is None:
        columns["impacts_error"] = columns["impacts_error"] or "energy or gwp missing"
        return columns
    columns["energy_kwh_min"], columns["energy_kwh_max"] = _bounds(impacts.energy)
    columns["gwp_kgco2eq_min"], columns["gwp_kgco2eq_max"] = _bounds(impacts.gwp)
    return columns


def append_row(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=LOG_FIELDS, restval="")
        if new_file:
            writer.writeheader()
        writer.writerow(row)


def log_cache_hit(path: Path, *, run_id: str, variant: str, question_id: str, model: str) -> None:
    """A reused answer makes no chat call, so its tokens, cost and energy are zero."""
    zeros = ("input_tokens", "cached_input_tokens", "cache_write_tokens", "output_tokens",
             "reasoning_tokens", "latency_ms", "cost_usd", "energy_kwh_min", "energy_kwh_max",
             "gwp_kgco2eq_min", "gwp_kgco2eq_max", "retries")  # fmt: skip
    row = dict.fromkeys(zeros, 0) | {
        "run_id": run_id,
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "variant": variant,
        "question_id": question_id,
        "call_purpose": "cache_hit",
        "model_requested": model,
        "ecologits_version": ecologits_version,
        "mix_zone": config.ELECTRICITY_MIX_ZONE,
        "cache_hit": "yes",
    }
    append_row(path, row)


def metered_chat(
    client: subscription.SubscriptionClient,
    *,
    log_path: Path,
    run_id: str,
    variant: str,
    question_id: str,
    call_purpose: str,
    model: str,
    messages: list[dict],
    system: str | None = None,
    max_tokens: int = config.MAX_TOKENS,
) -> tuple[str, dict]:
    """Make one chat call, append its row to log_path, and return the answer and the row."""
    request = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": messages,
        "output_config": {"effort": config.EFFORT},
    }
    if system is not None:
        request["system"] = system

    response = client.messages.create(**request)

    usage = response.usage
    cached = usage.cache_read_input_tokens or 0
    written = usage.cache_creation_input_tokens or 0
    # Anthropic reports uncached input separately; the log keeps the total.
    input_tokens = usage.input_tokens + cached + written
    details = usage.output_tokens_details

    row = {
        "run_id": run_id,
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "variant": variant,
        "question_id": question_id,
        "call_purpose": call_purpose,
        "model_requested": model,
        "model_returned": response.model,
        "input_tokens": input_tokens,
        "cached_input_tokens": cached,
        "cache_write_tokens": written,
        "output_tokens": usage.output_tokens,
        "reasoning_tokens": (details and details.thinking_tokens) or 0,
        "finish_reason": response.stop_reason,
        "latency_ms": response.latency_ms,
        "cost_usd": f"{cost_usd(model, input_tokens, 0, 0, usage.output_tokens):.8f}",
        "ecologits_version": ecologits_version,
        "mix_zone": config.ELECTRICITY_MIX_ZONE,
        "cache_hit": "no",
        "retries": response.retries,
    } | impact_columns(response)

    append_row(log_path, row)
    if row["impacts_error"]:
        raise ImpactsError(f"{model}: {row['impacts_error']}")
    return "".join(b.text for b in response.content if b.type == "text"), row
