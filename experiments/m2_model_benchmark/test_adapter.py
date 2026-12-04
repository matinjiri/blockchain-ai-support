"""Check that the benchmark adapter preserves the frozen routing request."""
from io import BytesIO
import json
from unittest import TestCase
from unittest.mock import Mock

from .run import Adapter
from experiments.m2_intent_driven.prompts import SYSTEM, response_schema


class AdapterTests(TestCase):
    def test_only_model_and_thinking_differ(self):
        expected_schema = response_schema(("H1",))
        captures = {}
        wire_reply = {"done": True, "message": {"content": '{"intents":[]}'},
                      "eval_count": 7, "eval_duration": 1_000_000_000}
        for tag in ("qwen3:4b", "qwen2.5:3b"):
            adapter = Adapter(tag)
            adapter.original_opener = Mock()
            adapter.original_opener.open.return_value = BytesIO(json.dumps(wire_reply).encode())
            out = adapter.chat(SYSTEM,"What is the status of H1?",schema=expected_schema,num_predict=180)
            request, timeout = adapter.original_opener.open.call_args.args
            self.assertEqual(timeout,90)
            self.assertEqual(request.full_url,"http://127.0.0.1:11434/api/chat")
            self.assertEqual(out,wire_reply["message"])
            captures[tag] = json.loads(request.data)
        self.assertEqual(captures["qwen3:4b"].pop("model"),"qwen3:4b")
        self.assertEqual(captures["qwen2.5:3b"].pop("model"),"qwen2.5:3b")
        self.assertIs(captures["qwen3:4b"].pop("think"),False)
        self.assertEqual(captures["qwen3:4b"],captures["qwen2.5:3b"])
        body = captures["qwen2.5:3b"]
        self.assertEqual(body["format"],expected_schema)
        self.assertEqual(body["options"],{"temperature":0,"num_ctx":4096,"num_predict":180})
        self.assertEqual(body["messages"][0]["content"],SYSTEM)
