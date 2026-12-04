"""Bilingual capability cues for explicit requests and semantic proposal validation."""
import re

from .routing import FIELD_KINDS, MISSING, bind
from .context import tokenize
from .registry import TOOLS
from .prompts import ROUTING, ROUTER_SCHEMA
from .errors import AgentError
import json
from pydantic import ValidationError

CUES = {
    "get_rejected_attempt": r"rejected|rejection|submission error|logged (?:attempt|submission)|ارسال.*(?:رد|ثبت)|رد.*(?:ارسال|درخواست)|خطای ارسال",
    "analyze_transaction_failure": r"\bwhy\b|\bcause(?:d|s)?\b|\bdiagnos\w*\b|what (?:went wrong|led)|reason (?:behind|for)|دلیل|علت|چرا|چه مشکلی|چه چیزی باعث|به چه دلیل",
    "calculate_transaction_fee": r"\bfee\w*\b|\bcharg(?:e|ed)\b|gas cost|paid in gas|cost .*execut|کارمزد|هزینه|بابت گس",
    "get_transaction_receipt": r"\brece?ie?pt\w*\b|\breceipt\w*\b|gas (?:used|burned|consumed|utilized)|units of gas|effective gas price|how much gas|رسید|گس.*مصرف|مصرف.*گس|تعداد لاگ",
    "get_transaction_status": r"\bstatus\b|\boutcome\b|\bexist\w*\b|\bmined\b|\bsucceed\w*\b|\bsuccess\w*\b|\bfinaliz\w*\b|\bpending\b|\bwaiting\b|\bincluded\b|made it|chain aware|happening|وضعیت|نتیجه|موفق بود|اصلاً.*پیدا|معلق|ثبت شده|تهش|پیدا می",
    "get_transaction": r"\b(?:transaction|transfer|tx) (?:record|details|data)\b|basic tx|\b(?:sender|recipient|nonce)\b|sent the funds|receiving end|where .*went|transfer amount|details of tx|جزئیات.*تراکنش|ریز تراکنش|اطلاعات (?:اصلی|انتقال|تراکنش)|فرستنده|گیرنده|به کدوم حساب|نانس",
    "get_token_balance": r"\berc[- ]?20\b|token (?:holdings|balance|contract)|\bhow many tokens\b|\bcount units of token\b|\btoken ADDRESS_|دارایی توکن|موجودی.*توکن|مانده توکن|تعداد توکن|از توکن",
    "get_balance": r"\bbal[ae]?nce\b|\bbalance\b|\bwealthy\b|sitting in|remaining ether|ether left|\b(?:ETH|ether) (?:left|balance|holdings)\b|(?:موجودی|مانده|دارایی).*(?:اتر|اتریوم|حساب|کیف)|چقدر.*(?:اتر|اتریوم)|(?:اتر|اتریوم).*چقدر",
    "get_block": r"\b(?:block|blok|blcok)\s+(?:NUMBER_|HASH_|at|identified|height|record|details)|\bblock record\b|\bblock hash\b|\bblock\b (?:information|details)|(?:بلوک|بلاک)",
}
CUES = {name: re.compile(pattern, re.I) for name, pattern in CUES.items()}
BOTH = re.compile(r"\b(?:both|each|all|two|compare)\b|هر\s*دو|هر دو|هر یک|مقایسه", re.I)
ORDINAL = re.compile(r"\b(?:first|second|third|last)\b|اول|دوم|سوم|آخر", re.I)
SPLIT = re.compile(r"\s+(?:and(?:\s+then)?|و|سپس|also)\s+|[;؛]", re.I)
NO_INTENT = re.compile(r"^(?:here (?:goes|you go)[:\s]*|this (?:one|here)[:\s]*|این رو داشته باش[:\s]*|این(?:و)?[:\s]*)?(?:[A-Z_]+\d+[.?!؟\s]*)$", re.I)
WALLET_ROLE = r"(?:wallet|holder|owner|account|کیف\s*پول|مالک|حساب)\s*(?:address\s*)?[:=]?\s*(ADDRESS_\d+)"
TOKEN_ROLE = r"(?:contract|token|قرارداد(?:\s+توکن)?|توکن)\s*[:=]?\s*(ADDRESS_\d+)"


def explicit_intents(text, kinds):
    names = {name for name, pattern in CUES.items() if pattern.search(text)}
    if "get_rejected_attempt" in names or "scenario" in kinds.values():
        return ["get_rejected_attempt"]
    if "get_token_balance" in names:
        names.discard("get_balance")
    if "get_block" in names and "get_transaction" in names:
        names.discard("get_transaction")
    if "get_block" in names and not re.search(r"\b(?:transaction|tx)\s+HASH_|تراکنش\s+HASH_", text, re.I):
        names.discard("get_transaction_status")
        names.discard("get_transaction_receipt")
    if "analyze_transaction_failure" in names and not re.search(r"\bfail|\brevert|\bexecut|ناموفق|شکست|خطا|برگشت",text,re.I):
        names.discard("analyze_transaction_failure")
    if "get_transaction_status" in names:
        if not re.search(r"\b(?:gas|price|fetch|show)\b|گس|قیمت|رسید.*(?:بیار|نشون)", text, re.I):
            names.discard("get_transaction_receipt")
        if "analyze_transaction_failure" in names and not re.search(r"\bstatus\b|وضعیت",text,re.I):
            names.discard("get_transaction_status")
    if "calculate_transaction_fee" in names and not re.search(r"\breceipt\b|(?:gas (?:used|burned|consumed)|effective gas price)|رسید|گس.*مصرف",text,re.I):
        names.discard("get_transaction_receipt")
    return [name for name in TOOLS if name in names]


