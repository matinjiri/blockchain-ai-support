"""Isolated M2 routing candidate. The deployed m2_agent package is unchanged."""
import json
import re
from collections import Counter
from typing import TypedDict

from m2_agent.errors import AgentError
from m2_agent.hybrid import BOTH, CUES, WALLET_ROLE
from m2_agent.registry import TOOLS
from m2_agent.prompts import ROUTING
from experiments.m2_langgraph.policy import Workflow, contract_intent, custom
from m2_agent.context import tokenize

PROMPT = ROUTING + """
The tools array is either a list of actual operation names, or exactly ["CLARIFY"] or ["UNSUPPORTED"].
Choose an operation if its intent is identifiable, even if an argument is missing.
A single requested operation may apply to multiple explicit targets. Name the operation once; Python binds every target.
Sender mentioned as the payer is not a second request. A nonce is a transaction field; registration wording alone does not request status.
Receipt fields (رسید، گس مصرف‌شده، قیمت مؤثر گس، لاگ) differ from total paid fees (کارمزد پرداختی).
A recorded submission rejection is historical RPC evidence with a scenario or request ID. Failure analysis is a mined transaction's execution cause.
Token holdings require a holder and contract. Native ETH and ERC-20 holdings are independent operations only when both are explicitly requested.
"""

def _schema(choices):
    return {"type":"object","additionalProperties":False,"required":["tools"],"properties":{"tools":choices}}


SCHEMA = {"anyOf":[
    _schema({"type":"array","minItems":1,"maxItems":3,"items":{"enum":list(TOOLS)}}),
    _schema({"type":"array","minItems":1,"maxItems":1,"items":{"enum":["CLARIFY","UNSUPPORTED"]}}),
]}
FEE = re.compile(r"\bfees?\b|\bcharged?\b|\bcost\b.{0,35}\b(?:execut|ran|gas)|gas cost|کارمزد|هزینه.{0,18}اجرا|بابت گس",re.I)
PARTY_ASK = re.compile(r"\bwho\b|\b(?:and|also|plus)\s+(?:(?:the|its)\s+)?(?:sender|recipient)\b|(?:و|همچنین)\s*(?:فرستنده|گیرنده)|چه کسی",re.I)
NONCE = re.compile(r"\bnonce\b|نانس",re.I)
STATUS_HEAD = re.compile(r"\b(?:status|whether|pending|succeeded|included|exists|successful)\b|وضعیت|آیا|موفق بود|معلق|پیدا می",re.I)
TOKEN = re.compile(r"\berc[- ]?20\b|\btoken\b|توکن",re.I)
BALANCE = re.compile(r"bal[ae]?nce|holdings|\bholds?\b|units|how many|موجودی|مانده|دارایی|چقدر|چه مقدار|چند واحد|تعداد",re.I)
HISTORY = re.compile(r"\b(?:rejection|rejected|submission)\b|ارسال|رد.?شده|رد درخواست",re.I)
RECORD = re.compile(r"\b(?:recorded|stored|historical|log(?:ged)?|saved)\b|ثبت.?شده|سوابق|تاریخی|گزارش",re.I)
CONTRACT = re.compile(r"\b(?:token|contract)\s+(ADDRESS_\d+)|(?:قرارداد\s+توکن|توکن|قرارداد)\s*[ِٔ]?\s*(ADDRESS_\d+)",re.I)

