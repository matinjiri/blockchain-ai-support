from pathlib import Path
import json

root=Path.cwd()
out=root/"output/m2-langgraph"
all_arms={arm:json.loads((out/f"{arm}-results.json").read_bytes()) for arm in "ABC"}
summary={}
for arm,data in all_arms.items():
    memory=data["resources"]
    samples=[s for s in memory["samples"] if "gpu_used_mib" in s]
    summary[arm]={"startup":data["startup"],"peak_python_working_set_mib":memory["peak_python_working_set_bytes"]/2**20,
      "python_cpu_ms":memory["python_cpu_ms"],"gpu_peak_mib":max(s["gpu_used_mib"] for s in samples),
      "system_ram_min_available_mib":min(s["available_ram_mib"] for s in samples),
      "suites":{name:suite["summary"] for name,suite in data["suites"].items()}}
parity={}
for s in ("fresh","frozen","failure"):
    pairs=list(zip(all_arms["B"]["suites"][s]["records"],all_arms["C"]["suites"][s]["records"],strict=True))
    assert all(b["id"]==c["id"] for b,c in pairs)
    parity[s]={"n":len(pairs),"same_decision":sum((b["actual_action"],b["actual_calls"])==(c["actual_action"],c["actual_calls"]) for b,c in pairs),
      "same_text":sum(b["response"]==c["response"] for b,c in pairs)}
def case_result(s,ids):
    return {arm:[{k:row[k] for k in ("id","expected_action","actual_action","actual_calls","answer_correct")} for row in data["suites"][s]["records"] if row["id"] in ids]
        for arm,data in all_arms.items()}
not_corrected=[{k:r[k] for k in ("id","expected_action","actual_action","actual_calls","selection_correct","binding_correct","answer_correct")}
               for r in all_arms["B"]["suites"]["fresh"]["records"] if not r["answer_correct"]]
doc={"metrics":summary,"B_C_behavioral_parity":parity,
     "root_cause_replays":case_result("frozen",{"en-standard-8-6","fa-standard-7-2"}),"fresh_remaining":not_corrected}
(out/"comparative-summary.json").write_text(json.dumps(doc,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
for arm,r in summary.items():
    print(arm,r["startup"],"resource",r["peak_python_working_set_mib"],r["python_cpu_ms"],r["gpu_peak_mib"],r["system_ram_min_available_mib"])
    for suite,x in r["suites"].items():
        print(suite,x["model_invocations"],x["client_cpu_ms"],x["response_ms"],"context",x["conversation_turns"])
print(json.dumps(doc["B_C_behavioral_parity"]))
print(json.dumps(doc["root_cause_replays"]))
print(json.dumps(doc["fresh_remaining"],ensure_ascii=False))
