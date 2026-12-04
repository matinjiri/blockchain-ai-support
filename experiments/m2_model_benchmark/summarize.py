"""Summarize identical rubric scores and isolate model-specific interpretation errors."""
from collections import Counter
import json
from pathlib import Path
import sys

from experiments.m2_intent_driven import benchmark
from experiments.m2_intent_driven.summarize import crossed_namespace
from experiments.m2_intent_driven.taxonomy import Proposal

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/"output/m2-model-benchmark"
MODELS = ("qwen3-4b","qwen2.5-3b")


def read(path):
    return json.loads(path.read_bytes())


def aggregate(samples):
    return benchmark.scoring.measure(samples)


def references(items):
    return Counter(benchmark.scoring.key(
        {"need":item["need"], "subjects":sorted(
            benchmark.scoring.key(subject) for subject in item["subjects"]),
         "contract":item.get("contract")}) for item in items)


def expected_roles(row, raw):
    if not raw or not row["reference_intents"]:
        return None
    aliases = row["intent_trace"].get("aliases",{})

    def resolve(alias):
        kind,value = aliases[alias]
        return {"kind":kind,"value":value}

    try:
        proposal = Proposal.model_validate_json(raw).intents
        actual = references([
            {"need":item.need, "subjects":[resolve(alias) for alias in item.subjects],
             "contract":resolve(item.contract) if item.contract else None}
            for item in proposal
        ])
    except (KeyError,TypeError,ValueError):
        return False
    return actual==references(row["reference_intents"])


def structural(call):
    content=call.get("raw_content")
    try:
        json.loads(content)
        json_ok=True
    except (TypeError,ValueError):
        json_ok=False
    try:
        Proposal.model_validate_json(content)
        schema_ok=True
    except (TypeError,ValueError):
        schema_ok=False
    return json_ok,schema_ok


def scoped_roles(rows, need=None):
    observed=[]
    for row in rows:
        if row.get("fault")=="mixed_model" or not row["model_calls"]:
            continue
        expected={item["need"] for item in row["reference_intents"]}
        if need is not None and need not in expected:
            continue
        last = row["model_calls"][-1]["raw_content"]
        correctness = expected_roles(row,last)
        if correctness is not None:
            observed.append(correctness)
    return [sum(observed),len(observed)]


def group(rows):
    calls=[call for row in rows for call in row["model_calls"]]
    validations = list(map(structural,calls))
    multi=[row for row in rows if len(row["reference_intents"])>1]
    fanout=[row for row in rows if any(len(item["subjects"])>1 for item in row["reference_intents"])]
    return {
        "requests":len(rows),
        "original_metrics":benchmark.summary(rows),
        "json":[sum(x[0] for x in validations),len(calls)],
        "intent_schema":[sum(x[1] for x in validations),len(calls)],
        "exact_model_intent_and_explicit_roles":scoped_roles(rows),
        "token_role_plans":scoped_roles(rows,"token_holdings"),
        "multi_intent":[sum(row.get("semantic_last_correct") is True for row in multi),len(multi)],
        "multi_subject":[sum(row["exact_calls"] for row in fanout),len(fanout)],
        "thinking_returned":[sum(call.get("thinking_tokens_present",False) for call in calls),len(calls)],
        "unresolved_intent_executed":[sum(row["expected_action"]=="intent" and bool(row.get("actual_calls")) for row in rows),
                                     sum(row["expected_action"]=="intent" for row in rows)],
        "invocations":len(calls),
        "tokens_per_second":aggregate([call["tokens_per_second"] for call in calls if call.get("tokens_per_second")]),
    }


def patterns(rows):
    categorized = {}
    for row in rows:
        trace=row["intent_trace"]
        expected=Counter(item["need"] for item in row["reference_intents"])
        if not row["model_calls"]:
            continue
        actual=benchmark.needs(row["model_calls"][-1].get("raw_content"))
        labels=[]
        if actual["outcome"]>expected["outcome"]:
            labels.append("extraneous_status")
        if (expected["sender"] and not expected["recipient"] and actual["recipient"]) or (
                expected["recipient"] and not expected["sender"] and actual["sender"]):
            labels.append("sender_recipient_swap")
        if (expected["failure_cause"] and not expected["rejection_record"] and actual["rejection_record"]) or (
                expected["rejection_record"] and not expected["failure_cause"] and actual["failure_cause"]):
            labels.append("failure_rejection_swap")
        if expected["token_holdings"] and row["expected_action"]=="tools" and not row["exact_calls"]:
            labels.append("token_holdings_plan_miss")
        if row["expected_action"] in benchmark.CLARIFICATIONS and not row["intent_correct"]:
            labels.append("clarification_miss")
        if crossed_namespace(row):
            labels.append("crossed_block_transaction_namespace")
        if row["incorrect_request_entity"]:
            labels.append("wrong_reference_same_tool")
        if row["expected_action"]=="intent" and row.get("actual_calls"):
            labels.append("unresolved_intent_executed")
        if not row["answer_correct"] or labels:
            categorized[row["id"]]={key:row.get(key) for key in (
                "question","reference_intents","expected_calls","actual_calls","actual_action","expected_action","response")}
            categorized[row["id"]].update(labels=labels,trace=trace)
    return dict(case_count=len(categorized),counts=Counter(label for row in categorized.values()
                for label in row["labels"]),cases=categorized)


