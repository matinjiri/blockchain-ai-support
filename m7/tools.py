"""Literal arguments, scoped retrieval and the fixed native tool surface."""
import re

from m2_agent.context import LITERAL
from m61.contracts import HASH_TOOLS, TOOL_ARGS, ARG_GUIDE
from m3_rag.binance_corpus import CORPUS

from .privacy import safe_query

DOCS = {"search_ethereum_docs": "ethereum", "search_binance_docs": "binance"}
BLOCK_LIMIT = 2**64 - 1
REJECTED = re.compile(r"rejected-(?:00[1-9]|01[0-9]|020)$")
UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$", re.I)
HASH = re.compile(r"0x[\da-f]{64}$", re.I)
ADDRESS = re.compile(r"0x[\da-f]{40}$", re.I)
SOURCE_MARKER = re.compile(r"\b(S[1-9]\d?)\b", re.I)


def declared_tools():
    descriptions = {**HASH_TOOLS, "get_balance": "Read native ETH balance for a local wallet.",
                    "get_token_balance": "Read ERC-20 holdings for a local holder and token contract.",
                    "get_block": "Read a local block by block height or block hash.",
                    "get_rejected_attempt": "Read the archived local rejection record.",
                    "search_ethereum_docs": "Search pinned Ethereum, EIP and Solidity documentation for public technical explanations.",
                    "search_binance_docs": "Search pinned official Binance public support guidance before explaining exchange policies. Gives no private account access."}
    result = []
    for name, description in descriptions.items():
        fields = TOOL_ARGS.get(name, {"query": ()})
        properties = {key: {"type": ["integer", "string"] if "integer" in kinds else "string",
                            "description": ARG_GUIDE.get(key, "Short search query without identifiers or account details")}
                      for key, kinds in fields.items()}
        result.append({"type": "function", "function": {"name": name, "description": description,
                       "parameters": {"type": "object", "properties": properties,
                                      "required": [key for key in fields if key != "run_id"],
                                      "additionalProperties": False}}})
    return result


class Literals:
    def __init__(self):
        self.values = {}

    def mask(self, text, *, user):
        def replace(match):
            value = match[0]
            matching = next((alias for alias, literal in self.values.items() if literal == value), None)
            if matching:
                return matching
            if value.lstrip("+-").isdecimal() and len(value) <= 20:
                if user:
                    self.values[value] = value
                return value
            if not (HASH.fullmatch(value) or ADDRESS.fullmatch(value) or UUID.fullmatch(value) or REJECTED.fullmatch(value)):
                return value
            if not user:
                return "[earlier observation]"
            prefix = "HASH" if HASH.fullmatch(value) else "ADDRESS" if ADDRESS.fullmatch(value) else "REF"
            alias = prefix + "_" + str(1 + sum(key.startswith(prefix + "_") for key in self.values))
            self.values[alias] = value
            return alias
        return LITERAL.sub(replace, text)

    def bind(self, name, fields):
        if name in DOCS:
            if set(fields) != {"query"} or not isinstance(fields["query"], str):
                raise ValueError("invalid_search_arguments")
            query = " ".join(fields["query"].split())
            if not 3 <= len(query) <= 240 or not safe_query(query) or re.search(r"\b(?:HASH|ADDRESS|REF)_\d+\b", query):
                raise ValueError("unsafe_or_unbounded_query")
            return {"query": query}
        if name not in TOOL_ARGS:
            raise ValueError("unregistered_tool")
        spec = TOOL_ARGS[name]
        if not set(spec) - {"run_id"} <= set(fields) <= set(spec):
            raise ValueError("incorrect_argument_fields")
        bound = {}
        for field, supplied in fields.items():
            if type(supplied) not in {str, int}:
                raise ValueError("invalid_argument_type")
            reference = str(supplied)
            value = self.values.get(reference)
            if value is None:
                value = next((v for v in self.values.values() if v.casefold() == reference.casefold()), None)
            if value is None:
                raise ValueError("identifier_not_provided")
            numeric = value.lstrip("+-").isdecimal()
            if numeric and "integer" in spec[field]:
                value = int(value)
                if not (0 <= value <= BLOCK_LIMIT if field == "block" else 0 < value < 2**53):
                    raise ValueError("number_out_of_range")
            elif not any(kind in spec[field] and pattern.fullmatch(value) for kind, pattern in
                         (("hash", HASH), ("address", ADDRESS), ("run_id", UUID), ("scenario", REJECTED))):
                raise ValueError("identifier_type_mismatch")
            bound[field] = value
        if name == "get_rejected_attempt" and type(bound["identifier"]) is int and "run_id" not in bound:
            raise ValueError("run_id_required")
        if name == "get_token_balance" and bound["address"].casefold() == bound["token_address"].casefold():
            raise ValueError("token_and_holder_must_differ")
        return bound


def source_rows(docs, name, query, deadline, previous):
    scope = DOCS[name]
    rows = docs.search(query, deadline, scope=scope, k=3, prefix="m7")
    found = {}
    for row in rows:
        if (row.get("corpus") == CORPUS) != (scope == "binance"):
            raise ValueError("source_scope_mismatch")
        key = next((key for key, source in previous.items() if source["chunk_id"] == row["chunk_id"]),
                   f"S{len(previous) + len(found) + 1}")
        if key not in previous:
            found[key] = {**row, "scope": scope}
    seen = {row["chunk_id"] for row in rows}
    return found, [{"id": key, "title": row["section_title"], "excerpt": row["text"][:900]}
                   for key, row in {**previous, **found}.items() if row["chunk_id"] in seen]
