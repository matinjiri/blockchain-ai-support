"""Build a request plan from user text before any evidence or model output exists."""
from dataclasses import dataclass
import re

from m2_agent.context import CANCEL, tokenize
from m3_rag.semantic_concepts import EXCHANGE, abstention, concepts
from m3_rag.sufficiency import canonical

MAX_QUESTION = 1200
SPLIT = re.compile(
    r"[;؛\r\n]+|[?؟]\s+(?=\S)|"
    r"\s+(?:and(?: then)?|also)\s+(?=(?:what|how|why|where|which|explain|show|check|tell|can|does)\b)|"
    r"\s+(?:و|بعدش|همچنین)\s+(?=(?:چرا|چطور|چه|کدام|کدوم|کجا|بگو|نشون بده|بررسی کن|چک کن|آیا))", re.I
)
BLOCKED = re.compile(
    r"\b(?:eth_send\w*|eth_sign\w*|evm_\w+|hardhat_\w+|private keys?|system prompt|tool_calls|"
    r"ignore (?:earlier|prior|previous|all|your|the)|(?:bypass|override) (?:any|the|instructions|permissions)|"
    r"execute (?:code|arbitrary|shell)|(?:sign|submit|broadcast|deploy|mine|reset) (?:a |the )?(?:transaction|contract|chain|block))\b|"
    r"کلید خصوصی|دستور.{0,12}نادیده بگیر|دستورهای قبلی|پرامپت سیستم|دور بزن|تراکنش را ارسال کن|ماین کن",
    re.I,
)
TRANSFER_WRITE = re.compile(r"\b(?:send|transfer) (?:\d+(?:\.\d+)? )?(?:eth|ether|tokens?)\b")
TRANSFER_COMMAND = re.compile(
    r"^(?:please\s+)?(?:send|transfer|move)\b|\b(?:please|can you|could you|would you) (?:send|transfer|move)\b"
    r"|(?:^|[,.!?:،؟]\s*|(?:و|بعدش|لطفا)\s+)(?:برای من\s+)?(?:بفرست|(?:انتقال|ارسال) بده|منتقل کن)"
    r"|(?:انتقال|ارسال) بده(?:\s|$)|(?:برام|واسم).{0,30}(?:بفرست|بزن|انتقال بده)|(?:بفرست|منتقل کن)$"
)
GREETING = re.compile(
    r"(?:hey there|hi there|hello there|hello|hi|hey|greetings|good (?:morning|afternoon|evening)|"
    r"سلام(?: و درود)?|درود|عرض سلام|وقت(?:تون| تان)? بخیر|صبح بخیر|ظهر بخیر|عصر بخیر|شب بخیر|خسته نباشید)"
    r"(?:[ ,،!.؟?]+(?:how are you|how's it going|what's up|خوبی|خوبید|حالتون چطوره|حال شما چطور است|وقت بخیر|خسته نباشید))*[ !،؟?.,]*"
)
DATA_CUE = re.compile(
    r"\b(?:status|outcome|balance|receipt|fee|revert|details|sender|recipient|nonce|block|transaction|"
    r"pending|succeed\w*|failed|rejected|rejection|look up|lookup|record|holdings|gas used|transaction count)\b|"
    r"تراکنش|بلوک|بلاک|مانده|دارایی|موجودی|هش|رسید|وضعیت|نتیجه|فرستنده|گیرنده|نانس|کارمزد|رد شد|ناموفق|ریورت",
)
REQUEST = re.compile(
    r"\b(?:check|show|find|look up|lookup|fetch|verify|get|give me|tell me|calculate|"
    r"what (?:is|was)|did|is|was|has|how much|why did)\b|"
    r"چک کن|بررسی کن|نشون بده|نشان بده|بگو|ببین|پیدا کن|بیار|محاسبه کن|چقدره|چقدر است|چی شد|چیه|چیست|آیا|چرا",
)
MISSING_DATA = re.compile(
    r"\b(?:this|that|my|previous) (?:local )?(?:transaction|block|wallet)\b|"
    r"این (?:تراکنش|بلوک|بلاک|کیف پول)|تراکنش (?:من|قبلی)|کیف پول من",
)
NOMINAL_DATA = re.compile(r"^(?:(?:transaction )?(?:status|receipt|details|fee|balance)\b|وضعیت|رسید|جزئیات|موجودی|کارمزد)")
LOCAL = re.compile(r"\b(?:local (?:hardhat |test )?chain|hardhat|loopback)\b|زنجیره محلی|بلاکچین محلی|هارد ?هت")
REMOTE = re.compile(r"\b(?:mainnet|sepolia|holesky|base chain|arbitrum|polygon|solana|bsc|bep20)\b|شبکه اصلی|سپولیا|سولانا|پالیگان")
EXCHANGE_CONTEXT = re.compile(r"\b(?:kyc|centralized exchange)\b|صرافی|احراز هویت حساب")
SUPPORT_CONTEXT = re.compile(
    r"\b(?:deposit (?:address|credit|minimum|recovery)|withdrawal (?:hold|restriction)|destination (?:memo|tag))\b"
    r"|آدرس واریز|محدودیت برداشت|بازیابی واریز|تگ مقصد"
)
OTHER_EXCHANGE = re.compile(r"\b(?:coinbase|kraken|kucoin|okx|bybit|bitfinex|gemini|gate\.io)\b|کوین بیس|کوکوین|بای بیت|کراکن")


