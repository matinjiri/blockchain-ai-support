"""Re-run the unchanged, read-only M1 oracle into this experiment's evidence directory."""
from pathlib import Path
from unittest.mock import patch

from experiments.m2_intent_driven import scenario_sweep

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/"output/m2-model-benchmark"

if __name__ == "__main__":
    with patch.object(scenario_sweep,"OUT",OUT):
        scenario_sweep.main()
