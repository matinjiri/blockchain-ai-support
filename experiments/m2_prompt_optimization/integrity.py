"""Protect the chain and every prior experiment using the existing read-only audit."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

from experiments.m2_model_benchmark import integrity

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/"output/m2-prompt-optimization"
REPORT = ROOT/"docs/M2_PROMPT_OPTIMIZATION_REPORT.md"

if __name__ == "__main__":
    with patch.multiple(integrity, OUT=OUT, REPORT=REPORT):
        state = integrity.capture()
    for path in (ROOT/"experiments/m2_prompt_optimization").glob("*.py"):
        state["sha256"].pop(str(path), None)
    before_file = OUT/"protected-before.json"
    if sys.argv[1]=="before":
        with before_file.open("x",encoding="utf-8") as stream:
            json.dump(state,stream,indent=2)
    else:
        before = json.loads(before_file.read_bytes())
        comparison = dict(unchanged=state==before, chain_id=state["chain_id"], height=state["height"],
                          blocks=len(state["block_hashes"]), mined=len(state["mined_hashes"]),
                          pending=len(state["pending_hashes"]), files=len(state["sha256"]),
                          before=before, after=state)
        (OUT/"protected-comparison.json").write_text(json.dumps(comparison,indent=2),encoding="utf-8")
        print({k:v for k,v in comparison.items() if k not in {"before","after"}})
        assert comparison["unchanged"]
