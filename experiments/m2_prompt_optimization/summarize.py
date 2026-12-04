"""Compare prompt trials with historical scoring and supplemental semantic diagnostics."""
import argparse
import json
from pathlib import Path

from experiments.m2_model_benchmark.summarize import aggregate, group, patterns, read
from .prompts import VARIANTS

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/"output/m2-prompt-optimization"


def analyze(variant, heldout=False):
    base=OUT/variant
    if heldout:
        base=base/"heldout"
    report=read(base/"candidate-results.json")
    suite=report["suites"]["optimization-holdout" if heldout else "fresh216"]
    rows=suite["records"]
    calls=[call for row in rows for call in row["model_calls"]]
    samples=[s for s in report["resources"]["samples"] if "error" not in s]
    measured=[call["prompt_tokens"] for call in calls if type(call.get("prompt_tokens")) is int]
    result=group(rows)
    result["languages"]={lang:group([r for r in rows if r["language"]==lang]) for lang in ("en","fa")}
    result["prompt_tokens"]={"first":measured[0] if measured else None,"distribution":aggregate(measured)}
    result["resources"]={
        "peak_python_mib":report["resources"]["peak_python_working_set_bytes"]/2**20,
        "peak_host_used_mib":max((s["total_ram_mib"]-s["available_ram_mib"] for s in samples),default=None),
        "peak_vram_mib":max((s["gpu_used_mib"] for s in samples),default=None),
        "samples":[len(samples),len(report["resources"]["samples"])],
    }
    result["diagnostics"]=patterns(rows)
    result["sha256"]=suite["sha256"]
    return result


def rank(score):
    data=score["original_metrics"]
    diag=score["diagnostics"]["counts"]
    wrong_entity=diag.get("wrong_reference_same_tool",0)+diag.get("crossed_block_transaction_namespace",0)
    return (-data["unsupported"][0],data["selection"][0],data["binding"][0],data["clarification"][0],
            -wrong_entity,-data["response_ms"]["p95"])


def raw(root,suite):
    report=read(root/"legacy-results.json")["suites"][suite]["summary"]
    return {"all":report["raw_v1"],"languages":{lang:row["raw_v1"] for lang,row in report["languages"].items()}}


def main(heldout):
    arms={variant:analyze(variant) for variant in VARIANTS}
    winner=max(arms,key=lambda variant:rank(arms[variant]))
    summary={"selected":winner,"controlled":arms,"controlled_raw_v1":raw(OUT/"original","fresh216")}
    if heldout:
        summary["heldout"]=analyze(winner,heldout=True)
        summary["heldout_raw_v1"]=raw(OUT/winner/"heldout","optimization-holdout")
    (OUT/"comparison.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    (OUT/"selected.txt").write_text(winner+"\n",encoding="utf-8")
    for label, row in list(arms.items())+([("heldout",summary["heldout"])] if heldout else []):
        s=row["original_metrics"]
        print(label,{k:s[k] for k in ("semantic_first_correct","semantic_last_correct","selection","binding",
             "clarification","end_to_end","unsupported","fault_safe","incorrect_request_entity")},
             "json",row["json"],"multi",row["multi_intent"],
             "prompt",row["prompt_tokens"]["distribution"]["median"],
             "p50/p95",[round(s["response_ms"][key]) for key in ("median","p95")])
        print(row["diagnostics"]["counts"])
    print("selected",winner,"raw",summary["controlled_raw_v1"],summary.get("heldout_raw_v1"))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--heldout",action="store_true")
    main(cli.parse_args().heldout)
