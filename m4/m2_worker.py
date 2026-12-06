"""Bridge unchanged M2 execution and its privacy-filtered timings to M4."""
import json
import sys

from m2_agent.agent import Agent
from m2_agent.blockchain import Blockchain
from m2_agent.execution import ToolExecutor
from m2_agent.ollama_client import Ollama

from .instrument import TOOLS, ObservedChat
from .telemetry import capture, span


class ObservedExecutor(ToolExecutor):
    def execute(self, tool, arguments):
        with span("python.tool", "tool") as metadata:
            metadata["tool"] = tool if tool in TOOLS else "unknown"
            result = super().execute(tool, arguments)
            metadata.update(status=result.execution_status, verification=result.verification_status,
                            error=result.error_code)
            return result


def main():
    request = json.load(sys.stdin)
    if set(request) != {"question"} or not isinstance(request["question"], str):
        raise ValueError("Invalid M2 bridge input")
    with capture() as recorder:
        answer = Agent(ObservedChat(Ollama(), "qwen.m2_routing"), ObservedExecutor(Blockchain())).ask(request["question"])
    print(json.dumps({"spans": recorder.spans, "answer": {
        "answer": answer.text, "action": answer.action, "calls": answer.calls, "fallback": answer.fallback,
        "duration_ms": answer.duration_ms, "results": [item.model_dump(mode="json") for item in answer.results],
    }}, ensure_ascii=False))


if __name__ == "__main__":
    main()
