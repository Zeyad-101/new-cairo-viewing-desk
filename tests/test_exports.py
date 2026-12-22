"""Check the import and routing contracts independently of a running n8n."""
import json
from pathlib import Path

import pytest


EXPORTS = Path(__file__).parents[1] / "workflows"
IDS = {"intake": "MidanIntake00001", "drain": "MidanDrain000001", "reminders": "MidanRemind00001"}


def load(name):
    path = EXPORTS / f"{name}.json"
    assert path.is_file(), f"Missing workflow export {path.name}"
    flow = json.loads(path.read_text(encoding="utf-8"))
    return flow, {node["name"]: node for node in flow["nodes"]}


def destinations(flow, node):
    return [[edge["node"] for edge in output]
            for output in flow["connections"].get(node["name"], {}).get("main", [])]


@pytest.mark.parametrize("name", IDS)
def test_importable_without_saved_payloads_or_inline_auth(name):
    flow, nodes = load(name)
    assert flow["id"] == IDS[name]
    assert not flow.get("pinData")
    assert len(nodes) == len({node["id"] for node in nodes.values()}) == len(flow["nodes"])
    settings = flow["settings"]
    assert settings["saveDataErrorExecution"] == settings["saveDataSuccessExecution"] == "none"
    assert settings["saveExecutionProgress"] is settings["saveManualExecutions"] is False
    assert flow["connections"].keys() <= nodes.keys()
    for node in nodes.values():
        for branch in destinations(flow, node):
            assert set(branch) <= nodes.keys()
        assert node["type"] != "n8n-nodes-base.code"
        if node["type"] == "n8n-nodes-base.httpRequest":
            params = node["parameters"]
            assert params["method"] == "POST"
            assert params["authentication"] == "genericCredentialType"
            assert params["genericAuthType"] == "httpHeaderAuth"
            assert node["credentials"]["httpHeaderAuth"] == {"id": "MidanApi00000001", "name": "Midan API"}
            assert params["options"]["timeout"] > 0
            assert params["sendBody"] and params["specifyBody"] == "json"
            assert params["headerParameters"]["parameters"] == [
                {"name": "X-Execution-Id", "value": "={{ $execution.id }}"}
            ]


@pytest.mark.parametrize(("name", "minutes", "body"), [("drain", 1, {"limit": 20}), ("reminders", 15, {})])
def test_scheduled_api_calls(name, minutes, body):
    flow, nodes = load(name)
    trigger, = (n for n in nodes.values() if n["type"] == "n8n-nodes-base.scheduleTrigger")
    assert trigger["parameters"]["rule"]["interval"] == [{"field": "minutes", "minutesInterval": minutes}]
    [[target]] = destinations(flow, trigger)
    request = nodes[target]["parameters"]
    assert request["url"] == f"http://api:8000/internal/{name}"
    assert json.loads(request["jsonBody"]) == body


def test_intake_retries_original_body_and_drains_only_after_acknowledgement():
    flow, nodes = load("intake")
    hook, = (n for n in nodes.values() if n["type"] == "n8n-nodes-base.webhook")
    assert hook["webhookId"]
    assert hook["parameters"]["path"] == "inquiry"
    assert hook["parameters"]["httpMethod"] == "POST"
    assert hook["parameters"]["authentication"] == "headerAuth"
    assert hook["parameters"]["responseMode"] == "responseNode"
    assert hook["credentials"]["httpHeaderAuth"] == {"id": "MidanWebhook0001", "name": "Midan webhook"}
    [[validate]] = destinations(flow, hook)
    [[post], [invalid]] = destinations(flow, nodes[validate])
    assert nodes[invalid]["parameters"]["options"]["responseCode"] == 422
    request = nodes[post]["parameters"]
    assert request["url"] == "http://api:8000/internal/events"
    assert request["jsonBody"] == "={{ $('" + hook["name"] + "').first().json.body }}"
    response = request["options"]["response"]["response"]
    assert response["neverError"] and response["fullResponse"]
    assert nodes[post]["onError"] == "continueRegularOutput"
    [[retry]] = destinations(flow, nodes[post])
    condition, = nodes[retry]["parameters"]["conditions"]["conditions"]
    assert condition["leftValue"] == "={{ $runIndex < 2 && (!$json.statusCode || $json.statusCode >= 500) }}"
    assert condition["operator"]["operation"] == "true"
    [[again], [respond]] = destinations(flow, nodes[retry])
    assert again == post
    assert nodes[respond]["type"] == "n8n-nodes-base.respondToWebhook"
    [[accepted]] = destinations(flow, nodes[respond])
    [[drain], *rejected] = destinations(flow, nodes[accepted])
    assert not any(rejected)
    assert nodes[drain]["parameters"]["url"] == "http://api:8000/internal/drain"
    assert json.loads(nodes[drain]["parameters"]["jsonBody"]) == {"limit": 1}
