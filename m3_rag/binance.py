"""Build and assess the separate Binance Support collection."""
import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter

from .binance_corpus import CORPUS, DB_DIRECTORY, SNAPSHOT, collection_key, reviewed_chunks
from .binance_gate import BinanceGate
from .evaluate import score
from .model import Embedder
from .review import EXPECTED, summary
from .store import Retriever, build
from .sufficiency import canonical

DATASET = Path(__file__).with_name("binance_eval.json")
DATASET_SHA256 = "44d2951530b56dfcc28a137dc12058e44d5e6c18a8ea425ad4c0ab642d57afc6"


def cases_for(chunks):
    raw = DATASET.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != DATASET_SHA256:
        raise ValueError("Frozen Binance evaluation digest mismatch")
    known = {chunk.metadata["section_id"] for chunk in chunks}
    seen_ids, seen_queries = set(), set()
    rows = json.loads(raw)
    for row in rows:
        key = canonical(row["query"])
        if (row["id"] in seen_ids or key in seen_queries or row["language"] not in {"en", "fa"}
                or row["expected"] != EXPECTED.get(row["kind"]) or set(row["gold"]) - known
                or bool(row["gold"]) != (row["kind"] == "answerable")):
            raise ValueError(f"Invalid or duplicate Binance case: {row['id']}")
        seen_ids.add(row["id"])
        seen_queries.add(key)
    return rows


def evaluate(gate, retrieve, chunks):
    rows = []
    for case in cases_for(chunks):
        result, hits, timing, gate_ms = gate.assess(case["query"], retrieve)
        if result["reason"] == "retrieval_unavailable":
            raise RuntimeError(f"Gate abstained after retrieval failed on {case['id']}; ranking run incomplete")
        on_path = hits is not None
        if not on_path:
            # Offline diagnostic ranking. It is not returned by the gate for these queries.
            hits, timing = retrieve(case["query"])
        if any(hit["corpus"] != CORPUS for hit in hits):
            raise RuntimeError("Unexpected corpus in Binance evaluation")
        ranked = [hit["section_id"] for hit in hits]
        rows.append({
            **case, "decision": result, "gate_ms": gate_ms, "retrieval_on_gate_path": on_path, "timing_ms": timing,
            "ranked": [{key: hit[key] for key in ("section_id", "chunk_id", "source_url", "category",
                                                 "article_id", "cosine_similarity")} for hit in hits],
            "score": score(ranked, case["gold"]) if case["gold"] else None,
        })
    return {"dataset_sha256_lf": DATASET_SHA256, "all": summary(rows),
            "by_language": {language: summary([row for row in rows if row["language"] == language])
                            for language in ("en", "fa")}, "records": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(".m3"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build")
    query = commands.add_parser("check")
    query.add_argument("query")
    evaluation = commands.add_parser("evaluate")
    evaluation.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    snapshot = json.loads(SNAPSHOT.read_bytes())
    chunks = reviewed_chunks(snapshot)
    name = collection_key(snapshot)
    path = args.root / DB_DIRECTORY
    if args.command == "build":
        started = perf_counter()
        report = build(path, name, chunks, Embedder())
        print(json.dumps({**report, "corpus": CORPUS, "official_articles": len(snapshot["sources"]),
                          "wall_seconds": perf_counter() - started}, indent=2))
        return

    gate = BinanceGate(chunks)
    retriever = None

    def retrieve(text):
        nonlocal retriever
        if retriever is None:
            retriever = Retriever(path, name, Embedder())
        return retriever.query(text, 10)

    if args.command == "check":
        result, _, _, duration = gate.assess(args.query, retrieve)
        cited_sections = {citation["section_id"] for citation in result["citations"]}
        notes = [{"section_id": chunk.metadata["section_id"], "text": chunk.text}
                 for chunk in chunks if chunk.metadata["section_id"] in cited_sections]
        print(json.dumps({**result, "evidence_notes": notes, "gate_ms": duration}, ensure_ascii=False, indent=2))
        return

    if args.out.exists():
        parser.error("Choose a new report file to preserve existing evidence")
    retrieve("Binance deposit transaction status")  # warm-up excluded from measurements
    report = {"corpus": CORPUS, "collection": name,
              **evaluate(gate, retrieve, chunks)}
    with args.out.open("x", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)
        file.write("\n")
    print(json.dumps(report["all"], indent=2))


if __name__ == "__main__":
    main()
