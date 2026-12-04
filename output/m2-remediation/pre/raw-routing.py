import json
import re
from itertools import product

from pydantic import ValidationError

from .context import tokenize
from .errors import AgentError
from .prompts import EXTRACTION, ROUTER_SCHEMA, ROUTING
from .registry import TOOLS

FIELD_KINDS = {
    "transaction_hash": {"hash"}, "address": {"address"}, "token_address": {"address"},
    "block": {"hash", "integer"}, "identifier": {"scenario", "integer"}, "run_id": {"run_id"},
}
MISSING = {"transaction_hash": "hash", "address": "address", "token_address": "token",
           "block": "block", "identifier": "identifier", "run_id": "identifier"}
CONJUNCTION = re.compile(r"\s+(?:and|و)\s+", re.I)


def route_plan(model, text):
    masked, values, kinds = tokenize(text)
    if {"invalid_ethereum_identifier", "invalid_number"}.intersection(kinds.values()) or len(values) > 8:
        return "invalid", []
    if re.fullmatch(r"[A-Z_]+\d+[.?!؟\s]*", masked.strip()):
        return "intent", []

    pieces = CONJUNCTION.split(masked, maxsplit=1)
    # Separate clauses only when each contains its own literal and an intent.
    if len(pieces) == 2 and all(
        any(alias in piece for alias in values)
        and len(piece.split()) > 1 for piece in pieces
    ):
        requests = pieces
    else:
        requests = [masked]

    calls = []
    try:
        for question in requests:
            selected = json.loads(model.chat(
                ROUTING, question, schema=ROUTER_SCHEMA, num_predict=72,
            )["content"])
            names = selected["tools"]
            if (set(selected) != {"tools"} or not isinstance(names, list) or not 1 <= len(names) <= 3
                    or any(not isinstance(name, str) for name in names)):
                return "invalid", []
            if names == ["CLARIFY"]:
                return "intent", []
            if names == ["UNSUPPORTED"]:
                return "unsupported", []
            if any(name not in TOOLS for name in names):
                return "unsupported", []
            for name in dict.fromkeys(names):
                candidates = {alias: kind for alias, kind in kinds.items()
                              if re.search(rf"\b{alias}\b", question)}
                action, args = bind(model, name, question, values, candidates)
                if action != "tools":
                    return action, []
                call = {"tool": name, "arguments": args}
                if call not in calls:
                    calls.append(call)
                if len(calls) > 3:
                    return "intent", []
        return "tools", calls
    except AgentError:
        return "unavailable", []
    except (ValueError, ValidationError, KeyError, TypeError):
        return "invalid", []


def bind(model, name, question, values, candidates):
    fields = TOOLS[name].schema.model_fields
    choices = {}
    for field in fields:
        matches = [alias for alias, kind in candidates.items() if kind in FIELD_KINDS[field]]
        if not matches and fields[field].is_required():
            return MISSING[field], {}
        choices[field] = matches or [None]
    if name == "get_rejected_attempt" and choices["run_id"] == [None]:
        if all(candidates[alias] == "integer" for alias in choices["identifier"]):
            return "identifier", {}
    if name == "get_token_balance" and len(choices["address"]) == 1:
        return "token", {}
    combinations = [dict(zip(choices, selection)) for selection in product(*choices.values())
                    if len(set(filter(None, selection))) == len(list(filter(None, selection)))]
    if not combinations:
        return "intent", {}
    if len(combinations) == 1:
        aliases = combinations[0]
    else:
        schema = {"type": "object", "additionalProperties": False, "required": list(choices),
                  "properties": {field: {"enum": options + ([None] if None not in options else [])}
                                 for field, options in choices.items()}}
        payload = f"Tool: {name}\nFields: {', '.join(choices)}\nQuestion: {question}"
        aliases = json.loads(model.chat(EXTRACTION, payload, schema=schema, num_predict=100)["content"])
        if aliases not in combinations:
            return "intent", {}
    arguments = {key: values[alias] for key, alias in aliases.items() if alias is not None}
    args = TOOLS[name].schema.model_validate(arguments)
    if name == "get_rejected_attempt" and isinstance(args.identifier, int) and args.run_id is None:
        return "identifier", {}
    return "tools", args.model_dump(exclude_none=True)

