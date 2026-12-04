from typing import Annotated

from pydantic import AfterValidator, Field
from web3 import Web3

from .schemas import Strict

HASH = r"0x[0-9a-fA-F]{64}"
ADDRESS = r"0x[0-9a-fA-F]{40}"
SCENARIO = r"rejected-(?:00[1-9]|01[0-9]|020)"
RUN_ID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
MAX_BLOCK = 2**64 - 1


def checksum(value):
    if value[2:] != value[2:].lower() and value[2:] != value[2:].upper():
        if not Web3.is_checksum_address(value):
            raise ValueError("Invalid mixed-case checksum")
    return Web3.to_checksum_address(value)


TransactionHash = Annotated[str, Field(pattern=f"^{HASH}$")]
Address = Annotated[str, Field(pattern=f"^{ADDRESS}$"), AfterValidator(checksum)]
BlockNumber = Annotated[int, Field(ge=0, le=MAX_BLOCK)]
RequestId = Annotated[int, Field(gt=0, le=2**53 - 1)]


class HashArgs(Strict):
    transaction_hash: TransactionHash


class WalletArgs(Strict):
    address: Address


class TokenArgs(WalletArgs):
    token_address: Address


class BlockArgs(Strict):
    block: BlockNumber | TransactionHash


class RejectionArgs(Strict):
    identifier: Annotated[str, Field(pattern=f"^{SCENARIO}$")] | RequestId
    run_id: Annotated[str, Field(pattern=f"^{RUN_ID}$")] | None = None
