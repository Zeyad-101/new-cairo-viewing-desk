"""Validate the held-out conversations before running any inference."""

import hashlib
import json
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from desk.match import PROFILE_CHECKS
from desk.route import FIELDS


_ROOT = Path(__file__).parent
_LANGUAGES = ("ar", "en", "mixed")
_QUOTAS = {"ready": 10, "ask": 8, "review": 6, "no_match": 6, "nurture": 5, "stopped": 5}
_CHECKS = PROFILE_CHECKS | {"wants_visit": lambda value: type(value) is bool}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Found duplicate JSON key")
    return result


def _index(payload, filename, keys):
    records = {}
    for line, raw in enumerate(payload.decode("utf8").splitlines(), 1):
        row = json.loads(raw, object_pairs_hook=_unique_keys)
        if not isinstance(row, dict) or row.keys() != keys or not _text(row["id"]):
            raise ValueError(f"{filename}:{line} invalid record")
        if row["id"] in records:
            raise ValueError(f"{filename}:{line} duplicate ID {row['id']}")
        records[row["id"]] = row
    return records


def _validate_turn(label, history, location):
    if not isinstance(label, dict) or label.keys() != {"fields", "evidence"}:
        raise ValueError(f"{location} missing fields or evidence")
    fields, evidence = label["fields"], label["evidence"]
    if not isinstance(fields, dict) or fields.keys() != set(FIELDS):
        raise ValueError(f"{location} expected all eight fields")
    known = {field for field in fields if fields[field] is not None}
    if not isinstance(evidence, dict) or evidence.keys() != known:
        raise ValueError(f"{location} evidence must cover exactly the non-null fields")
    for field in known:
        if not _CHECKS[field](fields[field]):
            raise ValueError(f"{location} invalid {field}")
        quote = evidence[field]
        if not _text(quote) or not any(quote in text for text in history):
            raise ValueError(f"{location} unsupported evidence for {field}")


def _tokens(turns):
    text = unicodedata.normalize("NFKC", " ".join(turns)).casefold()
    words = re.findall(r"\w+", text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")))
    # Changing just the amounts in a long template does not make a new example.
    if len(words) >= 8:
        words = [re.sub(r"\d+", "#", word) for word in words]
    return words


def _similar(left, right):
    matcher = SequenceMatcher(a=left, b=right, autojunk=False)
    return matcher.quick_ratio() >= 0.9 and matcher.ratio() >= 0.9


def _check_overlap(cases):
    replays = json.loads((_ROOT.parent / "data/replays.json").read_text(encoding="utf8"))
    examples = [(len(row["turns"]), _tokens(row["turns"])) for row in replays]
    seen = {}
    for key, case in cases.items():
        turns = case["turns"]
        for size, example in examples:
            if _similar(_tokens(turns[:size]), example):
                raise ValueError(f"{key} overlaps a replay")
        words = _tokens(turns)
        for other, prior in seen.items():
            if _similar(prior, words):
                raise ValueError(f"{key} is a near duplicate of {other}")
        seen[key] = words


def load(root: Path = _ROOT, *, verify: bool = True) -> tuple[list[dict], dict[str, dict]]:
    """Join by ID. Disable hash checks only during review before freezing."""
    files = {name: (root / name).read_bytes().replace(b"\r\n", b"\n")
             for name in ("cases.jsonl", "gold.jsonl")}
    if verify:
        expected = json.loads((root / "hashes.json").read_text(encoding="utf8"),
                              object_pairs_hook=_unique_keys)
        if expected != {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}:
            raise ValueError("Dataset hash mismatch")

    cases = _index(files["cases.jsonl"], "cases.jsonl", {"id", "language", "turns"})
    gold = _index(files["gold.jsonl"], "gold.jsonl", {"id", "action", "turns"})
    if cases.keys() != gold.keys():
        raise ValueError(f"Unpaired IDs: {cases.keys() ^ gold.keys()}")
    counts = {lang: Counter() for lang in _LANGUAGES}
    for key, case in cases.items():
        language, action = case["language"], gold[key]["action"]
        if language not in _LANGUAGES or not _text(action) or action not in _QUOTAS:
            raise ValueError(f"{key} invalid language or action")
        counts[language][action] += 1
        turns, labels = case["turns"], gold[key]["turns"]
        if not isinstance(turns, list) or not turns or not all(map(_text, turns)):
            raise ValueError(f"{key} expected nonempty messages")
        if not isinstance(labels, list) or len(labels) != len(turns):
            raise ValueError(f"{key} expected one label per turn")
        for i, label in enumerate(labels, 1):
            _validate_turn(label, turns[:i], f"{key} turn {i}")
    quotas = ({"ready": 5, "ask": 4, "review": 3, "no_match": 3, "nurture": 3, "stopped": 2}
              if root.name in {"qualification", "generalization", "transfer", "risk", "clarification",
                               "reasoning", "semantic", "adaptive", "selective", "stateful", "fieldwise",
                               "fieldwise_holdout"}
              else _QUOTAS)
    if root.name == "readiness":
        quotas = {"ready": 4, "ask": 2, "review": 2, "no_match": 2, "nurture": 1, "stopped": 1}
    if root.name == "confirmation":
        quotas = dict.fromkeys(_QUOTAS, 1) | {"ready": 3}
    if root.name == "transfer_check":
        quotas = dict.fromkeys(_QUOTAS, 1) | {"ready": 4, "review": 3, "no_match": 2}
    for language, observed in counts.items():
        expected = quotas
        if root.name == "egyptian":
            expected = ({"ready": 10, "review": 8, "no_match": 4, "ask": 3, "nurture": 2, "stopped": 3}
                        if language == "ar" else {})
        if root.name == "payment":
            expected = ({"ready": 20, "review": 14, "no_match": 12, "ask": 6, "nurture": 4, "stopped": 4}
                        if language == "ar" else {})
        if root.name in {"meaning", "intent", "followup", "recall", "acceptance"}:
            expected = ({"ready": 34, "review": 24, "no_match": 20, "ask": 10, "nurture": 6, "stopped": 6}
                        if language == "ar" else {})
        if observed != expected:
            raise ValueError(f"Wrong action counts for {language}: {observed}")
    _check_overlap(cases)
    return list(cases.values()), gold