HEADS = {
    "get_transaction": r"\b(?:sender|recipient|originat\w*|destination|transaction (?:details|record)|details of tx)\b|فرستنده|گیرنده|نانس|جزئیات|نشانی مقصد|آدرس مبدأ",
    "get_transaction_receipt": r"\b(?:rec(?:ei|ie)pt|effective gas price|gas (?:used|consum\w*))\b|رسید|گس مصرف",
    "get_transaction_status": r"\b(?:status|pending|includ\w*|outcome|succeed\w*|success\w*|whether|exists|made it)\b|وضعیت|نتیجه|معلق|موفق|ثبت شده یا",
    "calculate_transaction_fee": FEE.pattern,
    "analyze_transaction_failure": r"\b(?:why|cause\w*|reason|diagnos\w*)\b.*\b(?:fail\w*|revert\w*|execut\w*)\b|(?:علت|دلیل|چرا).*(?:شکست|ناموفق|خطا|برگشت|اجرا)",
    "get_balance": r"\b(?:bal[ae]?nce|holdings|ether left)\b|(?:موجودی|مانده|دارایی).*(?:اتر|وی|کیف پول|حساب)",
    "get_token_balance": r"\berc[- ]?20\b|توکن",
    "get_block": r"\b(?:block|blok|blcok)\b|بلوک|بلاک",
    "get_rejected_attempt": r"\b(?:recorded|historical|saved|stored|scenario)\b|ثبت.?شده|سوابق|سناریو",
}


class ExecutionUnit(TypedDict):
    tool: str
    arguments: dict[str, str | int]


def token_frame(text, types):
    return bool(TOKEN.search(text) and BALANCE.search(text) and (
        "address" in types.values() or re.search(r"wallet|holder|account|کیف|حساب|مالک",text,re.I)))


def proposal(model, text, context_note=None):
    prompt = PROMPT + ("\nPrior verified operation (context only): " + context_note if context_note else "")
    content = model.chat(prompt,text,schema=SCHEMA,num_predict=88)["content"]
    raw = json.loads(content)
    if not isinstance(raw,dict) or raw.keys()!={"tools"}:
        raise ValueError("Invalid disposition")
    names=raw["tools"]
    if not isinstance(names,list) or not 1<=len(names)<=3 or any(not isinstance(name,str) for name in names):
        raise ValueError("Invalid operations")
    if names in (["CLARIFY"],["UNSUPPORTED"]):
        return names
    if any(name not in TOOLS for name in names) or len(set(names))!=len(names):
        raise ValueError("Conflicting or unauthorized disposition")
    return names


def evidence_for(text, types):
    kinds=set(types.values())
    if "scenario" in kinds and (HISTORY.search(text) or RECORD.search(text)):
        return ["get_rejected_attempt"],"recorded-submission",["scenario identifier","recorded rejection wording"]
    if token_frame(text,types):
        return ["get_token_balance"],"token-holder-contract",["token context","requested holding","wallet/contract role"]
    if "hash" in kinds and NONCE.search(text) and not STATUS_HEAD.search(text):
        return ["get_transaction"],"explicit-nonce-field",["transaction hash","nonce","no separate status predicate"]
    if "hash" in kinds and FEE.search(text):
        hints=["calculate_transaction_fee"]
        if PARTY_ASK.search(text):
            hints.insert(0,"get_transaction")
        return hints,"execution-fee-field",["transaction hash","paid execution cost","explicit additional parties" if len(hints)>1 else "no separately requested party"]
    hints=contract_intent(text,types)
    # Inherited cues can corroborate one proposed action, but cannot add independent
    # operations from incidental terms. Multiple intents need distinct clauses.
    if len(hints)==1:
        name=hints[0]
        compatible = {
            "get_block":{"integer","hash"},"get_transaction":{"hash"},"get_transaction_receipt":{"hash"},
            "get_transaction_status":{"hash"},"calculate_transaction_fee":{"hash"},
            "analyze_transaction_failure":{"hash"},"get_balance":{"address"},
            "get_token_balance":{"address"},"get_rejected_attempt":{"scenario","integer"},
        }
        if re.search(HEADS[name],text,re.I) and (not kinds or kinds.intersection(compatible[name])):
            return hints,"singular-capability",["one applicable capability",f"identifier types: {sorted(kinds)}"]
    return [],"ambiguous",[]


