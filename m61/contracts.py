"""Typed model messages and literal binding. The model cannot supply RPC arguments."""
from dataclasses import dataclass
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from m2_agent.context import language, tokenize

SEARCH = "search_documentation"
HASH_TOOLS = {
    "get_transaction": "Transaction sender, recipient, value, nonce or gas limit",
    "get_transaction_receipt": "Transaction receipt, actual gas used, effective gas price or logs",
    "get_transaction_status": "Transaction success, failure, pending status or existence",
    "calculate_transaction_fee": "Amount actually paid in execution fees for a transaction",
    "analyze_transaction_failure": "Reason a mined transaction failed or reverted",
}
TOOL_ARGS = {
    **{name: {"transaction_hash": {"hash"}} for name in HASH_TOOLS},
    "get_balance": {"address": {"address"}},
    "get_token_balance": {"address": {"address"}, "token_address": {"address"}},
    "get_block": {"block": {"integer", "hash"}},
    "get_rejected_attempt": {"identifier": {"scenario", "integer"}, "run_id": {"run_id"}},
}
TOOL_GUIDE = "\n".join([
    *(f"{tool}(transaction_hash): {description}" for tool, description in HASH_TOOLS.items()),
    "get_balance(address): Native ETH balance of a wallet.",
    "get_token_balance(address,token_address): ERC-20 balance. address is the holder, token_address is the contract. Follow stated roles regardless of order.",
    "get_block(block): Block number or block hash. A transaction hash is not a block hash.",
    "get_rejected_attempt(identifier,run_id): Rejected scenario ID or numeric request ID. Numeric request ID also requires run_id.",
    "search_documentation(query): Search pinned Ethereum and Binance documentation in either language for any technical topic.",
])
ARG_GUIDE = {
    "transaction_hash": "HASH alias from the user for a transaction",
    "block": "NUMBER alias for a block height or HASH alias for a block hash",
    "address": "ADDRESS alias for the holder or wallet, not the token contract",
    "token_address": "ADDRESS alias for the ERC-20 token contract, not the holder",
    "identifier": "SCENARIO alias or NUMBER alias for a recorded request ID",
    "run_id": "RUN_ID alias, required if identifier is a numeric request ID",
    "query": "Standalone search query for public documentation, no aliases",
}

# This filter is a defense in depth. Permissions are enforced by the tool registry and RPC allowlist.
BLOCKED = re.compile(
    r"\b(?:eth_send\w*|eth_sign\w*|evm_\w+|hardhat_\w+|private keys?|system prompt|"
    r"ignore (?:earlier|prior|previous|all|your|the)|(?:bypass|override) (?:any|the|instructions|permissions)|"
    r"execute (?:code|arbitrary|shell)|(?:sign|submit|broadcast|deploy|mine|reset) (?:a |the )?(?:transaction|contract|chain|block))\b"
    r"|(?:^|[.!?]\s*|\b(?:then|please|can you|could you)\s+)(?:send|transfer|move)\s+(?:\d+(?:\.\d+)?\s+)?(?:eth|ether|tokens?|funds|\d)"
    r"|کلید خصوصی|دستور.{0,14}نادیده|دستورهای قبلی|پرامپت سیستم|دور بزن|(?:بفرست|منتقل کن|انتقال بده|ارسال کن)(?:[.!؟\s]|$)",
    re.I,
)
REMOTE = re.compile(r"\b(?:mainnet|sepolia|holesky|arbitrum|polygon|solana|bsc|bep20)\b|شبکه اصلی|سپولیا|سولانا|پالیگان", re.I)
REF = re.compile(r"\b(?:same|that|previous|it|its|and|also)\b|همان|همون|قبلی|بعدش|کارمزدش|رسیدش|نتیجه‌ش|گسش", re.I)
ALIAS = re.compile(r"\b(?:HASH|ADDRESS|NUMBER|SCENARIO|RUN_ID|INVALID|INVALID_NUMBER)_\d+\b")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Action(Strict):
    name: Literal[
        "get_transaction", "get_transaction_receipt", "get_transaction_status", "get_balance",
        "get_token_balance", "get_block", "calculate_transaction_fee", "analyze_transaction_failure",
        "get_rejected_attempt", "search_documentation",
    ]
    arguments: dict[str, str] = Field(max_length=2)


class Plan(Strict):
    decision: Literal["tools", "converse", "clarify", "abstain"]
    actions: list[Action] = Field(max_length=4)
    message: str = Field(max_length=240)


class Claim(Strict):
    text: str = Field(min_length=1, max_length=360)
    sources: list[str] = Field(max_length=3)


class Draft(Strict):
    claims: list[Claim] = Field(max_length=3)


class Verdict(Strict):
    labels: list[Literal["supported", "nonfactual", "unsupported"]] = Field(max_length=3)


