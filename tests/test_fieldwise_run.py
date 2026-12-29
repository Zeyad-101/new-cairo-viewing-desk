"""Verify paired field-level scoring independently of provider access."""

import json

import pytest


_PREVIOUS_CODE = "bc91dc6fed20dcf3827bb74b54a5e0be8168c747820be5343e300a9e0e9e8dae"
_TRANSFER_CODE = "d692dd6b3982fcce7776ce2a174b3a927a87792d273a0604fc4442e11d27517c"
_EGYPTIAN_CODE = "e4f113b6d7576cb8f0676d59b510e898b2a848586e9ca9e0477092229cc19e0f"
_PAYMENT_CODE = "16abcd7ac7730dc6dc39b5886d94cb553e379df3fc0a03c9f8fb5bf75ca736bb"
_MEANING_CODE = "cd50bf7d756c903e63b07d5f90a5229c216c517d1d366a1da7914e64d8e45286"
_INTENT_CODE = "1433b43479e08dbddc32755e2827c9903220aa4c5c09dab06e06d6f30e7269e4"


def test_fieldwise_uses_small_cohort_quotas(tmp_path):
    from evals.dataset import load
    from evals.run import ROOT

    target = tmp_path / "fieldwise"
    target.mkdir()
    for name in ("cases.jsonl", "gold.jsonl", "hashes.json"):
        (target / name).write_bytes((ROOT / "evals/stateful" / name).read_bytes())
    assert len(load(target)[0]) == 60


@pytest.fixture
def sample(monkeypatch, tmp_path):
    from evals import fieldwise_run as runner

    cases = [{"id": "one", "language": "en", "turns": ["private text", "delete my number"]}]
    labels = {"one": {"action": "stopped", "turns": [{"fields": {}}, {"fields": {}}]}}
    monkeypatch.setattr(runner, "REPORTS", tmp_path)
    monkeypatch.setattr(runner, "load", lambda _: (cases, labels))
    monkeypatch.setattr(runner, "digest", lambda path: path.name)
    monkeypatch.setenv("MODEL_URL", runner.capture.ENDPOINT)
    monkeypatch.setenv("MODEL_API_KEY", "dummy")
    return runner


def test_models_resume_separately_and_suppress_opt_out(sample, monkeypatch):
    import os
    calls = []

    def fake(text, prior, usage):
        calls.append((os.environ["MODEL_ID"], text))
        usage["total_tokens"] = 10
        return {"facts": [], "unresolved": True}

    monkeypatch.setattr(sample.extract, "_live", fake)
    for model in sample.MODELS:
        monkeypatch.setenv("MODEL_ID", model)
        with pytest.raises(SystemExit, match="Incomplete capture"):
            sample.main(["report", "--model", model])
        for _ in range(2):
            sample.main(["capture", "--model", model])
    assert calls == [(model, "private text") for model in sample.MODELS]
    with pytest.raises(SystemExit, match="Configure"):
        sample.main(["capture", "--model", sample.MODELS[0]])


