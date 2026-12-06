"""Resolve literal subjects before asking the model to choose how to respond."""
from dataclasses import dataclass
import re

from m2_agent.context import tokenize
from m61.contracts import ALIAS, REF, TOOL_ARGS

# Explicit request boundaries. Conjunctions inside a single noun phrase remain intact.
BREAK = re.compile(
    r"[;؛\n]+|[?؟]\s+(?=\S)|\s+(?:and(?: then)?|also|then|with)\s+"
    r"(?=(?:please |could you )?(?:explain|show|check|tell|describe|define|give|what|why|how|whether)\b)"
    r"|\s+(?:و|بعدش|همچنین|و بعد)\s+(?=(?:لطفاً )?(?:توضیح|بگو|چک|بررسی|نشون|نشان|چطور|چرا|چه|آیا))", re.I
)
REFERENCE = re.compile(r"\b(?:this|the same|the other|former|latter|that one|it|its|those|these)\b|این|همین|همون|همان|اون|آن|قبلی|رسیدش|کارمزدش|هزینه‌ش|گسش|موجودیش|تراکنشش", re.I)
NONNEAREST = re.compile(r"\b(?:first|earlier|older|former|other|both)\b|اولی|اولین|قدیمی|هردو|هر دو|دیگری", re.I)
TRANSACTION = re.compile(r"\b(?:tx|transaction)\b|تراکنش", re.I)
BLOCK = re.compile(r"\bblock\b|بلاک|بلوک", re.I)
WALLET = re.compile(r"\b(?:wallet|address|holder)\b|کیف[‌ ]?پول|آدرس|دارنده", re.I)
TOKEN = re.compile(r"\b(?:token contract|erc.?20 contract)\b|قرارداد(?:ِ)?(?: توکن)?|آدرس توکن", re.I)
PRIVATE = re.compile(
    r"\b(?:my (?:private |personal )?(?:exchange |binance )?account|credited .{0,45}my (?:private |personal )?account)\b"
    r"|حساب(?:ِ)? (?:شخصی|خصوصی|صرافی|بایننس)|حسابم.{0,22}(?:بایننس|صرافی)", re.I
)
DOC_CUE = re.compile(
    r"\b(?:explain|define|in general|according to|documentation|what (?:is|are|does|can|happens|.{1,30} will)|"
    r"(?:where|when|how) (?:does|do|can))\b"
    r"|(?:توضیح|تعریف|به طور کلی|طبق مستندات|چه نقشی|یعنی چی|چیه|چطور کار|چه می[‌ ]شو)", re.I
)
REFERENCED_ENTITY = re.compile(
    r"\b(?:this|that|same|my|local)\s+(?:local\s+)?(?:transaction|block|wallet|address)\b"
    r"|(?:همون|همان|این|آن)\s+(?:تراکنش|بلاک|بلوک|کیف پول|آدرس)", re.I
)
# Capability fields, shared across phrasing. These cues only choose a read operation for an anchored entity.
READ_FIELDS = {
    "calculate_transaction_fee": re.compile(r"\b(?:fees?|cost|paid|charged)\b|کارمزد|هزینه(?:ٔ|‌)?", re.I),
    "get_transaction_receipt": re.compile(
        r"\b(?:receipt|logs?|gas (?:did|spent|used|actually|consumed)|(?:actually |really )used|effective gas price)\b|رسید|گس مصرف|گسش", re.I),
    "analyze_transaction_failure": re.compile(
        r"\b(?:why|reason|cause|knocked|revert reason|failed because)\b|چرا|علت|دلیل", re.I),
    "get_transaction_status": re.compile(
        r"\b(?:status|confirmed|confirmation|finished|landed|waiting|pending|succeeded|successful|failed|exist|found|locate|find|go through|went through|mined)\b"
        r"|وضعیت|نتیجه|موفق|ناموفق|نهایی|پیدا|معلق|انجام شد|انجام شده", re.I),
    "get_transaction": re.compile(r"\b(?:sender|recipient|nonce|details|transferred|gas limit)\b|فرستنده|گیرنده|نانس|جزئیات|حد گس", re.I),
}
BALANCE = re.compile(r"\b(?:balance|holdings|hold)\b|موجودی|مانده|دارایی", re.I)


@dataclass(frozen=True)
class Literal:
    value: str | int
    kind: str
    role: str | None


