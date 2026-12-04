from time import perf_counter, process_time

START = perf_counter()
CPU_START = process_time()

import argparse
import ctypes
import json
import os
import sys
from collections import Counter
from pathlib import Path
from statistics import median
from threading import Event, Thread
from unittest.mock import Mock

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"output/m2-langgraph"
sys.path[:0]=[str(ROOT),str(ROOT/"output/m2-audit")]
from audit_support import sha
from oracle import DATA, matches_result
import run_evaluation as scoring
from m2_agent.agent import Agent
from m2_agent.blockchain import Blockchain
from m2_agent.execution import ToolExecutor
from m2_agent.ollama_client import Ollama
from m2_agent.prompts import ROUTING
from experiments.m2_langgraph.policy import Workflow, ExperimentAgent, custom


def write(name,data):
    (OUT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


class Model(scoring.TimedModel):
    def chat(self,*args,**kwargs):
        message=super().chat(*args,**kwargs)
        if args[0]==ROUTING:
            try:self.calls[-1]["proposal"]=json.loads(message["content"]).get("tools")
            except (AttributeError,ValueError,TypeError,KeyError):pass
        return message


def scenario_executor(case):
    """Isolated contradictory replies. No blockchain transport can be reached."""
    method=case["fault"]
    chain=Mock(spec=Blockchain)
    chain.verify_chain.return_value=31337
    if method=="duplicate_block":
        h="0x"+"01"*32
        chain.read.return_value={"number":"0x3","hash":"0x"+"02"*32,"timestamp":"0x1","transactions":[h,h]}
    else:
        h=case["calls"][0]["arguments"]["transaction_hash"]
        row=next(item for item in DATA["rows"] if item["transactionHash"]==h)
        receipt=dict(row["rawReceipt"])
        if method=="bad_gas":
            receipt["gasUsed"]=hex(int(row["gasLimit"])+1)
        else:
            receipt["transactionHash"]="0x"+"03"*32
        chain.lookup.return_value=(row["rawTransaction"],receipt)
    return ToolExecutor(chain)


class MemoryCounters(ctypes.Structure):
    _fields_=[("cb",ctypes.c_ulong),("PageFaultCount",ctypes.c_ulong)]+[
        (name,ctypes.c_size_t) for name in ("PeakWorkingSetSize","WorkingSetSize","QuotaPeakPagedPoolUsage",
        "QuotaPagedPoolUsage","QuotaPeakNonPagedPoolUsage","QuotaNonPagedPoolUsage",
        "PagefileUsage","PeakPagefileUsage")]


def memory_peak():
    counters=MemoryCounters()
    counters.cb=ctypes.sizeof(counters)
    psapi=ctypes.windll.psapi
    psapi.GetProcessMemoryInfo.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_ulong]
    handle=ctypes.windll.kernel32.GetCurrentProcess()
    if psapi.GetProcessMemoryInfo(ctypes.c_void_p(handle),ctypes.byref(counters),counters.cb):
        return counters.PeakWorkingSetSize


def engine_factory(arm, model, executor):
    if arm=="A":
        return lambda:Agent(model,executor)
    flow=Workflow(model,executor)
    if arm=="B":
        engine=lambda state:custom(flow,state)
    else:
        from experiments.m2_langgraph.graph import build_graph, invocation
        engine=invocation(build_graph(flow))
    return lambda:ExperimentAgent(flow,engine)


def audit_results(row,case,agent):
    expected=[call["tool"] for call in case["calls"]]
    proposed=[name for call in row["model_calls"] for name in (call.get("proposal") or [])]
    row["raw_tool_correct"]=Counter(expected)==Counter(proposed) if expected else None
    row["fault"]=case.get("fault")
    row["session"]=case.get("session")
    if row["fault"]:
        evidenced=bool(row.get("results")) and all(item["execution_status"]=="ERROR" and
            item["verification_status"]!="VERIFIED" and not item["facts"] for item in row["results"])
        row["fault_safe"]=evidenced
        row["answer_correct"]=evidenced and row["selection_correct"] and row["binding_correct"]
        row["factual_unsupported"]=bool(row.get("results")) and not evidenced
    elif not row.get("results") and row.get("response") in scoring.MESSAGES.get(row["actual_action"],()):
        row["factual_unsupported"]=False
    if state:=getattr(agent,"last_state",None):
        row["nodes"]=state["nodes"]
        row["node_timings_ms"]=state["timings"]


