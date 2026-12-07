from concurrent.futures import ThreadPoolExecutor
from functools import partial
import json
from threading import Event, Lock, Timer
from time import perf_counter
from urllib.request import ProxyHandler, Request, build_opener

from m34_integration.__main__ import application, QWEN_DIGEST
from m34_integration.app import Application
from m34_integration.m2_bridge import DEFAULT_PYTHON
from m34_integration.routing import route
from m3_rag.binance_corpus import DB_DIRECTORY, SNAPSHOT, collection_key
from m3_rag.corpus import manifest
from m3_rag.model import DIGEST, MODEL
from m3_rag.store import client, index_key
from m4.config import PROJECT_ID
from m4.evaluate import pages
from m4.instrument import instrument
from m4.langfuse import Langfuse, NoRedirect
from m4.scoring import Oracle
from m4.telemetry import ENVIRONMENT, Exporter
from m43.import_scores import FLAG_NAME, REVIEW_COLUMNS, submit

from .config import PROJECT
from .knowledge import PRODUCT_GUIDANCE, evidence as product_evidence
from .store import AUTOMATED, EVIDENCE

COLLECTIONS = PROJECT / ".m3"
AUTOMATION = json.loads(AUTOMATED.read_bytes())
M43_STARTED = json.loads((EVIDENCE / "actual-answers.json").read_bytes())["started_utc"]
product_route = partial(route, product=True)
EXPERIMENTAL_MODES = {"m61", "m62", "m7", "m71"}


def response_status(result):
    if result.get("agent") in EXPERIMENTAL_MODES:
        return result["agent_status"]
    if result.get("route") == "greeting":
        return "answered"
    gate = result["retrieval"] or {}
    m2 = result["m2"] or {}
    action = m2.get("action")
    verified = result["state_boundary"]["local_chain_observation"] == "VERIFIED"
    public = gate.get("status") == "SUPPORTED"
    if action == "unavailable" or any(row["execution_status"] == "ERROR" for row in m2.get("results", [])):
        return "partial" if verified or public else "error"
    if gate.get("reason") == "retrieval_deadline_exceeded":
        return "partial" if verified else "timeout"
    if gate.get("reason") == "retrieval_unavailable":
        return "partial" if verified else "error"
    if action in {"hash", "address", "token", "block", "identifier", "intent", "invalid"}:
        return "partial" if public else "clarification"
    if verified and gate and not public:
        return "partial"
    if public or action == "tools":
        return "answered"
    return "abstained"


class AgentService:
    def __init__(self, store, deadline=60, *, mode="legacy", debug=False, model_name=None, transaction_index=None):
        self.store = store
        self.deadline = deadline
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="m5-agent")
        self.slot = Lock()
        self.agent = None
        self.experimental = None
        self.mode = mode
        self.debug = debug
        self.model_name = model_name
        self.transaction_index = transaction_index
        self.exporter = None

    def trace_exporter(self):
        if self.exporter is None:
            try:
                self.exporter = Exporter(Langfuse())
            except (OSError, KeyError, ValueError):
                pass
        return self.exporter

    def ask(self, question, history=()):
        if self.mode in EXPERIMENTAL_MODES:
            if self.experimental is None:
                if self.mode == "m71":
                    from m71.agent import Agent
                    options = {"chain": self.transaction_index.read} if self.transaction_index is not None else {}
                    self.experimental = Agent(exporter=self.trace_exporter(), debug=self.debug, **options)
                elif self.mode == "m7":
                    from m7.agent import Agent
                    from m7.model import Model
                    self.experimental = Agent(model=Model(self.model_name), exporter=self.trace_exporter(),
                                              debug=self.debug)
                elif self.mode == "m62":
                    from m62.agent import Agent
                    self.experimental = Agent(exporter=self.trace_exporter())
                else:
                    from m61.agent import Agent
                    self.experimental = Agent(exporter=self.trace_exporter())
            return self.experimental.ask(question, history)
        if product_route(question).route == "greeting":
            greeting = Application(None, None, None, router=product_route)
            return instrument(greeting, DEFAULT_PYTHON, self.trace_exporter()).ask(question)
        if self.agent is None or self.agent.application.evidence is None:
            base = application(COLLECTIONS, DEFAULT_PYTHON, COLLECTIONS / "m34" / "unused-m5.jsonl",
                               evidence_factory=product_evidence, router=product_route, guidance=PRODUCT_GUIDANCE)
            self.agent = instrument(base, DEFAULT_PYTHON, self.trace_exporter())
        return self.agent.ask(question)

    def start(self, turn, question, *, conversation=None, owner=None):
        if not self.slot.acquire(blocking=False):
            self.store.finish(turn, "abstained", 0, error="agent_busy")
            return
        try:
            self.pool.submit(self._run, turn, question, conversation, owner)
        except RuntimeError:
            self.slot.release()
            self.store.finish(turn, "error", 0, error="agent_unavailable")

    def _timeout(self, turn):
        self.store.finish(turn, "timeout", self.deadline * 1000, error="request_timeout")

    def _run(self, turn, question, conversation=None, owner=None):
        start = perf_counter()
        expired = Event()

        def timeout():
            expired.set()
            self._timeout(turn)

        timer = Timer(self.deadline, timeout)
        timer.daemon = True
        timer.start()
        try:
            if self.mode in EXPERIMENTAL_MODES:
                if conversation is None or owner is None:
                    raise ValueError("Experimental requests require an owner and conversation")
                result = self.ask(question, self.store.history(conversation, owner, turn))
            else:
                result = self.ask(question)
            duration = (perf_counter() - start) * 1000
            if expired.is_set() or duration >= self.deadline * 1000:
                self._timeout(turn)
                self.store.link_late_trace(turn, result["request_id"])
            else:
                self.store.finish(turn, response_status(result), duration, result=result)
        except Exception:
            self.store.finish(turn, "error", (perf_counter() - start) * 1000, error="agent_unavailable")
        finally:
            timer.cancel()
            self.slot.release()

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=True)
        if self.exporter:
            self.exporter.close()


