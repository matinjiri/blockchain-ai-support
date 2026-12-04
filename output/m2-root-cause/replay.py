"""Replay frozen routing decisions only. No blockchain adapter is constructed."""
import json
import re
import sys
from pathlib import Path
from collections import Counter
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from experiments.m2_langgraph.policy import Workflow, contract_intent
from m2_agent.context import Conversation
from m2_agent.hybrid import CUES
from m2_agent.ollama_client import Ollama
from m2_agent.prompts import ROUTER_SCHEMA, ROUTING
from m2_agent.execution import ToolExecutor
from m2_agent.response import fact_lines

BASE=ROOT/"output/m2-langgraph"
FILENAMES=("fresh-dataset.json","B-results.json","A-results.json","C-results.json","comparative-summary.json")
before={name:sha256((BASE/name).read_bytes()).hexdigest() for name in FILENAMES}
cases=json.loads((BASE/FILENAMES[0]).read_bytes())["cases"]
records=json.loads((BASE/"B-results.json").read_bytes())["suites"]["fresh"]["records"]
by_id={r["id"]:r for r in records}
tool_cases=[c for c in cases if c["action"]=="tools"]
selection={c["id"] for c in tool_cases if not by_id[c["id"]]["selection_correct"]}
binding={c["id"] for c in tool_cases if not by_id[c["id"]]["binding_correct"]}
raw_fail={c["id"] for c in tool_cases if by_id[c["id"]]["raw_tool_correct"] is False}

class Recorded:
    def __init__(self,proposals):
        self.proposals=iter(proposals)
        self.calls=[]
    def chat(self,system,user,**kwargs):
        self.calls.append({"same_routing_prompt":system==ROUTING,"user_content":user})
        return {"content":json.dumps({"tools":next(self.proposals)})}

def normalize_args(args):
    return {k:v.lower() if isinstance(v,str) and v.startswith("0x") else v for k,v in args.items()}

def expected_response(case):
    evidence=[]
    for spec in case["calls"]:
        candidate=None
        for row in records:
            for call,result in zip(row["actual_calls"],row.get("results",[])):
                if call["tool"]==spec["tool"] and normalize_args(call["arguments"])==normalize_args(spec["arguments"]) and result["execution_status"]=="OK":
                    candidate=result
                    break
            if candidate:
                break
        if candidate is None and spec["tool"]=="get_rejected_attempt":
            candidate=ToolExecutor(None).execute(spec["tool"],spec["arguments"]).model_dump(mode="json")
        assert candidate,case["id"]
        from m2_agent.schemas import Result
        evidence.append(Result.model_validate_json(json.dumps(candidate,ensure_ascii=False)))
    return "\n".join(fact_lines(evidence,case["language"]))

def main(live):
    traces=[]
    client=Ollama() if live else None
    for case in cases:
        identifier=case["id"]
        if identifier not in selection|binding|raw_fail:
            continue
        recorded=by_id[identifier]
        earlier=[]
        context=Conversation()
        prev_tool=None
        if case.get("session"):
            for previous in cases[:cases.index(case)]:
                if previous.get("session")!=case["session"]:
                    continue
                prior=by_id[previous["id"]]
                earlier.append({"id":previous["id"],"question":previous["question"],"response":prior["response"],
                                "action":prior["actual_action"],"calls":prior["actual_calls"]})
                successful=[call for call,result in zip(prior["actual_calls"],prior["results"]) if result["execution_status"]=="OK"]
                context.clear()
                if len(successful)==1:
                    context.previous=successful[0]["arguments"]
                    prev_tool=successful[0]["tool"]
                else:prev_tool=None
        proposals=[call["proposal"] for call in recorded["model_calls"] if call.get("proposal") is not None]
        model=Recorded(proposals)
        flow=Workflow(model,None)
        state=flow.initial(case["question"],context,prev_tool)
        stage={}
        for name in ("normalize","intent","extract","select","correct","validate"):
            state.update(getattr(flow,name)(state))
            stage[name]={"action":state["action"],"error":state["error"],"calls":state["calls"],"selected":state["selected"]}
            if state["action"]!="tools":
                break
        masked=state["masked"]
        matches={name:sorted({m.group() for m in cue.finditer(masked)}) for name,cue in CUES.items() if cue.search(masked)}
        traces.append(dict(id=identifier,language=case["language"],question=case["question"],history=earlier,
                expected_calls=case["calls"],actual_calls=recorded["actual_calls"],actual_action=recorded["actual_action"],
                actual_response=recorded["response"],
                expected_response=expected_response(case) if identifier in selection|binding else None,
                original_parsed_proposals=proposals,original_model_metadata=recorded["model_calls"],
                post_policy_selection=state["selected"],stages=stage,masked=masked,cues=matches,
                identifier_types=state["types"],identifiers=state["identifiers"],clauses=state["clauses"],
                replayed_action=state["action"],replayed_calls=state["calls"],
                routing_inputs=model.calls))
    assert all((row["replayed_action"],row["replayed_calls"])==(row["actual_action"],row["actual_calls"]) for row in traces)
    if live:
        for row in traces:
            replay=[]
            for context in row["routing_inputs"]:
                assert context["same_routing_prompt"],row["id"]
                try:
                    result=client.chat(ROUTING,context["user_content"],schema=ROUTER_SCHEMA,num_predict=72)
                    replay.append({"input":context["user_content"],"message":result})
                except Exception as error:
                    replay.append({"input":context["user_content"],"error":str(error)})
            row["new_ollama_replay"]=replay
            print(row["id"],[(json.loads(r["message"]["content"]).get("tools") if "message" in r else r["error"]) for r in replay],flush=True)
    def breakdown(group):return dict(Counter(c["language"] for c in tool_cases if c["id"] in group))
    metrics={"total_by_language":breakdown({c["id"] for c in tool_cases}),"selection_failures":sorted(selection),
      "binding_failures":sorted(binding),"intersection":sorted(selection&binding),
      "raw_misses_by_language":breakdown(raw_fail),"raw_corrected_by_language":breakdown(raw_fail-selection),
      "raw_unresolved_by_language":breakdown(raw_fail&selection),"python_introduced_by_language":breakdown(selection-raw_fail),
      "raw_corrected_ids":sorted(raw_fail-selection),"raw_unresolved_ids":sorted(raw_fail&selection),
      "python_introduced_ids":sorted(selection-raw_fail)}
    assert before=={name:sha256((BASE/name).read_bytes()).hexdigest() for name in FILENAMES}
    (OUT/"diagnostics.json").write_text(json.dumps({"metrics":metrics,"records":traces,"original_sha256":before},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(metrics))

if __name__=="__main__":main("--ollama" in sys.argv)