def masked(text):
    value, literals, kinds = tokenize(text)
    # Only aliases created by tokenization are usable. Spoofed aliases are never shown as input slots.
    original_aliases = set(ALIAS.findall(text))
    value = ALIAS.sub(lambda match: "[invalid]" if match.group() in original_aliases else match.group(), value)
    refs = {}
    for alias, literal in literals.items():
        if alias in original_aliases:
            continue
        kind = kinds[alias]
        prefix = value[:value.index(alias)][-72:]
        suffix = value[value.index(alias) + len(alias):][:44].split(",")[0].split("،")[0]
        markers = (
            (TRANSACTION, "transaction"), (BLOCK, "block"), (WALLET, "wallet"), (TOKEN, "token")
        )
        left = [(match.end(), role) for pattern, role in markers for match in pattern.finditer(prefix)]
        # Immediate postfix labels are common in both languages, especially after an explicit colon.
        right = [(match.start(), role) for pattern, role in markers for match in pattern.finditer(suffix)]
        role = max(left)[1] if left else min(right)[1] if right else None
        refs[alias] = Literal(literal, kind, role)
    return value, refs


def split(question):
    parts = []
    for raw in BREAK.split(question):
        part = raw.strip(" ,،")
        if not part:
            continue
        value, refs = masked(part)
        if parts and refs and not ALIAS.sub("", value).strip(" .!?؟,،:"):
            parts[-1] += " " + part
        else:
            parts.append(part)
    return parts


def unique(items):
    return list({str(item.value).casefold(): item for item in items}.values())


def compatible(item, field, tool):
    if item.kind not in TOOL_ARGS[tool][field]:
        return False
    if field == "transaction_hash":
        return item.role != "block"
    if field == "block":
        return item.role == "block" or (item.kind == "hash" and item.role is None)
    if field in {"address", "token_address"}:
        return item.role in ({"wallet", None} if field == "address" else {"token", None})
    return True


def tool_hint(text, current, recent, prior_clause):
    is_reference = REF.search(text) or REFERENCE.search(text)
    available = list(current.values())
    if not available and is_reference:
        available = list(prior_clause.values()) or next((list(row.values()) for row in recent if row), [])
    kinds = {item.kind for item in available}
    roles = {item.role for item in available}
    if "scenario" in kinds:
        return "get_rejected_attempt"
    if BALANCE.search(text) and ("address" in kinds or is_reference or
                                 (WALLET.search(text) and not DOC_CUE.search(text))):
        return "get_token_balance" if TOKEN.search(text) or "token" in roles else "get_balance"
    if BLOCK.search(text) and (
        "block" in roles or kinds & {"integer", "hash"} or (is_reference and not TRANSACTION.search(text))
    ) and not ("transaction" in roles and not current):
        return "get_block"
    if is_reference and "block" in roles and kinds & {"integer", "hash"} and not TRANSACTION.search(text):
        for name in ("calculate_transaction_fee", "get_transaction_receipt", "analyze_transaction_failure",
                     "get_transaction"):
            if READ_FIELDS[name].search(text):
                return name
        return "get_block"
    if ("hash" in kinds or "invalid_ethereum_identifier" in kinds or TRANSACTION.search(text)) and (
        available or is_reference or re.search(r"\bmy\b|تراکنشم", text, re.I)
    ):
        if DOC_CUE.search(text) and not current and not is_reference:
            return None
        return next((name for name, pattern in READ_FIELDS.items() if pattern.search(text)), "get_transaction")
    return None


def arguments(tool, text, current, recent, prior_clause):
    """Bind unique named fields to the closest compatible user mention."""
    fields = TOOL_ARGS[tool]
    bound = {}
    for field in fields:
        chosen = unique(item for item in current.values() if compatible(item, field, tool))
        if not chosen and not current and (REF.search(text) or REFERENCE.search(text)):
            if not NONNEAREST.search(text):
                nearest = next((group for group in (prior_clause, *recent) if any(
                    item.kind in {"hash", "address", "scenario", "invalid_ethereum_identifier"} or item.role == "block"
                    for item in group.values()
                )), {})
                chosen = unique(item for item in nearest.values() if compatible(item, field, tool))
        if len(chosen) != 1:
            if tool == "get_rejected_attempt" and field == "run_id" and not chosen and isinstance(bound.get("identifier"), str):
                continue
            raise ValueError("ambiguous_or_missing_subject")
        bound[field] = chosen[0].value
    if tool == "get_token_balance" and str(bound["address"]).lower() == str(bound["token_address"]).lower():
        raise ValueError("ambiguous_or_missing_subject")
    return bound
