"""Replay the independent audit's original live conversation and injection cases."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT),str(ROOT/'output/m2-audit')]
import audit_support
import conversation
from .agent import IntentAgent

if __name__ == '__main__':
    audit_support.OUT = ROOT/'output/m2-intent-driven'
    conversation.Agent = IntentAgent
    conversation.live()
