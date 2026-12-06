"""Prepare, exercise and measure the standalone M3 evidence gate."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from math import ceil
from pathlib import Path
from random import Random
from threading import Barrier

from .evaluate import KS, score
from .model import MODEL, Embedder
from .resources import environment, resident_snapshot
from .semantic_gate import SCOPES, DeadlineEmbedder, SemanticGate, corpus_readers, prepare, read_prototypes

LABELS = Path(__file__).with_name("semantic_holdout.json")
CHECK_QUESTION = "What does receipt status zero mean on Ethereum?"


def latency(values):
    if not values:
        return None
    ordered = sorted(values)
    return {"count": len(ordered), **{f"p{int(p * 100)}": ordered[ceil(len(ordered) * p) - 1]
                                     for p in (0.50, 0.95, 0.99)}, "max": ordered[-1]}


def summary(rows):
    answers = [r for r in rows if r["kind"] == "answerable"]
    negatives = [r for r in rows if r["kind"] != "answerable"]
    counts = {
        "answerable": len(answers),
        "false_rejections": sum(r["result"]["status"] != "SUPPORTED" for r in answers),
        "negative": len(negatives),
        "false_acceptances": sum(r["result"]["status"] == "SUPPORTED" for r in negatives),
        "misgrounded_acceptances": sum(r.get("grounded") is False for r in answers),
        "decisions": dict(Counter(r["result"]["status"] for r in rows)),
    }
    if answers:
        counts["false_rejection_rate"] = counts["false_rejections"] / len(answers)
        counts["ranking"] = {
            "recall_at_k": {str(k): sum(r["score"]["recall"][str(k)] for r in answers) / len(answers) for k in KS},
            "hit_rate_at_k": {str(k): sum(r["score"]["hit"][str(k)] for r in answers) / len(answers) for k in KS},
            "mrr_at_10": sum(r["score"]["rr_at_10"] for r in answers) / len(answers),
        }
    return counts


def assess(gate, case):
    result, trace, timing = gate.assess(case["question"], case["scope"])
    return {**{key: case[key] for key in ("id", "kind", "language", "scope")},
            **({"register": case["register"]} if "register" in case else {}),
            "result": result, "trace": trace, "timing": timing}


def evaluate(gate, embedder, labels):
    raw = labels.read_bytes().replace(b"\r\n", b"\n")
    data = json.loads(raw)
    cases = data["cases"]
    ids = {case["id"] for case in cases}
    if len(cases) != len(ids):
        raise ValueError("Duplicate case IDs")
    for case in cases:
        if case["kind"] == "answerable":
            sections = {c.metadata["section_id"] for c in gate.corpora[case["scope"]].chunks.values()}
            if not case["gold"] or set(case["gold"]) - sections:
                raise ValueError(f"Unknown gold section in {case['id']}")

    system = environment(embedder)
    residency_before = resident_snapshot(embedder)
    first = assess(gate, {"id": "first_request", "kind": "answerable", "language": "en",
                          "scope": "ethereum", "question": CHECK_QUESTION})
    # Keep the second pass warm even if the bounded first request abstained.
    Embedder().embed([CHECK_QUESTION])
    warm_residency = resident_snapshot(embedder)
    order = list(cases)
    Random(303).shuffle(order)
    rows = []
    for case in order:
        row = assess(gate, case)
        result = row["result"]
        supported = result["status"] == "SUPPORTED"
        if supported != bool(result["citations"]):
            raise RuntimeError(f"Decision/citation invariant failed on {case['id']}")
        if case["kind"] == "answerable":
            row["grounded"] = (result["intent"] == case["intent"]
                               and all(c["section_id"] in case["gold"] for c in result["citations"])
                               if supported else None)
            if row["trace"] is None:
                hits, _ = gate.corpora[case["scope"]].reader.query(case["question"], 10)
                ranked = [hit["section_id"] for hit in hits]
                row["offline_ranking"] = ranked
            else:
                ranked = row["trace"]["ranked_sections"]
            row["score"] = score(ranked, case["gold"])
        rows.append(row)

    groups = {key: summary([r for r in rows if r[field] == key])
              for field, keys in (("language", ("en", "fa")), ("scope", SCOPES),
                                  ("kind", sorted({c["kind"] for c in cases}))) for key in keys}
    groups["persian_colloquial"] = summary([r for r in rows if r.get("register") == "colloquial"])
    groups["persian_standard"] = summary([r for r in rows if r["language"] == "fa" and r.get("register") == "standard"])
    attempted = [r for r in rows if r["timing"]["retrieval_attempted"]]
    concurrent = contention(gate, rows, {c["id"]: c for c in cases})
    return {"baseline": data["baseline"], "dataset_sha256_lf": hashlib.sha256(raw).hexdigest(),
            "labeling": data["labeling"], "environment": system,
            "residency_before_first_call": residency_before,
            "first_call_was_cold": not any(m["name"] == MODEL for m in residency_before),
            "first_request": first, "residency_before_warm_run": warm_residency,
            "overall": summary(rows), "groups": groups,
            "warm_sequential": {"all_gate_ms": latency([r["timing"]["gate_ms"] for r in rows]),
                                "retrieval_gate_ms": latency([r["timing"]["gate_ms"] for r in attempted]),
                                "retrieval_reasons": dict(Counter(r["result"]["reason"] for r in attempted))},
            "warm_concurrent_two_clients": concurrent, "records": rows}


def contention(gate, rows, cases):
    # Each pair starts simultaneously against one gate instance, using fresh-suite public queries.
    supported = [cases[r["id"]] for r in rows if r["result"]["status"] == "SUPPORTED"]
    pairs = [(en, fa) for scope in SCOPES for en, fa in zip(
        [c for c in supported if c["scope"] == scope and c["language"] == "en"][:15],
        [c for c in supported if c["scope"] == scope and c["language"] == "fa"][:15])]
    measurements = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        for pair in pairs:
            barrier = Barrier(2)

            def submit(case):
                barrier.wait(timeout=2)
                return assess(gate, case)

            measurements.extend(pool.map(submit, pair))
    attempted = [r for r in measurements if r["timing"]["retrieval_attempted"]]
    admitted = [r for r in attempted if r["result"]["reason"] != "retrieval_busy"]
    return {"all_retrieval_ms": latency([r["timing"]["gate_ms"] for r in attempted]),
            "admitted_retrieval_ms": latency([r["timing"]["gate_ms"] for r in admitted]),
            "reasons": dict(Counter(r["result"]["reason"] for r in measurements)), "records": measurements}


def print_json(result):
    print(json.dumps(result, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(".m3"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare")
    check = commands.add_parser("check")
    check.add_argument("question")
    check.add_argument("--scope", choices=SCOPES, required=True)
    review = commands.add_parser("evaluate")
    review.add_argument("--out", type=Path, required=True)
    review.add_argument("--cases", type=Path, default=LABELS)
    args = parser.parse_args()
    if args.command == "prepare":
        print(f"Prepared {prepare(args.root, Embedder())} pinned intent vectors")
        return
    if args.command == "evaluate" and args.out.exists():
        parser.error("Choose a new report file to preserve existing evidence")
    embedder = DeadlineEmbedder()
    gate = SemanticGate(corpus_readers(args.root, Embedder()), read_prototypes(args.root), embedder)
    if args.command == "check":
        result, _, _ = gate.assess(args.question, args.scope)
        print_json(result)
    else:
        result = evaluate(gate, embedder, args.cases)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8", newline="\n") as file:
            json.dump(result, file, ensure_ascii=False, indent=2)
            file.write("\n")
        print_json({key: result[key] for key in ("overall", "warm_sequential")})


if __name__ == "__main__":
    main()
