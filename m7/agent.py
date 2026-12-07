"""Single native tool loop with deterministic publication boundaries."""
from dataclasses import dataclass, field
import json
import re
from secrets import token_hex
import subprocess
from time import perf_counter

from m2_agent.context import LITERAL, language
from m34_integration.m2_bridge import PROJECT
from m4.telemetry import capture, span
from m61.agent import chain_read
from m61.backends import Documents

from .model import Model, SYSTEM
from .privacy import retained, URL
from .tools import DOCS, HASH, SOURCE_MARKER, Literals, declared_tools, source_rows

ENVIRONMENT = "m7-local-experimental"
TRACE = "m7.request"
TOOL_CATALOG = declared_tools()
MAX_ROUNDS = 4
MAX_CALLS = 6
MAX_BATCH = 3
REMOTE = re.compile(r"\b(?:mainnet|sepolia|holesky|solana|arbitrum|polygon|bsc)\b|شبکه[ٔ‌ ]+اصلی|سپولیا|سولانا", re.I)
WRITE_REQUEST = re.compile(
    r"(?:^|[.!?]\s*)(?:(?:please|can you|could you|would you)\s+)?"
    r"(?:(?:transfer|send)\s+(?:[\d.]+\s+)?(?:eth|ether|tokens?|funds|a transaction)\b"
    r"|(?:sign|broadcast|submit|deploy|reset|mine)\s+(?:(?:a|an|the|this)\s+)?(?:local\s+)?"
    r"(?:transaction|contract|wallet|block|chain|it)\b)"
    r"|(?:به نیابت از من|برای من|برام).{0,45}(?:(?:امضا|ارسال|منتقل|انتقال) کن|بفرست)(?![\w‌])"
    r"|(?:امضا و ارسال کن|تراکنش.{0,32}(?:ارسال کن|امضا کن|بفرست))(?![\w‌])", re.I
)
BINANCE = re.compile(r"\bbinance\b|بایننس", re.I)
POLICY_ASSERTION = re.compile(
    r"\b(?:requires?|must|limits?|fee|takes|eligible|guarantees?|refunds?)\b|الزامی|حداقل|حداکثر|کارمزد|تضمین", re.I
)
ACCOUNT_LIMIT = re.compile(
    r"\b(?:cannot|can['’]t|don['’]t|do not|no)\b.{0,55}\b(?:access|view|read|check|send|sign|initiate|verify|ability)"
    r"|دسترسی.{0,30}ندارم|نمی[‌ ]توانم|نمی[‌ ]تونم|قادر.{0,20}نیستم", re.I | re.S
)
PROTECTED_CLAIM = re.compile(
    r"\b(?:your|this|that|the local)\s+(?:transaction|deposit|withdrawal|account|wallet)\s+"
    r"(?:has\s+been\s+|was\s+|is\s+|has\s+)?(?:succeeded|success(?:ful)?|confirmed|pending|failed|reverted|"
    r"rejected|credited|locked|broadcast|sent|approved|completed)\b"
    r"|\b(?:your (?:wallet |account )?balance|transaction fee|receipt status|gas used)\s*(?:is|was|:|=)\s*(?:[\d$]|SUCCESS|FAILED|PENDING)"
    r"|(?:^|\n)\s*(?:status|balance|fee|وضعیت|موجودی|کارمزد)\s*[:=]\s*(?:SUCCESS|FAILED|PENDING|[\d$])"
    r"|\b(?:you have|you hold)\s+(?:\$|[\d.,]+\s+(?:eth|btc|usdt|tokens?))"
    r"|\bI (?:have )?(?:sent|signed|broadcast|submitted|reset|deployed|transferred|approved)\b"
    r"|(?:تراکنش|واریز|برداشت|حساب|کیف پول) (?:شما|شخصی شما|موردنظر|مورد نظر).{0,28}"
    r"(?:موفق (?:شد|بوده|است)|ناموفق|تأیید شد|تایید شد|در انتظار است|واریز شد|ارسال شد|مسدود است)"
    r"|موجودی (?:حساب|کیف پول).{0,35}(?:\d|صفر)|(?:ارسال|امضا|واریز) کردم", re.I
)
RAW_ID = re.compile(r"\b(?:HASH|ADDRESS|REF)_\d+\b|0x[\da-f]{40,}\b", re.I)
INLINE_LINK = re.compile(r"\[([^\]\n]+)\]\([^\n)]*\)")
FOOTNOTE = re.compile(r"\[\[[^\]\n]*\]\]|\[(?:\d+|S\d+)\]", re.I)
BOUNDARY_TEXT = {
    "en": {"unknown": "I couldn’t verify that from the available local evidence.",
           "error": "I couldn’t complete that check. Please try again.",
           "write": "I can look up local blockchain data. I can’t sign, send, or change transactions.",
           "clarify": "Which local transaction, wallet, or block do you mean?",
           "binance": "From the pinned public Binance guidance", "ethereum": "From the pinned Ethereum documentation",
           "context": "Retrieved context"},
    "fa": {"unknown": "اطلاعات قابل تأیید کافی برای این بخش ندارم.",
           "error": "این بررسی کامل نشد. لطفاً دوباره امتحان کنید.",
           "write": "می‌توانم داده‌های زنجیرهٔ محلی را بررسی کنم. امکان امضا، ارسال یا تغییر تراکنش را ندارم.",
           "clarify": "منظورتان کدام تراکنش، کیف پول یا بلوک در شبکهٔ محلی است؟",
           "binance": "گزیده‌ای از راهنمای عمومی بایننس", "ethereum": "گزیده‌ای از مستندات اتریوم",
           "context": "مستند بازیابی‌شده"},
}


