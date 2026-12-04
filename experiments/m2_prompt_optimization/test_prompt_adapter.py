"""Verify prompt substitution with the original client and an intercepted local reply."""
from io import BytesIO
import json
from unittest import TestCase
from unittest.mock import Mock

from experiments.m2_intent_driven.prompts import response_schema
from m2_agent.prompts import ROUTER_SCHEMA, ROUTING
from .prompts import ORIGINAL
from .run import AVAILABLE_PROMPTS, PromptAdapter


class PromptAdapterTests(TestCase):
    def capture(self, variant, system, schema, budget):
        adapter=PromptAdapter(variant)
        adapter.original_opener=Mock()
        reply={"done":True,"message":{"content":"{}"}}
        adapter.original_opener.open.return_value=BytesIO(json.dumps(reply).encode())
        adapter.chat(system,"H1 or A2?",schema=schema,num_predict=budget)
        req,timeout=adapter.original_opener.open.call_args.args
        self.assertEqual(timeout,90)
        self.assertEqual(req.full_url,"http://127.0.0.1:11434/api/chat")
        return json.loads(req.data)

    def test_changes_only_semantic_system_text(self):
        schema=response_schema(("H1","A2"))
        retry="\nCorrect the invalid prior format. Use only allowed needs and supplied aliases."
        baseline=self.capture("original",ORIGINAL+retry,schema,180)
        self.assertEqual(baseline["model"],"qwen2.5:3b")
        self.assertEqual(baseline["options"],{"temperature":0,"num_ctx":4096,"num_predict":180})
        self.assertEqual(baseline["format"],schema)
        for name,prompt in AVAILABLE_PROMPTS.items():
            with self.subTest(variant=name):
                actual=self.capture(name,ORIGINAL+retry,schema,180)
                self.assertEqual(actual["messages"][0]["content"],prompt+retry)
                actual["messages"][0]=baseline["messages"][0]
                self.assertEqual(actual,baseline)

    def test_legacy_raw_prompt_stays_identical(self):
        baseline=self.capture("original",ROUTING,ROUTER_SCHEMA,72)
        for name in AVAILABLE_PROMPTS:
            self.assertEqual(self.capture(name,ROUTING,ROUTER_SCHEMA,72),baseline)
