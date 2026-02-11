import logging
import threading

from opentelemetry import metrics
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import (
    OTLPMetricExporter,
)
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource

logger = logging.getLogger(__name__)


class MetricsState:
    """Thread-safe container for the latest polled metrics data."""

    def __init__(self):
        self._lock = threading.Lock()
        self._data: dict = {}

    def update(self, data: dict) -> None:
        with self._lock:
            self._data = data

    def get(self) -> dict:
        with self._lock:
            return self._data.copy()


def setup_meter_provider(endpoint: str, state: MetricsState) -> MeterProvider:
    resource = Resource.create({"service.name": "copilot-exporter"})
    exporter = OTLPMetricExporter(endpoint=endpoint, insecure=True)
    reader = PeriodicExportingMetricReader(
        exporter, export_interval_millis=60_000
    )
    provider = MeterProvider(resource=resource, metric_readers=[reader])
    metrics.set_meter_provider(provider)

    meter = provider.get_meter("copilot-exporter", "1.0.0")
    _register_gauges(meter, state)

    return provider


def _register_gauges(meter: metrics.Meter, state: MetricsState) -> None:
    meter.create_observable_gauge(
        name="copilot.active_users",
        description="Number of active Copilot users",
        callbacks=[lambda opts: _observe_active_users(state)],
    )
    meter.create_observable_gauge(
        name="copilot.engaged_users",
        description="Number of engaged Copilot users",
        callbacks=[lambda opts: _observe_engaged_users(state)],
    )
    meter.create_observable_gauge(
        name="copilot.completions.suggestions",
        description="Number of code completion suggestions",
        callbacks=[lambda opts: _observe_completions(state, "suggestions")],
    )
    meter.create_observable_gauge(
        name="copilot.completions.acceptances",
        description="Number of code completion acceptances",
        callbacks=[lambda opts: _observe_completions(state, "acceptances")],
    )
    meter.create_observable_gauge(
        name="copilot.completions.acceptance_rate",
        description="Code completion acceptance rate (%)",
        callbacks=[lambda opts: _observe_acceptance_rate(state)],
    )
    meter.create_observable_gauge(
        name="copilot.completions.lines_suggested",
        description="Number of lines suggested",
        callbacks=[lambda opts: _observe_completions(state, "lines_suggested")],
    )
    meter.create_observable_gauge(
        name="copilot.completions.lines_accepted",
        description="Number of lines accepted",
        callbacks=[lambda opts: _observe_completions(state, "lines_accepted")],
    )
    meter.create_observable_gauge(
        name="copilot.chat.interactions",
        description="Number of chat interactions",
        callbacks=[lambda opts: _observe_chat(state)],
    )
    meter.create_observable_gauge(
        name="copilot.pr_summaries",
        description="Number of PR summaries created",
        callbacks=[lambda opts: _observe_pr_summaries(state)],
    )


def _observe_active_users(state: MetricsState):
    data = state.get()
    if not data:
        return []
    value = data.get("total_active_users", 0)
    return [metrics.Observation(value, {"period": "1d"})]


def _observe_engaged_users(state: MetricsState):
    data = state.get()
    if not data:
        return []

    observations = [
        metrics.Observation(
            data.get("total_engaged_users", 0),
            {"period": "1d", "feature": "all"},
        )
    ]
    for feature, count in data.get("feature_engaged_users", {}).items():
        observations.append(
            metrics.Observation(count, {"period": "1d", "feature": feature})
        )
    return observations


def _observe_completions(state: MetricsState, field: str):
    data = state.get()
    if not data:
        return []

    observations = []
    for (language, ide, model), values in data.get("completions", {}).items():
        observations.append(
            metrics.Observation(
                values.get(field, 0),
                {"language": language, "ide": ide, "model": model},
            )
        )
    return observations


def _observe_acceptance_rate(state: MetricsState):
    data = state.get()
    if not data:
        return []

    observations = []
    for (language, ide, model), values in data.get("completions", {}).items():
        suggestions = values.get("suggestions", 0)
        acceptances = values.get("acceptances", 0)
        rate = (acceptances / suggestions * 100) if suggestions > 0 else 0.0
        observations.append(
            metrics.Observation(
                round(rate, 2),
                {"language": language, "ide": ide, "model": model},
            )
        )
    return observations


def _observe_chat(state: MetricsState):
    data = state.get()
    if not data:
        return []

    observations = []
    for (ide, model, chat_type), count in data.get("chat", {}).items():
        observations.append(
            metrics.Observation(
                count,
                {"ide": ide, "model": model, "chat_type": chat_type},
            )
        )
    return observations


def _observe_pr_summaries(state: MetricsState):
    data = state.get()
    if not data:
        return []

    observations = []
    for repo, count in data.get("pr_summaries", {}).items():
        observations.append(
            metrics.Observation(count, {"repository": repo})
        )
    return observations