@pytest.mark.parametrize("dataset,archive,revision", [
    ("meaning", "PAYMENT", "02b9610"),
    ("intent", "MEANING", "9b7b7b5"),
    ("followup", "INTENT", "0c2c3dd"),
    ("recall", "FOLLOWUP", "7303b7c"),
    ("acceptance", "RECALL", "b1f4a90"),
])
def test_export_requires_matching_ids_from_all_controls(sample, monkeypatch, dataset, archive, revision):
    import csv
    import hashlib
    from scripts import compare_previous

    monkeypatch.setenv("MODEL_ID", sample.MODEL)
    monkeypatch.setattr(sample.extract, "_live", lambda *a: {"facts": [], "unresolved": True})
    sample.main(["capture", f"--{dataset}"])
    sample.main(["report", f"--{dataset}"])
    # Use a disposable module directory so this test never needs a Git checkout.
    monkeypatch.setattr(compare_previous.desk, "__file__", str(sample.REPORTS / "__init__.py"))
    monkeypatch.setattr(compare_previous, archive, hashlib.sha256(b"").hexdigest())
    monkeypatch.setattr(compare_previous, "digest", sample.digest)
    report = sample.REPORTS / f"{dataset}.json"
    if dataset != "acceptance":
        # The archive replay consumes the original release report.
        (sample.REPORTS / f"{dataset}_acceptance_replay.json").rename(report)
    data = json.loads(report.read_text("utf8"))
    for mode, action in [("baseline", "ask"), ("live", "review"), ("phase21", "nurture")]:
        data["results"][mode][0]["action"] = action
    data["results"]["hybrid"][0]["turns"][0].update(
        action="ask", question="cadence", clarification=True)
    report.write_text(json.dumps(data), "utf8")
    # The archived package may predate a suppression rule. Its qualifier
    # should still receive exactly the same eligible prefixes as the others.
    monkeypatch.setattr(sample.capture, "is_stop_request", lambda *a, **k: False)
    monkeypatch.setattr("evals.inference.is_stop_request", lambda *a, **k: False)
    compare_previous.compare(**{dataset: True})
    with (sample.REPORTS / f"{dataset}_actions.csv").open(encoding="utf8") as source:
        assert list(csv.reader(source)) == [
            ["id", "expected", "baseline", "live", "phase21", revision, "current"],
            ["one", "stopped", "ask", "review", "nurture", "stopped", "stopped"],
        ]
    turns = sample.REPORTS / f"{dataset}_turns.csv"
    if dataset in {"followup", "recall", "acceptance"}:
        with turns.open(encoding="utf8") as source:
            assert list(csv.reader(source)) == [
                ["id", "turn", "old_action", "old_question", "old_clarification",
                 "current_action", "current_question", "current_clarification"],
                ["one", "1", "review", "", "False", "ask", "cadence", "True"],
                ["one", "2", "stopped", "", "False", "stopped", "", "False"],
            ]
    else:
        assert not turns.exists()
    data["results"]["phase21"][0]["id"] = "other"
    report.write_text(json.dumps(data), "utf8")
    with pytest.raises(SystemExit, match="Unpaired"):
        compare_previous.compare(**{dataset: True})


def test_paired_field_metrics_distinguish_loss_error_and_invention(sample):
    def rows(fields):
        return [{"id": "one", "turns": [{"fields": fields}]}]

    gold = {"one": {"turns": [{"fields": {"price_max": 10000000, "wants_visit": False,
                                           "bedrooms": 3, "down_max": 1100000}}]}}
    control = rows({"wants_visit": False, "bedrooms": 3})
    predictions = rows({"price_max": 10000000, "wants_visit": True, "cadence": "monthly"})
    assert sample.field_changes(predictions, control, gold) == {
        "correct": 1, "known": 4, "gained": 1, "lost": 2, "wrong": 1, "unsupported": 1,
    }


def test_incomplete_history_never_enters_comparison(sample, monkeypatch):
    cases, gold = sample.load(None)
    cases.append({"id": "two", "language": "mixed", "turns": ["first", "second"]})
    responses = {("private text",): {"error": None}, ("first",): {"error": None}}
    monkeypatch.setattr(sample.capture, "checkpoints", lambda *a, **k: (range(3), responses))
    with pytest.raises(SystemExit, match="Incomplete capture"):
        sample.main(["report"])
    seen = []
    monkeypatch.setattr(sample, "write_report", lambda *a, **k: seen.append((a, k)))
    sample.main(["report", "--complete-only"])
    assert seen == [(([cases[0]], gold, {("private text",): {"error": None}}),
                     {"population": 2, "model": sample.MODEL, "data": sample.DATA})]


