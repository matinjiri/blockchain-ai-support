"""Isolate Web3.py in the existing M2 environment."""
import json
import sys

from m2_agent.blockchain import Blockchain
from m2_agent.execution import ToolExecutor
from m2_agent.registry import TOOLS
from m2_agent.response import fact_lines


def execute(request, factory=ToolExecutor):
    if set(request) != {"calls", "locale"} or request["locale"] not in {"en", "fa"}:
        raise ValueError("Invalid request")
    calls = request["calls"]
    if not isinstance(calls, list) or not 1 <= len(calls) <= 3:
        raise ValueError("Invalid call count")
    validated = []
    for call in calls:
        if set(call) != {"tool", "arguments"}:
            raise ValueError("Invalid call")
        name = call["tool"]
        args = TOOLS[name].schema.model_validate(call["arguments"]).model_dump(exclude_none=True)
        validated.append((name, args))
    executor = factory(Blockchain())
    observations = []
    for name, args in validated:
        result = executor.execute(name, args)
        observations.append({
            "data": result.model_dump(mode="json"),
            "text": "\n".join(fact_lines([result], request["locale"])),
        })
    return observations


if __name__ == "__main__":
    print(json.dumps(execute(json.load(sys.stdin)), ensure_ascii=False))
