from dataclasses import dataclass

from .validation import BlockArgs, HashArgs, RejectionArgs, TokenArgs, WalletArgs


@dataclass(frozen=True)
class Tool:
    schema: type
    description: str


TOOLS = {
    "get_transaction": Tool(HashArgs, "Transaction details, sender, recipient, transferred ETH or gas limit"),
    "get_transaction_receipt": Tool(HashArgs, "Receipt, gas actually used, effective gas price or logs count"),
    "get_transaction_status": Tool(HashArgs, "Check success, failure, pending status or existence"),
    "get_balance": Tool(WalletArgs, "Native ETH balance of wallet"),
    "get_token_balance": Tool(TokenArgs, "ERC-20 balance. address is wallet; token_address is token contract"),
    "get_block": Tool(BlockArgs, "Block details. block is an integer height or a block hash"),
    "calculate_transaction_fee": Tool(HashArgs, "Actual paid execution fee"),
    "analyze_transaction_failure": Tool(HashArgs, "Why a mined transaction failed or reverted"),
    "get_rejected_attempt": Tool(RejectionArgs, "Recorded rejected submission. identifier is scenario or integer request ID; run_id optional for scenario, required for request ID"),
}
