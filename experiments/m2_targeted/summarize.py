"""Summarize immutable benchmark results and recheck explicit V2 fan-out semantics."""
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"output/m2-targeted-remediation"
sys.path.insert(0,str(ROOT))
from m2_agent.hybrid import BOTH, ORDINAL
from m2_agent.response import fact_lines
from m2_agent.schemas import Result

TX={"get_transaction_status","get_transaction","get_transaction_receipt","calculate_transaction_fee","analyze_transaction_failure"}
SOURCES={
 "audit120":("output/m2-audit/evaluation_dataset.json","held_out"),
 "failure100":("output/m2-audit/evaluation_dataset.json","failure_end_to_end"),
 "remediation222":("output/m2-remediation/fresh-evaluation-dataset.json","cases"),
 "comparative236":("output/m2-langgraph/fresh-dataset.json","cases"),
 "fresh210":("output/m2-targeted-remediation/fresh-dataset.json","cases"),
}
def read(path):return json.loads(path.read_bytes())
def v2(row,case):
    counts=Counter()
    for call in row["model_calls"]:
        if "proposal" not in call:
            continue
        text=call["user"]
        hashes=len(set(re.findall(r"\bHASH_\d+\b",text)))
        expand=1<hashes<=3 and BOTH.search(text) and not ORDINAL.search(text)
        for name in call["proposal"]:
            counts[name]+=hashes if expand and name in TX else 1
    return counts==Counter(call["tool"] for call in case["calls"])


def main():
    sources={name:read(ROOT/file)[key] for name,(file,key) in SOURCES.items()}
    diag=read(ROOT/"output/m2-root-cause/diagnostics.json")["metrics"]
    summary={}
    for arm in ("baseline","candidate"):
        data=read(OUT/f"{arm}-results.json")
        summaries={}
        operational=data["resources"]
        resources=[x for x in operational["snapshots"] if "gpu_used_mib" in x]
        for suite,entry in data["suites"].items():
            rows=entry["records"]
            cases=sources[suite]
            assert len(rows)==len(cases)
            raws=[(r,c) for r,c in zip(rows,cases,strict=True) if c["action"]=="tools"]
            value=entry["summary"].copy()
            value["raw_v2"]=[sum(v2(r,c) for r,c in raws),len(raws)]
            raw_good=[r for r,c in raws if r["raw_v1"]]
            raw_bad=[r for r,c in raws if not r["raw_v1"]]
            value["wrong_override_audit"]=[sum(bool(r["overrides"]) and not r["targeted_validation_v2"] for r in raw_good),len(raw_good)]
            value["joint_v2"]=[sum(r["targeted_validation_v2"] for r,c in raws),len(raws)]
            value["raw_errors_without_override"]=[sum(not r["overrides"] and not r["targeted_validation_v2"] for r in raw_bad),len(raw_bad)]

            for lang in ("en","fa"):
                subset=[(r,c) for r,c in raws if c["language"]==lang]
                value["languages"][lang]["raw_v2"]=[sum(v2(r,c) for r,c in subset),len(subset)]
            # Ordered complete sections from entity-bound evidence must reach the user as-is.
            result_rows=[(r,c) for r,c in zip(rows,cases,strict=True) if r.get("results")]
            matching=0
            for row,case in result_rows:
                evidence=[Result.model_validate_json(json.dumps(v,ensure_ascii=False)) for v in row["results"]]
                expected="\n".join(fact_lines(evidence,"fa" if "لغو" in case["question"] else case["language"]))
                if row["response"]==expected:
                    matching+=1
            value["ordered_entity_render"]=[matching,len(result_rows)]
            summaries[suite]=value
        summary[arm]={"suites":summaries,"memory":{"peak_python_working_set_mib":operational["peak_python_working_set_bytes"]/2**20,
          "gpu_peak_mib":max(x["gpu_used_mib"] for x in resources),
          "ram_available_min_mib":min(x["available_ram_mib"] for x in resources)}}
    candidate=read(OUT/"candidate-results.json")
    baseline=read(OUT/"baseline-results.json")
    comp={r["id"]:r for r in candidate["suites"]["comparative236"]["records"]}
    old={r["id"]:r for r in baseline["suites"]["comparative236"]["records"]}
    targets=diag["intersection"]
    evidence={i:{"baseline":old[i],"candidate":comp[i]} for i in targets}
    heldout={c["id"]:c for c in sources["fresh210"]}
    misses=[{"case":heldout[r["id"]],"actual":r} for r in candidate["suites"]["fresh210"]["records"] if not r["answer_correct"]]
    output={"metrics":summary,"targeted_nine":{"pass":sum(comp[i]["targeted_validation_v2"] for i in targets),"cases":evidence},
      "retained_31":{"pass":sum(comp[i]["targeted_validation_v2"] for i in diag["raw_corrected_ids"]),
                     "misses":[i for i in diag["raw_corrected_ids"] if not comp[i]["targeted_validation_v2"]]},
      "fresh_misses":misses}
    (OUT/"acceptance-summary.json").write_text(json.dumps(output,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    for arm,r in summary.items():
        print(arm,r["memory"])
        for name,s in r["suites"].items():
            print(name,{k:s[k] for k in ("selection","binding","clarification","raw_v1","raw_v2","end_to_end",
                 "correct_preserved","incorrect_corrected","correct_incorrectly_overridden","incorrect_unresolved",
                 "overrides","model_invocations","safe_rejections","fault_safety","conversation","ordered_entity_render")})
        print("LANGUAGE",r["suites"]["fresh210"]["languages"])
    print("NINE",output["targeted_nine"]["pass"],"31",output["retained_31"])
    for row in misses:
        c=row["case"]; r=row["actual"]
        print(c["id"],c["question"],"=>",r["actual_action"],[call["tool"] for call in r.get("actual_calls",[])],r["raw_proposals"])

if __name__=="__main__":main()
