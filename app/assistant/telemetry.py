"""Metadados de operação em produção e diagnóstico de mensagens em desenvolvimento."""

import json
from contextlib import contextmanager

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from . import config

tracer = trace.get_tracer("assistant")


def setup() -> None:
    resource = Resource.create({"service.name": config.OTEL_SERVICE_NAME,
                                "deployment.environment.name": config.APP_ENV})
    provider = TracerProvider(resource=resource)
    exporter = OTLPSpanExporter(endpoint=f"{config.OTEL_EXPORTER_OTLP_ENDPOINT}/v1/traces")
    provider.add_span_processor(BatchSpanProcessor(exporter, schedule_delay_millis=1000))
    trace.set_tracer_provider(provider)


@contextmanager
def stage(name: str):
    # Mensagens de exceção podem conter dados da requisição. Registre apenas o tipo.
    with tracer.start_as_current_span(name, record_exception=False, set_status_on_exception=False) as span:
        try:
            yield span
        except Exception as exc:
            span.set_status(trace.StatusCode.ERROR)
            span.set_attribute("error.type", type(exc).__name__)
            raise


def record_chat(span: trace.Span, messages: list[dict], usage: dict) -> None:
    span.set_attribute("gen_ai.request.model", config.CHAT_MODEL)
    span.set_attribute("gen_ai.usage.input_tokens", usage["prompt_tokens"])
    span.set_attribute("gen_ai.usage.output_tokens", usage["completion_tokens"])
    span.set_attribute("gen_ai.usage.cache_read.input_tokens", usage["prompt_tokens_details"]["cached_tokens"])
    if config.APP_ENV == "development":
        span.set_attribute("gen_ai.input.messages", json.dumps(messages, ensure_ascii=False))
