"""Fetch, index or query the standalone M3 knowledge base."""
import argparse
import json
import sys
from pathlib import Path

from .corpus import fetch_all, iter_chunks, manifest
from .model import Embedder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(".m3"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch", help="Download and verify the official source files")
    commands.add_parser("build", help="Persist a Chroma collection from verified source files")
    query = commands.add_parser("query", help="Return ranked evidence and citations")
    query.add_argument("text")
    query.add_argument("--k", type=int, default=5)
    args = parser.parse_args()
    sources = manifest()
    try:
        if args.command == "fetch":
            fetch_all(args.root / "sources", sources)
            result = {"verified_documents": len(sources)}
        else:
            from .store import Retriever, build, index_key

            name = index_key(sources)
            embedder = Embedder()
            if args.command == "build":
                chunks = list(iter_chunks(args.root / "sources", sources))
                result = build(args.root / "chroma", name, chunks, embedder)
            else:
                hits, timing = Retriever(args.root / "chroma", name, embedder).query(args.text, args.k)
                result = {"collection": name, "hits": hits, "timing_ms": timing}
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"M3: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
