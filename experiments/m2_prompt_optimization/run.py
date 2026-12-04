"""Evaluate only a system prompt substitution in the sealed intent architecture."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from experiments.m2_intent_driven import benchmark
from experiments.m2_model_benchmark.run import Adapter
from .prompts import ORIGINAL, V4, VARIANTS

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/"output/m2-prompt-optimization"
BASE = ROOT/"output/m2-intent-driven"
TAG = "qwen2.5:3b"
AVAILABLE_PROMPTS = {**VARIANTS, "v4": V4}


class PromptAdapter(Adapter):
    def __init__(self, variant):
        super().__init__(TAG)
        self.variant = variant

    def chat(self, system, *args, **kwargs):
        if system.startswith(ORIGINAL):
            system = AVAILABLE_PROMPTS[self.variant] + system[len(ORIGINAL):]
        answer = super().chat(system,*args,**kwargs)
        self.calls[-1]["system_prompt_sha256"] = sha256(system.encode()).hexdigest()
        return answer


def run(variant, mode):
    assert (OUT/"protected-before.json").is_file()
    directory = OUT/variant
    if mode=="heldout":
        directory = directory/"heldout"
    directory.mkdir(parents=True,exist_ok=True)
    for name in ("fresh-dataset.json","fresh-dataset.sha256"):
        contents=(BASE/name).read_bytes()
        path=directory/name
        if path.exists():
            assert path.read_bytes()==contents
        else:
            path.write_bytes(contents)
    for name,system in VARIANTS.items():
        (OUT/f"{name}-prompt.txt").write_bytes(system.encode("utf-8"))
    sources=dict(benchmark.SOURCES)
    suite="fresh216"
    if mode=="heldout":
        target=OUT/"heldout-dataset.json"
        digest=(OUT/"heldout-dataset.sha256").read_text().strip()
        assert sha256(target.read_bytes()).hexdigest()==digest
        sources["optimization-holdout"]=(str(target),"cases")
        suite="optimization-holdout"
    if mode=="raw" and variant!="original":
        raise ValueError("The original raw-tool path is a single shared control.")
    # Common warmup keeps model load outside measured semantic request latency.
    warm=Adapter(TAG)
    warm.chat("Return an acknowledgment in JSON.","Ready?",schema={"type":"object"},num_predict=16)
    arm="legacy" if mode=="raw" else "candidate"
    with patch.multiple(benchmark,Model=lambda:PromptAdapter(variant),OUT=directory,SOURCES=sources):
        benchmark.run(arm,(suite,))
    if mode=="heldout":
        # Shared historical compatibility prompt, independent of the selected semantic arm.
        with patch.multiple(benchmark,Model=lambda:PromptAdapter("original"),OUT=directory,SOURCES=sources):
            benchmark.run("legacy",(suite,))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("variant",choices=tuple(VARIANTS))
    parser.add_argument("--mode",choices=("controlled","raw","heldout"),default="controlled")
    args=parser.parse_args()
    run(args.variant,args.mode)
