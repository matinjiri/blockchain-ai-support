from audit_support import ROOT,OUT,snapshot,sha,write
import json
from pathlib import Path
from m2_agent.execution import ToolExecutor
from m2_agent.blockchain import Blockchain

def main():
    before=json.loads((OUT/"state-before.json").read_bytes())
    after=snapshot()
    shared=set(before["sha256"])&set(after["sha256"])
    changes=sorted(p for p in shared if before["sha256"][p]!=after["sha256"][p])
    allowed={"m2_agent","m2_tests","docs","README.md","AGENTS.md",".gitignore"}
    unexpected=[path for path in changes if not Path(path).is_relative_to(ROOT)
          or Path(path).relative_to(ROOT).parts[0] not in allowed]
    missing=sorted(set(before["sha256"])-set(after["sha256"]))
    preserved_paths={path:before["sha256"][path] for path in shared if
                     not Path(path).is_relative_to(ROOT) or (
                     Path(path).relative_to(ROOT).parts[0] not in allowed)}
    baseline=json.loads((OUT/"pre/original-audit-hashes.json").read_bytes())
    audit_failures=[r["path"] for r in baseline if sha(ROOT/r["path"])!=r["sha256"].lower()]
    chain={key:before[key]==after[key] for key in ("chain_id","height","block_hashes","mined_hashes","pending_hashes")}
    original_sha=sha(ROOT/"output/m1-dataset.json")
    report=dict(chain_checks=chain,before=before,after=after,unchanged_protected_files=len(preserved_paths),
                original_audit_file_count=len(baseline),audit_failures=audit_failures,expected_changes=changes,
                unexpected_changes=unexpected,missing=missing,original_dataset_sha256=original_sha)
    assert original_sha=="338cf9b832e78fc0e547fd62081581fc3b57276369435d55dec9d11b41011b10"
    assert all(chain.values()) and not audit_failures and not unexpected and not missing
    write("state_preservation.json",report)
    print(json.dumps({k:v for k,v in report.items() if k not in {"before","after","expected_changes"}}))
    exe=ToolExecutor(Blockchain())
    count=0
    for dataset in sorted((ROOT/"output/m1-remediation/final-runs").glob("run-*.json")):
        data=json.loads(dataset.read_bytes())
        for row in data["rows"]:
            if exchange:=row.get("rejectionEvidence"):
                query={"identifier": exchange["request"]["id"],"run_id":data["runId"]}
                result=exe.execute("get_rejected_attempt",query)
                assert result.transaction_status=="REJECTED" and result.transaction_hash is None
                assert result.facts["scenario_id"]==row["scenarioId"]
                count+=1
    write("historical-registry-check.json",{"correlated_rejections_verified":count})
    assert count==40

if __name__=="__main__":main()