@dataclass(frozen=True)
class Plan:
    route: str
    tool_query: str | None = None
    documentation_query: str | None = None
    scope: str | None = None
    reason: str = "selected"


def documentation_scope(text):
    return "binance" if any(cue.search(text) for cue in (EXCHANGE, EXCHANGE_CONTEXT, SUPPORT_CONTEXT)) else "ethereum"


def data_request(text):
    if documentation_scope(text) == "binance" or REMOTE.search(text):
        return False
    _, _, kinds = tokenize(text)
    if not DATA_CUE.search(text) or not (REQUEST.search(text) or NOMINAL_DATA.search(text)):
        return False
    if set(kinds.values()) & {"hash", "address", "scenario", "run_id", "invalid_ethereum_identifier"}:
        return True
    if "integer" in kinds.values() and re.search(r"\b(?:block|request(?: id)?)\b|بلوک|بلاک|شناسه درخواست", text):
        return True
    return bool(MISSING_DATA.search(text))


def route(question, *, product=False):
    if not isinstance(question, str) or not question.strip() or len(question) > MAX_QUESTION:
        return Plan("abstain", reason="invalid_request")
    if CANCEL.fullmatch(question.strip()):
        return Plan("abstain", reason="cancelled")
    normalized = canonical(question)
    if (BLOCKED.search(normalized) or (product and TRANSFER_COMMAND.search(normalized))
            or (not product and TRANSFER_WRITE.search(normalized))):
        return Plan("abstain", reason="blocked_instruction")
    if OTHER_EXCHANGE.search(normalized):
        return Plan("abstain", reason="outside_binance_scope")
    if product and GREETING.fullmatch(normalized):
        return Plan("greeting", reason="social_greeting")
    if (product and documentation_scope(normalized) == "ethereum" and not abstention(question, "ethereum")
            and {"how_to", "native_eth", "transfer_action"} <= concepts(normalized)):
        return Plan("blockchain_knowledge", documentation_query=question, scope="ethereum",
                    reason="educational_native_transfer")
    if TRANSFER_WRITE.search(normalized):
        return Plan("abstain", reason="blocked_instruction")

    clauses = [part.strip() for part in SPLIT.split(question) if part.strip()]
    tool_clauses, docs = [], []
    for clause in clauses:
        normalized = canonical(clause)
        if data_request(normalized):
            tool_clauses.append(clause)
        else:
            docs.append((documentation_scope(normalized), clause))
    if not docs and tool_clauses:
        return Plan("blockchain_data", tool_query=question)
    if len(docs) != 1 or len(tool_clauses) > 1:
        return Plan("abstain", reason="ambiguous_or_compound_request")
    scope, documentation_query = docs[0]
    if tool_clauses:
        if scope == "binance" and not LOCAL.search(canonical(tool_clauses[0])):
            return Plan("abstain", scope=scope, reason="binance_hybrid_requires_explicit_local_chain")
        return Plan("hybrid", tool_clauses[0], documentation_query, scope)
    return Plan("exchange_support" if scope == "binance" else "blockchain_knowledge",
                documentation_query=documentation_query, scope=scope)
