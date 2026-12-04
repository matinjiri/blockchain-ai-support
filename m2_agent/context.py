from dataclasses import dataclass, field
import re

FOLLOW_UP = re.compile(r"\b(?:same|that|previous)\b|همان|همون|قبلی", re.I)
CANCEL = re.compile(r"^(?:cancel|never mind|forget it|لغو|بی خیال|بی‌خیال)[.!؟\s]*$", re.I)
LITERAL = re.compile(r"(?<!\w)(?:[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|"
                     r"rejected-\d+|0x[\w]*|[+-]?\d+(?:\.\d+)?)(?!\w)", re.I)
PERSIAN = re.compile(r"[\u0600-\u06ff]")


def language(message):
    return "fa" if isinstance(message, str) and PERSIAN.search(message) else "en"


@dataclass(frozen=True)
class Clarification:
    request: str
    missing: str


@dataclass
class Conversation:
    previous: dict[str, str | int] = field(default_factory=dict)
    pending: Clarification | None = None

    def question(self, message):
        trimmed = message.strip()
        literals = list(LITERAL.finditer(message))
        if self.pending and LITERAL.fullmatch(trimmed):
            _, _, kinds = tokenize(trimmed)
            expected = {"hash": {"hash"}, "address": {"address"}, "token": {"address"},
                        "block": {"integer", "hash"}, "identifier": {"scenario", "integer", "run_id"}}
            if set(kinds.values()) <= expected.get(self.pending.missing, set()):
                return self.pending.request + "\n" + trimmed
        if self.previous and not literals and FOLLOW_UP.search(message):
            values = ", ".join(f"{key}={value}" for key, value in self.previous.items())
            return message + "\nReferenced previous verified identifiers: " + values
        return message

    def clear(self):
        self.pending = None
        self.previous = {}


def tokenize(question):
    arguments = {}
    kinds = {}
    def replace(match):
        value = match.group()
        if value[:2].lower() == "0x":
            if not re.fullmatch(r"0x[0-9a-fA-F]+", value):
                kind = "invalid_ethereum_identifier"
            else:
                kind = {42: "address", 66: "hash"}.get(len(value), "invalid_ethereum_identifier")
        elif value.lstrip("+-").isdecimal():
            kind = "integer"
            value = int(value) if len(value) <= 20 else value
        elif re.fullmatch(r"[+-]?\d+\.\d+", value):
            kind = "invalid_number"
        elif value.lower().startswith("rejected-"):
            kind = "scenario"
        else:
            kind = "run_id"
        alias = {"integer": "NUMBER", "invalid_ethereum_identifier": "INVALID"}.get(kind, kind.upper())
        token = f"{alias}_{len(arguments) + 1}"
        arguments[token], kinds[token] = value, kind
        return token
    return LITERAL.sub(replace, question), arguments, kinds
