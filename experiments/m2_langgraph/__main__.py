"""Run the corrected experimental Python or LangGraph agent from PowerShell."""
import argparse
import json
import os

from m2_agent.blockchain import Blockchain
from m2_agent.execution import ToolExecutor
from m2_agent.ollama_client import Ollama
from .policy import ExperimentAgent, Workflow, custom


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("question", nargs="?")
    parser.add_argument("--engine", choices=("python","graph"), default="graph")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    workflow = Workflow(Ollama(), ToolExecutor(Blockchain()))
    if args.engine == "graph":
        from .graph import build_graph, invocation
        engine = invocation(build_graph(workflow))
    else:
        def engine(state):
            return custom(workflow, state)
    agent = ExperimentAgent(workflow, engine)

    def reply(question):
        output = agent.ask(question)
        if args.json:
            print(json.dumps({"text":output.text,"action":output.action,"calls":output.calls,
                             "evidence":[result.model_dump(mode="json") for result in output.results],
                             "nodes":agent.last_state["nodes"],"error":agent.last_state["error"]},
                             ensure_ascii=False,indent=2))
        else:
            print(output.text)

    if args.question is not None:
        reply(args.question)
        return
    while True:
        try:
            question = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if question.casefold() in {"/quit","/exit"}:
            return
        if question:
            reply(question)


if __name__ == "__main__":
    main()