def test_replay_protects_private_capture_and_labels_model(sample, monkeypatch):
    model = sample.MODELS[1]
    monkeypatch.setenv("MODEL_ID", model)

    def fake(text, prior, usage):
        usage["total_tokens"] = 10
        return {"facts": [], "unresolved": True}

    seen = []
    predict = sample._predict_case

    def check_policy(*args, fieldwise=False, **kwargs):
        seen.append((args[1], kwargs["selective"], kwargs["stateful"], fieldwise))
        return predict(*args, **kwargs)

    monkeypatch.setattr(sample.extract, "_live", fake)
    monkeypatch.setattr(sample, "_predict_case", check_policy)
    sample.main(["capture", "--model", model])
    sample.main(["report", "--model", model])
    raw = (sample.REPORTS / "fieldwise_acceptance_replay.json").read_text("utf8")
    assert "private" not in raw
    record = json.loads(raw)
    assert seen == [("baseline", False, False, False), ("live", False, False, False),
                    ("hybrid", True, False, False), ("hybrid", False, True, False),
                    ("hybrid", False, False, True)]
    assert record["prefixes"] == record["attempts"] == 1
    assert record["model"] == model
    assert model in sample.render(record)
    assert "Partial sample" not in sample.render(record)
    assert "Partial sample" in sample.render(record | {"population": 2})


def test_holdout_never_reuses_original_capture_or_report(sample, monkeypatch):
    monkeypatch.setenv("MODEL_ID", sample.MODEL)
    monkeypatch.setattr(sample.extract, "_live", lambda *a: {"facts": [], "unresolved": True})
    sample.main(["capture"])
    with pytest.raises(SystemExit, match="Incomplete capture"):
        sample.main(["report", "--holdout"])
    sample.main(["capture", "--holdout"])
    sample.main(["report", "--holdout"])
    assert not (sample.REPORTS / "fieldwise_acceptance_replay.json").exists()
    report = (sample.REPORTS / "fieldwise_holdout_acceptance_replay.md").read_text("utf8")
    assert "fieldwise_holdout_acceptance_replay.json" in report
    assert not (sample.REPORTS / "fieldwise_holdout_intent_replay.json").exists()
    assert not (sample.REPORTS / "fieldwise_holdout_meaning_replay.json").exists()
    assert not (sample.REPORTS / "fieldwise_holdout_payment_replay.json").exists()
    assert not (sample.REPORTS / "fieldwise_holdout_arabic_replay.json").exists()
    assert not (sample.REPORTS / "fieldwise_holdout_development.json").exists()
    assert not (sample.REPORTS / "fieldwise_holdout_replay.json").exists()
    assert not (sample.REPORTS / "fieldwise_holdout.json").exists()
    assert "Release hybrid" in report
    assert "New reviews relative to Phase 21" in report


def test_fieldwise_corpus_is_independent():
    _check_corpus(holdout=False)


def test_fieldwise_holdout_is_independent():
    _check_corpus(holdout=True)


def _check_corpus(*, holdout):
    from desk.match import load_units
    from desk.route import decide
    from evals.dataset import _check_overlap, load
    from evals.fieldwise_run import DATA, HOLDOUT, ROOT

    earlier = ("", "challenge", "recovery", "dialogue", "qualification", "generalization",
               "transfer", "risk", "clarification", "reasoning", "semantic", "adaptive",
               "selective", "stateful")
    if holdout:
        earlier += (DATA.name,)
    combined = {case["id"]: case for name in earlier for case in load(ROOT / "evals" / name)[0]}
    cases, gold = load(HOLDOUT if holdout else DATA)
    combined.update({case["id"]: case for case in cases})
    assert len(cases) == 60 and len(combined) == (1200 if holdout else 1140)
    _check_overlap(combined)
    units = list(load_units(ROOT / "data/units.json").values())
    for label in gold.values():
        if label["action"] not in {"review", "stopped"}:
            assert decide(label["turns"][-1]["fields"], units)["action"] == label["action"]


def _values(rows):
    return {(row["id"], index, field): value
            for row in rows for index, turn in enumerate(row["turns"])
            for field, value in turn["fields"].items() if value is not None}


def test_published_fieldwise_scores():
    from evals.fieldwise_run import DATA

    _verify_scores(DATA, 60, "8c0685058a913ae0777af60920cd72b50c2928bb1b5d1e44740cae02ab598e1b")


