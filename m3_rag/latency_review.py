"""Replay baseline embedding outliers without changing the existing RAG index."""
import argparse
import hashlib
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from time import perf_counter

from .corpus import manifest
from .evaluate import latency
from .model import Embedder
from .resources import environment, monitor, resident_snapshot
from .store import Retriever, index_key, normalize_query

REFERENCE = Path(__file__).resolve().parents[1] / "docs/m3-evidence/retrieval-results.json"
TAIL_MS = 1000
REPEATS = 8
CONTROLS = ("en-receipt-zero", "fa-receipt-zero", "en-no-receipt", "fa-no-receipt")


def measurements(timing):
    backend = timing["ollama"]
    load = backend["load_duration"]
    total = backend["total_duration"]
    return {**timing, "backend_total_ms": total / 1e6 if total is not None else None,
            "backend_load_ms": load / 1e6 if load is not None else None,
            "wall_minus_backend_ms": timing["embedding_ms"] - total / 1e6 if total is not None else None}


def summarize(rows):
    return {"count": len(rows),
            "embedding_ms": latency([row["embedding_ms"] for row in rows]),
            "retrieval_ms": latency([row["total_ms"] for row in rows]),
            "backend_ms_median": median(row["backend_total_ms"] for row in rows),
            "backend_load_ms_median": median(row["backend_load_ms"] for row in rows),
            "at_least_1s": sum(row["embedding_ms"] >= TAIL_MS for row in rows)}


def run(root):
    original_bytes = REFERENCE.read_bytes().replace(b"\r\n", b"\n")
    original = json.loads(original_bytes)
    cases = {row["id"]: row for row in original["records"]}
    outliers = [row for row in cases.values() if row["timing_ms"]["embedding_ms"] >= TAIL_MS]
    controls = [cases[case] for case in CONTROLS]
    if set(CONTROLS) & {row["id"] for row in outliers}:
        raise ValueError("A fixed control was a baseline outlier")
    embedder = Embedder()
    retriever = Retriever(root / "chroma", index_key(manifest()), embedder)
    system = environment(embedder)
    before = resident_snapshot(embedder)
    started = datetime.now(timezone.utc).isoformat()
    first = outliers[0]
    _, first_timing = retriever.query(first["query"], 10)
    warm = []
    rng = random.Random(33153)
    with monitor() as usage:
        for index in range(REPEATS):
            schedule = [(row, "original_outlier") for row in outliers] + [(row, "control") for row in controls]
            rng.shuffle(schedule)
            for row, cohort in schedule:
                _, timing = retriever.query(row["query"], 10)
                warm.append({"id": row["id"], "cohort": cohort, "round": index + 1,
                             "timestamp_utc": datetime.now(timezone.utc).isoformat(), **measurements(timing)})
    return {"baseline_sha256_lf": hashlib.sha256(original_bytes).hexdigest(),
            "started_utc": started, "environment": system, "resident_before_first": before,
            "resident_after": resident_snapshot(embedder), "threshold_ms": TAIL_MS,
            "baseline_outliers": [{"id": row["id"], **measurements(row["timing_ms"])} for row in outliers],
            "first_request": {"id": first["id"], **measurements(first_timing)},
            "warm_summary": {cohort: summarize([row for row in warm if row["cohort"] == cohort])
                             for cohort in ("original_outlier", "control")},
            "per_case": {row["id"]: summarize([sample for sample in warm if sample["id"] == row["id"]])
                         for row in outliers + controls},
            "warm_resources": usage, "warm_trials": warm}


def compare_paths(root, evidence):
    raw = evidence.read_bytes().replace(b"\r\n", b"\n")
    cases = {row["id"]: row for row in json.loads(raw)["records"]}
    slow = [row for row in cases.values() if row["timing_ms"]["embedding_ms"] >= TAIL_MS]
    counterparts = [cases[("fa" if row["language"] == "en" else "en") + row["id"][2:]] for row in slow]
    candidates = {row["id"]: row for row in [*slow, *counterparts]}
    if not candidates:
        raise ValueError("The review evidence has no embedding outliers to replay")
    embedder = Embedder()
    retriever = Retriever(root / "chroma", index_key(manifest()), embedder)
    embedder.embed(["Ethereum gas price"])
    before = resident_snapshot(embedder)
    schedule = [(row, path, round_) for row in candidates.values()
                for path in ("embed_only", "full_retrieval") for round_ in (1, 2)]
    random.Random(33154).shuffle(schedule)
    rows = []
    for row, path, round_ in schedule:
        if path == "embed_only":
            start = perf_counter()
            _, backend = embedder.embed([normalize_query(row["query"])])
            elapsed = (perf_counter() - start) * 1000
            timing = {"embedding_ms": elapsed, "search_ms": 0.0, "total_ms": elapsed, "ollama": backend}
        else:
            _, timing = retriever.query(row["query"], 10)
        rows.append({"id": row["id"], "path": path, "round": round_, **measurements(timing)})
    return {"review_results_sha256_lf": hashlib.sha256(raw).hexdigest(), "threshold_ms": TAIL_MS,
            "environment": environment(embedder), "resident_before": before,
            "resident_after": resident_snapshot(embedder), "outlier_ids": [row["id"] for row in slow],
            "paths": {path: summarize([row for row in rows if row["path"] == path])
                      for path in ("embed_only", "full_retrieval")}, "trials": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(".m3"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--compare-paths-from", type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new report file to preserve existing evidence")
    result = compare_paths(args.root, args.compare_paths_from) if args.compare_paths_from else run(args.root)
    with args.out.open("x", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)
        file.write("\n")
    keys = ("paths",) if args.compare_paths_from else ("first_request", "warm_summary")
    print(json.dumps({key: result[key] for key in keys}, indent=2))


if __name__ == "__main__":
    main()
