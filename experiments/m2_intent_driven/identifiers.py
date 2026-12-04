"""Lexical extraction. A 32-byte hash stays untyped as block vs transaction until semantic binding."""
from dataclasses import dataclass
import re

LITERALS = re.compile(
    r"(?<![\w-])(?:[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|"
    r"rejected-\d+|0[xX][\w]*|[+-]?\d+(?:\.\d+)?)(?!\w|[.-]\d)",re.I,
)
NUMBER = re.compile(r"[+-]?\d+")
HEX = re.compile(r"0x[0-9a-f]{40}(?:[0-9a-f]{24})?",re.I)
PREFIX = {"hash":"H","address":"A","number":"N","scenario":"S","run":"R","invalid":"X"}


@dataclass(frozen=True)
class Literal:
    kind: str
    value: str | int
    previous: bool = False


def extract(text):
    entries={}

    def replace(match):
        value=match.group()
        if value[:2].lower()=="0x":
            if HEX.fullmatch(value) and value.startswith("0x"):
                kind="address" if len(value)==42 else "hash"
            else:
                kind="invalid"
        elif value.lower().startswith("rejected-"):
            kind="scenario"
        elif NUMBER.fullmatch(value):
            kind="number" if len(value)<=20 else "invalid"
            if kind=="number":
                value=int(value)
                if value<0:
                    kind="invalid"
        elif "." in value:
            kind="invalid"
        else:
            kind="run"
        alias=next((key for key,item in entries.items() if item.kind==kind and item.value==value),None)
        if alias is None:
            alias=PREFIX[kind]+str(sum(item.kind==kind for item in entries.values())+1)
            entries[alias]=Literal(kind,value)
        return alias

    return LITERALS.sub(replace,text),entries


def with_history(current, previous):
    values=dict(current)
    for alias,entity in previous.items():
        values["P"+alias]=Literal(entity.kind,entity.value,True)
    return values