def test_published_fieldwise_holdout_scores():
    from evals.fieldwise_run import HOLDOUT

    _verify_scores(HOLDOUT, 60, "a68ac68a0e44435f4c90ecedfdcbea8da107ac9e35720c313b17d2ea25a0674e")


def test_published_readiness_scores():
    from evals.fieldwise_run import READINESS

    _verify_scores(READINESS, 36, "5527072d2140c01eb4758e2d3e0598fb08b152e07a19291532f042a0fa5639b6")
    _verify_scores(READINESS, 36, _PREVIOUS_CODE, "_replay")


def test_confirmation_scores():
    from evals.fieldwise_run import CONFIRMATION

    _verify_scores(CONFIRMATION, 24, _PREVIOUS_CODE)


def test_revised_holdout_replay():
    from evals.fieldwise_run import HOLDOUT

    _verify_scores(HOLDOUT, 60, _PREVIOUS_CODE, "_replay")


def test_transfer_check_scores():
    from evals.fieldwise_run import TRANSFER_CHECK

    _verify_scores(TRANSFER_CHECK, 36, _TRANSFER_CODE)


def test_egyptian_scores():
    from evals.fieldwise_run import EGYPTIAN

    _verify_scores(EGYPTIAN, 30, _EGYPTIAN_CODE)


def test_payment_scores():
    from evals.fieldwise_run import EGYPTIAN, PAYMENT

    _verify_scores(PAYMENT, 60, _PAYMENT_CODE)
    _verify_scores(EGYPTIAN, 30, _PAYMENT_CODE, "_payment_replay")


def test_meaning_scores():
    from evals.fieldwise_run import MEANING, PAYMENT

    _verify_scores(MEANING, 100, _MEANING_CODE)
    _verify_scores(PAYMENT, 60, _MEANING_CODE, "_meaning_replay")


def test_intent_scores():
    from evals.fieldwise_run import INTENT, MEANING

    _verify_scores(INTENT, 100, _INTENT_CODE)
    _verify_scores(MEANING, 100, _INTENT_CODE, "_intent_replay")


def test_followup_scores():
    from evals.fieldwise_run import FOLLOWUP, INTENT

    code = "1654d79af3b5587ad1e228ecc04003d87e71f4223cc5c177b35de2269a02eca0"

    _verify_scores(FOLLOWUP, 100, code)
    _verify_scores(INTENT, 100, code, "_followup_replay")


def test_recall_scores():
    from evals.fieldwise_run import RECALL, FOLLOWUP

    code = "818649935eecabc3434375afeb70b5eea5201c24c9b44b470da346d81a69e89d"

    _verify_scores(RECALL, 100, code)
    _verify_scores(FOLLOWUP, 100, code, "_recall_replay")


def test_acceptance_scores():
    from evals.fieldwise_run import ACCEPTANCE, RECALL, versions

    _verify_scores(ACCEPTANCE, 100, versions()["code"])
    _verify_scores(RECALL, 100, versions()["code"], "_acceptance_replay")


