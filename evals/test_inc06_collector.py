"""Controles negativos da lógica do avaliador, sem serviços externos."""

import json
import unittest
from unittest.mock import patch

from . import inc06_collector as target


def simulated_jaeger(
    environment, *, leaking=False, missing_usage=False, unmasked_allowed=False
):
    trace_id, payload, operational, genai, messages = target.synthetic_payload(
        environment
    )
    src = payload["resourceSpans"][0]["scopeSpans"][0]["spans"]
    root_tags = dict(operational)
    root_tags["error.type"] = (
        f"Probe CPF: {target.CPF}; Salário: R$ {target.SALARY}"
        if unmasked_allowed
        else "Probe CPF: [CPF]; Salário: [VALOR]"
    )
    chat_tags = dict(genai)
    if environment == "development":
        messages[1]["content"] = (
            messages[1]["content"]
            if leaking
            else messages[1]["content"]
            .replace(target.CPF, "[CPF]")
            .replace(f"R$ {target.SALARY}", "[VALOR]")
        )
        chat_tags["gen_ai.input.messages"] = json.dumps(messages)
    elif leaking:
        root_tags["app.question"] = target.QUESTION
    if missing_usage:
        del chat_tags["gen_ai.usage.input_tokens"]
    tags = [{"key": "deployment.environment.name", "value": environment}]
    return {
        "traceID": trace_id,
        "processes": {"p1": {"serviceName": target.SYNTHETIC_SERVICE, "tags": tags}},
        "spans": [
            {
                "operationName": span["name"],
                "processID": "p1",
                "tags": [{"key": k, "value": v} for k, v in values.items()],
            }
            for span, values in zip(src, (root_tags, chat_tags))
        ],
    }


class CollectorProbeTests(unittest.TestCase):
    def evaluate(self, environment, **kwargs):
        trace = simulated_jaeger(environment, **kwargs)
        with (
            patch.object(target, "request", return_value={}),
            patch.object(target, "await_trace", return_value=trace),
            patch("builtins.print"),
        ):
            return target.check_synthetic(environment)

    def test_production_accepts_operational_only(self):
        self.assertEqual(self.evaluate("production")["status"], "PASS")

    def test_production_rejects_content_leak(self):
        with self.assertRaises(target.CheckFailure):
            self.evaluate("production", leaking=True)

    def test_development_requires_redaction(self):
        self.assertEqual(self.evaluate("development")["status"], "PASS")
        with self.assertRaises(target.CheckFailure):
            self.evaluate("development", leaking=True)

    def test_operational_metadata_cannot_disappear(self):
        with self.assertRaises(target.CheckFailure):
            self.evaluate("production", missing_usage=True)

    def test_production_rejects_unmasked_value_in_allowed_attribute(self):
        with self.assertRaises(target.CheckFailure):
            self.evaluate("production", unmasked_allowed=True)

    def test_waits_for_remaining_spans_in_a_partial_trace(self):
        partial = {
            "traceID": "probe",
            "spans": [{"operationName": "ask", "startTime": 2}],
        }
        full = {
            "traceID": "probe",
            "spans": partial["spans"]
            + [{"operationName": name} for name in ("cache", "retrieval", "chat")],
        }
        with (
            patch.object(target, "get_traces", side_effect=[[partial], [full]]),
            patch.object(target.time, "sleep"),
        ):
            trace, _ = target.await_app_trace(set(), 1)
        self.assertEqual(trace, full)


if __name__ == "__main__":
    unittest.main()
