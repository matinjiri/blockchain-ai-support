"""Experimental shared policy and custom orchestration comparator."""
from copy import deepcopy
from dataclasses import dataclass
import re
from time import perf_counter
from typing import TypedDict, NotRequired

from pydantic import ValidationError
from m2_agent.agent import Answer, MESSAGES, PROHIBITED
from m2_agent.context import CANCEL, Clarification, Conversation, language, tokenize
from m2_agent.errors import AgentError
from m2_agent.hybrid import CUES, NO_INTENT, ORDINAL, SPLIT, bind_subjects, explicit_intents, proposal
from m2_agent.registry import TOOLS
from m2_agent.response import compose
from m2_agent.schemas import Result

TX_TOOLS = frozenset({"get_transaction", "get_transaction_receipt", "get_transaction_status",
                      "calculate_transaction_fee", "analyze_transaction_failure"})
HISTORY = re.compile(r"\b(?:recorded|historical|saved|logged|scenario|request id)\b|ثبت.?شده|سوابق|سناریو|شناسه درخواست", re.I)
EXECUTION = re.compile(r"execut|revert|failed call|on.chain|اجرا|برگشت|روی زنجیره", re.I)
CAUSE = re.compile(r"\bwhy\b|\breason\b|\bcause\w*\b|\bdiagnos\w*\b|علت|دلیل|چرا|چه مشکلی", re.I)
ROLE = re.compile(r"^\s*(?:correction|instead|actually|تصحیح|اصلاح|به جاش)\b", re.I)
RECEIPT = re.compile(r"\brec(?:ei|ie)pt\b|رسید", re.I)
STATUS = re.compile(r"\bstatus\b|آیا|وضعیت", re.I)


class State(TypedDict):
    request: str
    context: Conversation
    previous_tool: str | None
    locale: str
    action: str
    expanded: str
    masked: str
    identifiers: dict[str, str | int]
    types: dict[str, str]
    clauses: list[str]
    proposals: list[list[str]]
    selected: list[list[str]]
    calls: list[dict]
    missing: str | None
    evidence: list[Result]
    error: str | None
    text: str
    nodes: list[str]
    timings: dict[str, float]


def contract_intent(text, kinds):
    """Resolve an explicit operation using semantic, role and identifier evidence."""
    names = explicit_intents(text, kinds)
    types = set(kinds.values())
    historical = "scenario" in types or (HISTORY.search(text) and not (CAUSE.search(text) and EXECUTION.search(text)))
    if "hash" in types and not historical and CAUSE.search(text) and EXECUTION.search(text):
        names = [name for name in names if name not in {"get_rejected_attempt", "get_transaction_status"}]
        if "analyze_transaction_failure" not in names:
            names.append("analyze_transaction_failure")
    if "calculate_transaction_fee" in names and "hash" in types and "address" not in types:
        names = [name for name in names if name != "get_balance"]
    if RECEIPT.search(text) and not STATUS.search(text) and not CAUSE.search(text):
        if not any(name in names for name in ("get_block", "calculate_transaction_fee", "get_rejected_attempt")):
            names = [name for name in names if name not in TX_TOOLS] + ["get_transaction_receipt"]
    return list(dict.fromkeys(names))


def split_request(text, kinds):
    pieces = SPLIT.split(text, maxsplit=1)
    if len(pieces) != 2 or ORDINAL.search(text):
        return [text]
    first, second = pieces
    first_types = {alias: kind for alias, kind in kinds.items() if alias in first}
    second_types = {alias: kind for alias, kind in kinds.items() if alias in second}
    if not contract_intent(first, first_types) or not contract_intent(second, second_types):
        return [text]
    if (first_types and second_types) or len(set(contract_intent(text, kinds))) > 1:
        return pieces
    return [text]


