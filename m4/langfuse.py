"""Loopback-only Langfuse API over HTTP, with no inherited proxy or redirects."""
from base64 import b64encode
import json
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .config import ENV_FILE, local_host, read_settings


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Langfuse:
    def __init__(self, path=ENV_FILE):
        settings = read_settings(path)
        self.host = local_host(settings)
        pair = f"{settings['M4_PUBLIC_KEY']}:{settings['M4_SECRET_KEY']}".encode()
        self.authorization = "Basic " + b64encode(pair).decode("ascii")
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def call(self, endpoint, data=None, params=None, *, timeout=4):
        if not endpoint.startswith("/api/public/"):
            raise ValueError("Expected a Langfuse public API path")
        url = self.host + endpoint
        if params:
            url += "?" + urlencode(params)
        body = json.dumps(data, ensure_ascii=False).encode() if data is not None else None
        request = Request(url, data=body, headers={"Authorization": self.authorization,
                                                   "Content-Type": "application/json",
                                                   "x-langfuse-ingestion-version": "4"})
        with self.opener.open(request, timeout=timeout) as response:
            raw = response.read()
        return json.loads(raw) if raw else {}

    def traces(self, bundle):
        reply = self.call("/api/public/otel/v1/traces", bundle)
        if reply.get("partialSuccess", {}).get("rejectedSpans") not in (None, 0, "0"):
            raise RuntimeError("Langfuse rejected one or more spans")
