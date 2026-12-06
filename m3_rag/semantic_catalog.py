"""Semantic intent prototypes, compatibility concepts and pinned passage witnesses."""
from dataclasses import dataclass

from .binance_gate import RULES as BINANCE_RULES
from .sufficiency import RULES as ETHEREUM_RULES


@dataclass(frozen=True)
class Intent:
    name: str
    description: str
    concepts: tuple[str, ...]
    witnesses: tuple
    # A compound witness requirement needs another verified passage.
    secondary: tuple = ()


def intent(rules, name, description, *concepts):
    return Intent(name, description, concepts, rules[name].witnesses)


ETH = {rule.intent: rule for rule in ETHEREUM_RULES}
BINANCE = {rule.intent: rule for rule in BINANCE_RULES}


def eth(name, description, *concepts):
    return intent(ETH, name, description, *concepts)


def bn(name, description, *concepts):
    return intent(BINANCE, name, description, *concepts)


INTENTS = {
    "ethereum": (
        eth("receipt_status", "Interpret execution success or failure from Ethereum transaction receipt status 0 or 1.",
            "receipt", "status_value", "meaning"),
        eth("pending_receipt", "Is a transaction receipt available while the Ethereum transaction is pending?",
            "receipt", "pending", "availability"),
        eth("pending_pool", "Where does an accepted pending Ethereum transfer wait for the block proposer?",
            "pending", "pool_question", "transaction"),
        eth("unknown_transaction_lookup", "The eth_getTransactionByHash RPC returns null when no transaction is known for the hash.",
            "tx_lookup", "not_found"),
        eth("pending_block_number", "Value of the block number field for an unmined pending transaction.",
            "block_number", "pending"),
        eth("base_fee_burn", "The Ethereum base gas fee is burned instead of paid to the validator.",
            "fee", "burn"),
        eth("tip_recipient", "Who receives the Ethereum priority fee or gas tip paid for inclusion?",
            "tip", "recipient"),
        eth("gas_limit", "Gas limit is the upper bound on the number of gas units used by a transaction.",
            "gas_limit", "meaning"),
        eth("revert_state", "Does a Solidity REVERT roll back state modifications in the failed call?",
            "revert", "state_changes"),
        eth("erc20_allowance", "Define ERC-20 allowance as remaining spend permission for an owner and spender.",
            "allowance", "meaning"),
        eth("erc20_approve", "What does ERC-20 approve do? It authorizes another spender up to a set amount.",
            "approve", "meaning"),
        eth("rpc_call", "Use eth_call for read-only execution without submitting a blockchain transaction.",
            "eth_call", "without_send"),
        eth("finalized_tag", "Which JSON-RPC block tag selects the latest finalized state?",
            "finalized", "block_tag"),
        eth("transaction_nonce", "What does the Ethereum transaction sender nonce count?",
            "nonce", "meaning"),
        Intent("custom_error", "How is Solidity custom error data encoded, including selector and error parameters?",
               ("custom_error", "encoding"),
               (("solidity-abi/error-encoding", ("encoding of an error", "its arguments")),)),
        Intent("token_decimals", "How token decimals convert raw on-chain token units to a displayed balance.",
               ("decimals", "display"),
               (("openzeppelin-erc20/erc20-decimals", ("display", "arithmetic")),
                ("erc-20/decimals", ("user representation",)))),
        Intent("token_transfer_from", "What transferFrom does and how one account transfers another owner's ERC-20 tokens using delegated permission.",
               ("transfer_from", "delegated"),
               (("erc-20/transfer-from", ("withdraw workflow", "authorized")),
                ("openzeppelin-erc20/delegated-transfer", ("caller", "allowance", "from")),)),
        Intent("infinite_allowance", "Why maximum uint256 allowance is not decremented when using OpenZeppelin token transferFrom.",
               ("allowance", "max_uint", "spending"),
               (("openzeppelin-erc20/infinite-approve", ("allowance is not updated", "uint256")),
                ("openzeppelin-erc20/spend-allowance", ("does not update", "infinite allowance")))),
        Intent("optional_return", "SafeERC20 wrapper can handle tokens that return no boolean value on transfer.",
               ("no_return", "safe_token"),
               (("openzeppelin-safe-erc20/safe-erc20", ("return no value", "non-reverting")),)),
        Intent("paid_fee", "Actual paid transaction fee equals gas used times the effective per-gas price from the receipt.",
               ("gas_used", "effective_price", "fee"),
               (("ethereum-rpc/receipt", ("effectivegasprice", "gasused")),),
               (("ethereum-gas/fee-calculation", ("gas used *", "base fee + priority fee")),)),
        Intent("intrinsic_vs_execution", "Difference between a pre-inclusion intrinsic gas rejection and running out of gas during execution.",
               ("intrinsic", "out_of_gas"),
               (("ethereum-gas/gas-limit", ("rejected before", "runs out of gas")),)),
    ),
    "binance": (
        bn("deposit-address", "Where to find and copy the crypto deposit address for a selected Binance asset and network.",
           "deposit", "address", "locate"),
        bn("deposit-network", "Match the sending wallet chain and Binance deposit chain before transferring.",
           "deposit", "network", "matching"),
        bn("memo-purpose", "What is a Binance destination memo or tag for? It routes a deposit at a shared address to an account.",
           "deposit", "memo", "meaning"),
        bn("withdrawal-checklist", "Which details to double-check before sending a crypto withdrawal to an external wallet.",
           "withdrawal", "before_send", "check"),
        bn("deposit-confirmations", "Network confirmations can delay a Binance deposit credit after a successful blockchain transfer.",
           "deposit", "confirmations", "credit"),
        bn("deposit-minimum", "Why a deposit below the Binance minimum amount may not be credited.",
           "deposit", "below_minimum"),
        bn("deposit-address-outside", "Incorrect Binance deposit sent to an address not owned or controlled by Binance cannot be recovered there.",
           "deposit", "outside_address", "recovery"),
        bn("wrong-network-recovery", "Binance recovery eligibility and limits for deposits sent over the wrong network.",
           "deposit", "wrong_network", "recovery"),
        bn("memo-recovery", "Where to request official Binance review for deposits with an omitted or incorrect destination memo or tag.",
           "deposit", "memo", "missing", "recovery"),
        bn("recovery-eligibility", "Can an unconfirmed pending or failed deposit qualify for Binance inbound self-service recovery?",
           "deposit", "recovery", "pending_or_failed"),
        bn("recovery-inputs", "Which on-chain details need to match in a Binance deposit recovery application?",
           "recovery", "form", "details"),
        bn("withdrawal-processing", "Processing Binance withdrawal without a TxID cannot prove it was broadcast on chain.",
           "withdrawal", "processing", "missing_txid"),
        bn("withdrawal-completed", "Binance has sent a completed withdrawal, but this does not prove a credit at the receiving wallet.",
           "withdrawal", "completed", "receiving_credit"),
        bn("txid-chain-check", "Use a transaction ID on the correct explorer to check the public Binance transfer result.",
           "txid", "chain_check"),
        bn("failed-transfer", "Contact the sending platform if an incoming Binance deposit failed on chain.",
           "deposit", "failed", "contact"),
        bn("withdrawal-wrong-address", "What can a Binance user do after a withdrawal went to the wrong destination address?",
           "withdrawal", "wrong_address", "assistance"),
        bn("withdrawal-missing-memo", "Contact the receiving platform if a Binance withdrawal left out a memo or tag.",
           "withdrawal", "memo", "missing", "contact"),
        bn("wallet-maintenance", "Can Binance network wallet maintenance pause crypto deposits and withdrawals?",
           "maintenance", "transfer", "hold"),
        bn("security-hold", "A Binance password or security change can temporarily restrict withdrawals.",
           "password", "withdrawal", "hold"),
        bn("withdrawal-appeal", "Where can one find official instructions to appeal a Binance withdrawal restriction?",
           "withdrawal", "appeal", "locate"),
        bn("identity-start", "Where does a personal Binance account start identity verification or KYC?",
           "identity", "locate"),
        bn("identity-region", "Can verification requirements depend on a Binance user's residence or region?",
           "identity", "residence", "vary"),
        bn("identity-features", "Incomplete Binance identity verification may prevent deposits and withdrawals.",
           "identity", "incomplete", "transfer", "hold"),
    ),
}
