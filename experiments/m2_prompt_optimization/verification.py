"""Repeat the independent chain evidence sweep without editing its original artifacts."""
from unittest.mock import patch

from experiments.m2_intent_driven import scenario_sweep
from .run import OUT

if __name__=="__main__":
    with patch.object(scenario_sweep,"OUT",OUT):
        scenario_sweep.main()