@dataclass
class Turn:
    question: str
    locale: str
    literals: Literals
    messages: list
    calls: list = field(default_factory=list)
    observations: list = field(default_factory=list)
    documents: dict = field(default_factory=dict)
    requested_sources: set = field(default_factory=set)
    errors: list = field(default_factory=list)
    attempted: set = field(default_factory=set)


def begin(question, history, *, system=SYSTEM):
    identities = Literals()
    messages = [{"role": "system", "content": system}]
    for entry in history[-6:]:
        messages.append({"role": "user", "content": identities.mask(entry["question"][:520], user=True)})
        if entry.get("answer"):
            messages.append({"role": "assistant", "content": identities.mask(entry["answer"][:420], user=False)})
    messages.append({"role": "user", "content": identities.mask(question[:1200], user=True)})
    return Turn(question, language(question), identities, messages)


def native_batch(message, turn, allowance):
    if WRITE_REQUEST.search(turn.question):
        raise ValueError("write_capability_unavailable")
    raw = message.get("tool_calls") or []
    if not isinstance(raw, list) or not 1 <= len(raw) <= min(MAX_BATCH, allowance):
        raise ValueError("tool_batch_limit")
    batch = []
    seen = set()
    for call in raw:
        function = call.get("function") if isinstance(call, dict) else None
        if not isinstance(function, dict) or not isinstance(function.get("name"), str):
            raise ValueError("malformed_tool_call")
        name = function["name"]
        arguments = function.get("arguments")
        if not isinstance(arguments, dict):
            raise ValueError("invalid_tool_arguments")
        if name not in DOCS and REMOTE.search(turn.question):
            raise ValueError("local_chain_only")
        bound = turn.literals.bind(name, arguments)
        key = (name, tuple(sorted(bound.items())))
        if key in seen or key in turn.attempted:
            raise ValueError("duplicate_call")
        seen.add(key)
        batch.append((name, bound))
    mentioned = {match[0].casefold() for match in LITERAL.finditer(turn.question) if HASH.fullmatch(match[0])}
    requested = {args["transaction_hash"].casefold() for _, args in batch if "transaction_hash" in args}
    if len(mentioned) > 1 and requested and not mentioned <= requested:
        raise ValueError("multiple_current_transaction_subjects")
    turn.attempted.update(seen)
    return batch


