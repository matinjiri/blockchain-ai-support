from audit_support import OUT,write,sha
import run_evaluation as eval
from m2_agent.agent import Agent
from m2_agent.blockchain import Blockchain
from m2_agent.execution import ToolExecutor
from m2_agent.hybrid import route_hybrid
from m2_agent.routing import route_plan
from m2_agent.context import tokenize
import m2_agent.execution as execution
import m2_agent.agent as agent_module
from unittest.mock import patch
from threading import Thread,Event
from time import perf_counter
from collections import Counter
import json,re

class RawAgent(Agent):
    def route(self,question):
        with patch.object(agent_module,"route_hybrid",route_plan):
            return super().route(question)

class Tap(eval.TimedModel):
    def chat(self,*args,**kwargs):
        result=super().chat(*args,**kwargs)
        try:
            self.calls[-1]["proposal"]=json.loads(result["content"]).get("tools")
        except (ValueError,TypeError,AttributeError,KeyError):
            pass
        return result

def extraction(q):
    explicit=re.findall(r"(?<!\w)0x[\w]+|\brejected-\d+",q,re.I)
    if not explicit:return None
    _,values,_=tokenize(q)
    actual=[v for v in values.values() if isinstance(v,str) and v.startswith(("0x","rejected-"))]
    return actual==explicit

def main():
    data=OUT/"fresh-evaluation-dataset.json"
    assert sha(data)==(OUT/"fresh-evaluation-frozen.sha256").read_text().strip().lower()
    cases=json.loads(data.read_bytes())["cases"]
    exe=ToolExecutor(Blockchain())
    performance=[]
    done=Event()
    def poll():
        while not done.is_set():
            try:performance.append(eval.sample())
            except Exception as error:performance.append({"error":str(error)})
            done.wait(1.5)
    worker=Thread(target=poll,daemon=True)
    worker.start()
    original_verify, original_compose = execution.verify_pair, agent_module.compose
    overhead={"evidence_validation":[],"response_composition":[]}
    def wrap(function, name):
        def timed(*args,**kwargs):
            start=perf_counter()
            try:return function(*args,**kwargs)
            finally:overhead[name].append((perf_counter()-start)*1000)
        return timed
    result={}
    try:
        for name,kind in [("hybrid",Agent),("raw",RawAgent)]:
            model=Tap()
            sessions={}
            rows=[]
            for c in cases:
                session=c.get("session")
                if session:
                    if session not in sessions:sessions[session]=kind(model,exe)
                    agent=sessions[session]
                else:agent=kind(model,exe)
                eval.Agent=lambda *_:agent
                if name=="hybrid":
                    with patch.object(execution,"verify_pair",wrap(original_verify,"evidence_validation")), patch.object(agent_module,"compose",wrap(original_compose,"response_composition")):
                        row=eval.evaluate(model,exe,c)
                else:
                    row=eval.evaluate(model,exe,c)
                proposed=[t for entry in row["model_calls"] for t in (entry.get("proposal") or [])]
                actual=[call["tool"] for call in row.get("actual_calls",[])]
                row["identifier_extraction_correct"]=extraction(c["question"])
                row["corrected"]=None if not proposed or c["action"]!="tools" else Counter(proposed)!=Counter(actual)
                if not row.get("results") and row.get("response") in agent_module.MESSAGES.get(row["actual_action"],()):
                    # A localized clarification is factual-claim-free even on a bare language-neutral literal.
                    row["factual_unsupported"]=False
                rows.append(row)
                print(name,c["id"],row["actual_action"],row["selection_correct"],row["binding_correct"],row["answer_correct"],flush=True)
            summary=eval.summarize(rows)
            for field in ("identifier_extraction_correct","corrected"):
                checks=[row[field] for row in rows if row[field] is not None]
                summary[field]=[sum(checks),len(checks)]
            bound=[row for row,c in zip(rows,cases) if c["action"]=="tools" and row["selection_correct"]]
            summary["binding_when_tool_selected"]=[sum(row["binding_correct"] for row in bound),len(bound)]
            result[name]={"summary":summary,"records":rows}
            write("fresh-evaluation-results.json",{"dataset_sha256":sha(data),**result})
            print(name,json.dumps(summary),flush=True)
    finally:
        done.set();worker.join(timeout=7)
        write("fresh-performance.json",{"samples":performance,"instrumentation_ms":overhead,
            "summary":{key:eval.measure(items) for key,items in overhead.items()}})

if __name__=="__main__":main()
