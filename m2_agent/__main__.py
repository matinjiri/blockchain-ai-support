import argparse
import json

from .agent import Agent
from .blockchain import Blockchain
from .execution import ToolExecutor
from .ollama_client import Ollama


def main():
    parser = argparse.ArgumentParser(description="Local read-only blockchain support agent")
    parser.add_argument("question", nargs="?")
    parser.add_argument("--json", action="store_true", help="Return the response and structured evidence")
    options = parser.parse_args()
    agent = Agent(Ollama(), ToolExecutor(Blockchain()))

    def respond(question):
        result = agent.ask(question)
        if options.json:
            print(json.dumps({"answer": result.text, "action": result.action,
                              "calls": result.calls, "fallback": result.fallback,
                              "duration_ms": result.duration_ms,
                              "results": [item.model_dump(mode="json") for item in result.results]},
                             ensure_ascii=False, indent=2))
        else:
            print(result.text)

    if options.question is not None:
        respond(options.question)
        return
    while True:
        try:
            question = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question.casefold() in {"/quit", "/exit"}:
            break
        if question:
            respond(question)


if __name__ == "__main__":
    main()