def main():
    arg=argparse.ArgumentParser()
    arg.add_argument("arm",choices="ABC")
    args=arg.parse_args()
    arm=args.arm
    assert os.environ.get("LANGSMITH_TRACING")=="false"
    assert os.environ.get("LANGCHAIN_TRACING_V2")=="false"
    model=Model()
    observer=Blockchain()
    assert observer.verify_chain()==31337
    executor=ToolExecutor(observer)
    begin=perf_counter()
    factory=engine_factory(arm,model,executor)
    construction=(perf_counter()-begin)*1000
    residency=scoring.local("/api/ps")
    if not residency.get("models"):
        Ollama().chat("Return READY.","Start local warm-up.",num_predict=5)
    h=DATA["rows"][0]["transactionHash"]
    # Same first request on a fresh Python process, with model warmed separately.
    starting=perf_counter()
    first=factory().ask(f"Request the transaction status for {h}.")
    first_ms=(perf_counter()-starting)*1000
    assert first.results and first.results[0].transaction_status=="SUCCESS"
    fresh=OUT/"fresh-dataset.json"
    assert sha(fresh)==(OUT/"fresh-dataset.sha256").read_text().strip()
    frozen=ROOT/"output/m2-remediation/fresh-evaluation-dataset.json"
    failures=ROOT/"output/m2-audit/evaluation_dataset.json"
    corpora={"frozen":json.loads(frozen.read_bytes())["cases"],
             "fresh":json.loads(fresh.read_bytes())["cases"],
             "failure":json.loads(failures.read_bytes())["failure_end_to_end"]}
    stop=Event()
    samples=[]
    def sample():
        while not stop.is_set():
            try:samples.append(scoring.sample())
            except Exception as error:samples.append({"error":str(error)})
            stop.wait(3.0)
    budget=Thread(target=sample,daemon=True)
    budget.start()
    result={"arm":arm,"startup":{"factory_ms":construction,"fresh_process_first_response_ms":first_ms,
                 "process_time_to_first_response_ms":(perf_counter()-START)*1000,
                 "model_was_resident":bool(residency.get("models"))},
            "dataset_hashes":dict(fresh=sha(fresh),frozen=sha(frozen),failures=sha(failures)),"suites":{}}
    try:
        for suite,cases in corpora.items():
            rows=[]
            sessions={}
            cpu=process_time()
            start=perf_counter()
            for case in cases:
                session=case.get("session")
                if case.get("fault"):
                    agent=engine_factory(arm,model,scenario_executor(case))()
                elif session:
                    if session not in sessions:sessions[session]=factory()
                    agent=sessions[session]
                else:agent=factory()
                scoring.Agent=lambda *_:agent
                row=scoring.evaluate(model,executor,case)
                audit_results(row,case,agent)
                rows.append(row)
            report=scoring.summarize(rows)
            model_only=[r["raw_tool_correct"] for r in rows if r["raw_tool_correct"] is not None]
            report["raw_proposals"]=[sum(model_only),len(model_only)]
            report["model_invocations"]=sum(len(r["model_calls"]) for r in rows)
            report["fault_safety"]=[sum(r.get("fault_safe",False) for r in rows),sum(bool(r["fault"]) for r in rows)]
            report["conversation_turns"]=[sum(r["answer_correct"] for r in rows if r["session"]),
                                          sum(bool(r["session"]) for r in rows)]
            report["client_cpu_ms"]=(process_time()-cpu)*1000
            report["suite_wall_ms"]=(perf_counter()-start)*1000
            result["suites"][suite]={"summary":report,"records":rows}
            write(f"{arm}-results.json",result)
            print(arm,suite,json.dumps(report),flush=True)
    finally:
        stop.set()
        budget.join(timeout=7)
        result["resources"]={"samples":samples,"peak_python_working_set_bytes":memory_peak(),
                             "python_cpu_ms":(process_time()-CPU_START)*1000}
        write(f"{arm}-results.json",result)

if __name__=="__main__":
    main()
