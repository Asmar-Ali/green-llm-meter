"""Chat calls through `claude -p`, so they count against a claude.ai subscription.

Each call starts Claude Code with no tools, no customizations and our own system prompt,
and stops it after the first model response. EcoLogits cannot wrap this, so its estimate is
computed here from the same function its Anthropic tracer uses.

Claude Code adds some text of its own to every request, so input token counts are higher
than a direct API call would report.
"""

import datetime as dt
import json
import os
import subprocess
import tempfile
import time
from types import SimpleNamespace

from ecologits.tracers.utils import _llm_impacts

import config

# Nothing else is passed on, so a key, token or profile in the shell cannot redirect billing.
KEPT_ENV = ("HOME", "PATH", "USER", "LANG", "TMPDIR")
DEFAULT_SYSTEM = "Answer the question."


class ClaudeCodeError(RuntimeError):
    """Claude Code gave no usable response. Nothing is logged for the call."""


def clean_env(max_tokens: int | None = None) -> dict:
    env = {name: os.environ[name] for name in KEPT_ENV if name in os.environ}
    if max_tokens is not None:
        env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] = str(max_tokens)
    return env


def check_sign_in() -> None:
    """Only a personal plan counts: not an API key, a Console sign-in or a team seat."""
    done = subprocess.run(
        ["claude", "auth", "status"], env=clean_env(), capture_output=True, text=True, check=False
    )
    try:
        status = json.loads(done.stdout)
    except json.JSONDecodeError:
        status = {}
    method, plan = status.get("authMethod"), status.get("subscriptionType")
    if method != "claude.ai" or plan not in ("pro", "max"):
        raise SystemExit(
            f"Claude Code must be signed in with a Pro or Max plan (found {method!r}, {plan!r}). "
            "Run `claude` and use /login."
        )


def stream_claude(command: list[str], env: dict, prompt: str):
    """Yield the events Claude Code prints. It is stopped when the caller stops reading."""
    with tempfile.TemporaryDirectory() as empty:
        process = subprocess.Popen(
            command,
            env=env,
            cwd=empty,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        try:
            process.stdin.write(prompt)
            process.stdin.close()
            for line in process.stdout:
                yield json.loads(line)
        finally:
            process.kill()
            process.wait()


def _impacts(model: str, output_tokens: int, latency_s: float):
    return _llm_impacts(
        provider="anthropic",
        model_name=model,
        output_token_count=output_tokens,
        request_latency=latency_s,
        electricity_mix_zone=config.ELECTRICITY_MIX_ZONE,
    )


class SubscriptionClient:
    """Answers `client.messages.create(...)` with the fields the meter reads."""

    def __init__(self, stream=stream_claude):
        self.messages = self
        self._stream = stream

    def create(self, *, model, max_tokens, messages, output_config, system=None):
        [message] = messages  # the pipeline only ever sends one user message
        command = [
            "claude",
            "--print",
            "--model", model,
            "--effort", output_config["effort"],
            "--system-prompt", system or DEFAULT_SYSTEM,
            "--tools", "",
            "--safe-mode",
            "--no-session-persistence",
            "--output-format", "stream-json",
            "--include-partial-messages",
            "--verbose",
        ]  # fmt: skip

        returned, text, usage, stop_reason, retries = None, [], {}, None, 0
        started = time.perf_counter()
        first_token_ms = 0
        for item in self._stream(command, clean_env(max_tokens), message["content"]):
            kind = item.get("type")
            if kind == "system" and item.get("subtype") == "api_retry":
                retries += 1
            elif kind == "rate_limit_event":
                self._check_limit(item["rate_limit_info"])
            elif kind == "result":
                raise ClaudeCodeError(f"{model}: {item.get('result') or item.get('subtype')}")
            elif kind == "stream_event":
                event = item["event"]
                if event["type"] == "message_start":
                    returned = event["message"]["model"]
                    usage = dict(event["message"]["usage"])
                    started = time.perf_counter()
                    first_token_ms = item.get("ttft_ms") or 0
                elif event["type"] == "content_block_delta":
                    if event["delta"]["type"] == "text_delta":
                        text.append(event["delta"]["text"])
                elif event["type"] == "message_delta":
                    usage.update({k: v for k, v in event["usage"].items() if v is not None})
                    stop_reason = event["delta"]["stop_reason"]
                    break  # anything after this would be Claude Code continuing by itself

        if stop_reason is None:
            raise ClaudeCodeError(f"{model}: Claude Code stopped without a complete response")
        latency_s = first_token_ms / 1000 + time.perf_counter() - started
        details = usage.get("output_tokens_details") or {}
        return SimpleNamespace(
            model=returned,
            content=[SimpleNamespace(type="text", text="".join(text))],
            stop_reason=stop_reason,
            usage=SimpleNamespace(
                input_tokens=usage["input_tokens"],
                cache_read_input_tokens=usage.get("cache_read_input_tokens"),
                cache_creation_input_tokens=usage.get("cache_creation_input_tokens"),
                output_tokens=usage["output_tokens"],
                output_tokens_details=SimpleNamespace(
                    thinking_tokens=details.get("thinking_tokens", 0)
                ),
            ),
            impacts=_impacts(returned, usage["output_tokens"], latency_s),
            latency_ms=round(latency_s * 1000),
            retries=retries,
        )

    @staticmethod
    def _check_limit(info: dict) -> None:
        if info.get("isUsingOverage"):
            raise SystemExit("The plan limit is used up and extra usage is billing. Stopping.")
        if info.get("status") == "rejected":
            when = dt.datetime.fromtimestamp(info["resetsAt"]).strftime("%a %d %b %H:%M")
            raise SystemExit(f"Plan limit reached. It resets {when}.")