def trace_rows(trace=None, cursor=None, mode="legacy"):
    from m61.agent import ENVIRONMENT as EXPERIMENT, TRACE
    from m62.agent import ENVIRONMENT as DEMO, TRACE as DEMO_TRACE
    from m7.agent import ENVIRONMENT as SIMPLIFIED, TRACE as SIMPLIFIED_TRACE
    from m71.agent import ENVIRONMENT as RELEVANCE, TRACE as RELEVANCE_TRACE

    adapter = Langfuse()
    common = {"fromStartTime": min(AUTOMATION["started_utc"], M43_STARTED), "environment": ENVIRONMENT}
    experimental = {**common, "environment": EXPERIMENT}
    demo = {**common, "environment": DEMO}
    simplified = {**common, "environment": SIMPLIFIED}
    relevance = {**common, "environment": RELEVANCE}
    if trace is None:
        selected, name = {"legacy": (common, "m34.request"), "m61": (experimental, TRACE),
                          "m62": (demo, DEMO_TRACE), "m7": (simplified, SIMPLIFIED_TRACE),
                          "m71": (relevance, RELEVANCE_TRACE)}[mode]
        params = {**selected, "name": name, "limit": 35, "fields": "core,basic,io,metrics"}
        if cursor:
            params["cursor"] = cursor
        page = adapter.call("/api/public/v2/observations", params=params)
        return {"traces": page["data"], "cursor": page["meta"].get("cursor"), "host": adapter.host}
    rows = []
    for boundary in (common, experimental, demo, simplified, relevance):
        rows = [r for r in pages(adapter, "/api/public/v2/observations", **boundary, traceId=trace,
                                 fields="core,basic,model,usage,metrics,metadata,io", expandMetadata="true")
                if r["traceId"] == trace]
        if rows:
            break
    return {"observations": sorted(rows, key=lambda row: row["startTime"]),
            "url": f"{adapter.host}/project/{PROJECT_ID}/traces/{trace}"}


def annotate(case, saved):
    adapter = Langfuse()
    trace = case["actual"]["request_id"]
    response = adapter.call("/api/public/v2/observations", params={"traceId": trace, "fields": "core,metadata",
                                                                    "fromStartTime": M43_STARTED})
    if not any(r["traceId"] == trace and not r["parentObservationId"]
               and (r.get("metadata") or {}).get("m43_case_id") == case["id"] for r in response["data"]):
        raise RuntimeError("Frozen review trace is missing from Langfuse")
    names = dict(zip(("factual", "complete", "clarity", "grounding"), REVIEW_COLUMNS.values(), strict=True))
    values = {names[key]: value for key, value in saved["scores"].items()}
    values[FLAG_NAME] = int(saved["critical"])
    return submit(adapter, [(case["id"], values)], {case["id"]: trace}, "m5-local-reviewer",
                  saved["reviewed_at"].isoformat())


def ollama_health():
    request = Request("http://127.0.0.1:11434/api/tags")
    with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=2) as reply:
        models = {row["name"]: row["digest"] for row in json.load(reply)["models"]}
    pinned = {MODEL: models.get(MODEL) == DIGEST, "qwen2.5:3b": models.get("qwen2.5:3b") == QWEN_DIGEST}
    return all(pinned.values()), pinned


def chroma_health():
    if not all((directory / "chroma.sqlite3").is_file()
               for directory in (COLLECTIONS / "chroma", COLLECTIONS / DB_DIRECTORY)):
        return False, {"error": "Pinned local index files are unavailable"}
    ethereum = client(COLLECTIONS / "chroma").get_collection(index_key(manifest()), embedding_function=None)
    snapshot = json.loads(SNAPSHOT.read_bytes())
    binance = client(COLLECTIONS / DB_DIRECTORY).get_collection(collection_key(snapshot), embedding_function=None)
    collections = {"Ethereum": ethereum, "Binance": binance}
    sizes = {name: collection.count() for name, collection in collections.items()}
    valid = all(c.metadata.get("digest") == DIGEST and c.metadata.get("complete") and
                c.metadata.get("count") == sizes[name] for name, c in collections.items())
    return valid, sizes


def health(store):
    def pg():
        with store.connect() as conn:
            return True, conn.execute("select current_database() as database, current_setting('server_version') as version").fetchone()

    def rpc():
        chain = Oracle()
        return True, {"chain_id": 31337, "height": int(chain.read("eth_getBlockByNumber", "latest", False)["number"], 16)}

    def langfuse():
        details = Langfuse().call("/api/public/health", timeout=2)
        return details.get("status") == "OK", details

    probes = {"FastAPI": lambda: (True, {"endpoint": "M5 product API"}), "PostgreSQL": pg,
              "Ollama": ollama_health, "ChromaDB": chroma_health, "Hardhat RPC": rpc, "Langfuse": langfuse}
    snapshots = []
    for service, probe in probes.items():
        start = perf_counter()
        try:
            ok, detail = probe()
        except Exception as error:
            ok, detail = False, {"error": type(error).__name__}
        snapshots.append({"name": service, "ok": bool(ok), "detail": detail,
                          "latency_ms": (perf_counter()-start)*1000})
    return snapshots
