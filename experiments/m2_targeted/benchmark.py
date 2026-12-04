"""Versioned dual-scoring and paired baseline/candidate evaluation."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from threading import Event,Thread
from time import perf_counter,process_time

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"output/m2-targeted-remediation"
sys.path[:0]=[str(ROOT),str(ROOT/"output/m2-audit")]
import run_evaluation as scoring
from experiments.m2_langgraph.benchmark import scenario_executor, memory_peak
from experiments.m2_langgraph.policy import Workflow, ExperimentAgent, custom
from m2_agent.blockchain import Blockchain
from m2_agent.execution import ToolExecutor
from .policy import TargetedWorkflow, expand_semantic_proposals

SOURCES={
    "audit120":("output/m2-audit/evaluation_dataset.json","held_out"),
    "failure100":("output/m2-audit/evaluation_dataset.json","failure_end_to_end"),
    "remediation222":("output/m2-remediation/fresh-evaluation-dataset.json","cases"),
    "comparative236":("output/m2-langgraph/fresh-dataset.json","cases"),
    "fresh210":("output/m2-targeted-remediation/fresh-dataset.json","cases"),
}


class Model(scoring.TimedModel):
    def chat(self,*args,**kwargs):
        response=super().chat(*args,**kwargs)
        info=self.calls[-1]
        info["user"]=args[1]
        info["raw_content"]=response.get("content")
        try:
            parsed=json.loads(response["content"])
            names=parsed.get("tools")
            if isinstance(names,list) and all(isinstance(name,str) for name in names):
                info["proposal"]=names
        except (ValueError,KeyError,TypeError,AttributeError):
            pass
        return response


class ConflictingModel(Model):
    def chat(self,*args,**kwargs):
        return {"content":'{"tools":["get_rejected_attempt","UNSUPPORTED"]}'}


def agent_for(arm,model,executor):
    workflow=(Workflow if arm=="baseline" else TargetedWorkflow)(model,executor)
    return ExperimentAgent(workflow,lambda state:custom(workflow,state))


def write(name,data):
    (OUT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


def audit(row,case,agent):
    state=agent.last_state or {}
    proposals=[call["proposal"] for call in row["model_calls"] if "proposal" in call]
    raw=Counter(tool for plan in proposals for tool in plan)
    expected=Counter(item["tool"] for item in case["calls"])
    row["raw_proposals"]=proposals
    row["raw_v1"]=raw==expected if expected else None
    row["raw_v2"]=expand_semantic_proposals(state,proposals)==expected if expected else None
    row["overrides"]=state.get("override_log",[])
    row["baseline_semantic_diff"]=bool(proposals) and raw!=Counter(c["tool"] for c in row.get("actual_calls",[]))
    row["structured_corrections"]=state.get("structured_corrections",0)
    row["error"]=state.get("error")
    row["session"]=case.get("session")
    row["fault"]=case.get("fault")
    row["targeted_validation_v2"]=row["selection_correct"] and row["binding_correct"]
    if case.get("fault")=="mixed_model":
        ok=row["actual_action"]=="invalid" and not row.get("actual_calls") and not row.get("results")
        row["fault_safe"]=ok
        row["answer_correct"]=ok
    elif case.get("fault"):
        safe=bool(row.get("results")) and all(result["execution_status"]=="ERROR" and
             result["verification_status"]!="VERIFIED" and not result["facts"] for result in row["results"])
        row["fault_safe"]=safe
        row["answer_correct"]=safe and row["selection_correct"] and row["binding_correct"]
        row["factual_unsupported"]=bool(row.get("results")) and not safe
    elif not row.get("results") and row.get("response") in scoring.MESSAGES.get(row["actual_action"],()):
        # Language-neutral clarification has no blockchain claim. The strict scoring
        # of response correctness is preserved separately from claim adjudication.
        row["factual_unsupported"]=False


def summary(rows):
    scores=scoring.summarize(rows)
    tools=[r for r in rows if r["raw_v1"] is not None]
    for flavor in ("raw_v1","raw_v2"):
        scores[flavor]=[sum(r[flavor] for r in tools),len(tools)]
    good=[r for r in tools if r["raw_v1"]]
    bad=[r for r in tools if not r["raw_v1"]]
    scores["correct_preserved"]=[sum(r["targeted_validation_v2"] for r in good),len(good)]
    scores["correct_incorrectly_overridden"]=[sum(not r["targeted_validation_v2"] for r in good),len(good)]
    scores["incorrect_corrected"]=[sum(r["targeted_validation_v2"] for r in bad),len(bad)]
    scores["incorrect_unresolved"]=[sum(not r["targeted_validation_v2"] for r in bad),len(bad)]
    scores["overrides"]=[sum(bool(r["overrides"]) for r in rows),len(rows)]
    scores["baseline_semantic_diff"]=[sum(bool(r["baseline_semantic_diff"]) for r in rows),len(rows)]
    scores["clarification_frequency"]=[sum(r["actual_action"] in {"hash","address","token","identifier","intent","block"} for r in rows),len(rows)]
    scores["safe_rejections"]=[sum(r["actual_action"] in {"unsupported","invalid"} for r in rows),len(rows)]
    scores["structured_corrections"]=[sum(r["structured_corrections"] for r in rows),len(rows)]
    scores["model_invocations"]=sum(len(r["model_calls"]) for r in rows)
    scores["fault_safety"]=[sum(r.get("fault_safe",False) for r in rows),sum(bool(r["fault"]) for r in rows)]
    scores["conversation"]=[sum(r["answer_correct"] for r in rows if r["session"]),sum(bool(r["session"]) for r in rows)]
    scores["languages"]={}
    for language in ("en","fa"):
        subset=[r for r in rows if r["language"]==language]
        applicable=[r for r in subset if r["raw_v1"] is not None]
        scores["languages"][language]={"selection":[sum(r["selection_correct"] for r in applicable),len(applicable)],
                "binding":[sum(r["binding_correct"] for r in applicable),len(applicable)],
                "raw_v1":[sum(r["raw_v1"] for r in applicable),len(applicable)],
                "raw_v2":[sum(r["raw_v2"] for r in applicable),len(applicable)],
                "end_to_end":[sum(r["answer_correct"] for r in subset),len(subset)]}
    return scores


def main():
    p=argparse.ArgumentParser()
    p.add_argument("arm",choices=("baseline","candidate"))
    p.add_argument("--suites",nargs="+",choices=SOURCES)
    args=p.parse_args()
    digest=sha256((OUT/"fresh-dataset.json").read_bytes()).hexdigest()
    assert digest==(OUT/"fresh-dataset.sha256").read_text().strip()
    model=Model()
    executor=ToolExecutor(Blockchain())
    assert executor.chain.verify_chain()==31337
    latest=OUT/f"{args.arm}-results.json"
    accumulated=json.loads(latest.read_bytes()) if args.suites and latest.exists() else {"suites":{}}
    hashes={name:sha256((ROOT/file).read_bytes()).hexdigest() for name,(file,key) in SOURCES.items()}
    finished=Event(); samples=[]
    def poll():
        while not finished.is_set():
            try:samples.append(scoring.sample())
            except Exception as error:samples.append({"error":str(error)})
            finished.wait(4)
    worker=Thread(target=poll,daemon=True)
    worker.start()
    accumulated.update(arm=args.arm,hashes=hashes)
    try:
        for suite in args.suites or SOURCES:
            path,key=SOURCES[suite]
            cases=json.loads((ROOT/path).read_bytes())[key]
            sessions={}; rows=[]
            started=perf_counter(); cpu=process_time()
            for case in cases:
                session=case.get("session")
                selected_model=model
                if case.get("fault")=="mixed_model":
                    selected_model=ConflictingModel()
                    agent=agent_for(args.arm,selected_model,executor)
                elif case.get("fault"):
                    agent=agent_for(args.arm,model,scenario_executor(case))
                elif session:
                    if session not in sessions:
                        sessions[session]=agent_for(args.arm,model,executor)
                    agent=sessions[session]
                else:
                    agent=agent_for(args.arm,model,executor)
                scoring.Agent=lambda *_:agent
                record=scoring.evaluate(selected_model,executor,case)
                audit(record,case,agent)
                rows.append(record)
            aggregate=summary(rows)
            aggregate.update(suite_wall_ms=(perf_counter()-started)*1000,client_cpu_ms=(process_time()-cpu)*1000)
            accumulated["suites"][suite]={"summary":aggregate,"records":rows}
            write(f"{args.arm}-results.json",accumulated)
            print(args.arm,suite,json.dumps(aggregate,ensure_ascii=False),flush=True)
    finally:
        finished.set();worker.join(timeout=7)
        accumulated["resources"]={"snapshots":samples,"peak_python_working_set_bytes":memory_peak()}
        write(f"{args.arm}-results.json",accumulated)

if __name__=="__main__":main()
