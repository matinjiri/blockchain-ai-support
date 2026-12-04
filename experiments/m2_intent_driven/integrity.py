"""Read-only protected-chain and historical-file integrity check."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output/m2-intent-driven"
sys.path[:0] = [str(ROOT), str(ROOT / "output/m2-audit")]
from audit_support import snapshot, sha


def write(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(label):
    state = snapshot()
    for directory in ("output/m2-audit", "output/m2-remediation", "output/m2-langgraph", "output/m2-root-cause", "output/m2-targeted-remediation"):
        for file in sorted((ROOT / directory).rglob("*")):
            if file.is_file() and "__pycache__" not in file.parts:
                state["sha256"][str(file)] = sha(file)
    # This experiment's report is the sole intended write under docs.
    report = str(ROOT / "docs/M2_INTENT_DRIVEN_ARCHITECTURE_REPORT.md")
    state["sha256"].pop(report, None)
    if label == "before":
        write("protected-before.json", state)
    else:
        before = json.loads((OUT/"protected-before.json").read_bytes())
        result = {"unchanged": before == state, "height": state["height"],
                  "blocks": len(state["block_hashes"]), "mined": len(state["mined_hashes"]),
                  "pending": len(state["pending_hashes"]), "tracked_files": len(state["sha256"]),
                  "before": before, "after": state}
        write("protected-comparison.json", result)
        assert result["unchanged"]
        print({k:v for k,v in result.items() if k not in {"before","after"}})


if __name__ == "__main__":
    main(sys.argv[1])


