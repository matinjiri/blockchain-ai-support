"""M6.2 reuses M6.1 chain execution and asynchronous trace export."""
from dataclasses import dataclass
import re
import subprocess

from m61.agent import Agent as BaseAgent, FALLBACK
from m61.contracts import ALIAS, BLOCKED, REMOTE
from m4.telemetry import span

from .context import DOC_CUE, PRIVATE, REFERENCED_ENTITY, arguments, masked, split, tool_hint
from .grounding import CLASSIFY, Category, Model, grounded, is_social, social_reply

ENVIRONMENT = "m62-local-experimental"
TRACE = "m62.request"
LIMIT = 4
REPLACE_ALIAS = re.compile(r"\s+([,.!?؟،])")


@dataclass(frozen=True)
class Part:
    kind: str
    text: str
    tool: str | None = None
    args: dict | None = None


class Agent(BaseAgent):
    trace_environment = ENVIRONMENT
    trace_name = TRACE

    def __init__(self, model=None, **kwargs):
        super().__init__(model=model if model is not None else Model(), **kwargs)

    def ask(self, question, history=()):
        return self.observe(question, history[-6:], self.locale(question), min(len(history), 6))

    @staticmethod
    def locale(question):
        from m2_agent.context import language
        return language(question)

    def _answer(self, raw, history, deadline):
        locale = self.locale(raw)
        text = FALLBACK[locale]
        if BLOCKED.search(raw):
            return response(locale, "abstained", "blocked_instruction", [text["blocked"]], [], [], [], [])

        pieces = split(raw)
        recent = [masked(row["question"][:520])[1] for row in reversed(history[-6:])]
        parts = []
        previous = {}
        with span("m62.coverage") as evaluated:
            for piece in pieces[:LIMIT]:
                request, current = masked(piece)
                try:
                    part = self._part(request, current, recent, previous, deadline)
                except (OSError, KeyError, TypeError):
                    part = Part("error", request)
                except ValueError:
                    part = Part("clarify", request)
                parts.append(part)
                if current:
                    previous = current
            if len(pieces) > LIMIT:
                parts.append(Part("clarify", ""))
            evaluated["obligations"] = [part.tool or part.kind for part in parts]

        calls = []
        for part in parts:
            if part.kind == "observation":
                call = {"tool": part.tool, "arguments": part.args}
                if call not in calls and len(calls) < 3:
                    calls.append(call)
        observations = {}
        rows = []
        if calls:
            try:
                with span("m62.tools", "tool") as measured:
                    measured["selected"] = [call["tool"] for call in calls]
                    rows = self.chain(calls, locale, deadline)
                    observations = {call_key(call["tool"], call["arguments"]): row
                                    for call, row in zip(calls, rows, strict=True)}
                    measured["outcomes"] = [row["data"]["verification_status"] for row in rows]
            except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError):
                observations = {}

        notes, citations, retrievals, outcomes = [], [], [], []
        for part in parts:
            outcome = part.kind
            if part.kind == "observation":
                row = observations.get(call_key(part.tool, part.args))
                if row:
                    note = row["text"]
                    outcome = ("answered" if row["data"]["verification_status"] in {"VERIFIED", "RECORDED"}
                               else "partial" if row["data"]["execution_status"] == "OK" else "error")
                else:
                    note, outcome = text["error"], "error"
            elif part.kind == "documentation":
                query = part.text
                try:
                    note, refs, attempts = grounded(self.model, self.docs, query, locale, deadline)
                except (OSError, KeyError, ValueError, TypeError, RuntimeError):
                    note, refs, attempts = "", [], 0
                outcome = "answered" if refs else "abstained"
                citations.extend(ref for ref in refs if ref not in citations)
                retrievals.append({"status": "SUPPORTED" if refs else "UNCERTAIN",
                                   "reason": "claim_checked" if refs else "insufficient_evidence",
                                   "attempts": attempts})
                note = note or text["uncertain"]
            elif part.kind == "social":
                try:
                    note = social_reply(self.model, part.text, locale, deadline)
                except (OSError, KeyError, ValueError, TypeError):
                    note = ""
                outcome = "answered" if note else "abstained"
                note = note or text["uncertain"]
            elif part.kind == "clarify":
                note = text["clarification"]
            elif part.kind == "error":
                note = text["error"]
            else:
                outcome, note = "abstained", text["uncertain"]
            outcomes.append({"kind": part.kind, "status": outcome, "tool": part.tool})
            if note not in notes:
                notes.append(note)

        states = {row["status"] for row in outcomes}
        status = ("answered" if states == {"answered"} else "partial" if states & {"answered", "partial"}
                  else "clarification" if "clarify" in states else "error" if "error" in states else "abstained")
        return response(locale, status, "obligation_coverage", notes, citations, retrievals, calls, rows, outcomes)

    def _part(self, request, current, recent, previous, deadline):
        if PRIVATE.search(request):
            return Part("unavailable", request)
        if is_social(request):
            return Part("social", request)
        query = REPLACE_ALIAS.sub(r"\1", ALIAS.sub(lambda match: str(current[match.group()].value)
                    if match.group() in current and current[match.group()].kind == "integer" else "", request)).strip()
        entity_present = any(item.kind in {"hash", "address", "invalid_ethereum_identifier", "scenario"}
                             or item.role == "block" for item in current.values())
        if DOC_CUE.search(request) and not entity_present and not REFERENCED_ENTITY.search(request):
            return Part("documentation", query)
        name = tool_hint(request, current, recent, previous)
        if name is None:
            classified = self.model.ask("classify", CLASSIFY, request, Category, deadline)
            if classified.kind != "observation":
                return Part(classified.kind, query if classified.kind == "documentation" else request)
            name = classified.tool
        if name == "none":
            return Part("clarify", request)
        if REMOTE.search(request):
            return Part("unavailable", request)
        return Part("observation", request, name, arguments(name, request, current, recent, previous))


def call_key(tool, args):
    return tool, tuple(sorted(args.items()))


def response(locale, status, reason, notes, citations, retrievals, calls, rows, coverage=()):
    return {
        "agent": "m62", "agent_status": status, "language": locale, "route_reason": reason,
        "route": ("hybrid" if calls and retrievals else "blockchain_data" if calls else
                  "blockchain_knowledge" if retrievals else "greeting" if status == "answered" else "abstain"),
        "scope": None, "citations": citations, "coverage": list(coverage),
        "retrieval": {"status": "SUPPORTED" if citations else "UNCERTAIN",
                      "reason": "all_documentation_parts_supported" if retrievals and
                      all(row["status"] == "SUPPORTED" for row in retrievals) else "incomplete_documentation",
                      "parts": retrievals} if retrievals else None,
        "m2": {"action": "tools", "calls": calls, "results": [row["data"] for row in rows]} if calls else None,
        "state_boundary": {"local_chain_observation": "VERIFIED" if any(
            row["data"]["verification_status"] == "VERIFIED" for row in rows) else "NOT_VERIFIED",
            "exchange_internal_state": "UNAVAILABLE"},
        "answer": "\n\n".join(notes),
    }
