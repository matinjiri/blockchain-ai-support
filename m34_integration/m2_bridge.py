"""Call the unchanged M2 Agent in its own pinned environment."""
import json
from pathlib import Path
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[1]
DEFAULT_PYTHON = PROJECT / ".venv" / "Scripts" / "python.exe"


class M2Bridge:
    def __init__(self, python):
        self.python = python

    def ask(self, question):
        completed = subprocess.run(
            [str(self.python), "-B", "-X", "utf8", "-m", "m34_integration.m2_bridge"],
            cwd=PROJECT, input=json.dumps({"question": question}, ensure_ascii=False),
            capture_output=True, encoding="utf-8", timeout=120, check=True,
        )
        return json.loads(completed.stdout)


def main():
    from m2_agent.agent import Agent
    from m2_agent.blockchain import Blockchain
    from m2_agent.execution import ToolExecutor
    from m2_agent.ollama_client import Ollama

    request = json.load(sys.stdin)
    if set(request) != {"question"} or not isinstance(request["question"], str):
        raise ValueError("Invalid M2 bridge input")
    answer = Agent(Ollama(), ToolExecutor(Blockchain())).ask(request["question"])
    print(json.dumps({"answer": answer.text, "action": answer.action, "calls": answer.calls,
                      "fallback": answer.fallback, "duration_ms": answer.duration_ms,
                      "results": [item.model_dump(mode="json") for item in answer.results]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
