"""Experimental router, execution boundary, and request tracing."""
from contextlib import nullcontext
import json
import subprocess
from threading import Lock
from time import perf_counter
from uuid import uuid4

from m2_agent.context import language

from .evidence import Evidence
from .guidance import GUIDANCE
from .presentation import PRIVATE_NOTICE, choose_format, render
from .routing import route

MESSAGES = {
    "invalid_request": ("Enter a specific question.", "یک پرسش مشخص وارد کنید."),
    "cancelled": ("Request cancelled.", "درخواست لغو شد."),
    "blocked_instruction": ("I can answer read-only questions and explain verified documentation.",
                            "می‌توانم به پرسش‌های فقط‌خواندنی پاسخ دهم و مستندات تأییدشده را توضیح دهم."),
    "outside_binance_scope": ("Exchange support is limited to public Binance documentation.",
                              "پشتیبانی صرافی محدود به مستندات عمومی بایننس است."),
    "ambiguous_or_compound_request": ("Ask one documentation question at a time.",
                                     "هر بار یک پرسش دربارهٔ مستندات بپرسید."),
    "binance_hybrid_requires_explicit_local_chain": (
        "Specify the local Hardhat chain for a blockchain lookup alongside a Binance question.",
        "برای بررسی بلاکچین در کنار پرسش بایننس، زنجیرهٔ محلی هاردهت را مشخص کنید."),
}
LOCAL_HEADING = ("Local Hardhat evidence · chain 31337", "شواهد هاردهت محلی · زنجیرهٔ ۳۱۳۳۷")
TOOL_UNAVAILABLE = ("The local M2 lookup is unavailable.", "جست‌وجوی محلی M2 در دسترس نیست.")
GREETING = ("Hello! How can I help with your blockchain question?", "سلام! چطور می‌تونم در مورد بلاکچین کمکتون کنم؟")


def elapsed(started):
    return round((perf_counter() - started) * 1000, 3)


class JsonlTrace:
    def __init__(self, path):
        self.path = path
        self.lock = Lock()

    def write(self, entry):
        line = json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n"
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8", newline="\n") as file:
                file.write(line)


class Application:
    def __init__(self, m2, evidence, model, trace=None, *, router=route, guidance=GUIDANCE):
        self.m2 = m2
        self.evidence = evidence
        self.model = model
        self.trace = trace
        self.router = router
        self.guidance = guidance
        self.observe = lambda *_: nullcontext({})

    def ask(self, question):
        started = perf_counter()
        lang = language(question)
        locale = int(lang == "fa")
        with self.observe("routing", "chain") as routing:
            plan = self.router(question)
            routing.update(route=plan.route, reason=plan.reason, scope=plan.scope, language=lang)
        report = {"request_id": uuid4().hex, "language": lang, "route": plan.route,
                  "route_reason": plan.reason, "scope": plan.scope,
                  "m2": None, "retrieval": None, "presentation": None,
                  "citations": [], "state_boundary": {"exchange_internal_state": "UNAVAILABLE",
                                                       "local_chain_observation": "NOT_VERIFIED"}}
        text = []
        if plan.route == "abstain":
            text.append(MESSAGES[plan.reason][locale])
        elif plan.route == "greeting":
            text.append(GREETING[locale])

        # A tool call only receives a user-authored data clause from the prevalidated plan.
        if plan.tool_query is not None:
            tool_started = perf_counter()
            try:
                with self.observe("m2.worker", "chain"):
                    m2 = self.m2.ask(plan.tool_query)
                answer = m2["answer"]
                if not isinstance(answer, str) or not isinstance(m2["calls"], list) or not isinstance(m2["results"], list):
                    raise ValueError("Invalid M2 bridge output")
                report["m2"] = m2
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
                report["m2"] = {"action": "unavailable", "calls": [], "results": []}
                answer = TOOL_UNAVAILABLE[locale]
            report["m2"]["bridge_ms"] = elapsed(tool_started)
            if any(result.get("chain_id") == 31337 and result.get("execution_status") == "OK"
                   and result.get("evidence_source") == "LIVE_RPC" and result.get("verification_status") == "VERIFIED"
                   for result in report["m2"]["results"]):
                report["state_boundary"]["local_chain_observation"] = "VERIFIED"
            text.append(f"**{LOCAL_HEADING[locale]}**\n{answer}")

        if plan.documentation_query is not None:
            started_retrieval = perf_counter()
            with self.observe("evidence.gate", "guardrail") as guardrail:
                evidence = (self.evidence.assess(plan.documentation_query, plan.scope) if self.evidence is not None
                            else Evidence(plan.scope, "UNCERTAIN", "retrieval_unavailable"))
                guardrail.update(scope=plan.scope, status=evidence.status, reason=evidence.reason)
            report["retrieval"] = {**evidence.trace(), "duration_ms": elapsed(started_retrieval)}
            layout = "summary"
            if evidence.status == "SUPPORTED":
                presentation_started = perf_counter()
                layout, outcome = choose_format(self.model, evidence, lang)
                report["presentation"] = {"layout": layout, "outcome": outcome,
                                          "duration_ms": elapsed(presentation_started)}
                report["citations"] = list(evidence.citations)
            with self.observe("render.documentation", "chain"):
                text.append(render(evidence, lang, layout, guidance=self.guidance))

        if plan.scope == "binance":
            text.append(PRIVATE_NOTICE[locale])
        with self.observe("render.response", "chain") as rendering:
            answer = "\n\n".join(text)
            rendering.update(citation_count=len(report["citations"]), language=lang)
        report["end_to_end_ms"] = elapsed(started)
        if self.trace is not None:
            # Keep raw questions, rendered answers and document bodies out of the local trace.
            entry = {**report}
            if m2 := report["m2"]:
                entry["m2"] = {key: value for key, value in m2.items() if key not in {"answer", "results"}}
                entry["m2"]["results"] = [
                    {key: result.get(key) for key in ("tool", "execution_id", "chain_id", "evidence_source",
                                                  "execution_status", "verification_status", "duration_ms")}
                    for result in m2["results"]
                ]
            try:
                self.trace.write(entry)
            except OSError:
                report["trace_error"] = "local_trace_unavailable"
        return {**report, "answer": answer}
