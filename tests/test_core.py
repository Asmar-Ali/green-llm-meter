"""Offline tests: a fake Claude Code process stands in for the real one, so no usage is spent."""

import csv
import json
import re

import numpy as np
import pytest

import analyse_full
import config
import corpus
import judge
import meter
import run
import subscription
import variants
from pipeline import Index, build_messages


def fake_client(model_returned=None, retries=0, text="An answer.", stop_reason="end_turn", limit=None):
    seen = {"calls": 0, "bodies": []}

    def stream(command, env, prompt):
        flags = dict(zip(command, command[1:]))
        body = {
            "model": flags["--model"],
            "system": flags["--system-prompt"],
            "max_tokens": int(env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"]),
            "effort": flags["--effort"],
            "messages": [{"role": "user", "content": prompt}],
        }
        seen.update(body=body, command=command, env=env)
        seen["bodies"].append(body)
        seen["calls"] += 1
        for _ in range(retries):
            yield {"type": "system", "subtype": "api_retry"}
        if limit:
            yield {"type": "rate_limit_event", "rate_limit_info": limit}
        usage = {
            "input_tokens": 1500,
            "cache_read_input_tokens": 1000,
            "cache_creation_input_tokens": 500,
            "output_tokens": 1,
        }
        message = {"model": model_returned or body["model"], "usage": usage}
        for event in (
            {"type": "message_start", "message": message},
            {"type": "content_block_delta", "delta": {"type": "thinking_delta", "thinking": "no"}},
            {"type": "content_block_delta", "delta": {"type": "text_delta", "text": text}},
            {
                "type": "message_delta",
                "delta": {"stop_reason": stop_reason},
                "usage": {"output_tokens": 300, "output_tokens_details": {"thinking_tokens": 120}},
            },
        ):
            yield {"type": "stream_event", "event": event, "ttft_ms": 900}
        raise AssertionError("read past the first response")

    return subscription.SubscriptionClient(stream), seen


def call(client, log, model):
    return meter.metered_chat(
        client,
        log_path=log,
        run_id="r",
        variant="baseline",
        question_id="q1",
        call_purpose="generate",
        model=model,
        messages=[{"role": "user", "content": "hi"}],
    )


def read_rows(path):
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.mark.parametrize("model", [config.LARGE_MODEL, config.SMALL_MODEL, config.JUDGE_MODEL])
def test_every_configured_model_gets_energy(tmp_path, model):
    client, seen = fake_client()
    log = tmp_path / "log.csv"
    answer, _ = call(client, log, model)
    [row] = read_rows(log)
    assert answer == "An answer."
    assert row["impacts_error"] == ""
    assert 0 < float(row["energy_kwh_min"]) <= float(row["energy_kwh_max"])
    assert 0 < float(row["gwp_kgco2eq_min"]) <= float(row["gwp_kgco2eq_max"])
    assert (row["input_tokens"], row["output_tokens"], row["reasoning_tokens"]) == ("3000", "300", "120")
    assert row["finish_reason"] == "end_turn"
    assert seen["body"]["effort"] == "low"
    assert seen["command"][seen["command"].index("--tools") + 1] == ""
    assert "--safe-mode" in seen["command"]
    assert float(row["cost_usd"]) == pytest.approx(meter.cost_usd(model, 3000, 0, 0, 300))


def test_cost_prices_cached_and_written_tokens_separately():
    cost = meter.cost_usd(config.LARGE_MODEL, 3000, 1000, 500, 300)
    assert cost == pytest.approx((1500 * 4 + 1000 * 0.2 + 500 * 5 + 300 * 20) / 1e6)


def test_unknown_model_is_logged_then_stops_the_run(tmp_path, monkeypatch):
    monkeypatch.setitem(config.PRICES, "no-such-model", config.PRICES[config.SMALL_MODEL])
    client, _ = fake_client()
    log = tmp_path / "log.csv"
    with pytest.raises(meter.ImpactsError):
        call(client, log, "no-such-model")
    [row] = read_rows(log)
    assert row["impacts_error"] == "model-not-registered"
    assert row["energy_kwh_min"] == ""


def test_retries_and_a_cut_off_answer_are_logged(tmp_path):
    client, _ = fake_client(retries=2, stop_reason="max_tokens")
    log = tmp_path / "log.csv"
    call(client, log, config.SMALL_MODEL)
    [row] = read_rows(log)
    assert (row["retries"], row["finish_reason"]) == ("2", "max_tokens")


def test_shell_credentials_are_not_passed_on(monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"):
        monkeypatch.setenv(name, "work-value")
    assert "work-value" not in subscription.clean_env(10).values()


@pytest.mark.parametrize(
    "info",
    [{"status": "rejected", "resetsAt": 0}, {"status": "allowed", "isUsingOverage": True}],
)
def test_a_used_up_plan_stops_the_run(tmp_path, info):
    client, _ = fake_client(limit=info)
    with pytest.raises(SystemExit):
        call(client, tmp_path / "log.csv", config.SMALL_MODEL)


def test_search_returns_closest_first():
    chunks = [{"id": "a", "text": "A"}, {"id": "b", "text": "B"}, {"id": "c", "text": "C"}]
    index = Index(chunks, np.array([[1, 0], [0, 1], [0.6, 0.8]], dtype=np.float32))
    found = index.search(np.array([0, 1], dtype=np.float32), 2)
    assert [c["id"] for c in found] == ["b", "c"]
    assert "Question: why?" in build_messages("why?", found)[0]["content"]


@pytest.fixture(scope="module")
def chunks():
    return corpus.build_chunks()


def test_corpus_has_every_part_of_the_act(chunks):
    documents = {c["id"].split("#")[0] for c in chunks}
    assert {f"rct_{n}" for n in range(1, 181)} <= documents
    assert {f"art_{n}" for n in range(1, 114)} | {"art_4a", "art_60a"} <= documents
    assert sum(d.startswith("anx_") for d in documents) == 14
    assert len({c["id"] for c in chunks}) == len(chunks)


def test_corpus_text_is_clean_and_amended(chunks):
    text = "\n".join(c["text"] for c in chunks)
    assert "10^25" in text
    assert not set("►▼◄") & set(text)
    assert "2 December 2027" in text


def test_committed_chunks_match_the_splitter(chunks):
    assert corpus.load_chunks() == chunks


def test_each_numbered_paragraph_is_its_own_chunk(chunks):
    [fine] = [c["text"] for c in chunks if "EUR 35 000 000" in c["text"]]
    assert fine.startswith("Article 99: Penalties\n3. ")
    assert "\n4. " not in fine


def test_points_are_split_and_keep_their_introduction(chunks):
    dates = [c["text"] for c in chunks if c["label"] == "Article 113"]
    assert len(dates) == 4
    assert all("It shall apply from 2 August 2026." in text for text in dates)
    assert "\n(c) " in next(text for text in dates if "2 December 2027" in text)


def test_no_text_is_lost(chunks, monkeypatch):
    joined = "\n".join(c["text"] for c in chunks)
    monkeypatch.setattr(corpus, "make_chunks", lambda doc_id, label, title, paragraphs: paragraphs)
    for paragraph in corpus.build_chunks():
        for line in paragraph:
            for sentence in re.split(r"(?<=[.;]) (?=[A-Z])", line):
                assert sentence in joined


def test_questions_reject_a_paraphrase_before_its_original(tmp_path):
    path = tmp_path / "q.csv"
    path.write_text(",".join(run.QUESTION_FIELDS) + "\nq2,Why?,Because.,easy,q1\nq1,Why so?,Because.,easy,\n")
    with pytest.raises(SystemExit, match="after its original"):
        run.load_questions(path)


def make_run(tmp_path, monkeypatch, text="An answer."):
    client, seen = fake_client(text=text)
    chunks = [{"id": f"c{n}", "text": f"Excerpt {n}"} for n in range(10)]
    index = Index(chunks, np.eye(10, dtype=np.float32))
    return variants.Run(client, index, tmp_path / "log.csv", "r"), seen


QUESTION = {"id": "q1", "question": "Why?", "difficulty": "SECRET-LABEL"}
VECTOR = np.eye(10, dtype=np.float32)[0]


def test_each_variant_changes_only_its_own_setting(tmp_path, monkeypatch):
    run_, seen = make_run(tmp_path, monkeypatch)
    for variant in ("baseline", "trimming", "cache", "output_limit"):
        run_.answer(variant, QUESTION, VECTOR)
    baseline, trimming, cache, limited = seen["bodies"]
    assert cache == baseline
    assert baseline["messages"][0]["content"].count("Excerpt ") == config.TOP_K
    assert trimming["messages"][0]["content"].count("Excerpt ") == config.TRIMMED_TOP_K
    assert trimming | {"messages": 0} == baseline | {"messages": 0}
    assert limited["max_tokens"] == config.OUTPUT_LIMIT_TOKENS
    assert limited["system"].endswith(config.OUTPUT_LIMIT_PROMPT)
    assert limited["messages"] == baseline["messages"]


@pytest.mark.parametrize(
    "reply, model",
    [("easy", config.SMALL_MODEL), ("Hard.", config.LARGE_MODEL), ("?", config.LARGE_MODEL)],
)
def test_routing_meters_the_router_and_hides_the_label(tmp_path, monkeypatch, reply, model):
    run_, seen = make_run(tmp_path, monkeypatch, text=reply)
    assert run_.answer("routing", QUESTION, VECTOR)["model"] == model
    assert [row["call_purpose"] for row in read_rows(run_.log_path)] == ["route", "generate"]
    assert seen["bodies"][1]["model"] == model
    assert "SECRET-LABEL" not in json.dumps(seen["bodies"])


def test_cache_reuses_close_questions_only_within_a_run(tmp_path, monkeypatch):
    run_, seen = make_run(tmp_path, monkeypatch)
    far = np.eye(10, dtype=np.float32)[1]
    run_.answer("cache", QUESTION, VECTOR)
    hit = run_.answer("cache", QUESTION | {"id": "p1"}, VECTOR)
    run_.answer("cache", QUESTION | {"id": "q2"}, far)
    assert (hit["question_id"], hit["cached_from"], hit["answer"]) == ("p1", "q1", "An answer.")
    assert seen["calls"] == 2
    rows = read_rows(run_.log_path)
    assert [row["cache_hit"] for row in rows] == ["no", "yes", "no"]
    assert float(rows[1]["energy_kwh_max"]) == 0
    fresh = variants.Run(run_.client, run_.index, run_.log_path, "r2")
    assert fresh.answer("cache", QUESTION, VECTOR)["cached_from"] == ""


def test_pilot_then_judge_end_to_end(tmp_path, monkeypatch):
    client, seen = fake_client(text="4")
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(meter, "make_client", lambda: client)
    questions = run.pilot_questions(run.load_questions())
    assert len(questions) == 5 and questions[-1]["paraphrase_of"] == questions[0]["id"]
    vectors = np.eye(768, dtype=np.float32)[[0, 1, 2, 3, 0]]
    monkeypatch.setattr(corpus, "embed_texts", lambda texts, kind: vectors)
    run.run_variants("pilot", questions, variants.VARIANTS, 1, False)
    judge.judge("pilot", False)
    scores = read_rows(tmp_path / "results" / "pilot_scores.csv")
    assert len(scores) == 25 and {row["quality_score"] for row in scores} == {"4"}
    rows = read_rows(tmp_path / "results" / "pilot.csv")
    assert sum(row["cache_hit"] == "yes" for row in rows) == 1
    assert len(rows) == 30  # 25 answers and 5 router calls
    assert "baseline" not in json.dumps(seen["bodies"][-25:])  # the judge is blind
    with pytest.raises(SystemExit, match="already exists"):
        run.run_variants("pilot", questions, variants.VARIANTS, 1, False)


@pytest.mark.parametrize("reply, score", [("5", 5), (" 3.\n", 3), ("Score: 4", None), ("10", None)])
def test_judge_accepts_only_a_bare_score(reply, score):
    assert judge.parse_score(reply) == score


class Stopped(Exception):
    pass


def stop_after(client, limit):
    """Make the client fail after `limit` calls, as when the plan limit is reached."""
    create = client.create
    left = [limit]

    def limited(**request):
        if not left[0]:
            raise Stopped
        left[0] -= 1
        return create(**request)

    client.messages = type("Messages", (), {"create": staticmethod(limited)})


def test_resume_finishes_the_run_and_the_judging_then_analyses_it(tmp_path, monkeypatch):
    results = tmp_path / "results"
    monkeypatch.setattr(config, "RESULTS_DIR", results)
    questions = run.pilot_questions(run.load_questions())
    vectors = np.eye(768, dtype=np.float32)[[0, 1, 2, 3, 0]]
    monkeypatch.setattr(corpus, "embed_texts", lambda texts, kind: vectors)

    def use(limit=None):
        client, seen = fake_client(text="4")
        if limit is not None:
            stop_after(client, limit)
        monkeypatch.setattr(meter, "make_client", lambda: client)
        return seen

    def start(resuming):
        run.run_variants("full", questions, variants.VARIANTS, 2, False, resuming)

    # 11 calls stops between a routing answer's two calls or between two answers.
    for limit in (11, 30):
        use(limit)
        with pytest.raises(Stopped):
            start(resuming=limit != 11)
    with (results / "full_answers.jsonl").open("a") as handle:
        handle.write('{"run_id": "cut off')
    use()
    start(resuming=True)

    rows = read_rows(results / "full.csv")
    records = [json.loads(line) for line in (results / "full_answers.jsonl").read_text().splitlines()]
    assert len(records) == len({(r["run_id"], r["variant"], r["question_id"]) for r in records}) == 50
    assert len(rows) == 60  # 50 answers and 10 router calls, none counted twice
    assert sum(row["cache_hit"] == "yes" for row in rows) == 2  # the cache survived the stops
    assert len({row["run_id"] for row in rows}) == 2

    with pytest.raises(SystemExit, match="0 of 50 answers are judged"):
        analyse_full.full_analysis(questions, repeats=2)
    use(7)
    with pytest.raises(Stopped):
        judge.judge("full", False)
    seen = use()
    judge.judge("full", False, resuming=True)
    assert seen["calls"] == 43
    assert len(read_rows(results / "full_scores.csv")) == 50
    assert len(read_rows(results / "full_judge.csv")) == 50

    analyse_full.full_analysis(questions, repeats=2)
    text = (results / "full_summary.md").read_text()
    assert "Cache: 2 hits (0 false) with 2 paraphrases asked." in text
    assert (results / "full_energy.png").exists() and (results / "full_scatter.png").exists()


def test_resume_sets_aside_a_call_with_no_answer(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    questions = run.load_questions()[:1]
    monkeypatch.setattr(corpus, "embed_texts", lambda texts, kind: np.eye(768, dtype=np.float32)[:1])
    client, _ = fake_client(text="hard")
    stop_after(client, 1)  # the router answers, the generation call fails
    monkeypatch.setattr(meter, "make_client", lambda: client)
    with pytest.raises(Stopped):
        run.run_variants("hard", questions, ("routing",), 1, False)
    client, _ = fake_client(text="hard")
    monkeypatch.setattr(meter, "make_client", lambda: client)
    run.run_variants("hard", questions, ("routing",), 1, False, True)
    assert [r["call_purpose"] for r in read_rows(tmp_path / "hard.csv")] == ["route", "generate"]
    assert [r["call_purpose"] for r in read_rows(tmp_path / "hard_discarded.csv")] == ["route"]
