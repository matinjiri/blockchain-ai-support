"""Freeze live evidence, then capture the unchanged agent sequentially."""
import argparse
from collections import Counter
from datetime import datetime, UTC
import hashlib
import json
from math import ceil
from pathlib import Path
from statistics import median

from m34_integration.__main__ import application
from m34_integration.m2_bridge import DEFAULT_PYTHON
from m3_rag.model import Embedder
from m3_rag.sufficiency import canonical
from m4.config import PROJECT
from m4.evaluate import pages
from m4.instrument import instrument
from m4.langfuse import Langfuse
from m4.scoring import Oracle, sources
from m4.telemetry import ENVIRONMENT, attr

QUESTIONS = Path(__file__).with_name("questions.json")
ROOT = PROJECT / ".m3"
MODES = {
    "status": "get_transaction_status", "diagnosis": "analyze_transaction_failure",
    "receipt": "get_transaction_receipt", "fee": "calculate_transaction_fee",
    "transaction": "get_transaction",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_new(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(document, file, ensure_ascii=False, indent=2)
        file.write("\n")


def chain_identity(oracle):
    head = oracle.read("eth_getBlockByNumber", "latest", False)
    pending = oracle.read("eth_getBlockByNumber", "pending", False)
    return {"chain_id": 31337, "height": int(head["number"], 16), "head_hash": head["hash"],
            "pending_transaction_hashes": pending["transactions"]}


def prior_questions():
    def visit(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key in {"question", "query"} and isinstance(child, str):
                    yield child
                else:
                    yield from visit(child)
        elif isinstance(value, list):
            for child in value:
                yield from visit(child)

    paths = [*PROJECT.glob("m3_rag/*.json"), PROJECT / "m4" / "cases.json",
             *PROJECT.glob("docs/m34-evidence/*.json"), *PROJECT.glob("docs/m4-evidence/*.json")]
    return {canonical(question) for path in paths for question in visit(json.loads(path.read_bytes()))}


def transaction_expectation(oracle, scenario, mode):
    tx_hash = scenario["transactionHash"]
    tool = MODES[mode]
    call = {"tool": tool, "arguments": {"transaction_hash": tx_hash}}
    handle = {**call, "scenario_id": scenario["scenarioId"]}
    if mode == "diagnosis":
        receipt = oracle.read("eth_getTransactionReceipt", tx_hash)
        if receipt["transactionHash"] != tx_hash or int(receipt["status"], 16) != 0:
            raise RuntimeError(f"No matching failure receipt for {scenario['scenarioId']}")
        reason = scenario["verifiedFailureReason"]
        if not reason or reason.get("source") != "debug_traceTransaction":
            raise RuntimeError("The independently verified replay did not record a trace-backed reason")
        handle.update(status="FAILED", facts={"receipt_status": 0}, failure_reason=reason,
                      provenance="Matching live receipt plus independently verified replay trace")
    elif mode == "transaction":
        tx = oracle.read("eth_getTransactionByHash", tx_hash)
        if tx["hash"] != tx_hash:
            raise RuntimeError("Missing or substituted transaction")
        status = oracle.expected({**call, "tool": "get_transaction_status"}).status
        handle.update(status=status, facts={"sender": tx["from"], "recipient": tx["to"],
                                           "value_wei": str(int(tx["value"], 16))})
    else:
        expected = oracle.expected(call)
        if expected.status != scenario["observedOutcome"]:
            raise RuntimeError(f"Live status differs from verified replay for {scenario['scenarioId']}")
        handle.update(status=expected.status, facts=expected.fields)
    return handle


def freeze(dataset_path, output, root=ROOT):
    labeled = json.loads(QUESTIONS.read_bytes())
    dataset = json.loads(dataset_path.read_bytes())
    oracle = Oracle()
    identity = chain_identity(oracle)
    if identity["height"] != 202 or len(identity["pending_transaction_hashes"]) != 20:
        raise RuntimeError("Expected the independently verified M1 scenario baseline on the read-only relay")
    pool = {row["scenarioId"]: row for row in dataset["rows"]}
    pins = sources(root)
    previous = prior_questions()
    used = set()
    frozen = []
    for template in labeled["cases"]:
        case = {**template}
        identifiers = {}
        tool_evidence = None
        if tx := case.pop("transaction", None):
            row = pool[tx["scenario"]]
            identifiers["tx"] = row["transactionHash"]
            if tx["mode"] == "negative-reference":
                if oracle.read("eth_getTransactionByHash", identifiers["tx"])["hash"] != identifiers["tx"]:
                    raise RuntimeError("Negative-control identifier is not present locally")
            else:
                tool_evidence = transaction_expectation(oracle, row, tx["mode"])
        if height := case.pop("block", None):
            identifiers["block"] = height
            call = {"tool": "get_block", "arguments": {"block": height}}
            tool_evidence = {**call, "facts": oracle.expected(call).fields}
        question = case["question"].format(**identifiers)
        normalized = canonical(question)
        if normalized in used or normalized in previous or canonical(case["question"]) in previous:
            raise ValueError(f"Duplicate or previously evaluated question: {case['id']}")
        used.add(normalized)
        case["question"] = question
        case["expected_tool_evidence"] = tool_evidence
        if doc := case.get("documentation"):
            doc["sources"] = []
            for alternatives in doc["sections"]:
                found = {}
                for metadata in pins[doc["scope"]].values():
                    section = metadata["section_id"]
                    if section in alternatives:
                        found.setdefault(section, {"section": section, "title": metadata["section_title"],
                                                   "url": metadata["source_url"]})
                if set(found) != set(alternatives):
                    raise ValueError(f"Missing expected source section for {case['id']}")
                doc["sources"].append(list(found.values()))
        frozen.append(case)
    if len(frozen) != 60 or len({c["id"] for c in frozen}) != 60:
        raise ValueError("Expected 60 unique labeled cases")
    if Counter(c["register"] for c in frozen) != {"English": 30, "Standard Persian": 15, "Colloquial Persian": 15}:
        raise ValueError("Unexpected register distribution")
    if sorted(Counter(c["category"] for c in frozen).values()) != [10] * 6:
        raise ValueError("Unexpected category distribution")
    if chain_identity(oracle) != identity:
        raise RuntimeError("The chain changed during evidence collection")
    json_new(output, {"baseline": labeled["baseline"], "frozen_utc": datetime.now(UTC).isoformat(),
                      "questions_sha256": sha(QUESTIONS), "m1_dataset_sha256": sha(dataset_path),
                      "m1_replay_run_id": dataset["runId"], "chain": identity, "cases": frozen})
    print(sha(output))


def run(frozen_path, digest, directory, root=ROOT):
    if sha(frozen_path) != digest:
        raise ValueError("Frozen review evidence digest does not match")
    frozen = json.loads(frozen_path.read_bytes())
    oracle = Oracle()
    if chain_identity(oracle) != frozen["chain"]:
        raise RuntimeError("Active local chain differs from the frozen review snapshot")
    app = instrument(application(root, DEFAULT_PYTHON, root / "m34" / "unused-m43.jsonl"), DEFAULT_PYTHON)
    if app.application.model is None or app.application.evidence is None:
        raise RuntimeError("Pinned models and both RAG collections are required")
    Embedder().embed(["Ethereum transaction receipt"])
    app.application.model.chat("Reply with OK.", "Warm-up.", num_predict=4)
    directory.mkdir(parents=True, exist_ok=False)
    started = datetime.now(UTC).isoformat()
    rows = []
    with (directory / "traces.jsonl").open("x", encoding="utf-8", newline="\n") as traces:
        for case in frozen["cases"]:
            result, bundle = app.record(case["question"])
            root = bundle["resourceSpans"][0]["scopeSpans"][0]["spans"][0]
            root["attributes"].append(attr("langfuse.observation.metadata.m43_case_id", case["id"]))
            rows.append({"case_id": case["id"], **result})
            traces.write(json.dumps(bundle, ensure_ascii=False, separators=(",", ":")) + "\n")
            print(case["id"], result["route"], (result["retrieval"] or {}).get("status"), flush=True)
    if chain_identity(oracle) != frozen["chain"]:
        raise RuntimeError("The chain changed during review capture")
    latency = sorted(r["end_to_end_ms"] for r in rows)
    summary = {"count": len(rows), "routes": dict(Counter(r["route"] for r in rows)),
               "gate_outcomes": dict(Counter((r["retrieval"] or {}).get("status", "NOT_RUN") for r in rows)),
               "gate_reasons": dict(Counter(r["retrieval"]["reason"] for r in rows if r["retrieval"])),
               "tool_calls": sum(len((r["m2"] or {}).get("calls", [])) for r in rows),
               "citations": sum(len(r["citations"]) for r in rows),
               "latency_ms": {"median": median(latency), "p95_nearest_rank": latency[ceil(len(latency) * 0.95) - 1],
                              "max": latency[-1]}}
    json_new(directory / "actual-answers.json", {"frozen_sha256": digest, "started_utc": started,
                                                "summary": summary, "answers": rows})
    print(json.dumps(summary, indent=2))


def publish(directory, answers_path):
    client = Langfuse()
    record = json.loads(answers_path.read_bytes())
    ids = {row["request_id"] for row in record["answers"]}
    bundle_ids = set()
    with (directory / "traces.jsonl").open(encoding="utf-8") as file:
        for line in file:
            bundle = json.loads(line)
            root = bundle["resourceSpans"][0]["scopeSpans"][0]["spans"][0]
            if root["traceId"] not in ids or root["traceId"] in bundle_ids:
                raise ValueError("Unexpected or duplicate trace in the capture")
            client.traces(bundle)
            bundle_ids.add(root["traceId"])
    if ids != bundle_ids:
        raise ValueError("Trace capture does not cover every response")
    print(json.dumps({"submitted_traces": len(bundle_ids)}))


def verify(answers_path):
    client = Langfuse()
    record = json.loads(answers_path.read_bytes())
    ids = {row["request_id"] for row in record["answers"]}
    rows = [r for r in pages(client, "/api/public/v2/observations", fromStartTime=record["started_utc"],
                             fields="core,basic", environment=ENVIRONMENT) if r["traceId"] in ids]
    roots = [r["traceId"] for r in rows if not r["parentObservationId"]]
    span_ids = {(r["traceId"], r["id"]) for r in rows}
    orphans = [r for r in rows if r["parentObservationId"] and
               (r["traceId"], r["parentObservationId"]) not in span_ids]
    if set(roots) != ids or len(roots) != 60 or orphans:
        raise RuntimeError(f"Langfuse readback found {len(roots)} review trace roots")
    print(json.dumps({"trace_roots": len(roots), "observations": len(rows), "orphan_spans": len(orphans),
                      "human_scores_uploaded": 0}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    freeze_cmd = commands.add_parser("freeze")
    freeze_cmd.add_argument("--dataset", type=Path, required=True)
    freeze_cmd.add_argument("--out", type=Path, required=True)
    run_cmd = commands.add_parser("run")
    run_cmd.add_argument("--frozen", type=Path, required=True)
    run_cmd.add_argument("--sha256", required=True)
    run_cmd.add_argument("--out", type=Path, required=True)
    upload = commands.add_parser("publish")
    upload.add_argument("--dir", type=Path, required=True)
    upload.add_argument("--answers", type=Path, required=True)
    check = commands.add_parser("verify")
    check.add_argument("--answers", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "freeze":
        freeze(args.dataset, args.out)
    elif args.command == "run":
        run(args.frozen, args.sha256, args.out)
    elif args.command == "publish":
        publish(args.dir, args.answers)
    else:
        verify(args.answers)


if __name__ == "__main__":
    main()
