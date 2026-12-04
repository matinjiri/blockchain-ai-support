"""Compare protected chain state and all pre-existing experiment and evidence files."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output/m2-model-benchmark"
sys.path.insert(0, str(ROOT/"output/m2-audit"))
from audit_support import snapshot, sha

REPORT = ROOT/"docs/M2_LOCAL_MODEL_BENCHMARK_REPORT.md"


def capture():
    state = snapshot()
    for folder in (ROOT/"output",ROOT/"experiments"):
        for child in folder.iterdir():
            if not child.is_dir() or child.name in {OUT.name,"m2_model_benchmark"}:
                continue
            for path in child.rglob("*"):
                if path.is_file() and not {"__pycache__","workspace"}.intersection(path.parts):
                    state["sha256"][str(path)] = sha(path)
    state["sha256"].pop(str(REPORT), None)
    return state


if __name__ == "__main__":
    state = capture()
    before_path = OUT/"protected-before.json"
    if sys.argv[1] == "before":
        with before_path.open("x", encoding="utf-8") as stream:
            json.dump(state, stream, indent=2)
    else:
        before = json.loads(before_path.read_bytes())
        comparison = dict(unchanged=state==before, blocks=len(state["block_hashes"]),
                          mined=len(state["mined_hashes"]), pending=len(state["pending_hashes"]),
                          height=state["height"], files=len(state["sha256"]), before=before, after=state)
        (OUT/"protected-comparison.json").write_text(json.dumps(comparison,indent=2),encoding="utf-8")
        print({k:v for k,v in comparison.items() if k not in {"before","after"}})
        assert comparison["unchanged"]