class TargetedWorkflow(Workflow):
    def initial(self, request, context, previous_tool):
        return {**super().initial(request,context,previous_tool), "override_log":[],
                "execution_units":[], "proposal_events":[], "structured_corrections":0}

    def normalize(self,state):
        prepared=super().normalize(state)
        if prepared.get("action","tools")!="tools":
            return prepared
        masked,_,types=tokenize(prepared["expanded"])
        if token_frame(masked,types) and len(prepared["clauses"])>1:
            head,tail=prepared["clauses"]
            independent=any(CUES[name].search(clause) and re.search(r"\bHASH_\d+\b",clause)
                            for clause in (head,tail) for name in
                            ("calculate_transaction_fee","get_transaction_status","analyze_transaction_failure"))
            if not independent:
                prepared["clauses"]=[masked]
        return prepared

    def intent(self,state):
        proposals, events = [], []
        for clause in state["clauses"]:
            correction = bool(state["previous_tool"] and re.match(
                r"^(?:actually|correction|instead|تصحیح|اصلاح|به جاش)", clause.strip(), re.I))
            try:
                names=proposal(self.model,clause,state["previous_tool"] if correction else None)
            except AgentError:
                return {"action":"unavailable","error":"MODEL","proposal_events":events}
            except (ValueError, TypeError, KeyError) as error:
                # An incompatible disposition is a refusal boundary, not a recovery opportunity.
                return {"action":"invalid","error":"MODEL_SCHEMA","proposal_events":[*events,{"error":str(error),"clause":clause}]}
            proposals.append(names)
            events.append({"clause":clause,"proposal":names})
        return {"proposals":proposals,"proposal_events":events}

    def select(self,state):
        selected=[]
        for clause in state["clauses"]:
            typed=self.local_types(state,clause)
            selected.append(evidence_for(clause,typed))
        return {"selected":selected}

    def correct(self,state):
        plans=[]; traces=[]
        for clause,(explicit,rule,evidence),proposed in zip(state["clauses"],state["selected"],state["proposals"],strict=True):
            if explicit and Counter(explicit)!=Counter(proposed):
                plans.append(explicit)
                traces.append({"clause":clause,"original":proposed,"corrected":explicit,"rule":rule,
                               "support":evidence,"reason":"Explicit capability and subject evidence defines a different plan"})
            else:
                plans.append(proposed)
        return {"selected":plans,"override_log":traces}

    @staticmethod
    def token_arguments(clause, typed, values):
        match=CONTRACT.search(clause)
        owner=re.search(WALLET_ROLE,clause,re.I)
        addresses=[alias for alias, kind in typed.items() if kind=="address"]
        token=next((part.upper() for part in match.groups() if part),None) if match else None
        wallet=owner[1] if owner else None
        if len(addresses)==2:
            if token in addresses and wallet is None:
                wallet=next(alias for alias in addresses if alias!=token)
            if wallet in addresses and token is None:
                token=next(alias for alias in addresses if alias!=wallet)
        if token in addresses and wallet in addresses and token!=wallet:
            return TOOLS["get_token_balance"].schema.model_validate(
                dict(address=values[wallet],token_address=values[token])).model_dump()
        return None

    def validate(self,state):
        if len(state["clauses"])==1 and state["selected"]==[["get_token_balance"]]:
            clause=state["clauses"][0]
            arguments=self.token_arguments(clause,self.local_types(state,clause),state["identifiers"])
            if arguments:
                unit: ExecutionUnit={"tool":"get_token_balance","arguments":arguments}
                return {"calls":[unit],"execution_units":[unit]}
        result=super().validate(state)
        return {**result,"execution_units":result.get("calls",[])}


def run(workflow,state):
    return custom(workflow,state)


def expand_semantic_proposals(state, proposals):
    """V2 raw-operation score expands only explicit same-operation fan-out, without intent overrides."""
    counts=Counter()
    clauses=state.get("clauses",[])
    for clause, names in zip(clauses,proposals):
        hashes=len(set(re.findall(r"\bHASH_\d+\b",clause)))

        for name in names:
            count=hashes if (name in {"get_transaction_status","get_transaction","get_transaction_receipt",
                         "calculate_transaction_fee","analyze_transaction_failure"}
                         and 1<hashes<=3 and BOTH.search(clause)) else 1
            counts[name]+=count
    return counts

