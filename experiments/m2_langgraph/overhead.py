"""Measure incremental scheduling overhead without Ollama or a socket transport."""
import ast
import json
import math
import os
from pathlib import Path
from statistics import median
from time import perf_counter
from datetime import UTC,datetime

os.environ["LANGSMITH_TRACING"]="false"
os.environ["LANGCHAIN_TRACING_V2"]="false"

from m2_agent.entities import bind_result
from m2_agent.schemas import Result
from .policy import ExperimentAgent, Workflow, custom
from .graph import build_graph, invocation

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"output/m2-langgraph"

class Model:
    def chat(self,*args,**kwargs):
        return {"content":'{"tools":["get_transaction_status"]}'}

class StaticExecutor:
    def execute(self,tool,args):
        result=Result(tool=tool,execution_status="OK",chain_id=31337,
                     transaction_hash=args["transaction_hash"],transaction_status="PENDING",
                     evidence_source="LIVE_RPC",verification_status="VERIFIED",
                     observed_at=datetime.now(UTC),duration_ms=0.0)
        return result.model_copy(update={"entity":bind_result(result,args)})

def main():
    workflow=Workflow(Model(),StaticExecutor())
    query="Read the transaction status for 0x"+"a1"*32+"."
    before=perf_counter()
    compiled=build_graph(workflow)
    compile_ms=(perf_counter()-before)*1000
    arms={"B":ExperimentAgent(workflow,lambda state:custom(workflow,state)),
          "C":ExperimentAgent(workflow,invocation(compiled))}
    samples={arm:[] for arm in arms}
    for i in range(520):
        for arm in ("BC" if i%2==0 else "CB"):
            began=perf_counter()
            answer=arms[arm].ask(query)
            elapsed=(perf_counter()-began)*1000
            assert answer.results[0].transaction_status=="PENDING"
            if i>=20:samples[arm].append(elapsed)
    timing={arm:{"n":len(x),"median_ms":median(x),
                "p95_ms":sorted(x)[math.ceil(.95*len(x))-1],"max_ms":max(x)} for arm,x in samples.items()}
    files={}
    for p in ["m2_agent/agent.py","m2_agent/hybrid.py","m2_agent/routing.py",
              "experiments/m2_langgraph/policy.py","experiments/m2_langgraph/graph.py"]:
        code=(ROOT/p).read_text(encoding="utf-8")
        files[p]={"nonblank_noncomment_lines":sum(bool(line.strip()) and not line.lstrip().startswith("#") for line in code.splitlines()),
                  "branch_nodes":sum(isinstance(node,(ast.If,ast.For,ast.While,ast.ExceptHandler,ast.IfExp))
                                     for node in ast.walk(ast.parse(code)))}
    a=set((ROOT/"requirements-m2.txt").read_text().splitlines())
    c=set((ROOT/"experiments/m2_langgraph/requirements.lock.txt").read_text().splitlines())
    result={"latency":timing,"compile_ms":compile_ms,"complexity_by_file":files,
            "m2_pins":len(a),"experimental_pins":len(c),"extra_pins":sorted(c-a),"missing_original_pins":sorted(a-c)}
    (OUT/"orchestration-overhead.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result))

if __name__=="__main__":main()
