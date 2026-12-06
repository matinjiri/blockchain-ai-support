"""Run the frozen M4 experiment and optionally publish its automated results."""
import argparse
from collections import Counter
from datetime import datetime, UTC
import hashlib
import json
from math import ceil
from pathlib import Path
from statistics import median
from uuid import NAMESPACE_URL, uuid4, uuid5

from m34_integration.__main__ import application
from m34_integration.m2_bridge import DEFAULT_PYTHON
from m3_rag.model import Embedder

from .config import PROJECT, RUNTIME
from .instrument import instrument, public_result
from .langfuse import Langfuse
from .scoring import Oracle, evaluate, sources
from .telemetry import ENVIRONMENT, attr

CASES = Path(__file__).with_name("cases.json")
M1 = PROJECT / "output" / "m1-local-baseline-2026-12-05" / "dataset.json"
DEFAULT_ROOT = PROJECT / ".m3"


def load_cases():
    raw = CASES.read_bytes().replace(b"\r\n", b"\n")
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def bindings(path):
    rows = {row["scenarioId"]: row for row in json.loads(path.read_bytes())["rows"]}
    return {f"{key}_tx": rows[scenario]["transactionHash"] for key, scenario in
            (("success", "success-012"), ("failed", "failed-007"), ("pending", "pending-006"))}


def resolve(template, literals):
    case = {**template, "question": template["question"].format(**literals)}
    case["tools"] = [{**call, "arguments": {
        key: value.format(**literals) if isinstance(value, str) else value
        for key, value in call["arguments"].items()}} for call in template.get("tools", [])]
    return case


def summarize(rows):
    latency = sorted(r["scores"]["latency_ms"] for r in rows)
    if not latency:
        raise ValueError("No rows to summarize")
    scores = {}
    for metric in rows[0]["scores"]:
        if metric == "latency_ms":
            continue
        values = [r["scores"][metric] for r in rows if r["scores"][metric] is not None]
        scores[metric] = {"numerator": sum(values), "denominator": len(values),
                          "rate": sum(values) / len(values) if values else None}
    return {"cases": len(rows), "metrics": scores,
            "latency_ms": {"median": median(latency), "p95_nearest_rank": latency[ceil(len(latency) * 0.95) - 1],
                           "max": latency[-1]},
            "routes": dict(Counter(r["observed"]["route"] for r in rows)),
            "gate_reasons": dict(Counter(r["observed"]["gate_reason"] for r in rows if r["observed"]["gate_reason"]))}


def run(output, root, m1_path, m2_python):
    dataset, digest = load_cases()
    if output.exists():
        raise FileExistsError("Use a new run directory to preserve previous results")
    literals = bindings(m1_path)
    effective = [resolve(template, literals) for template in dataset["cases"]]
    if len({case["id"] for case in effective}) != len(effective):
        raise ValueError("Duplicate case IDs")
    oracle = Oracle()
    pins = sources(root)
    truths = {case["id"]: [oracle.expected(call) for call in case["tools"]] for case in effective}
    app = instrument(application(root, m2_python, root / "m34" / "m4-evaluation-trace.jsonl"), m2_python)
    if app.application.evidence is None or app.application.model is None:
        raise RuntimeError("The live evaluation requires the pinned M3 collections and both pinned models")
    # This warm-up is outside the judged run and is never exported.
    Embedder().embed(["Ethereum transaction receipt"])
    app.application.model.chat("Reply with OK.", "Warm-up.", num_predict=4)
    identity = f"m4-{datetime.now(UTC):%Y%m%d-%H%M%S}-{uuid4().hex[:8]}"
    started = datetime.now(UTC).isoformat()
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    with (output / "traces.jsonl").open("x", encoding="utf-8", newline="\n") as traces:
        for case in effective:
            answer, bundle = app.record(case["question"])
            scores = evaluate(case, answer, pins, truths[case["id"]])
            rows.append({"id": case["id"], "register": case["register"], "kind": case["kind"],
                         "expected_route": case["route"], "trace_id": answer["request_id"],
                         "observed": public_result(answer), "scores": scores})
            traces.write(json.dumps(bundle, ensure_ascii=False, separators=(",", ":")) + "\n")
    report = {
        "baseline": dataset["baseline"], "dataset": dataset["dataset"], "dataset_sha256_lf": digest,
        "labeling": dataset["labeling"], "run_id": identity, "started_utc": started,
        "overall": summarize(rows),
        "by_register": {register: summarize([r for r in rows if r["register"] == register])
                        for register in sorted({r["register"] for r in rows})},
        "records": rows,
    }
    with (output / "evaluation.json").open("x", encoding="utf-8", newline="\n") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)
        file.write("\n")
    return report


