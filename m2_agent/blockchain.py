import json

from requests import Session
from web3 import HTTPProvider, Web3
from .errors import AgentError

ENDPOINT = "http://127.0.0.1:8545"
CHAIN_ID = 31337
READ_METHODS = frozenset({
    "eth_chainId", "eth_getTransactionByHash", "eth_getTransactionReceipt",
    "eth_getBalance", "eth_getCode", "eth_call", "eth_getBlockByNumber",
    "eth_getBlockByHash", "debug_traceTransaction", "eth_blockNumber",
})


class LocalSession(Session):
    def __init__(self):
        super().__init__()
        self.trust_env = False

    def request(self, method, url, **kwargs):
        if url != ENDPOINT:
            raise AgentError("ENDPOINT", "RPC endpoint must be the protected loopback URL")
        kwargs["allow_redirects"] = False
        return super().request(method, url, **kwargs)


class ReadOnlyProvider(HTTPProvider):
    def make_batch_request(self, requests):
        raise AgentError("RPC_METHOD_BLOCKED", "Batch RPC is disabled")

    def make_request(self, method, params):
        if method not in READ_METHODS:
            raise AgentError("RPC_METHOD_BLOCKED", "RPC method is outside the read-only allowlist")
        if str(self.endpoint_uri) != ENDPOINT:
            raise AgentError("ENDPOINT", "Unexpected RPC endpoint")
        try:
            request = self.encode_rpc_request(method, params)
            request_id = json.loads(request)["id"]
            reply = self.decode_rpc_response(self._make_request(method, request))
        except AgentError:
            raise
        except (OSError, ValueError) as error:
            raise AgentError("RPC_TRANSPORT", f"{method}: local RPC transport failed") from error
        if not isinstance(reply, dict) or reply.get("jsonrpc") != "2.0" or type(reply.get("id")) is not int or reply["id"] != request_id:
            raise AgentError("RPC_RESPONSE", f"{method}: malformed or uncorrelated RPC response")
        if "error" in reply:
            error = reply["error"]
            code = error.get("code") if isinstance(error, dict) else None
            raise AgentError("RPC_RESPONSE", f"{method}: JSON-RPC error {code}")
        if "result" not in reply:
            raise AgentError("RPC_RESPONSE", f"{method}: missing result")
        return reply


class Blockchain:
    def __init__(self, endpoint=ENDPOINT):
        if endpoint != ENDPOINT:
            raise AgentError("ENDPOINT", "Only http://127.0.0.1:8545 is allowed")
        self.web3 = Web3(ReadOnlyProvider(endpoint, session=LocalSession(),
                                         request_kwargs={"timeout": 10},
                                         exception_retry_configuration=None))

    def read(self, method, *params):
        return self.web3.provider.make_request(method, list(params))["result"]

    def verify_chain(self):
        if self.read("eth_chainId") != hex(CHAIN_ID):
            raise AgentError("WRONG_CHAIN", "Expected chain ID 31337")
        return CHAIN_ID

    def lookup(self, tx_hash):
        tx = self.read("eth_getTransactionByHash", tx_hash)
        try:
            receipt = self.read("eth_getTransactionReceipt", tx_hash)
        except AgentError as error:
            error.transaction = tx
            raise
        return tx, receipt


