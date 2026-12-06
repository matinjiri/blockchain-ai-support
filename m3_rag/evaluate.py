"""Evaluate source-section retrieval against frozen bilingual judgments."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter

from .corpus import iter_chunks, manifest
from .model import Embedder
from .resources import environment, monitor, resident_snapshot
from .store import Retriever, index_key

LABELS = Path(__file__).with_name("evaluation.json")
KS = (1, 3, 5, 10)


def latency(values):
    return {"p50": median(values), "p95": quantiles(values, n=20, method="inclusive")[18],
            "max": max(values)}


def score(ranked, gold):
    relevant = set(gold)
    if not relevant:
        raise ValueError("Answerable scoring requires relevance judgments")
    rank = next((index for index, key in enumerate(ranked, 1) if key in relevant), None)
    return {
        "first_relevant_rank": rank,
        "rr_at_10": 0.0 if rank is None or rank > 10 else 1.0 / rank,
        "recall": {str(k): len(relevant.intersection(ranked[:k])) / len(relevant) for k in KS},
        "hit": {str(k): rank is not None and rank <= k for k in KS},
    }


def aggregate(rows):
    if not rows:
        raise ValueError("No answerable cases in group")
    return {"count": len(rows),
            "mrr_at_10": sum(row["score"]["rr_at_10"] for row in rows) / len(rows),
            "recall_at_k": {str(k): sum(row["score"]["recall"][str(k)] for row in rows) / len(rows) for k in KS},
            "hit_rate_at_k": {str(k): sum(row["score"]["hit"][str(k)] for row in rows) / len(rows) for k in KS},
            "latency_ms": {key: latency([row["timing_ms"][key] for row in rows])
                           for key in ("embedding_ms", "search_ms", "total_ms")}}


def evaluate(path, embedder, sources):
    raw = LABELS.read_bytes().replace(b"\r\n", b"\n")
    evaluation = json.loads(raw)
    known_sections = {f"{source['id']}/{section['id']}" for source in sources for section in source["sections"]}
    seen = set()
    for case in evaluation:
        if case["id"] in seen or case["language"] not in {"en", "fa"} or set(case["gold"]) - known_sections:
            raise ValueError(f"Invalid evaluation case: {case['id']}")
        seen.add(case["id"])
    key = index_key(sources)
    retriever = Retriever(path / "chroma", key, embedder)
    retriever.query("Ethereum transaction receipt", 1)  # fixed, unscored warm-up
    rows = []
    system = environment(embedder)
    with monitor() as resources:
        for case in evaluation:
            hits, timing = retriever.query(case["query"], 10)
            ranked = [hit["section_id"] for hit in hits]
            summaries = [{key: hit[key] for key in ("chunk_id", "section_id", "section_title",
                                                   "cosine_similarity", "permalink")} for hit in hits]
            rows.append({**case, "ranked": summaries, "timing_ms": timing,
                         "score": score(ranked, case["gold"]) if case["gold"] else None,
                         "top_hit_unjudged": not case["gold"] or ranked[0] not in case["gold"],
                         "outside_gold_top_5": [section for section in ranked[:5] if section not in case["gold"]]})
    relevant = [row for row in rows if row["score"] is not None]
    by_language = {lang: aggregate([row for row in relevant if row["language"] == lang]) for lang in ("en", "fa")}
    return {"index": key, "dataset_sha256": hashlib.sha256(raw).hexdigest(),
            "environment": system, "resources": resources, "resident_after": resident_snapshot(embedder),
            "aggregate": aggregate(relevant), "by_language": by_language,
            "out_of_scope_with_results": sum(bool(row["ranked"]) for row in rows if not row["gold"]),
            "top_rank_misses": [row["id"] for row in relevant if row["top_hit_unjudged"]], "records": rows}


def benchmark(path, embedder, sources):
    corpus = list(iter_chunks(path / "sources", sources))
    inputs = [chunk.embedding_text for chunk in corpus[:16]]
    system = environment(embedder)
    resident_before = resident_snapshot(embedder)
    trials = []
    with monitor() as resources:
        for phase, batch, repeat in [("first_request", 1, 1), ("warm", 1, 3),
                                     ("warm", 8, 3), ("warm", 16, 3)]:
            for _ in range(repeat):
                start = perf_counter()
                vectors, backend = embedder.embed(inputs[:batch])
                seconds = perf_counter() - start
                trials.append({"phase": phase, "batch": len(vectors), "wall_ms": seconds * 1000,
                               "passages_per_second": len(vectors) / seconds, "backend": backend})
    return {"environment": system, "resident_before": resident_before,
            "resident_after": resident_snapshot(embedder), "resources": resources, "trials": trials}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["benchmark", "evaluate"])
    parser.add_argument("--root", type=Path, default=Path(".m3"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new report file to preserve existing evidence")
    operation = benchmark if args.command == "benchmark" else evaluate
    result = operation(args.root, Embedder(), manifest())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)
        file.write("\n")
    print(args.out)
    if "aggregate" in result:
        print(json.dumps(result["aggregate"], indent=2))


if __name__ == "__main__":
    main()
