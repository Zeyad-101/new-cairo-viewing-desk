import hashlib
import json
from pathlib import Path

import pytest

from desk.route import FIELDS
from evals.dataset import load


@pytest.fixture
def records():
    cases, gold = [], []
    actions = (["ready"] * 10 + ["ask"] * 8 + ["review"] * 6 +
               ["no_match"] * 6 + ["nurture"] * 5 + ["stopped"] * 5)
    for language in ("ar", "en", "mixed"):
        for i, action in enumerate(actions, 1):
            key = f"{language}-{i:02}"
            name = hashlib.sha256(key.encode()).hexdigest()[:16]
            cases.append(dict(id=key, language=language, turns=[f"{name} ٢", "please"]))
            fields = dict.fromkeys(FIELDS) | {"bedrooms": 2}
            turns = [dict(fields=fields.copy(), evidence={"bedrooms": "٢"}) for _ in range(2)]
            gold.append(dict(id=key, action=action, turns=turns))
    return cases, gold


def write_dataset(root, cases, gold):
    hashes = {}
    for filename, rows in [("cases.jsonl", cases), ("gold.jsonl", gold)]:
        payload = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        hashes[filename] = hashlib.sha256(payload.encode()).hexdigest()
        (root / filename).write_text(payload, encoding="utf8", newline="\r\n")
    (root / "hashes.json").write_text(json.dumps(hashes), encoding="utf8")


def test_join_by_id_and_verify_lf_hashes(tmp_path, records):
    cases, gold = records
    write_dataset(tmp_path, cases, reversed(gold))
    assert load(tmp_path) == (cases, {row["id"]: row for row in gold})


@pytest.mark.parametrize("filename", ["cases.jsonl", "gold.jsonl"])
def test_changed_file_rejected(tmp_path, records, filename):
    write_dataset(tmp_path, *records)
    path = tmp_path / filename
    path.write_bytes(b" " + path.read_bytes())
    with pytest.raises(ValueError, match="hash"):
        load(tmp_path)
    load(tmp_path, verify=False)


@pytest.mark.parametrize("damage", [
    lambda c, g: c.append(c[0]),
    lambda c, g: g.append(g[0]),
    lambda c, g: g.pop(),
    lambda c, g: (g.pop(), c.pop()),
    lambda c, g: g[0].update(action="ask"),
    lambda c, g: c[0].update(language="en"),
    lambda c, g: c[0].update(action="ready"),
    lambda c, g: c[0]["turns"].__setitem__(0, " "),
    lambda c, g: g[0]["turns"].pop(),
    lambda c, g: g[0]["turns"][0]["fields"].pop("district"),
    lambda c, g: g[0]["turns"][0]["fields"].update(visit_preference=None),
    lambda c, g: g[0]["turns"][0]["fields"].update(bedrooms=True),
    lambda c, g: g[0]["turns"][0]["evidence"].clear(),
    lambda c, g: g[0]["turns"][0]["evidence"].update(district="٢"),
    lambda c, g: g[0]["turns"][0]["evidence"].update(bedrooms="please"),
    lambda c, g: g[0]["turns"][0]["evidence"].update(bedrooms=" "),
])
def test_invalid_records_rejected_before_freeze(tmp_path, records, damage):
    damage(*records)
    write_dataset(tmp_path, *records)
    with pytest.raises(ValueError):
        load(tmp_path, verify=False)


def test_duplicate_json_key_rejected(tmp_path, records):
    write_dataset(tmp_path, *records)
    path = tmp_path / "gold.jsonl"
    path.write_bytes(path.read_bytes().replace(b'{"id"', b'{"id":"oops","id"', 1))
    with pytest.raises(ValueError, match="duplicate"):
        load(tmp_path, verify=False)


@pytest.mark.parametrize("suffix", ["", " شكرا"])
def test_replay_prefix_rejected(tmp_path, records, suffix):
    replay = Path(__file__).parents[1] / "data/replays.json"
    records[0][0]["turns"][0] = json.loads(replay.read_text(encoding="utf8"))[0]["turns"][0] + suffix
    for turn in records[1][0]["turns"]:
        turn["fields"]["bedrooms"] = None
        turn["evidence"].clear()
    write_dataset(tmp_path, *records)
    with pytest.raises(ValueError, match="replay"):
        load(tmp_path)


def test_near_duplicate_with_changed_amount_rejected(tmp_path, records):
    for case, amount in zip(records[0], ["10", "12"]):
        case["turns"][0] = f"I need ٢ bedrooms within a budget of {amount} million in Cairo"
    write_dataset(tmp_path, *records)
    with pytest.raises(ValueError, match="duplicate"):
        load(tmp_path)
