"""Extract buyer proposals and verify every fact against the current turn."""

import json
import os
from pathlib import Path

import httpx
from pydantic import BaseModel, ConfigDict, Field

from desk.fields import Fact, validate_facts

_ROOT = Path(__file__).resolve().parents[2]


class ReviewRequired(Exception):
    """Safe to display or store as a review reason."""


class ModelTimeout(ReviewRequired):
    """The provider failed to respond within the request timeout."""


class _Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    facts: list[Fact] = Field(min_length=1)


def _unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return obj


def _reject_constant(value):
    raise ValueError("Non-finite JSON number")


def _parse(raw: str):
    return json.loads(raw, object_pairs_hook=_unique_keys, parse_constant=_reject_constant)


def _replay(turns: list[str]) -> dict:
    records = _parse((_ROOT / "data/replays.json").read_text(encoding="utf-8"))
    index = {}
    for record in records:
        key = tuple(record["turns"])
        if not isinstance(record["turns"], list) or key in index:
            raise ReviewRequired("Invalid replay index")
        index[key] = {"facts": record["facts"]}
    if tuple(turns) not in index:
        raise ReviewRequired("No matching replay")
    return index[tuple(turns)]


def _live(text: str, prior: list[str], usage: dict | None, *, coverage=True, semantic=False) -> dict:
    url = httpx.URL(os.getenv("MODEL_URL", "").strip())
    model = os.getenv("MODEL_ID", "").strip()
    key = os.getenv("MODEL_API_KEY", "").strip()
    local = url.scheme == "http" and url.host in {"localhost", "127.0.0.1", "::1"}
    if (not model or not key or not url.host or url.userinfo or url.query or url.fragment
            or (url.scheme != "https" and not local)):
        raise ReviewRequired("Invalid model configuration")
    name = "semantic" if semantic else "qualify" if coverage else "extract"
    prompt = (_ROOT / "prompts" / f"{name}.txt").read_text(encoding="utf-8")
    buyer = json.dumps({"history": prior, "current": text}, ensure_ascii=False)
    with httpx.Client(timeout=15) as client:
        response = client.post(url, headers={"Authorization": f"Bearer {key}"}, json={
            "model": model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": buyer},
            ],
        })
        response.raise_for_status()
    envelope = _parse(response.content.decode("utf-8"))
    if usage is not None:
        match envelope:
            case {"usage": {"total_tokens": int(total)}} if type(total) is int and total >= 0:
                usage["total_tokens"] = total
    match envelope:
        case {"choices": [{"finish_reason": "stop", "message": {
            "role": "assistant", "content": str(content)
        } as message}]} if not (message.get("refusal") or message.get("tool_calls")):
            if usage is not None:
                usage["provider_response"] = True
            return _parse(content)
        case _:
            raise ReviewRequired("Invalid model response")


def facts_only(proposal):
    """Keep strict and historical validators independent of the coverage verdict."""
    if (isinstance(proposal, dict) and proposal.keys() == {"facts", "unresolved"}
            and type(proposal["unresolved"]) is bool):
        return {"facts": proposal["facts"]}
    return proposal


def extract(text: str, history: list[dict], mode: str, *, usage: dict | None = None) -> list[Fact]:
    try:
        prior = [turn["text"] for turn in history]
        if not all(isinstance(item, str) for item in [*prior, text]):
            raise ReviewRequired("Invalid buyer text")
        if mode == "replay":
            proposal = _replay([*prior, text])
        elif mode == "hybrid":
            from desk.hybrid import local_facts

            if usage is not None:
                usage["total_tokens"] = 0
            facts = local_facts(text, prior)
            if facts is not None:
                return facts
            if usage is not None:
                usage.pop("total_tokens")
                usage["provider_requested"] = True
            proposal = _live(text, prior, usage)
        elif mode == "live":
            proposal = _live(text, prior, usage)
        else:
            raise ReviewRequired("Unknown extraction mode")
        return validate_facts(text, _Proposal.model_validate(facts_only(proposal)).facts,
                              require_coverage=mode == "live", hybrid=mode == "hybrid")
    except httpx.TimeoutException:
        raise ModelTimeout("Model request timed out") from None
    except (httpx.HTTPError, httpx.InvalidURL):
        raise ReviewRequired("Model request failed") from None
    except (OSError, KeyError, TypeError, ValueError, RecursionError, OverflowError):
        raise ReviewRequired("Invalid or unsupported extraction") from None
