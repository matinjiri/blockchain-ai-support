import json
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .errors import AgentError

MODEL = "qwen2.5:3b"
CHAT_URL = "http://127.0.0.1:11434/api/chat"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Ollama:
    def __init__(self):
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def chat(self, system, user, *, schema=None, tools=None, num_predict=200):
        body = {"model": MODEL, "stream": False, "messages": [
            {"role": "system", "content": system}, {"role": "user", "content": user},
        ], "options": {"temperature": 0, "num_ctx": 4096, "num_predict": num_predict}}
        if schema is not None:
            body["format"] = schema
        if tools is not None:
            body["tools"] = tools
        request = Request(CHAT_URL, data=json.dumps(body, ensure_ascii=False).encode(),
                          headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(request, timeout=90) as response:
                result = json.loads(response.read(131_072))
            if result.get("done") is not True or not isinstance(result.get("message"), dict):
                raise ValueError("Incomplete model result")
            return result["message"]
        except (URLError, TimeoutError, ValueError, OSError) as error:
            raise AgentError("MODEL_UNAVAILABLE", "The local model could not provide a complete response") from error