def publish(output, client):
    report = json.loads((output / "evaluation.json").read_bytes())
    dataset, digest = load_cases()
    if report["dataset_sha256_lf"] != digest:
        raise ValueError("Dataset changed after the evaluation")
    created = client.call("/api/public/v2/datasets", {
        "name": dataset["dataset"], "description": dataset["labeling"], "metadata": {"sha256_lf": digest},
    })
    dataset_id = created["id"]
    catalog = {case["id"]: case for case in dataset["cases"]}
    experiment_name = report["run_id"]
    cases = {row["trace_id"]: row for row in report["records"]}
    linked = 0
    with (output / "traces.jsonl").open(encoding="utf-8") as file:
        for line in file:
            bundle = json.loads(line)
            spans = bundle["resourceSpans"][0]["scopeSpans"][0]["spans"]
            trace_id = spans[0]["traceId"]
            record = cases[trace_id]
            case = catalog[record["id"]]
            item = client.call("/api/public/dataset-items", {
                "id": str(uuid5(NAMESPACE_URL, f"{dataset['dataset']}:{digest}:{case['id']}")),
                "datasetName": dataset["dataset"],
                "input": {"case_id": case["id"], "question": case["question"]},
                "metadata": {"register": case["register"], "kind": case["kind"]},
                "expectedOutput": {"route": case["route"], "tools": [call["tool"] for call in case.get("tools", [])],
                                   "intent": case.get("doc", {}).get("intent")},
            })
            span_root = spans[0]["spanId"]
            tags = {
                "langfuse.experiment.id": experiment_name, "langfuse.experiment.name": experiment_name,
                "langfuse.experiment.dataset.id": dataset_id, "langfuse.experiment.item.id": item["id"],
                "langfuse.experiment.item.root_observation_id": span_root,
            }
            spans[0]["attributes"].append(attr("langfuse.observation.input", {"case_id": case["id"]}))
            for entry in spans:
                entry["attributes"].extend(attr(key, value) for key, value in tags.items())
            client.traces(bundle)
            linked += 1
    scores = []
    for row in report["records"]:
        for name, value in row["scores"].items():
            if value is not None:
                scores.append({
                    "id": str(uuid5(NAMESPACE_URL, f"{row['trace_id']}:{name}")),
                    "traceId": row["trace_id"], "name": name, "value": int(value) if type(value) is bool else value,
                    "dataType": "BOOLEAN" if type(value) is bool else "NUMERIC", "environment": ENVIRONMENT,
                    "comment": "Deterministic M4 rubric. No independent human adjudication.",
                    "timestamp": report["started_utc"],
                })
    for start in range(0, len(scores), 50):
        response = client.call("/api/public/scores", scores[start:start + 50])
        if response.get("rejected", 0) or response.get("errors"):
            raise RuntimeError("Langfuse rejected some score items")
    return {"run_id": experiment_name, "dataset_id": dataset_id, "traces_uploaded": linked,
            "scores_submitted": len(scores)}


def pages(client, path, **params):
    seen = set()
    while True:
        page = client.call(path, params={"limit": 100, **params})
        yield from page["data"]
        cursor = page["meta"].get("cursor")
        if not cursor:
            break
        if cursor in seen:
            raise RuntimeError("Langfuse returned a repeated pagination cursor")
        params["cursor"] = cursor
        seen.add(cursor)


def verify(output, client):
    report = json.loads((output / "evaluation.json").read_bytes())
    run_id = report["run_id"]
    started = report["started_utc"]
    trace_ids = {row["trace_id"] for row in report["records"]}
    items = list(pages(client, "/api/public/experiment-items", experimentId=run_id, fromStartTime=started))
    scores = list(pages(client, "/api/public/v3/scores", environment=ENVIRONMENT, fromTimestamp=started))
    matched_scores = {item["id"]: item["value"] for item in scores}
    expected_scores = {
        str(uuid5(NAMESPACE_URL, f"{row['trace_id']}:{name}")): value
        for row in report["records"] for name, value in row["scores"].items() if value is not None
    }
    observations = [item for item in pages(client, "/api/public/v2/observations", fromStartTime=started,
                                          fields="core,basic,usage", environment=ENVIRONMENT)
                    if item["traceId"] in trace_ids]
    roots = [item["traceId"] for item in observations if not item["parentObservationId"]]
    root_ids = set(roots)
    span_ids = {(item["traceId"], item["id"]) for item in observations}
    orphans = [item for item in observations if item["parentObservationId"]
               and (item["traceId"], item["parentObservationId"]) not in span_ids]
    kinds = Counter(item["name"] for item in observations)
    if len(items) != len(trace_ids) or root_ids != trace_ids or len(roots) != len(trace_ids) or orphans or any(
        matched_scores.get(id_) != expected for id_, expected in expected_scores.items()
    ):
        raise RuntimeError(f"Langfuse is not reconciled yet. Items={len(items)}, roots={len(root_ids)}, "
                           f"scores={len(matched_scores.keys() & expected_scores.keys())}")
    return {"run_id": run_id, "experiment_items": len(items), "trace_roots": len(root_ids),
            "scores_verified": len(expected_scores), "observations": len(observations),
            "observation_counts": dict(kinds), "orphan_spans": len(orphans),
            "observations_with_token_usage": sum(bool(item.get("usageDetails")) for item in observations)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    local = commands.add_parser("run")
    local.add_argument("--out", type=Path, required=True)
    local.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    local.add_argument("--m1-evidence", type=Path, default=M1)
    local.add_argument("--m2-python", type=Path, default=DEFAULT_PYTHON)
    remote = commands.add_parser("publish")
    remote.add_argument("--out", type=Path, required=True)
    check = commands.add_parser("verify")
    check.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "run":
        print(json.dumps(run(args.out, args.root, args.m1_evidence, args.m2_python)["overall"], indent=2))
    elif args.command == "publish":
        print(json.dumps(publish(args.out, Langfuse()), indent=2))
    else:
        print(json.dumps(verify(args.out, Langfuse()), indent=2))


if __name__ == "__main__":
    main()