def _verify_scores(data, population, code, suffix=""):
    """Reconstruct paired changes from sets of correct field positions."""
    from evals import fieldwise_run as runner
    from evals.dataset import _CHECKS
    from evals.run import ACTIONS

    cases, gold = runner.load(data)
    record = json.loads((runner.REPORTS / f"{data.name}{suffix}.json").read_text("utf8"))
    assert record.get("dataset", "fieldwise") == data.name
    assert record["population"] == len(cases) == population
    results = record["results"]
    included = {r["id"] for r in results["live"]}
    cases = [c for c in cases if c["id"] in included]
    gold = {c["id"]: gold[c["id"]] for c in cases}
    assert len(cases) == len(included) > 0
    assert record["model"] in runner.MODELS
    assert record["versions"] == {
        "code": code,
        **json.loads((data / "hashes.json").read_text("utf8")),
        "prompts/qualify.txt": runner.digest(runner.ROOT / "prompts/qualify.txt"),
    }
    eligible = set(runner.capture.prefixes(cases, legacy_stop=False))
    assert record["prefixes"] == len(eligible)
    assert len(eligible) <= record["attempts"] <= 4 * len(eligible)
    assert results.keys() == runner.NAMES.keys() == record["metrics"].keys()
    expected = _values([label | {"id": key} for key, label in gold.items()])
    reference = _values(results["phase21"])
    retained = {key for key in expected if expected[key] == reference.get(key)}
    prior = {r["id"] for r in results["phase21"] if r["action"] == "review"}
    initial = {r["id"] for r in results["phase21"] if len(r["turns"]) > 1
               and r["turns"][0]["action"] == "review"
               and gold[r["id"]]["action"] not in ("review", "stopped")}
    required = {k for k, v in gold.items() if v["action"] == "review"}
    keys = {"action", "fields", "question", "contextual", "clarification", "incomplete",
            "elapsed_ms", "tokens", "error", "provider_response", "provider_requested", "grounded"}
    for mode, rows in results.items():
        metrics = runner.summarize(cases, gold, rows)
        observed = _values(rows)
        matched = {key for key in expected if expected[key] == observed.get(key)}
        turns = [t for r in rows for t in r["turns"]]
        held = {r["id"] for r in rows if r["action"] == "review"}
        correct = {r["id"] for r in rows if r["action"] == gold[r["id"]]["action"]}
        assert record["common_review"][mode] == [len(initial & correct), len(initial)]
        earlier = {r["id"] for r in rows if gold[r["id"]]["action"] != "stopped"
                   and "review" in [t["action"] for t in r["turns"][:-1]]}
        metrics.update(
            field_changes={"known": len(expected), "correct": len(matched),
                           "gained": len(matched - retained), "lost": len(retained - matched),
                           "wrong": len(expected.keys() & observed.keys()) - len(matched),
                           "unsupported": len(observed.keys() - expected.keys())},
            avoided_correct=len((prior - held) & correct), avoided_incorrect=len(prior - held - correct),
            added=len(held - prior), required_review=[len(held & required), len(required)],
            exits={"correct": len((earlier - held) & correct), "incorrect": len(earlier - held - correct),
                   "held": len(earlier & held)},
            grounded=sum(t["grounded"] for t in turns), clarified=runner.clarified(rows, gold),
            clarifications=sum(t["clarification"] and t["action"] == "ask" for t in turns),
            calls=sum(t["provider_requested"] for t in turns),
        )
        if mode == "baseline":
            assert not metrics["requests"]
            metrics["tokens"] = 0
        assert metrics == record["metrics"][mode]
        requested = set()
        for case, row, strict in zip(cases, rows, results["live"], strict=True):
            assert row.keys() == {"id", "action", "turns"}
            assert row["id"] == case["id"] and row["action"] == row["turns"][-1]["action"]
            assert len(row["turns"]) == len(case["turns"])
            for i, turn in enumerate(row["turns"], 1):
                assert turn.keys() == keys
                assert turn["action"] in ACTIONS and turn["error"] in (*runner.ERRORS, "extraction rejected")
                assert turn["question"] is None or turn["question"] in _CHECKS
                assert all(_CHECKS[k](v) for k, v in turn["fields"].items())
                if turn["provider_requested"]:
                    requested.add(tuple(case["turns"][:i]))
                    standard = strict["turns"][i-1]
                    assert turn["provider_response"] == standard["provider_response"]
                    assert turn["tokens"] == standard["tokens"]
                elif mode == "hybrid":
                    assert not turn["provider_response"] and turn["tokens"] in (0, None)
        assert requested <= eligible
        if mode == "live":
            assert requested == eligible
    assert (runner.REPORTS / f"{data.name}{suffix}.md").read_text("utf8") == runner.render(record)


def test_previous_release_refuses_to_label_current_code_as_old():
    from scripts.compare_previous import compare

    with pytest.raises(SystemExit, match="bc17d11"):
        compare()


