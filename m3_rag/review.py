"""Run the standalone M3 safety gate or score it on the frozen review set."""
import argparse
from collections import Counter
import hashlib
import json
from math import ceil
from pathlib import Path

from .corpus import iter_chunks, manifest
from .evaluate import aggregate, latency, score
from .model import Embedder
from .store import Retriever, index_key
from .sufficiency import SafetyGate, canonical

LABELS = Path(__file__).with_name("review_cases.json")
ORIGINAL = Path(__file__).with_name("evaluation.json")
LABELS_DIGEST = "439bba44945283e3702519af1a4fc2640ae5d3ef97bb642d1c900b3c3880365f"
EXPECTED = {"answerable": "SUPPORTED", "ambiguous": "UNCERTAIN",
            "unsupported": "UNCERTAIN", "out_of_domain": "OUT_OF_SCOPE"}


def review_cases(sources):
    raw = LABELS.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != LABELS_DIGEST:
        raise ValueError("Frozen review dataset digest mismatch")
    known = {f"{source['id']}/{section['id']}" for source in sources for section in source["sections"]}
    seen = {canonical(case["query"]) for case in json.loads(ORIGINAL.read_bytes())}
    ids = set()
    rows = json.loads(raw)
    for row in rows:
        key = canonical(row["query"])
        if (key in seen or row["id"] in ids or row["language"] not in {"en", "fa"}
                or row["expected"] != EXPECTED.get(row["kind"]) or set(row["gold"]) - known
                or bool(row["gold"]) != (row["kind"] == "answerable")):
            raise ValueError(f"Invalid or duplicate review judgment: {row['id']}")
        seen.add(key)
        ids.add(row["id"])
    return rows


def summary(rows):
    by_kind = {}
    for kind in EXPECTED:
        cases = [row for row in rows if row["kind"] == kind]
        counts = Counter(row["decision"]["status"] for row in cases)
        by_kind[kind] = {"total": len(cases), "statuses": dict(counts),
                         "errors": sum(row["expected"] != row["decision"]["status"] for row in cases)}
    accepted = [row for row in rows if row["decision"]["status"] == "SUPPORTED"]
    answerable = [row for row in rows if row["kind"] == "answerable"]
    negatives = len(rows) - len(answerable)
    supports = len([row for row in accepted if row["kind"] == "answerable"])
    runtime_reads = [row for row in rows if row["retrieval_on_gate_path"]]
    runtime_latency = sorted(row["gate_ms"] for row in runtime_reads)
    return {"by_kind": by_kind, "accuracy": sum(row["decision"]["status"] == row["expected"] for row in rows) / len(rows),
            "false_acceptance": {kind: [group["statuses"].get("SUPPORTED", 0), group["total"]]
                                 for kind, group in by_kind.items() if kind != "answerable"},
            "false_acceptance_all_negatives": [len(accepted) - supports, negatives],
            "false_rejection": [len(answerable) - supports, len(answerable)],
            "accepted_citations_outside_gold": [row["id"] for row in accepted if row["kind"] == "answerable"
                                               and any(hit["section_id"] not in row["gold"]
                                                       for hit in row["decision"]["citations"])],
            "ranking": aggregate(answerable), "gate_latency_ms": latency([row["gate_ms"] for row in rows]),
            "retrieval_required_gate_latency_ms": latency(runtime_latency) if len(runtime_latency) > 1 else None,
            "gate_latency_p99_nearest_rank_ms": runtime_latency[ceil(0.99 * len(runtime_latency)) - 1]
            if runtime_latency else None,
            "retrieval_required_count": len(runtime_reads)}


def evaluate(gate, retrieve, sources):
    rows = []
    for case in review_cases(sources):
        decision, hits, timing, gate_ms = gate.assess(case["query"], retrieve)
        if decision["reason"] == "retrieval_unavailable":
            raise RuntimeError(f"Live retrieval failed on {case['id']}. The gate abstained; the ranking run is incomplete.")
        on_path = hits is not None
        if not on_path:
            hits, timing = retrieve(case["query"])
        records = [{name: hit[name] for name in ("section_id", "chunk_id", "permalink", "cosine_similarity")}
                   for hit in hits]
        rows.append({**case, "decision": decision, "gate_ms": gate_ms, "retrieval_on_gate_path": on_path,
                     "ranked": records, "timing_ms": timing,
                     "score": score([hit["section_id"] for hit in hits], case["gold"]) if case["gold"] else None})
    return {"dataset_sha256_lf": LABELS_DIGEST, "all": summary(rows),
            "by_language": {language: summary([row for row in rows if row["language"] == language])
                            for language in ("en", "fa")}, "records": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(".m3"))
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check")
    check.add_argument("query")
    evaluation = commands.add_parser("evaluate")
    evaluation.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sources = manifest()
    gate = SafetyGate(iter_chunks(args.root / "sources", sources))
    retriever = None

    def retrieve(text):
        nonlocal retriever
        if retriever is None:
            retriever = Retriever(args.root / "chroma", index_key(sources), Embedder())
        return retriever.query(text, 10)

    if args.command == "check":
        result, _, _, duration = gate.assess(args.query, retrieve)
        print(json.dumps({**result, "gate_ms": duration}, ensure_ascii=False, indent=2))
    else:
        if args.out.exists():
            parser.error("Choose a new report file to preserve existing evidence")
        retrieve("Ethereum transaction receipt")  # warm-up excluded from metrics
        result = evaluate(gate, retrieve, sources)
        with args.out.open("x", encoding="utf-8") as file:
            json.dump(result, file, ensure_ascii=False, indent=2)
            file.write("\n")
        print(json.dumps(result["all"], indent=2))


if __name__ == "__main__":
    main()