def proposal(model, text):
    raw = json.loads(model.chat(ROUTING, text, schema=ROUTER_SCHEMA, num_predict=72)["content"])
    names = raw.get("tools")
    if set(raw) != {"tools"} or not isinstance(names,list) or not 1 <= len(names) <= 3:
        raise ValueError("Invalid tool plan")
    if any(not isinstance(name,str) for name in names):
        raise ValueError("Invalid tool name")
    return names


def route_hybrid(model, text):
    masked, values, kinds = tokenize(text)
    if {"invalid_ethereum_identifier","invalid_number"} & set(kinds.values()) or len(values)>8:
        return "invalid", []
    if NO_INTENT.fullmatch(masked.strip()):
        return "intent", []
    try:
        # Explicit clauses with their own action can be validated separately. Otherwise
        # keep the entire semantic request together, including a shared entity list.
        original = explicit_intents(masked, kinds)
        split = SPLIT.split(masked, maxsplit=1)
        if len(split)==2 and all(explicit_intents(piece, {}) for piece in split) and (
            len(original)>1 or any(token in split[0] for token in kinds) and any(token in split[1] for token in kinds)
        ) and not ORDINAL.search(masked):
            pieces = split
        else:
            pieces = [masked]
        calls=[]
        for piece in pieces:
            candidates = {alias: kind for alias,kind in kinds.items() if re.search(rf"\b{alias}\b",piece)}
            candidates_by_intent = explicit_intents(piece, candidates)
            proposed = proposal(model, piece)
            if any(name not in {*TOOLS, "CLARIFY", "UNSUPPORTED"} for name in proposed):
                return "unsupported", []
            if any(name in {"CLARIFY", "UNSUPPORTED"} for name in proposed) and len(proposed) != 1:
                return "invalid", []
            names = candidates_by_intent or proposed
            if names==["CLARIFY"]:
                return "intent", []
            if names==["UNSUPPORTED"] or any(name not in TOOLS for name in names):
                return "unsupported", []
            for name in dict.fromkeys(names):
                action, planned = bind_subjects(model,name,piece,values,candidates,kinds)
                if action!="tools":
                    return action, []
                for args in planned:
                    call=dict(tool=name,arguments=args)
                    if call not in calls: calls.append(call)
                    if len(calls)>3:
                        return "intent", []
        return "tools", calls
    except AgentError:
        return "unavailable", []
    except (KeyError,ValueError,TypeError,ValidationError):
        return "invalid", []


def bind_subjects(model, name, text, values, local, whole):
    spec=TOOLS[name].schema
    fields=list(spec.model_fields)
    first=fields[0]
    # Allow a shared identifier across adjacent explicit operations only when unique.
    if not any(kind in FIELD_KINDS[first] for kind in local.values()):
        compatible={a:k for a,k in whole.items() if k in FIELD_KINDS[first]}
        if len(compatible)==1:
            local={**local,**compatible}
    if name=="get_token_balance":
        addresses=[a for a,k in local.items() if k=="address"]
        w=re.search(WALLET_ROLE,text,re.I)
        t=re.search(TOKEN_ROLE,text,re.I)
        wallet=w[1] if w and w[1] in addresses else None
        token=t[1] if t and t[1] in addresses else None
        if len(addresses)==1:
            return ("address" if token else "token"), []
        if len(addresses)==2 and (wallet or token):
            wallet=wallet or next(a for a in addresses if a!=token)
            token=token or next(a for a in addresses if a!=wallet)
            if wallet!=token:
                args=spec.model_validate(dict(address=values[wallet],token_address=values[token]))
                return "tools", [args.model_dump()]
    if len(fields)==1:
        options=[a for a,k in local.items() if k in FIELD_KINDS[first]]
        if len(options)>1:
            if ordinal:=ORDINAL.search(text):
                marker=ordinal[0].lower()
                index={"first":0,"second":1,"third":2,"last":-1,"اول":0,"دوم":1,"سوم":2,"آخر":-1}[marker]
                if index>=len(options):
                    return "intent", []
                options=[options[index]]
            elif not BOTH.search(text):
                return "intent", []
            if len(options)>3:
                return "intent", []
            return "tools", [spec.model_validate({first:values[a]}).model_dump() for a in options]
    action,args=bind(model,name,text,values,local)
    return action,[args] if action=="tools" else []