def test_confirmation_development_scores():
    from evals.fieldwise_run import CONFIRMATION

    _verify_scores(CONFIRMATION, 24, _TRANSFER_CODE, "_development")


def test_paired_release_actions_cover_every_conversation():
    import csv

    from evals.fieldwise_run import REPORTS, TRANSFER_CHECK, load
    from evals.run import ACTIONS

    cases, gold = load(TRANSFER_CHECK)
    current = json.loads((REPORTS / "transfer_check.json").read_text("utf8"))["results"]["hybrid"]
    with (REPORTS / "transfer_check_actions.csv").open(encoding="utf8") as source:
        rows = list(csv.DictReader(source))
    for case, row, prediction in zip(cases, rows, current, strict=True):
        assert row["id"] == case["id"] == prediction["id"]
        assert row["expected"] == gold[row["id"]]["action"]
        assert row["current"] == prediction["action"]
        assert row["bc17d11"] in ACTIONS


def test_transfer_check_keeps_required_reviews_and_never_promotes_a_negative():
    from evals.fieldwise_run import REPORTS, TRANSFER_CHECK, load

    _, gold = load(TRANSFER_CHECK)
    rows = json.loads((REPORTS / "transfer_check.json").read_text("utf8"))["results"]["hybrid"]
    for row in rows:
        expected = gold[row["id"]]["action"]
        if expected in {"review", "stopped"}:
            assert row["action"] == expected, row["id"]
        if row["action"] == "ready":
            assert expected == "ready", row["id"]
            assert row["turns"][-1]["fields"] == gold[row["id"]]["turns"][-1]["fields"]


def test_arabic_replay_keeps_previous_control_scores():
    from evals.fieldwise_run import TRANSFER_CHECK, REPORTS

    _verify_scores(TRANSFER_CHECK, 36, _EGYPTIAN_CODE, "_arabic_replay")
    original = json.loads((REPORTS / "transfer_check.json").read_text("utf8"))
    replay = json.loads((REPORTS / "transfer_check_arabic_replay.json").read_text("utf8"))
    for mode in ("baseline", "live", "phase20", "phase21"):
        for old, new in zip(original["results"][mode], replay["results"][mode], strict=True):
            assert (old["id"], old["action"]) == (new["id"], new["action"])
            assert [t["fields"] for t in old["turns"]] == [t["fields"] for t in new["turns"]]


def test_egyptian_comparison_is_complete_and_safe():
    import csv
    from evals.fieldwise_run import EGYPTIAN, REPORTS, load
    from evals.run import ACTIONS

    cases, gold = load(EGYPTIAN)
    predictions = json.loads((REPORTS / "egyptian.json").read_text("utf8"))["results"]["hybrid"]
    with (REPORTS / "egyptian_actions.csv").open(encoding="utf8") as file:
        rows = list(csv.DictReader(file))
    for case, row, current in zip(cases, rows, predictions, strict=True):
        assert case["language"] == "ar"
        assert row["id"] == case["id"] == current["id"]
        assert row["c5631a3"] in ACTIONS
        assert row["expected"] == gold[case["id"]]["action"]
        assert row["current"] == current["action"]
        if row["expected"] in ("review", "stopped"):
            assert row["current"] == row["expected"], case["id"]
        if row["current"] == "ready":
            assert row["expected"] == "ready", case["id"]
            assert current["turns"][-1]["fields"] == gold[case["id"]]["turns"][-1]["fields"]

def test_partial_archive_export_requires_the_same_complete_histories(sample, monkeypatch):
    from scripts import compare_previous

    cases = [{"id": "one", "turns": ["first", "second"]}, {"id": "two", "turns": ["third"]}]
    replies = {("first",): {}, ("third",): {}}
    report = {"prefixes": 1, "population": 2, "results": {"hybrid": [{"id": "two"}]}}
    assert compare_previous.complete_sample(cases, replies, report) == cases[1:]
    report["results"]["hybrid"][0]["id"] = "one"
    with pytest.raises(SystemExit, match="complete"):
        compare_previous.complete_sample(cases, replies, report)
