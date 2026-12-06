"""Experimental entry point. The ordinary M2 CLI remains the default."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from .m2_bridge import DEFAULT_PYTHON, PROJECT

QWEN_DIGEST = "357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b"


def build_evidence(root, embedder):
    from m3_rag.semantic_gate import SemanticGate, corpus_readers, read_prototypes

    from .evidence import EvidenceBoundary

    readers = corpus_readers(root, embedder)
    gate = SemanticGate(readers, read_prototypes(root), embedder)
    return EvidenceBoundary(gate, {scope: reader.chunks for scope, reader in readers.items()})


def application(root, m2_python, trace_file, *, evidence_factory=build_evidence, **app_options):
    from chromadb.errors import ChromaError

    from m2_agent.ollama_client import MODEL, Ollama
    from m3_rag.semantic_gate import DeadlineEmbedder

    from .app import Application, JsonlTrace
    from .m2_bridge import M2Bridge

    evidence, model = None, None
    try:
        embedder = DeadlineEmbedder()
        if any(m.get("name") == MODEL and m.get("digest") == QWEN_DIGEST
               for m in embedder.get("/api/tags")["models"]):
            model = Ollama()
        evidence = evidence_factory(root, embedder)
    except (OSError, ValueError, RuntimeError, KeyError, ChromaError):
        # The local M2 path still works when M3 setup or retrieval is unavailable.
        pass
    return Application(M2Bridge(m2_python), evidence, model, JsonlTrace(trace_file), **app_options)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experimental-rag", action="store_true", help="Enable the experimental M3.4 path")
    parser.add_argument("--langfuse", action="store_true", help="Export privacy-filtered local M4 traces")
    parser.add_argument("--json", action="store_true", help="Include routing and evidence for each response")
    parser.add_argument("--root", type=Path, default=PROJECT / ".m3", help="Existing pinned M3 workspace")
    parser.add_argument("--m2-python", type=Path, default=DEFAULT_PYTHON)
    parser.add_argument("--trace-file", type=Path, help="Local JSONL trace destination")
    parser.add_argument("question", nargs="?")
    args = parser.parse_args(argv)
    if args.langfuse and not args.experimental_rag:
        parser.error("--langfuse requires --experimental-rag")
    m2_python = args.m2_python.resolve()
    if not args.experimental_rag:
        command = [str(m2_python), "-B", "-X", "utf8", "-m", "m2_agent"]
        if args.json:
            command.append("--json")
        if args.question is not None:
            command.extend(("--", args.question))
        return subprocess.run(command, cwd=PROJECT, check=False).returncode

    agent = application(args.root, m2_python, args.trace_file or args.root / "m34" / "trace.jsonl")
    exporter = None
    if args.langfuse:
        from m4.instrument import instrument
        from m4.langfuse import Langfuse
        from m4.telemetry import Exporter

        try:
            exporter = Exporter(Langfuse())
        except (OSError, KeyError, ValueError):
            print("Local Langfuse configuration unavailable.", file=sys.stderr)
        agent = instrument(agent, m2_python, exporter)

    def respond(question):
        result = agent.ask(question)
        print(json.dumps(result, indent=2, ensure_ascii=False) if args.json else result["answer"])
        if result.get("trace_error"):
            print("The local M3.4 trace could not be written.", file=sys.stderr)

    try:
        if args.question is not None:
            respond(args.question)
            return 0
        while True:
            try:
                question = input("> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if question.casefold() in {"/quit", "/exit"}:
                break
            if question:
                respond(question)
        return 0
    finally:
        if exporter is not None:
            exporter.close()
            if exporter.failed or exporter.dropped:
                print(f"Langfuse traces failed or dropped: {exporter.failed + exporter.dropped}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
