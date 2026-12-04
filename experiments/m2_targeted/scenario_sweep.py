"""Check all M1 records through each orchestrator using a fixed tool proposer."""
from pathlib import Path
from collections import Counter
import json,os,sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"output/m2-targeted-remediation"
sys.path[:0]=[str(ROOT),str(ROOT/"output/m2-audit")]
from oracle import DATA, matches_result
from m2_agent.blockchain import Blockchain
from m2_agent.execution import ToolExecutor
from .benchmark import agent_for

class Proposer:
    operation=""
    def chat(self,*args,**kwargs):
        return {"content":json.dumps({"tools":[self.operation]})}

def main():
    model=Proposer()
    executor=ToolExecutor(Blockchain())
    all_results={}
    for arm in ("baseline","candidate"):
        factory=lambda:agent_for(arm,model,executor)
        counters=Counter()
        errors=[]
        for item in DATA["rows"]:
            expected=item["observedOutcome"]
            h=item["transactionHash"]
            if expected=="REJECTED":
                name="get_rejected_attempt"
                question=f"Read the recorded rejection attempt for {item['scenarioId']}."
                args={"identifier":item["scenarioId"]}
            elif expected=="FAILED":
                name="analyze_transaction_failure"
                question=f"Explain why transaction {h} failed during execution."
                args={"transaction_hash":h}
            else:
                name="get_transaction_status"
                question=f"Check the status of transaction {h}."
                args={"transaction_hash":h}
            model.operation=name
            result=factory().ask(question)
            good=(len(result.calls)==1 and result.calls[0]=={"tool":name,"arguments":args}
                  and len(result.results)==1 and matches_result(result.results[0],name,args)
                  and result.results[0].transaction_status==expected)
            if not good:errors.append({"scenario":item["scenarioId"],"action":result.action,"calls":result.calls})
            counters["scenarios"]+=int(good)
            if expected=="FAILED":
                counters["failure_reasons"]+=int(good and result.results[0].failure_reason["name"]==item["verifiedFailureReason"]["name"])
            if expected in {"SUCCESS","FAILED"}:
                model.operation="calculate_transaction_fee"
                fee=factory().ask(f"Calculate the execution fee paid for transaction {h}.")
                correct=(len(fee.results)==1 and matches_result(fee.results[0],model.operation,args)
                         and fee.results[0].facts.get("fee_wei")==item["transactionFeeWei"])
                counters["fees"]+=int(correct)
                if not correct:errors.append({"scenario":item["scenarioId"],"fee":fee.text})
        all_results[arm]={"counts":dict(counters),"mismatches":errors}
        print(arm,dict(counters),len(errors),flush=True)
    (OUT/"orchestrator-scenario-sweep.json").write_text(json.dumps(all_results,indent=2)+"\n",encoding="utf-8")
    assert not any(r["mismatches"] for r in all_results.values())

if __name__=="__main__":main()
