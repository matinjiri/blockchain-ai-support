"""Use the existing models, readers, gate and agent with read-only observation."""
from contextlib import contextmanager
from contextvars import ContextVar
import json
import subprocess
from time import perf_counter

from m2_agent.ollama_client import MODEL as QWEN
from m3_rag.model import MODEL as BGE
from m34_integration.m2_bridge import PROJECT

from .telemetry import ACTIVE, PARENT, TracedRunner, capture, span

USAGE = ContextVar("m4_usage", default=None)
TOOLS = frozenset({
    "get_transaction", "get_transaction_receipt", "get_transaction_status", "get_balance",
    "get_token_balance", "get_block", "calculate_transaction_fee", "analyze_transaction_failure",
    "get_rejected_attempt",
})


class Reading:
    def __init__(self, response):
        self.response = response

    def read(self, *args):
        data = self.response.read(*args)
        metadata = USAGE.get()
        if metadata is not None:
            try:
                raw = json.loads(data)
                counters = {field: raw[key] for field, key in
                            (("input", "prompt_eval_count"), ("output", "eval_count"))
                            if type(raw.get(key)) is int and raw[key] >= 0}
                if counters:
                    metadata["usage"] = counters
            except (ValueError, TypeError, AttributeError):
                pass
        return data


class UsageOpener:
    def __init__(self, delegate):
        self.delegate = delegate

    @contextmanager
    def open(self, *args, **kwargs):
        with self.delegate.open(*args, **kwargs) as response:
            yield Reading(response)


@contextmanager
def model_call(name, kind, model):
    with span(name, kind) as metadata:
        metadata["model"] = model
        token = USAGE.set(metadata)
        try:
            yield metadata
        finally:
            USAGE.reset(token)


class ObservedChat:
    def __init__(self, delegate, name):
        self.delegate = delegate
        self.name = name
        delegate.opener = UsageOpener(delegate.opener)

    def chat(self, *args, **kwargs):
        with model_call(self.name, "generation", QWEN):
            return self.delegate.chat(*args, **kwargs)


class ObservedEmbed:
    def __init__(self, delegate):
        self.delegate = delegate
        delegate.opener = UsageOpener(delegate.opener)

    def embed_until(self, *args):
        with model_call("embeddings", "embedding", BGE):
            return self.delegate.embed_until(*args)


class ObservedReader:
    def __init__(self, scope, delegate):
        self.scope = scope
        self.delegate = delegate

    def search(self, vector):
        with span("chromadb.retrieval", "retriever") as metadata:
            metadata["scope"] = self.scope
            hits = self.delegate.search(vector)
            metadata["sections"] = list(hits)[:5]
            return hits


class ObservedM2:
    def __init__(self, python):
        self.python = python

    def ask(self, question):
        completed = subprocess.run(
            [str(self.python), "-B", "-X", "utf8", "-m", "m4.m2_worker"],
            cwd=PROJECT, input=json.dumps({"question": question}, ensure_ascii=False),
            capture_output=True, encoding="utf-8", timeout=120, check=True,
        )
        response = json.loads(completed.stdout)
        recorder = ACTIVE.get()
        if recorder is not None:
            # The worker emits only typed timing and counter fields.
            with recorder.lock:
                parent = PARENT.get()
                recorder.spans.extend({**row, "parent": row["parent"] or parent} for row in response["spans"])
        return response["answer"]


def public_result(result):
    gate = result["retrieval"] or {}
    return {
        "route": result["route"], "route_reason": result["route_reason"], "language": result["language"],
        "scope": result["scope"], "gate_status": gate.get("status"), "gate_reason": gate.get("reason"),
        "presentation": (result["presentation"] or {}).get("outcome"),
        "tools": [call["tool"] for call in (result["m2"] or {}).get("calls", []) if call["tool"] in TOOLS],
        "tool_verification": [row.get("verification_status") for row in (result["m2"] or {}).get("results", [])],
        "citations": [{"section": citation["section_id"],
                       "url": citation.get("permalink", citation["source_url"])} for citation in result["citations"]],
        "local_chain_observation": result["state_boundary"]["local_chain_observation"],
        "exchange_internal_state": "UNAVAILABLE",
    }


class ObservedApplication:
    def __init__(self, application, exporter=None):
        self.application = application
        self.exporter = exporter

    def run(self, question):
        started = perf_counter()
        with capture() as recorder:
            with span("m34.request", "agent") as root:
                result = self.application.ask(question)
                root.update(output=public_result(result), latency_ms=round((perf_counter() - started) * 1000, 3))
                if (result["m2"] or {}).get("action") == "unavailable":
                    root["error"] = "m2_worker_unavailable"
                if (result["retrieval"] or {}).get("reason") in {
                    "retrieval_deadline_exceeded", "retrieval_unavailable", "invalid_evidence",
                }:
                    root["error"] = result["retrieval"]["reason"]
            stop = recorder.now()
        return result, recorder, stop

    def record(self, question):
        result, recorder, stop = self.run(question)
        return result, recorder.bundle(result["request_id"], stop=stop)

    def ask(self, question):
        result, recorder, stop = self.run(question)
        if self.exporter is not None:
            try:
                self.exporter.offer(lambda: recorder.bundle(result["request_id"], stop=stop))
            except Exception:
                pass
        return result


def instrument(app, python, exporter=None):
    app.observe = span
    # M3.4's opt-in diagnostic JSONL includes literal arguments. M4 uses a separate sanitized sink.
    app.trace = None
    app.m2 = ObservedM2(python)
    if app.model is not None:
        app.model = ObservedChat(app.model, "qwen.presentation")
    if app.evidence is not None:
        gate = app.evidence.gate
        app.evidence.runner = TracedRunner()
        gate.runner = TracedRunner()
        gate.embedder = ObservedEmbed(gate.embedder)
        gate.corpora = {scope: ObservedReader(scope, reader) for scope, reader in gate.corpora.items()}
        if gate.intent_readers:
            gate.intent_readers = {(scope, name): ObservedReader(scope, reader)
                                   for (scope, name), reader in gate.intent_readers.items()}
    return ObservedApplication(app, exporter)
