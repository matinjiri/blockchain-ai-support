"""Bounded best-effort span capture, export and offline experiment correlation."""
from contextlib import contextmanager
from contextvars import ContextVar, copy_context
import json
from queue import Full, Queue
from secrets import token_hex
from threading import Lock, Thread
from time import perf_counter_ns, time_ns

from m3_rag.retrieval_deadline import DeadlineRunner

ACTIVE = ContextVar("m4_capture", default=None)
PARENT = ContextVar("m4_parent", default=None)
ENVIRONMENT = "m4-local-experimental"


def attr(key, value):
    if isinstance(value, bool):
        return {"key": key, "value": {"boolValue": value}}
    if isinstance(value, int):
        return {"key": key, "value": {"intValue": str(value)}}
    if isinstance(value, float):
        return {"key": key, "value": {"doubleValue": value}}
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return {"key": key, "value": {"stringValue": value}}


class Capture:
    def __init__(self):
        self.clock_origin = time_ns() - perf_counter_ns()
        self.lock = Lock()
        self.spans = []

    def now(self):
        return self.clock_origin + perf_counter_ns()

    def bundle(self, trace_id, *, stop=None, environment=ENVIRONMENT, trace_name="m34.request"):
        end = self.now() if stop is None else stop
        with self.lock:
            rows = [
                {**row, "metadata": dict(row["metadata"])}
                for row in self.spans if row["started"] <= end
            ]
        common = {"langfuse.environment": environment, "langfuse.trace.name": trace_name}
        spans = []
        for row in rows:
            metadata = row["metadata"]
            ending = row.get("ended")
            fields = {**common, "langfuse.observation.type": row["kind"]}
            if ending is None or ending > end:
                # The gate returned while a timed-out worker was still unwinding.
                metadata = {"outcome": "unfinished_at_response"}
                ending = end
            fields.update({f"langfuse.observation.metadata.{k}": value for k, value in metadata.items()
                           if value is not None and k not in {"usage", "model", "error", "input", "output"}})
            for key in ("model", "input", "output"):
                if key in metadata:
                    fields[f"langfuse.observation.{key}"] = metadata[key]
            if metadata.get("usage"):
                fields["langfuse.observation.usage_details"] = metadata["usage"]
            if error := metadata.get("error"):
                fields.update({"langfuse.observation.level": "ERROR", "langfuse.observation.status_message": error})
            observed = {"traceId": trace_id, "spanId": row["id"], "name": row["name"], "kind": 1,
                        "startTimeUnixNano": str(row["started"]), "endTimeUnixNano": str(max(row["started"], ending)),
                        "attributes": [attr(key, value) for key, value in fields.items()]}
            if row["parent"]:
                observed["parentSpanId"] = row["parent"]
            spans.append(observed)
        return {"resourceSpans": [{"resource": {"attributes": [attr("service.name", "blockchain-ai-support")]},
                                  "scopeSpans": [{"scope": {"name": "blockchain-ai-support.m4"}, "spans": spans}]}]}


@contextmanager
def capture():
    recorder = Capture()
    token = ACTIVE.set(recorder)
    parent = PARENT.set(None)
    try:
        yield recorder
    finally:
        PARENT.reset(parent)
        ACTIVE.reset(token)


@contextmanager
def span(name, kind="span"):
    recorder = ACTIVE.get()
    metadata = {}
    if recorder is None:
        yield metadata
        return
    row = {"id": token_hex(8), "parent": PARENT.get(), "name": name, "kind": kind,
           "started": recorder.now(), "metadata": metadata}
    with recorder.lock:
        recorder.spans.append(row)
    token = PARENT.set(row["id"])
    try:
        yield metadata
    except Exception as error:
        metadata["error"] = type(error).__name__
        raise
    finally:
        row["ended"] = recorder.now()
        PARENT.reset(token)


class TracedRunner(DeadlineRunner):
    def call(self, operation, deadline):
        return super().call(lambda end, ctx=copy_context(): ctx.run(operation, end), deadline)


class Exporter:
    """Network I/O runs on one worker. A blocked endpoint can only drop telemetry."""
    def __init__(self, client, capacity=64):
        self.client = client
        self.queue = Queue(maxsize=capacity)
        self.failed = 0
        self.dropped = 0
        self.sent = 0
        Thread(target=self._send, daemon=True, name="m4-langfuse").start()

    def offer(self, bundle):
        try:
            self.queue.put_nowait(bundle)
        except Full:
            self.dropped += 1

    def _send(self):
        while bundle := self.queue.get():
            try:
                self.client.traces(bundle())
                self.sent += 1
            except Exception:
                self.failed += 1
            finally:
                self.queue.task_done()
        self.queue.task_done()

    def close(self, timeout=5):
        """Bounded drain used on CLI exit, after the final response."""
        try:
            self.queue.put(None, timeout=timeout)
        except Full:
            return
        # A sentinel acknowledged by the worker also accounts for in-flight work.
        with self.queue.all_tasks_done:
            self.queue.all_tasks_done.wait_for(lambda: self.queue.unfinished_tasks == 0, timeout=timeout)
