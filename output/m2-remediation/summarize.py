from audit_support import OUT,ROOT,write
import json
from collections import Counter
from run_evaluation import measure

def read(p):return json.loads(p.read_bytes())
fresh=read(OUT/"fresh-evaluation-results.json")
data=read(OUT/"fresh-evaluation-dataset.json")["cases"]
old=read(ROOT/"output/m2-audit/evaluation_results.json")
reg=read(OUT/"evaluation_results.json")
perf=read(OUT/"performance-raw.json")
over=read(OUT/"fresh-performance.json")
answers=fresh["hybrid"]["records"]
raw=fresh["raw"]["records"]
raw_proposals=[]
for case,row in zip(data,raw):
    if case["action"]!="tools":continue
    proposals=[name for call in row["model_calls"] for name in call.get("proposal",[]) or []]
    correct=Counter(proposals)==Counter(c["tool"] for c in case["calls"])
    raw_proposals.append(correct)
failures=[dict(id=c["id"],expected_action=c["action"],expected_calls=c["calls"],actual_action=r["actual_action"],actual_calls=r.get("actual_calls"),
               expected_language=c["language"],text=r.get("response")) for c,r in zip(data,answers) if not r["answer_correct"]]
samples=[record for record in perf["samples"] if 'gpu_used_mib' in record]
warm=[row["latency_ms"] for row in reg["held_out"]["records"][1:]]
summary=dict(heldout_before=old["held_out"]["summary"],regression_after=reg["held_out"]["summary"],
    regression_fa100=reg["failure_end_to_end"]["summary"],fresh_hybrid=fresh["hybrid"]["summary"],
    fresh_raw=fresh["raw"]["summary"],raw_proposal_exact_tool_multiset=[sum(raw_proposals),len(raw_proposals)],
    fresh_misses=failures,operating=dict(regression_first_call=perf["first_call"],
          regression_warm_responses=measure(warm),warm_process_memory=over["samples"][-1],
          validation_and_composition=over["summary"],gpu_peak_mib=max(x["gpu_used_mib"] for x in samples),
          ram_available_min_mib=min(x["available_ram_mib"] for x in samples)),
    stability=dict(passed_route=sum(x["same_decision"] for x in reg["stability"]),passed_text=sum(x["same_text"] for x in reg["stability"]),
                   total=len(reg["stability"])))
write("acceptance-metrics.json",summary)
print(json.dumps({key:summary[key] for key in ("raw_proposal_exact_tool_multiset","fresh_misses","operating","stability")},ensure_ascii=False))
