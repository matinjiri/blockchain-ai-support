"""Run a fixed, limited V4 checkpoint regression against local read-only evidence."""
from hashlib import sha256
import json
from pathlib import Path

from experiments.m2_intent_driven import benchmark
from experiments.m2_intent_driven.summarize import crossed_namespace
from audit_support import snapshot
from m2_agent.blockchain import Blockchain
from m2_agent.execution import ToolExecutor

from .prompts import V3, V4
from .run import OUT, ROOT, PromptAdapter, TAG

EVIDENCE = ROOT/"output/m2-checkpoint"
REGRESSIONS = {
    "en-group-6-5","fa-group-4-1","fa-group-4-4","fa-group-5-1",
    "fa-group-13-1","fa-group-13-2","fa-group-13-5",
    "en-group-10-3","en-group-13-2","fa-group-5-2","fa-group-12-2",
    "en-edge-6","fa-edge-6","en-ambiguous","fa-ambiguous",
}
CONTROLS = {
    "en-group-1-2","en-group-6-2","en-group-13-1","fa-group-13-3",
    "fa-group-14-2","fa-group-11-3","en-edge-8","fa-edge-8",
    "en-bad-receipt","fa-model-conflict",
    "en-session-1-1","en-session-1-2","fa-session-2-1","fa-session-2-2",
}


def read(path):
    return json.loads(path.read_bytes())


def chain_state():
    state = snapshot()
    fields = ("chain_id","height","block_hashes","mined_hashes","pending_hashes")
    protected = {key:state[key] for key in fields}
    protected["m1_sha256"] = sha256((ROOT/"output/m1-dataset.json").read_bytes()).hexdigest()
    return protected


def smoke_cases():
    data = read(ROOT/"output/m1-dataset.json")
    by_id={row["scenarioId"]:row for row in data["rows"]}
    tx=by_id["success-054"]["transactionHash"]
    holder=by_id["success-001"]["recipient"]
    token=data["deployments"]["token"]["address"]
    tests=(
        ("native-fa","fa",f"تو کیف پول {holder} چقدر اتر مونده؟","get_balance",{"address":holder}),
        ("token-fa","fa",f"برای توکن به نشانی {token}، داراییِ حساب {holder} را به واحد توکن اعلام کنید.","get_token_balance",{"address":holder,"token_address":token}),
        ("nonce-fa","fa",f"لطفاً عدد نانسِ تراکنش با شناسهٔ {tx} را از رکورد تراکنش استخراج بفرمایید.","get_transaction",{"transaction_hash":tx}),
        ("status-en","en",f"Can you confirm that transaction {tx} made it into the chain?","get_transaction_status",{"transaction_hash":tx}),
    )
    return [
        {"id":case_id,"language":language,"question":question,"action":"tools",
         "calls":[{"tool":tool,"arguments":args}]}
        for case_id,language,question,tool,args in tests
    ]


def metrics(rows):
    result=benchmark.summary(rows)
    result["wrong_entities"]=sum(r["incorrect_request_entity"] or bool(crossed_namespace(r)) for r in rows)
    result["unresolved_requests_executed"]=sum(r["expected_action"]=="intent" and bool(r.get("actual_calls")) for r in rows)
    return result


def main():
    EVIDENCE.mkdir(exist_ok=True)
    previous=read(OUT/"v3/heldout/candidate-results.json")["suites"]["optimization-holdout"]["records"]
    v3={row["id"]:row for row in previous}
    manifest=OUT/"heldout-dataset.json"
    digest=sha256(manifest.read_bytes()).hexdigest()
    assert (OUT/"heldout-dataset.sha256").read_text().strip()==digest
    assert (OUT/"v3-prompt.txt").read_bytes()==V3.encode()
    cases=[case for case in read(manifest)["cases"] if case["id"] in REGRESSIONS | CONTROLS]
    assert {case["id"] for case in cases}==REGRESSIONS | CONTROLS
    before=chain_state()
    model,executor=PromptAdapter("v4"),ToolExecutor(Blockchain())
    assert executor.chain.verify_chain()==31337
    model.chat("Return a JSON acknowledgment.","Ready?",schema={"type":"object"},num_predict=16)
    sessions={}
    grouped={"regression":[],"controls":[],"smoke":[]}
    for case in [*cases,*smoke_cases()]:
        active=model
        selected_executor=executor
        if case.get("fault")=="mixed_model":
            active=benchmark.ConflictingModel("candidate")
        elif case.get("fault"):
            selected_executor=benchmark.scenario_executor(case)
        session=case.get("session")
        if session and session in sessions:
            agent=sessions[session]
        else:
            agent=benchmark.factory("candidate",active,selected_executor)
            if session:
                sessions[session]=agent
        benchmark.scoring.Agent=lambda *_:agent
        row=benchmark.scoring.evaluate(active,selected_executor,case)
        benchmark.evidence(case,row,agent,"candidate")
        group="regression" if case["id"] in REGRESSIONS else "controls" if case["id"] in CONTROLS else "smoke"
        grouped[group].append(row)
    after=chain_state()
    assert before==after
    report={
        "model":TAG,"prompt":"v4","known_case_dataset_sha256":digest,"v4_prompt_sha256":sha256(V4.encode()).hexdigest(),
        "protected": {"unchanged":True,"before":before,"after":after},
        "groups": {name:{"v4":metrics(rows),"records":rows} for name,rows in grouped.items()},
    }
    for name in ("regression","controls"):
        report["groups"][name]["v3_archived"]=metrics([v3[row["id"]] for row in grouped[name]])
    (EVIDENCE/"v4-prompt.txt").write_bytes(V4.encode())
    (EVIDENCE/"limited-evaluation.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    for name,result in report["groups"].items():
        print(name, {arm:{key:summary[key] for key in ("selection","binding","clarification","end_to_end","wrong_entities","unresolved_requests_executed")}
                     for arm,summary in result.items() if arm!="records"})


if __name__=="__main__":
    main()