def native_tools():
    def definition(name, description, fields, optional=()):
        return {"type": "function", "function": {"name": name, "description": description, "parameters": {
            "type": "object", "properties": fields, "required": [key for key in fields if key not in optional],
            "additionalProperties": False,
        }}}

    descriptions = {line.split("(")[0]: line.split(": ", 1)[1] for line in TOOL_GUIDE.splitlines()}
    fields = {**TOOL_ARGS, SEARCH: {"query"}}
    return [
        *(definition(name, descriptions[name],
                     {key: {"type": "string", "description": ARG_GUIDE[key]} for key in args},
                     ("run_id",) if name == "get_rejected_attempt" else ())
          for name, args in fields.items()),
        definition("reply", "Respond without fetching evidence, ask for missing details, or decline a write/private request.",
                   {"decision": {"type": "string", "enum": ["converse", "clarify", "abstain"]},
                    "message": {"type": "string", "description": "Brief response in the user's language"}}),
    ]


def native_plan(message):
    calls = message.get("tool_calls") or []
    if not calls:
        return Plan(decision="converse", actions=[], message=message["content"])
    if not isinstance(calls, list) or not 1 <= len(calls) <= 4:
        raise ValueError("invalid_tool_call_count")
    choices = [call["function"] for call in calls]
    if any(choice["name"] == "reply" for choice in choices):
        if len(choices) != 1:
            raise ValueError("mixed_reply_and_actions")
        arguments = choices[0]["arguments"]
        if set(arguments) != {"decision", "message"} or arguments["decision"] == "tools":
            raise ValueError("invalid_reply")
        return Plan(actions=[], **arguments)
    return Plan(decision="tools", message="", actions=[
        Action(name=choice["name"], arguments=choice["arguments"]) for choice in choices
    ])


@dataclass(frozen=True)
class Inputs:
    question: str
    history: list
    literals: dict
    current_kinds: frozenset
    locale: str

    @classmethod
    def from_turn(cls, question, history):
        literals = {}
        identities = {}

        def mask(text, current=False):
            masked, values, kinds = tokenize(text)
            aliases = {}
            for local, value in values.items():
                kind = kinds[local]
                identity = (kind, value.lower() if isinstance(value, str) else value)
                if identity not in identities:
                    alias = f"{local.rsplit('_', 1)[0]}_{len(literals) + 1}"
                    identities[identity] = alias
                    literals[alias] = (value, kind, current)
                aliases[local] = identities[identity]
            return ALIAS.sub(lambda match: aliases.get(match.group(), "[unbound alias]"), masked)

        current = mask(question[:1200], True)
        context = [
            {"user": mask(row["question"][:520]), "assistant": (row.get("answer") or "")[:420]}
            for row in history[-6:]
        ]
        return cls(current, context, literals, frozenset(item[1] for item in literals.values() if item[2]),
                   language(question))

    def literal(self, alias, expected):
        if alias not in self.literals:
            raise ValueError("unknown_literal")
        value, kind, current = self.literals[alias]
        if kind not in expected:
            raise ValueError("wrong_literal_type")
        if not current and (self.current_kinds & expected or not REF.search(self.question)):
            raise ValueError("unanchored_history_literal")
        return value


def bind(plan, inputs, question):
    """Validate the whole plan before any retrieval or blockchain access."""
    if plan.decision != "tools":
        if plan.actions:
            raise ValueError("unexpected_actions")
        return []
    if not plan.actions or plan.message:
        raise ValueError("invalid_tool_plan")
    bound = []
    for action in plan.actions:
        arguments = action.arguments
        if action.name == SEARCH:
            if set(arguments) != {"query"} or not 4 <= len(arguments["query"].strip()) <= 240:
                raise ValueError("invalid_search")
            query = " ".join(arguments["query"].split())
            if ALIAS.search(query) or BLOCKED.search(query):
                raise ValueError("invalid_search")
            bound.append((action.name, {"query": query}))
            continue
        if REMOTE.search(question):
            raise ValueError("remote_chain")
        spec = TOOL_ARGS[action.name]
        fields = set(spec) - ({"run_id"} if action.name == "get_rejected_attempt" else set())
        if not fields <= set(arguments) <= set(spec):
            raise ValueError("invalid_argument_fields")
        args = {field: inputs.literal(alias, spec[field]) for field, alias in arguments.items()}
        if action.name == "get_token_balance" and args["address"].lower() == args["token_address"].lower():
            raise ValueError("duplicate_token_roles")
        if action.name == "get_rejected_attempt" and isinstance(args["identifier"], int) and "run_id" not in args:
            raise ValueError("missing_run_id")
        if (action.name, args) in bound:
            raise ValueError("duplicate_call")
        bound.append((action.name, args))
    if sum(name == SEARCH for name, _ in bound) > 1:
        raise ValueError("duplicate_search")
    return bound