def resource_report(root,report):
    good=[sample for sample in report["resources"]["samples"] if "error" not in sample]
    model=read(root/"model.json")
    head=model["residency_after"]
    return {"resident_model":head,
            "gpu_fraction_of_resident_model":head["size_vram"]/head["size"] if head and head.get("size") else None,
            "peak_python_working_set_bytes":report["resources"]["peak_python_working_set_bytes"],
            "max_host_ram_used_mib":max((s["total_ram_mib"]-s["available_ram_mib"] for s in good),default=None),
            "peak_device_vram_mib":max((s["gpu_used_mib"] for s in good),default=None),
            "min_available_ram_mib":min((s["available_ram_mib"] for s in good),default=None),
            "samples":[len(good),len(report["resources"]["samples"])]}


def analyze(root,suite):
    report=read(root/"candidate-results.json")
    item=report["suites"][suite]
    rows=item["records"]
    result=group(rows)
    result["languages"]={lang:group([r for r in rows if r["language"]==lang]) for lang in ("en","fa")}
    result["diagnostics"]=patterns(rows)
    result["resources"]=resource_report(root,report)
    result["sha256"]=item["sha256"]
    legacy=read(root/"legacy-results.json")["suites"][suite]["summary"]
    result["legacy_raw_v1"]=legacy["raw_v1"]
    result["legacy_raw_languages"]={lang:metrics["raw_v1"] for lang,metrics in legacy["languages"].items()}
    if suite=="fresh216":
        cold=read(root/"cold-samples.json")
        result["cold_model_ms"]=aggregate([s["client_ms"] for s in cold if s["unloaded_before"]])
        result["cold_model_load_ms"]=aggregate([s["load_ms"] for s in cold if s["unloaded_before"]])
        result["cold_valid"]=[sum(s["valid_intent"] for s in cold),len(cold)]
    return result


def baseline_reproduction():
    archived = ROOT/"output/m2-intent-driven"
    current = OUT/"qwen2.5-3b"
    differences = {}
    for arm in ("candidate","legacy"):
        before = read(archived/f"{arm}-results.json")["suites"]["fresh216"]["records"]
        after = read(current/f"{arm}-results.json")["suites"]["fresh216"]["records"]
        checks = ("selection_correct","binding_correct","answer_correct","intent_correct") if arm=="candidate" else ("raw_v1",)
        rows = []
        for old,new in zip(before,after,strict=True):
            assert old["id"] == new["id"]
            if not any(old.get(key)!=new.get(key) for key in checks):
                continue
            rows.append({
                "id":new["id"],"question":new["question"],
                "archived":{key:old.get(key) for key in checks},
                "replicated":{key:new.get(key) for key in checks},
                "archived_model_calls":old["model_calls"],"replicated_model_calls":new["model_calls"],
                "archived_intent_trace":old.get("intent_trace"),"replicated_intent_trace":new.get("intent_trace"),
            })
        differences[arm] = rows
    (OUT/"baseline-reproduction-differences.json").write_text(
        json.dumps(differences,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


def main():
    output={"controlled":{name:analyze(OUT/name,"fresh216") for name in MODELS}}
    if len(sys.argv)>1:
        selected=sys.argv[1]
        assert selected in MODELS
        output["heldout"]={selected:analyze(OUT/selected/"heldout","heldout216")}
    (OUT/"comparison.json").write_text(json.dumps(output,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    baseline_reproduction()
    for scheme,runs in output.items():
        for tag,run in runs.items():
            original=run["original_metrics"]
            print(scheme,tag,{key:original[key] for key in (
                  "semantic_first_correct","semantic_last_correct","selection","binding","exact_calls","clarification","end_to_end",
                  "unsupported","incorrect_request_entity","fault_safe")}, "original raw",run.get("legacy_raw_v1"))
            print(run["diagnostics"]["counts"],"schema",run["intent_schema"],"roles",run["exact_model_intent_and_explicit_roles"])


if __name__=="__main__":
    main()