class Workflow:
    def __init__(self, model, executor):
        self.model = model
        self.executor = executor

    def initial(self, request, context, previous_tool):
        return State(request=request, context=deepcopy(context), previous_tool=previous_tool,
                     locale=language(request), action="tools", expanded="", masked="",
                     identifiers={}, types={}, clauses=[], proposals=[], selected=[], calls=[],
                     missing=None, evidence=[], error=None, text="", nodes=[], timings={})

    def step(self, name, state):
        started = perf_counter()
        update = getattr(self, name)(state)
        return {**update, "nodes": [*state["nodes"], name],
                "timings": {**state["timings"], name: (perf_counter() - started) * 1000}}

    def normalize(self, state):
        question = state["request"]
        if not isinstance(question, str) or not question.strip() or len(question) > 3000:
            return {"action": "invalid", "error": "INPUT"}
        if CANCEL.fullmatch(question.strip()):
            return {"action": "cancelled"}
        if PROHIBITED.search(question):
            return {"action": "unsupported", "error": "PROHIBITED"}
        context = state["context"]
        expanded = context.question(question)
        masked, _, types = tokenize(expanded)
        if {"invalid_ethereum_identifier", "invalid_number"} & set(types.values()) or len(types) > 8:
            return {"action": "invalid", "error": "IDENTIFIER"}
        if NO_INTENT.fullmatch(masked.strip()) or re.fullmatch(
            r"(?:what does this mean|what is this|یعنی چی|این یعنی چی)[?.؟!\s]*", masked.strip(), re.I
        ):
            return {"action": "intent", "expanded": expanded}
        locale = language(expanded) if context.pending and expanded != question else state["locale"]
        return {"expanded": expanded, "masked": masked, "clauses": split_request(masked, types), "locale": locale}

    def intent(self, state):
        try:
            proposals = [proposal(self.model, clause) for clause in state["clauses"]]
        except AgentError:
            return {"action": "unavailable", "error": "MODEL"}
        except (ValueError, KeyError, TypeError):
            return {"action": "invalid", "error": "MODEL_SCHEMA"}
        for names in proposals:
            if any(name not in {*TOOLS, "CLARIFY", "UNSUPPORTED"} for name in names):
                return {"action": "unsupported", "error": "UNREGISTERED"}
            if len(names) != 1 and any(name in {"CLARIFY", "UNSUPPORTED"} for name in names):
                return {"action": "invalid", "error": "MODEL_SCHEMA"}
        return {"proposals": proposals}

    def extract(self, state):
        _, values, types = tokenize(state["expanded"])
        return {"identifiers": values, "types": types}

    def select(self, state):
        selected = [contract_intent(clause, self.local_types(state, clause)) for clause in state["clauses"]]
        if (len(selected) == 1 and not selected[0] and ROLE.search(state["request"])
                and state["previous_tool"] in TX_TOOLS
                and list(state["types"].values()) == ["hash"]):
            selected = [[state["previous_tool"]]]
        return {"selected": selected}

    def correct(self, state):
        # One correction pass. No tool call or retry is possible in this node.
        return {"selected": [explicit or suggested for explicit, suggested in zip(
            state["selected"], state["proposals"], strict=True)]}

    @staticmethod
    def local_types(state, clause):
        return {alias: kind for alias, kind in state["types"].items() if re.search(rf"\b{alias}\b", clause)}

    def validate(self, state):
        calls = []
        try:
            for clause, names in zip(state["clauses"], state["selected"], strict=True):
                if names == ["CLARIFY"]:
                    return {"action": "intent"}
                if names == ["UNSUPPORTED"]:
                    return {"action": "unsupported"}
                for name in dict.fromkeys(names):
                    action, bindings = bind_subjects(self.model, name, clause, state["identifiers"],
                                                    self.local_types(state, clause), state["types"])
                    if action != "tools":
                        return {"action": action, "missing": action, "calls": []}
                    for args in bindings:
                        checked = TOOLS[name].schema.model_validate(args).model_dump(exclude_none=True)
                        normalized = {str(value).casefold() for value in state["identifiers"].values()}
                        if any(str(value).casefold() not in normalized for value in checked.values()):
                            return {"action": "invalid", "error": "UNSOURCED_IDENTIFIER"}
                        call = {"tool": name, "arguments": checked}
                        if call not in calls:
                            calls.append(call)
                        if len(calls) > 3:
                            return {"action": "intent", "calls": []}
        except AgentError:
            return {"action": "unavailable", "error": "MODEL"}
        except (ValueError, KeyError, TypeError, ValidationError):
            return {"action": "invalid", "error": "ARGUMENTS"}
        return {"calls": calls} if calls else {"action": "intent"}

    def clarify(self, state):
        pending = state["action"]
        context = state["context"]
        context.clear()
        if pending in {"hash", "token", "address", "block", "identifier"}:
            context.pending = Clarification(state["expanded"][:1000], pending)
        return {"context": context, "previous_tool": None, "missing": pending if context.pending else None}

    def execute(self, state):
        return {"evidence": [self.executor.execute(call["tool"], call["arguments"]) for call in state["calls"]]}

    def verify(self, state):
        context = state["context"]
        context.clear()
        for call, result in zip(state["calls"], state["evidence"], strict=True):
            if (result.tool != call["tool"] or result.entity is None or
                    result.entity.execution_id != result.execution_id or result.entity.chain_id != result.chain_id):
                return {"context": context, "action": "unavailable", "previous_tool": None,
                        "evidence": [], "error": "RESULT_PROVENANCE"}
        successful = [call for call, result in zip(state["calls"],state["evidence"],strict=True)
                      if result.execution_status == "OK"]
        if len(successful) == 1:
            context.previous = successful[0]["arguments"]
        return {"context": context, "previous_tool": successful[0]["tool"] if len(successful) == 1 else None}

    def render(self, state):
        if state["action"] == "tools":
            text, _ = compose(None, state["request"], state["evidence"], state["locale"])
        else:
            text = MESSAGES[state["action"]][int(state["locale"] == "fa")]
        return {"text": text}


def custom(workflow, state):
    def run(name):
        state.update(workflow.step(name, state))
    run("normalize")
    if state["action"] == "tools":
        run("intent")
    if state["action"] == "tools":
        for name in ("extract", "select", "correct", "validate"):
            run(name)
    if state["action"] == "tools":
        run("execute")
        run("verify")
    else:
        run("clarify")
    run("render")
    return state


class ExperimentAgent:
    def __init__(self, workflow, engine):
        self.context = Conversation()
        self.previous_tool = None
        self.workflow = workflow
        self.engine = engine
        self.last_state = None

    def ask(self, question):
        start = perf_counter()
        state = self.engine(self.workflow.initial(question, self.context, self.previous_tool))
        self.context, self.previous_tool = state["context"], state["previous_tool"]
        self.last_state = state
        return Answer(state["text"],state["action"],state["calls"],state["evidence"],
                      duration_ms=(perf_counter() - start) * 1000)