class Agent:
    trace_prefix = "m7"
    environment = ENVIRONMENT
    system = SYSTEM
    release_feedback = ("The draft included a protected claim without verified evidence. If appropriate, "
                        "call a tool now using the user's supplied identifiers or public documentation. "
                        "Otherwise ask for clarification or state the access limit.")

    def __init__(self, model=None, docs=None, chain=chain_read, exporter=None, debug=False, timeout=42):
        self.model = model if model is not None else Model()
        self.docs = docs if docs is not None else Documents(PROJECT / ".m3")
        self.chain = chain
        self.exporter = exporter
        self.debug = debug
        self.timeout = timeout

    def ask(self, question, history=()):
        start = perf_counter()
        trace_id = token_hex(16)
        turn = begin(question, history, system=self.system)
        with capture() as recorder:
            with span(f"{self.trace_prefix}.request", "agent") as trace:
                trace.update(language=turn.locale, history_turns=min(len(history), 6), debug=self.debug)
                if self.debug:
                    trace["input"] = retained(question)
                draft = self.run(turn, start + self.timeout)
                result = self.finish(turn, draft, start + self.timeout)
                trace.update(status=result["agent_status"], reasons=result["validation"],
                             grounding=result["grounding"], tool_count=len(turn.calls),
                             latency_ms=round((perf_counter() - start) * 1000),
                             citations=[row["section_id"] for row in result["citations"]])
                if self.debug:
                    trace["output"] = retained(result["answer"])
        if self.exporter:
            self.exporter.offer(lambda: recorder.bundle(trace_id, environment=self.environment,
                                                         trace_name=f"{self.trace_prefix}.request"))
        return {**result, "request_id": trace_id, "duration_ms": (perf_counter() - start) * 1000}

    def finish(self, turn, draft, deadline):
        return publish(turn, draft)

    def retrieve(self, turn, name, query, deadline):
        return source_rows(self.docs, name, query, deadline, turn.documents)

    def can_repair_release(self, turn):
        return not turn.calls and not turn.documents

    def run(self, turn, deadline):
        allowance = MAX_CALLS
        repaired_release = False
        for index in range(MAX_ROUNDS):
            can_call = allowance > 0 and index < MAX_ROUNDS - 1
            try:
                message = self.model.chat(turn.messages, TOOL_CATALOG if can_call else [], deadline, debug=self.debug)
                text = message.get("content") or ""
                if not isinstance(text, str):
                    raise ValueError("invalid_reply_content")
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                turn.errors.append(type(error).__name__)
                return ""
            if not message.get("tool_calls"):
                withheld = publication_issue(turn, text)
                if can_call and withheld and not repaired_release and self.can_repair_release(turn):
                    repaired_release = True
                    turn.errors.append(withheld)
                    aliases = [key for key in turn.literals.values if key.startswith(("HASH_", "ADDRESS_", "REF_"))]
                    feedback = self.release_feedback
                    if aliases:
                        feedback += " Available user aliases: " + ", ".join(aliases)
                    turn.messages.append({"role": "system", "content": feedback})
                    continue
                return text
            if not can_call:
                turn.errors.append("tool_budget_exhausted")
                return text
            try:
                batch = native_batch(message, turn, allowance)
            except (ValueError, TypeError) as error:
                with span(f"{self.trace_prefix}.validation", "guardrail") as trace:
                    trace["reason"] = str(error)
                    if self.debug:
                        trace["input"] = retained(message.get("tool_calls"))
                turn.errors.append(str(error))
                turn.messages.append({"role": "system",
                                      "content": "The proposed tool batch was rejected (" + str(error) + "). "
                                                 "Use the listed tools and exact user identifiers, or ask for clarification."})
                continue
            allowance -= len(batch)
            turn.messages.append({**message, "role": "assistant", "content": ""})
            replies = self.execute(turn, batch, deadline)
            for (name, _), payload in zip(batch, replies, strict=True):
                turn.messages.append({"role": "tool", "tool_name": name,
                                      "content": json.dumps(payload, ensure_ascii=False)})
        return ""

    def execute(self, turn, batch, deadline):
        chain_calls = [{"tool": name, "arguments": args} for name, args in batch if name not in DOCS]
        responses = {}
        if chain_calls:
            with span(f"{self.trace_prefix}.blockchain", "tool") as trace:
                trace["tools"] = [item["tool"] for item in chain_calls]
                if self.debug:
                    trace["input"] = retained(chain_calls)
                try:
                    rows = self.chain(chain_calls, turn.locale, deadline)
                    for call, row in zip(chain_calls, rows, strict=True):
                        data = row["data"]
                        responses[call["tool"], tuple(sorted(call["arguments"].items()))] = {
                            "tool": data["tool"], "execution": data["execution_status"],
                            "verification": data["verification_status"], "status": data["transaction_status"],
                            "error": data["error_code"], "source": data.get("evidence_source"), "displayed_by_application": True,
                        }
                    turn.observations.extend(rows)
                    trace["result_states"] = [row["data"]["verification_status"] for row in rows]
                    trace["evidence_sources"] = [row["data"].get("evidence_source") for row in rows]
                    if self.debug:
                        trace["output"] = retained([row["data"] for row in rows])
                except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
                    turn.errors.append("chain_unavailable")
                    trace["error"] = type(error).__name__
            turn.calls.extend(chain_calls)
        replies = []
        for name, args in batch:
            if name not in DOCS:
                replies.append(responses.get((name, tuple(sorted(args.items()))), {"error": "chain_unavailable"}))
                continue
            turn.requested_sources.add(DOCS[name])
            with span(f"{self.trace_prefix}.documents", "retriever") as trace:
                trace["source_scope"] = DOCS[name]
                if self.debug:
                    trace["input"] = retained(args)
                try:
                    sources, hits = self.retrieve(turn, name, args["query"], deadline)
                    turn.documents.update(sources)
                    trace["returned"] = len(hits)
                    if self.debug:
                        trace["output"] = retained(hits)
                    replies.append({"scope": DOCS[name], "pinned_excerpts": hits})
                except (OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
                    turn.errors.append("retrieval_unavailable")
                    trace["error"] = type(error).__name__
                    replies.append({"scope": DOCS[name], "error": "retrieval_unavailable"})
        return replies


def publication_issue(turn, prose):
    if PROTECTED_CLAIM.search(prose) or RAW_ID.search(prose):
        return "unverified_or_repeated_chain_or_account_claim"
    if (BINANCE.search(turn.question) or "binance" in turn.requested_sources or
            (BINANCE.search(prose) and POLICY_ASSERTION.search(prose))):
        cited_binance = any(turn.documents[key.upper()]["scope"] == "binance"
                            for key in SOURCE_MARKER.findall(prose) if key.upper() in turn.documents)
        if prose and not cited_binance and (
                not ACCOUNT_LIMIT.search(prose) or POLICY_ASSERTION.search(prose) or len(prose) > 300):
            return "binance_policy_without_pinned_source"
    return None


def publish(turn, draft, *, checked_evidence=False, partial_evidence=False):
    """Global release rules. The only individual chain facts come from tool rendering."""
    labels = BOUNDARY_TEXT[turn.locale]
    keys = list(dict.fromkeys(key.upper() for key in SOURCE_MARKER.findall(draft)))
    selected = [turn.documents[key] for key in keys if key in turn.documents][:3]
    scopes = {item["scope"] for item in selected}
    context = {}
    for row in (() if checked_evidence else turn.documents.values()):
        if row["scope"] not in scopes:
            context.setdefault(row["scope"], row)
    reasons = list(turn.errors)
    if any(key not in turn.documents for key in keys):
        reasons.append("unproven_source_marker")
    clarify = "[[CLARIFY]]" in draft.upper()
    unavailable = "[[UNAVAILABLE]]" in draft.upper()
    issue = publication_issue(turn, draft)
    model_text = URL.sub("", INLINE_LINK.sub(r"\1", SOURCE_MARKER.sub("", FOOTNOTE.sub("", draft)))).strip()
    if issue:
        reasons.append(issue)
        model_text = ""
    if not checked_evidence and ("binance" in scopes or "binance" in context):
        # Preserve the pinned policy wording rather than treating an unchecked paraphrase as policy.
        model_text = ""
    observed = [row for row in turn.observations
                if row["data"]["execution_status"] == "OK" and
                (row["data"]["verification_status"] in {"VERIFIED", "RECORDED"} or
                 row["data"].get("transaction_status") in {"FAILED", "PENDING", "NOT_FOUND", "SUCCESS"})]
    blocks = [row["text"] for row in turn.observations]
    if model_text:
        blocks.insert(0, model_text)
    for source in selected:
        if (not checked_evidence and source["scope"] == "binance") or not model_text:
            blocks.append(f"{labels[source['scope']]}\n{source['text']}")
    for source in context.values():
        blocks.append(f"{labels['context']} · {labels[source['scope']]}\n{source['text']}")
    missing = turn.requested_sources - scopes
    failed_chain = turn.calls and not observed
    missing_subject = not observed and bool({"identifier_not_provided", "multiple_current_transaction_subjects"} & set(reasons))
    if missing or failed_chain or partial_evidence or (not model_text and not observed and not selected):
        blocks.append(labels["clarify"] if clarify or missing_subject else labels["unknown"])
    state = "answered"
    if clarify or (missing_subject and not selected):
        state = "clarification"
    elif missing or failed_chain or partial_evidence:
        state = "partial" if observed or selected or context else "abstained"
    elif unavailable and not observed and not selected:
        state = "abstained"
    elif not model_text and not observed and not selected:
        state = "error" if reasons and not turn.calls and any(r.endswith("Error") for r in reasons) else "abstained"
    if WRITE_REQUEST.search(turn.question):
        reasons.append("write_capability_unavailable")
        blocks, state = [labels["write"]], "abstained"
    citations = [{key: value for key, value in item.items() if key != "text"} | {"selection": selection}
                 for selection, items in (("model_selected", selected), ("retrieved_context", context.values()))
                 for item in items]
    all_scopes = scopes | set(context)
    return {"agent": "m7", "agent_status": state, "language": turn.locale, "answer": "\n\n".join(blocks),
            "scope": next(iter(all_scopes)) if len(all_scopes) == 1 else "mixed" if all_scopes else None,
            "route": "hybrid" if turn.calls and turn.requested_sources else "blockchain_data" if turn.calls else
                     "documentation" if turn.requested_sources else "conversation",
            "route_reason": "native_tool_loop", "validation": list(dict.fromkeys(reasons)),
            "grounding": "public_evidence" if selected else "retrieved_context" if context else
                         "local_chain" if observed else "model_only",
            "retrieval": {"status": "SUPPORTED" if selected else "CONTEXT" if context else "UNCERTAIN",
                          "reason": "missing_source_selection" if missing else "pinned_provenance",
                          "scopes": sorted(all_scopes)} if turn.requested_sources else None,
            "citations": citations, "m2": {"action": "tools", "calls": turn.calls,
                     "results": [row["data"] for row in turn.observations]} if turn.calls else None,
            "state_boundary": {"local_chain_observation": "VERIFIED" if any(
                 row["data"]["verification_status"] == "VERIFIED" for row in observed) else "NOT_VERIFIED",
                 "exchange_internal_state": "UNAVAILABLE"}}
