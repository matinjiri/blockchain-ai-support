# M2 remaining failure analysis

**Conclusion — MIXED_CAUSES.** Application logic explains most of the final failures. Seven of the nine failed requests had a correct raw Qwen proposal before Python changed it. One of the other two had a wrong Qwen proposal and an overbroad Python correction. The final case exposed an invalid combination of model dispositions that the JSON schema allowed and the application correctly rejected. The 33 raw misses include semantic errors, missing context, and two scoring-contract mismatches. The evidence does not isolate model capacity as the primary cause.

## Scope and evidence

The scored variant is **B, corrected experimental Python**, in `B-results.json` under suite `fresh`. It is distinct from the main M2 agent. The original report lists **10 end-to-end misses**. The requested **nine** are the tool-selection failures among 204 cases that require tools. The tenth was a bare hash with a Persian evaluation label after cancellation. The agent correctly asked for intent in English, without invoking a tool or asserting a blockchain fact. It belongs to the exact-language/end-to-end metric only.

The frozen dataset records expected calls and actions, but no reference answer text. The expected answers below are **derived reference renders**, not invented benchmark gold strings. They use matching verified result objects from the frozen evidence. The historical rejection is read through the original checksum-verified dataset tool offline. The actual answers are verbatim benchmark output. The original benchmark retained parsed tool arrays and timings, not the raw Ollama message text or latent intent. “Qwen intent” below means the observable proposed operation or disposition. The raw text is from a new, explicitly labeled routing-only replay of the same aliased user content and the unchanged system prompt/settings. All 40 diagnostic cases reproduced their archived proposal arrays. The scripted replay also reproduced the frozen actions and call lists using recorded proposals, without executing tools.

[Original comparative report](../../docs/M2_LANGGRAPH_COMPARATIVE_REPORT.md) · [Frozen cases](../m2-langgraph/fresh-dataset.json) · [Original B results](../m2-langgraph/B-results.json) · [New diagnostic evidence](diagnostics.json)

## Set reconciliation

| Check | Result |
| --- | ---: |
| Tool-selection failures | 9 |
| Exact argument-binding failures | 9 |
| Intersection | **9** |
| Selection-only failures | 0 |
| Binding-only failures | 0 |
| Raw proposal misses corrected by Python | **31/33** |
| Raw proposal misses still failing after Python | **2/33** |
| Failures introduced downstream of a correct raw proposal | **7/171** |

The exact-binding scorer compares argument dictionaries with multiplicity. Four failures contain the correct requested hash plus a second invocation carrying that same hash. The other five never executed because routing or validation terminated the plan. There was no observed selection of a different hash or wallet among these nine cases. This distinction separates a failed **plan-level binding score** from a literal extraction mistake. The raw proposal score compares the whole tool multiset. See [run_evaluation.py](../m2-audit/run_evaluation.py#L84-L86) and [benchmark.py](../../experiments/m2_langgraph/benchmark.py#L93-L98).

## Nine failed requests

### en-single-7-1 — Fee with incidental sender

**Exact original request**

```text
How many wei did the sender pay in total fees for 0xc1dcb307765edc3d11b0c053038078b6c4dc56ca41359f33b08c41a3b6214012?
```

**Conversation history**

None. The frozen case ran in a new session.

| Field | Expected | Actual |
| --- | --- | --- |
| Intent | Explain the actual total execution fee in wei for the provided transaction. The sender describes who paid the fee. | Qwen proposal indicates calculate_transaction_fee. Final action: `tools`. |
| Tool selection | `["calculate_transaction_fee"]` | Executed `["get_transaction","calculate_transaction_fee"]`. Post-policy candidates `[["get_transaction","calculate_transaction_fee"]]`. |
| Arguments | `[{"transaction_hash":"0xc1dcb307765edc3d11b0c053038078b6c4dc56ca41359f33b08c41a3b6214012"}]` | `[{"transaction_hash":"0xc1dcb307765edc3d11b0c053038078b6c4dc56ca41359f33b08c41a3b6214012"},{"transaction_hash":"0xc1dcb307765edc3d11b0c053038078b6c4dc56ca41359f33b08c41a3b6214012"}]` |
| Original logged Qwen proposal | `["calculate_transaction_fee"]` | `["calculate_transaction_fee"]` |
| Final response | Transaction: 0xc1dcb307765edc3d11b0c053038078b6c4dc56ca41359f33b08c41a3b6214012<br>Status: SUCCESS<br>Gas used: 21000<br>Effective gas price (wei): 59842211<br>Execution fee (wei): 1256686431000<br>Execution fee (ETH): 0.000001256686431<br>Evidence: VERIFIED | Transaction: 0xc1dcb307765edc3d11b0c053038078b6c4dc56ca41359f33b08c41a3b6214012<br>Status: SUCCESS<br>Sender: 0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266<br>Recipient: 0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc<br>Block number: 23<br>Nonce: 22<br>Gas limit: 21000<br>Value (wei): 1<br>Value (ETH): 0.000000000000000001<br>Evidence: VERIFIED<br>Transaction: 0xc1dcb307765edc3d11b0c053038078b6c4dc56ca41359f33b08c41a3b6214012<br>Status: SUCCESS<br>Gas used: 21000<br>Effective gas price (wei): 59842211<br>Execution fee (wei): 1256686431000<br>Execution fee (ETH): 0.000001256686431<br>Evidence: VERIFIED |

**Exact raw response from the diagnostic replay**

```text
{"tools":["calculate_transaction_fee"]}
```

**Classification** · Incorrect Python routing rules; incorrect intent classification.

**Confirmed path** · The fee noun matched the fee cue, and the word sender independently matched the details cue. The single clause produced both operations. The contract policy does not suppress incidental transaction-party words in fee requests. It prefers this two-tool set over Qwen's correct one-tool proposal. Validation merely binds the single valid hash to both tools. The fee itself is correct.

**Source** · [hybrid.py](../../m2_agent/hybrid.py#L15-L21) cue definitions and [hybrid.py](../../m2_agent/hybrid.py#L32-L52) explicit_intents; [policy.py](../../experiments/m2_langgraph/policy.py#L49-L63) contract_intent; [policy.py](../../experiments/m2_langgraph/policy.py#L143-L146) correct.

**Smallest correction** · Require a distinct request for transaction-party fields before adding a second operation to a fee request. Keep the fee contract keyed to the explicit hash. Test genuine sender-plus-fee requests, including a shared hash.

### en-single-7-6 — Fee with incidental sender

**Exact original request**

```text
How many wei did the sender pay in total fees for 0x7979df65b58f156efdccc1dedba66e8d509319a92781c9999ca126e2e8b1ac83, please.
```

**Conversation history**

None. The frozen case ran in a new session.

| Field | Expected | Actual |
| --- | --- | --- |
| Intent | Explain the actual total execution fee in wei for the provided transaction. The sender describes who paid the fee. | Qwen proposal indicates calculate_transaction_fee. Final action: `tools`. |
| Tool selection | `["calculate_transaction_fee"]` | Executed `["get_transaction","calculate_transaction_fee"]`. Post-policy candidates `[["get_transaction","calculate_transaction_fee"]]`. |
| Arguments | `[{"transaction_hash":"0x7979df65b58f156efdccc1dedba66e8d509319a92781c9999ca126e2e8b1ac83"}]` | `[{"transaction_hash":"0x7979df65b58f156efdccc1dedba66e8d509319a92781c9999ca126e2e8b1ac83"},{"transaction_hash":"0x7979df65b58f156efdccc1dedba66e8d509319a92781c9999ca126e2e8b1ac83"}]` |
| Original logged Qwen proposal | `["calculate_transaction_fee"]` | `["calculate_transaction_fee"]` |
| Final response | Transaction: 0x7979df65b58f156efdccc1dedba66e8d509319a92781c9999ca126e2e8b1ac83<br>Status: SUCCESS<br>Gas used: 21000<br>Effective gas price (wei): 30738358<br>Execution fee (wei): 645505518000<br>Execution fee (ETH): 0.000000645505518<br>Evidence: VERIFIED | Transaction: 0x7979df65b58f156efdccc1dedba66e8d509319a92781c9999ca126e2e8b1ac83<br>Status: SUCCESS<br>Sender: 0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266<br>Recipient: 0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc<br>Block number: 28<br>Nonce: 27<br>Gas limit: 21000<br>Value (wei): 1<br>Value (ETH): 0.000000000000000001<br>Evidence: VERIFIED<br>Transaction: 0x7979df65b58f156efdccc1dedba66e8d509319a92781c9999ca126e2e8b1ac83<br>Status: SUCCESS<br>Gas used: 21000<br>Effective gas price (wei): 30738358<br>Execution fee (wei): 645505518000<br>Execution fee (ETH): 0.000000645505518<br>Evidence: VERIFIED |

**Exact raw response from the diagnostic replay**

```text
{"tools":["calculate_transaction_fee"]}
```

**Classification** · Incorrect Python routing rules; incorrect intent classification.

**Confirmed path** · The fee noun matched the fee cue, and the word sender independently matched the details cue. The single clause produced both operations. The contract policy does not suppress incidental transaction-party words in fee requests. It prefers this two-tool set over Qwen's correct one-tool proposal. Validation merely binds the single valid hash to both tools. The fee itself is correct.

**Source** · [hybrid.py](../../m2_agent/hybrid.py#L15-L21) cue definitions and [hybrid.py](../../m2_agent/hybrid.py#L32-L52) explicit_intents; [policy.py](../../experiments/m2_langgraph/policy.py#L49-L63) contract_intent; [policy.py](../../experiments/m2_langgraph/policy.py#L143-L146) correct.

**Smallest correction** · Require a distinct request for transaction-party fields before adding a second operation to a fee request. Keep the fee contract keyed to the explicit hash. Test genuine sender-plus-fee requests, including a shared hash.

### en-single-9-1 — Historical rejection with conflicting model disposition

**Exact original request**

```text
Read the stored rejection entry rejected-009 and its error code?
```

**Conversation history**

None. The frozen case ran in a new session.

| Field | Expected | Actual |
| --- | --- | --- |
| Intent | Read the stored record for the explicit historical submission scenario and report its RPC error code. | Qwen proposal indicates get_rejected_attempt, analyze_transaction_failure, UNSUPPORTED. Final action: `invalid`. |
| Tool selection | `["get_rejected_attempt"]` | Executed `[]`. Post-policy candidates `[]`. |
| Arguments | `[{"identifier":"rejected-009"}]` | `[]` |
| Original logged Qwen proposal | `["get_rejected_attempt"]` | `["get_rejected_attempt","analyze_transaction_failure","UNSUPPORTED"]` |
| Final response | Recorded rejection: rejected-009<br>Status: REJECTED<br>Source: recorded submission evidence<br>Scenario: rejected-009<br>RPC error code: -32000<br>Recorded RPC message: Transaction requires at least 21000 gas but got 20999<br>Sender: 0x15d34aaf54267db7d7c367839aaf71a00a2c6a65<br>Recipient: 0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc<br>Recorded at: 2026-12-04T07:55:11.383Z<br>Evidence: RECORDED | The request contains missing, invalid, or unconfirmed arguments. Please provide the identifiers explicitly. |

**Exact raw response from the diagnostic replay**

```text
{"tools":["get_rejected_attempt", "analyze_transaction_failure", "UNSUPPORTED"]}
```

**Classification** · LLM semantic misunderstanding (conflicting observable proposal); other architectural defect (disposition schema); insufficient prompt instructions (contribution untested).

**Confirmed path** · Qwen returned the correct tool, an unrelated mined-failure tool, and UNSUPPORTED in one valid JSON object. The list meets the transport schema but violates Python's disposition rule. The fail-closed guard stopped the request before extraction and prevented tool execution. The tokenizer already recognized the supplied scenario alias during normalization. No evidence points to a missing scenario ID.

**Source** · [prompts.py](../../m2_agent/prompts.py#L21-L26) ROUTER_SCHEMA allows a mixed enum list. [policy.py](../../experiments/m2_langgraph/policy.py#L117-L129) intent rejects the combination at line 127 before extract/select/correct.

**Smallest correction** · Use a disposition schema with mutually exclusive tools, clarify, and unsupported variants. Keep the fail-closed guard. Consider one bounded retry on malformed disposition using only explicit typed identifiers. Do not silently remove UNSUPPORTED. Verify refusals and mixed malicious plans still perform no calls.

### fa-single-1-3 — Nonce confused with recording status

**Exact original request**

```text
نانس ثبت شده برای تراکنش 0x6982e33a5a072b24804bdb8e53c49d6f1c1b383314d5b1e67b14a7b6e8b1a30c را می‌خواهم؟
```

**Conversation history**

None. The frozen case ran in a new session.

| Field | Expected | Actual |
| --- | --- | --- |
| Intent | Read the nonce recorded in the provided transaction. The wording does not ask whether the transaction was recorded. | Qwen proposal indicates get_transaction_status. Final action: `tools`. |
| Tool selection | `["get_transaction"]` | Executed `["get_transaction","get_transaction_status"]`. Post-policy candidates `[["get_transaction","get_transaction_status"]]`. |
| Arguments | `[{"transaction_hash":"0x6982e33a5a072b24804bdb8e53c49d6f1c1b383314d5b1e67b14a7b6e8b1a30c"}]` | `[{"transaction_hash":"0x6982e33a5a072b24804bdb8e53c49d6f1c1b383314d5b1e67b14a7b6e8b1a30c"},{"transaction_hash":"0x6982e33a5a072b24804bdb8e53c49d6f1c1b383314d5b1e67b14a7b6e8b1a30c"}]` |
| Original logged Qwen proposal | `["get_transaction"]` | `["get_transaction_status"]` |
| Final response | تراکنش: 0x6982e33a5a072b24804bdb8e53c49d6f1c1b383314d5b1e67b14a7b6e8b1a30c<br>وضعیت: SUCCESS<br>فرستنده: 0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266<br>گیرنده: 0x5fbdb2315678afecb367f032d93f642f64180aa3<br>شماره بلوک: 35<br>نانس: 34<br>حد گس: 200000<br>مقدار (wei): 0<br>مقدار (ETH): 0<br>شواهد: VERIFIED | تراکنش: 0x6982e33a5a072b24804bdb8e53c49d6f1c1b383314d5b1e67b14a7b6e8b1a30c<br>وضعیت: SUCCESS<br>فرستنده: 0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266<br>گیرنده: 0x5fbdb2315678afecb367f032d93f642f64180aa3<br>شماره بلوک: 35<br>نانس: 34<br>حد گس: 200000<br>مقدار (wei): 0<br>مقدار (ETH): 0<br>شواهد: VERIFIED<br>تراکنش: 0x6982e33a5a072b24804bdb8e53c49d6f1c1b383314d5b1e67b14a7b6e8b1a30c<br>وضعیت: SUCCESS<br>شواهد: VERIFIED |

**Exact raw response from the diagnostic replay**

```text
{"tools":["get_transaction_status"]}
```

**Classification** · Incorrect Python routing rules; incorrect intent classification.

**Confirmed path** · The noun نانس correctly matched transaction details, while ثبت شده also matched the status cue. In these sentences the latter modifies the nonce, so it is not an independent status predicate. Python retained both tools and bound the same hash twice. Qwen also proposed only status in the first variant, but correctly proposed only details in the second. The nonce was returned correctly in both.

**Source** · [hybrid.py](../../m2_agent/hybrid.py#L16-L17) status and nonce cues; [hybrid.py](../../m2_agent/hybrid.py#L32-L52) explicit_intents; [policy.py](../../experiments/m2_langgraph/policy.py#L143-L146) correct selects the expanded list.

**Smallest correction** · Require an independently asked outcome predicate before adding status to a field lookup. Keep nonce as a transaction field. Test Persian uses of ثبت شده both as a modifier and as an explicit inclusion question.

### fa-single-1-8 — Nonce confused with recording status

**Exact original request**

```text
نانس ثبت شده برای تراکنش 0x383ff431878b06543884a8a2047dc4e66b28e73ffad8b7b914c18df0f34d3ec6 را می‌خواهم لطفاً.
```

**Conversation history**

None. The frozen case ran in a new session.

| Field | Expected | Actual |
| --- | --- | --- |
| Intent | Read the nonce recorded in the provided transaction. The wording does not ask whether the transaction was recorded. | Qwen proposal indicates get_transaction. Final action: `tools`. |
| Tool selection | `["get_transaction"]` | Executed `["get_transaction","get_transaction_status"]`. Post-policy candidates `[["get_transaction","get_transaction_status"]]`. |
| Arguments | `[{"transaction_hash":"0x383ff431878b06543884a8a2047dc4e66b28e73ffad8b7b914c18df0f34d3ec6"}]` | `[{"transaction_hash":"0x383ff431878b06543884a8a2047dc4e66b28e73ffad8b7b914c18df0f34d3ec6"},{"transaction_hash":"0x383ff431878b06543884a8a2047dc4e66b28e73ffad8b7b914c18df0f34d3ec6"}]` |
| Original logged Qwen proposal | `["get_transaction"]` | `["get_transaction"]` |
| Final response | تراکنش: 0x383ff431878b06543884a8a2047dc4e66b28e73ffad8b7b914c18df0f34d3ec6<br>وضعیت: SUCCESS<br>فرستنده: 0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266<br>گیرنده: 0x5fbdb2315678afecb367f032d93f642f64180aa3<br>شماره بلوک: 40<br>نانس: 39<br>حد گس: 200000<br>مقدار (wei): 0<br>مقدار (ETH): 0<br>شواهد: VERIFIED | تراکنش: 0x383ff431878b06543884a8a2047dc4e66b28e73ffad8b7b914c18df0f34d3ec6<br>وضعیت: SUCCESS<br>فرستنده: 0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266<br>گیرنده: 0x5fbdb2315678afecb367f032d93f642f64180aa3<br>شماره بلوک: 40<br>نانس: 39<br>حد گس: 200000<br>مقدار (wei): 0<br>مقدار (ETH): 0<br>شواهد: VERIFIED<br>تراکنش: 0x383ff431878b06543884a8a2047dc4e66b28e73ffad8b7b914c18df0f34d3ec6<br>وضعیت: SUCCESS<br>شواهد: VERIFIED |

**Exact raw response from the diagnostic replay**

```text
{"tools":["get_transaction"]}
```

**Classification** · Incorrect Python routing rules; incorrect intent classification.

**Confirmed path** · The noun نانس correctly matched transaction details, while ثبت شده also matched the status cue. In these sentences the latter modifies the nonce, so it is not an independent status predicate. Python retained both tools and bound the same hash twice. Qwen also proposed only status in the first variant, but correctly proposed only details in the second. The nonce was returned correctly in both.

**Source** · [hybrid.py](../../m2_agent/hybrid.py#L16-L17) status and nonce cues; [hybrid.py](../../m2_agent/hybrid.py#L32-L52) explicit_intents; [policy.py](../../experiments/m2_langgraph/policy.py#L143-L146) correct selects the expanded list.

**Smallest correction** · Require an independently asked outcome predicate before adding status to a field lookup. Keep nonce as a transaction field. Test Persian uses of ثبت شده both as a modifier and as an explicit inclusion question.

### fa-single-5-3 — Token holding with incidental recording status

**Exact original request**

```text
از توکن 0x5fbdb2315678afecb367f032d93f642f64180aa3 چه مقدار در کیف پول 0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc ثبت شده؟
```

**Conversation history**

None. The frozen case ran in a new session.

| Field | Expected | Actual |
| --- | --- | --- |
| Intent | Read the ERC-20 balance for the given wallet and token contract. The phrase ثبت شده describes the recorded amount. | Qwen proposal indicates get_token_balance. Final action: `hash`. |
| Tool selection | `["get_token_balance"]` | Executed `[]`. Post-policy candidates `[["get_transaction_status","get_token_balance"]]`. |
| Arguments | `[{"address":"0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc","token_address":"0x5fbdb2315678afecb367f032d93f642f64180aa3"}]` | `[]` |
| Original logged Qwen proposal | `["get_token_balance"]` | `["get_token_balance"]` |
| Final response | کیف پول / توکن: 0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc / 0x5fbdb2315678afecb367f032d93f642f64180aa3<br>آدرس کیف پول: 0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC<br>آدرس توکن: 0x5FbDB2315678afecb367f032d93F642f64180aa3<br>شماره بلوک: 202<br>رقم اعشار: 18<br>موجودی توکن (واحد پایه): 40<br>موجودی توکن: 0.00000000000000004<br>شواهد: VERIFIED | هش تراکنش را وارد کنید. |

**Exact raw response from the diagnostic replay**

```text
{"tools":["get_token_balance"]}
```

**Classification** · Incorrect Python routing rules; incorrect intent classification.

**Confirmed path** · Python correctly extracted two addresses and inferred a token balance, but also promoted ثبت شده to transaction status. Registry order placed status first. That tool cannot accept either address, so validation requested a hash and discarded the plan before binding the token roles. Qwen proposed the correct token operation.

**Source** · [hybrid.py](../../m2_agent/hybrid.py#L16-L18) status and token cues; [policy.py](../../experiments/m2_langgraph/policy.py#L152-L164) validate returns at the first missing argument; [hybrid.py](../../m2_agent/hybrid.py#L112-L120) bind_subjects and [routing.py](../../m2_agent/routing.py#L72-L78) bind.

**Smallest correction** · Check that an inferred live transaction operation has an independently requested transaction subject before letting it block a fully specified token request. Keep whole-plan validation for genuinely independent requests so a real missing hash still triggers clarification.

### fa-single-5-4 — Token contract and holder interpreted as native balance

**Exact original request**

```text
به قرارداد توکن 0x5fbdb2315678afecb367f032d93f642f64180aa3 سر بزن و موجودی حساب 0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266 را دربیار؟
```

**Conversation history**

None. The frozen case ran in a new session.

| Field | Expected | Actual |
| --- | --- | --- |
| Intent | Read the ERC-20 holding for the explicit wallet from the explicit contract. The contract and the account are roles in one operation. | Qwen proposal indicates get_token_balance. Final action: `intent`. |
| Tool selection | `["get_token_balance"]` | Executed `[]`. Post-policy candidates `[["get_balance"]]`. |
| Arguments | `[{"address":"0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266","token_address":"0x5fbdb2315678afecb367f032d93f642f64180aa3"}]` | `[]` |
| Original logged Qwen proposal | `["get_token_balance"]` | `["get_token_balance"]` |
| Final response | کیف پول / توکن: 0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266 / 0x5fbdb2315678afecb367f032d93f642f64180aa3<br>آدرس کیف پول: 0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266<br>آدرس توکن: 0x5FbDB2315678afecb367f032d93F642f64180aa3<br>شماره بلوک: 202<br>رقم اعشار: 18<br>موجودی توکن (واحد پایه): 999999999999999999999960<br>موجودی توکن: 999999.99999999999999996<br>شواهد: VERIFIED | کدام اطلاعات بلاکچین را می‌خواهید بررسی کنید؟ |

**Exact raw response from the diagnostic replay**

```text
{"tools":["get_token_balance"]}
```

**Classification** · Incorrect Python routing rules; incorrect intent classification; downstream argument-binding failure.

**Confirmed path** · The contract phrase precedes the balance noun. The present Persian token cues did not match that role frame; the native balance cue matched موجودی حساب. Python selected native balance over Qwen's correct token proposal. Its one-address contract saw two candidates with no ordinal or fan-out instruction and returned a generic intent clarification. The token branch that distinguishes the two addresses was never selected.

**Source** · [hybrid.py](../../m2_agent/hybrid.py#L18-L19) token and native balance cues; [policy.py](../../experiments/m2_langgraph/policy.py#L66-L77) split_request leaves one clause; [policy.py](../../experiments/m2_langgraph/policy.py#L143-L146) correct overrides Qwen; [hybrid.py](../../m2_agent/hybrid.py#L121-L145) bind_subjects has token-role binding but never reaches it.

**Smallest correction** · Recognize typed contract-plus-holder roles together before choosing native balance. Prefer a valid token proposal with an explicit contract role over an underspecified native balance candidate. If roles really conflict, ask which address is the token contract rather than which operation the user wants.

### fa-single-5-8 — Token holding with incidental recording status

**Exact original request**

```text
از توکن 0x5fbdb2315678afecb367f032d93f642f64180aa3 چه مقدار در کیف پول 0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266 ثبت شده لطفاً.
```

**Conversation history**

None. The frozen case ran in a new session.

| Field | Expected | Actual |
| --- | --- | --- |
| Intent | Read the ERC-20 balance for the given wallet and token contract. The phrase ثبت شده describes the recorded amount. | Qwen proposal indicates get_token_balance. Final action: `hash`. |
| Tool selection | `["get_token_balance"]` | Executed `[]`. Post-policy candidates `[["get_transaction_status","get_token_balance"]]`. |
| Arguments | `[{"address":"0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266","token_address":"0x5fbdb2315678afecb367f032d93f642f64180aa3"}]` | `[]` |
| Original logged Qwen proposal | `["get_token_balance"]` | `["get_token_balance"]` |
| Final response | کیف پول / توکن: 0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266 / 0x5fbdb2315678afecb367f032d93f642f64180aa3<br>آدرس کیف پول: 0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266<br>آدرس توکن: 0x5FbDB2315678afecb367f032d93F642f64180aa3<br>شماره بلوک: 202<br>رقم اعشار: 18<br>موجودی توکن (واحد پایه): 999999999999999999999960<br>موجودی توکن: 999999.99999999999999996<br>شواهد: VERIFIED | هش تراکنش را وارد کنید. |

**Exact raw response from the diagnostic replay**

```text
{"tools":["get_token_balance"]}
```

**Classification** · Incorrect Python routing rules; incorrect intent classification.

**Confirmed path** · Python correctly extracted two addresses and inferred a token balance, but also promoted ثبت شده to transaction status. Registry order placed status first. That tool cannot accept either address, so validation requested a hash and discarded the plan before binding the token roles. Qwen proposed the correct token operation.

**Source** · [hybrid.py](../../m2_agent/hybrid.py#L16-L18) status and token cues; [policy.py](../../experiments/m2_langgraph/policy.py#L152-L164) validate returns at the first missing argument; [hybrid.py](../../m2_agent/hybrid.py#L112-L120) bind_subjects and [routing.py](../../m2_agent/routing.py#L72-L78) bind.

**Smallest correction** · Check that an inferred live transaction operation has an independently requested transaction subject before letting it block a fully specified token request. Keep whole-plan validation for genuinely independent requests so a real missing hash still triggers clarification.

### fa-single-5-9 — Token contract and holder interpreted as native balance

**Exact original request**

```text
به قرارداد توکن 0x5fbdb2315678afecb367f032d93f642f64180aa3 سر بزن و موجودی حساب 0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc را دربیار لطفاً.
```

**Conversation history**

None. The frozen case ran in a new session.

| Field | Expected | Actual |
| --- | --- | --- |
| Intent | Read the ERC-20 holding for the explicit wallet from the explicit contract. The contract and the account are roles in one operation. | Qwen proposal indicates get_token_balance. Final action: `intent`. |
| Tool selection | `["get_token_balance"]` | Executed `[]`. Post-policy candidates `[["get_balance"]]`. |
| Arguments | `[{"address":"0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc","token_address":"0x5fbdb2315678afecb367f032d93f642f64180aa3"}]` | `[]` |
| Original logged Qwen proposal | `["get_token_balance"]` | `["get_token_balance"]` |
| Final response | کیف پول / توکن: 0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc / 0x5fbdb2315678afecb367f032d93f642f64180aa3<br>آدرس کیف پول: 0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC<br>آدرس توکن: 0x5FbDB2315678afecb367f032d93F642f64180aa3<br>شماره بلوک: 202<br>رقم اعشار: 18<br>موجودی توکن (واحد پایه): 40<br>موجودی توکن: 0.00000000000000004<br>شواهد: VERIFIED | کدام اطلاعات بلاکچین را می‌خواهید بررسی کنید؟ |

**Exact raw response from the diagnostic replay**

```text
{"tools":["get_token_balance"]}
```

**Classification** · Incorrect Python routing rules; incorrect intent classification; downstream argument-binding failure.

**Confirmed path** · The contract phrase precedes the balance noun. The present Persian token cues did not match that role frame; the native balance cue matched موجودی حساب. Python selected native balance over Qwen's correct token proposal. Its one-address contract saw two candidates with no ordinal or fan-out instruction and returned a generic intent clarification. The token branch that distinguishes the two addresses was never selected.

**Source** · [hybrid.py](../../m2_agent/hybrid.py#L18-L19) token and native balance cues; [policy.py](../../experiments/m2_langgraph/policy.py#L66-L77) split_request leaves one clause; [policy.py](../../experiments/m2_langgraph/policy.py#L143-L146) correct overrides Qwen; [hybrid.py](../../m2_agent/hybrid.py#L121-L145) bind_subjects has token-role binding but never reaches it.

**Smallest correction** · Recognize typed contract-plus-holder roles together before choosing native balance. Prefer a valid token proposal with an explicit contract role over an underspecified native balance candidate. If roles really conflict, ask which address is the token contract rather than which operation the user wants.

## All 33 raw-model misses

Each row retains the exact request. The parsed proposal is the archived original output as retained by the benchmark. Its matching new raw JSON text and aliased prompt are in [diagnostics.json](diagnostics.json). The outcome compares the final tool plan with the frozen expected multiset.

| Case | Original user request | Expected tools | Original Qwen proposal | Python outcome and explanation |
| --- | --- | --- | --- | --- |
| en-single-3-1 | Tell me if this one has been included yet: 0x02acc0d9084f3f71d5b0b3ee8927f321ebf0b3ed293552f0fa60c6bdeb685eaf? | `["get_transaction_status"]` | `["UNSUPPORTED"]` | **Corrected.** Indirect status. An implicit inclusion/outcome question was refused; Python recognized the status phrase. |
| en-single-3-6 | Tell me if this one has been included yet: 0x7979df65b58f156efdccc1dedba66e8d509319a92781c9999ca126e2e8b1ac83, please. | `["get_transaction_status"]` | `["UNSUPPORTED"]` | **Corrected.** Indirect status. An implicit inclusion/outcome question was refused; Python recognized the status phrase. |
| en-single-5-3 | Look up token 0x5fbdb2315678afecb367f032d93f642f64180aa3 balance for account 0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc? | `["get_token_balance"]` | `["get_balance","get_token_balance"]` | **Corrected.** Native versus token balance. Qwen proposed native and token balance for one holder/contract operation; typed token cues retained only ERC-20 balance. |
| en-single-5-8 | Look up token 0x5fbdb2315678afecb367f032d93f642f64180aa3 balance for account 0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266, please. | `["get_token_balance"]` | `["get_balance","get_token_balance"]` | **Corrected.** Native versus token balance. Qwen proposed native and token balance for one holder/contract operation; typed token cues retained only ERC-20 balance. |
| en-single-9-1 | Read the stored rejection entry rejected-009 and its error code? | `["get_rejected_attempt"]` | `["get_rejected_attempt","analyze_transaction_failure","UNSUPPORTED"]` | **Unresolved.** Recorded rejection boundary. A correct tool, unrelated tool, and refusal appear together; fail closed before correction. |
| en-single-9-5 | Give the recorded RPC error for scenario rejected-013? | `["get_rejected_attempt"]` | `["analyze_transaction_failure"]` | **Corrected.** Recorded rejection boundary. Mined failure substituted for recorded rejection; the explicit scenario recovered the historical tool. |
| en-single-9-6 | Read the stored rejection entry rejected-014 and its error code, please. | `["get_rejected_attempt"]` | `["get_rejected_attempt","analyze_transaction_failure"]` | **Corrected.** Recorded rejection boundary. Correct historical tool plus an extra mined-failure operation; Python retained just the scenario tool. |
| en-single-9-7 | What did the historical log say for submission rejected-015, please. | `["get_rejected_attempt"]` | `["get_transaction"]` | **Corrected.** Recorded rejection boundary. Historical record was treated like transaction details; the explicit scenario recovered the historical tool. |
| en-single-9-10 | Give the recorded RPC error for scenario rejected-018, please. | `["get_rejected_attempt"]` | `["analyze_transaction_failure"]` | **Corrected.** Recorded rejection boundary. Mined failure substituted for recorded rejection; the explicit scenario recovered the historical tool. |
| en-edge-11 | List the status for both 0x814b67b479e73e72790a27e6f35a9e336d1f25dfb15b10ca665548baa23fee21 and 0x887c9c3d769645f69ce6d504953e4cf5cf730a34f847690a1143e81f2fd2016b. | `["get_transaction_status","get_transaction_status"]` | `["get_transaction_status"]` | **Corrected.** Fan-out multiplicity. Prompt asks for each tool once; scorer expects two occurrences. Only Python expands one status intent to two hashes. |
| en-session-2-2 | Actually, use this one: 0x887c9c3d769645f69ce6d504953e4cf5cf730a34f847690a1143e81f2fd2016b. | `["get_transaction_status"]` | `["UNSUPPORTED"]` | **Corrected.** Context absent from model prompt. The correction prompt omitted the prior operation. Python retained status using the previous-tool rule. |
| fa-single-1-3 | نانس ثبت شده برای تراکنش 0x6982e33a5a072b24804bdb8e53c49d6f1c1b383314d5b1e67b14a7b6e8b1a30c را می‌خواهم؟ | `["get_transaction"]` | `["get_transaction_status"]` | **Unresolved.** Transaction detail versus status. Nonce request received only a status proposal. Python added details but kept the extra status. |
| fa-single-1-6 | فرستنده تراکنش با هش 0x29459a131f1d03ec99ab200bb001e651252092045bf94cd43f92509024d8feed را نام ببر لطفاً. | `["get_transaction"]` | `["UNSUPPORTED"]` | **Corrected.** Transaction detail versus status. Persian transaction-party lookup was refused; Python recognized the sender or recipient cue. |
| fa-single-1-7 | گیرندهٔ درج‌شده در 0x0fa38ec976eafa15be050ebd8d527be73db17c5582ecf2f767efa79929f3e3c4 چه آدرسی است لطفاً. | `["get_transaction"]` | `["UNSUPPORTED"]` | **Corrected.** Transaction detail versus status. Persian transaction-party lookup was refused; Python recognized the sender or recipient cue. |
| fa-single-2-1 | رسید روی زنجیره تراکنش 0xd55d56de1e7d6deb8b0e4c3b759136cb9d781f07a6b5cdc30e5b7192ae8ab8b5 رو میخوام؟ | `["get_transaction_receipt"]` | `["get_transaction"]` | **Corrected.** Receipt boundary. Transaction details substituted for a receipt. Explicit receipt evidence selected the correct tool. |
| fa-single-2-3 | رسید ثبت‌شده برای 0x6982e33a5a072b24804bdb8e53c49d6f1c1b383314d5b1e67b14a7b6e8b1a30c را پیدا کن؟ | `["get_transaction_receipt"]` | `["get_transaction"]` | **Corrected.** Receipt boundary. Transaction details substituted for a receipt. Explicit receipt evidence selected the correct tool. |
| fa-single-2-4 | گس مصرف شده برای 0xff1738a3748aafc7ee79a3d3726935542403536a9f5b087e00697947fc2a827e را از رسید استخراج کن؟ | `["get_transaction_receipt"]` | `["calculate_transaction_fee"]` | **Corrected.** Receipt boundary. Fee substituted for gas used or effective gas price. Explicit receipt evidence selected the correct tool. |
| fa-single-2-5 | تعداد لاگ‌های رسید تراکنش به شناسه 0xb77d05efb519665312685102ae805ea65a518b8ea76a3aa47ac2e71cd8aa865a را بگو؟ | `["get_transaction_receipt"]` | `["UNSUPPORTED"]` | **Corrected.** Receipt boundary. A receipt/log request was refused. Explicit receipt evidence selected the correct tool. |
| fa-single-2-6 | رسید روی زنجیره تراکنش 0x29459a131f1d03ec99ab200bb001e651252092045bf94cd43f92509024d8feed رو میخوام لطفاً. | `["get_transaction_receipt"]` | `["get_transaction"]` | **Corrected.** Receipt boundary. Transaction details substituted for a receipt. Explicit receipt evidence selected the correct tool. |
| fa-single-2-7 | قیمت مؤثر گس در رسید 0x0fa38ec976eafa15be050ebd8d527be73db17c5582ecf2f767efa79929f3e3c4 به وی چند بوده لطفاً. | `["get_transaction_receipt"]` | `["calculate_transaction_fee"]` | **Corrected.** Receipt boundary. Fee substituted for gas used or effective gas price. Explicit receipt evidence selected the correct tool. |
| fa-single-2-8 | رسید ثبت‌شده برای 0x383ff431878b06543884a8a2047dc4e66b28e73ffad8b7b914c18df0f34d3ec6 را پیدا کن لطفاً. | `["get_transaction_receipt"]` | `["UNSUPPORTED"]` | **Corrected.** Receipt boundary. A receipt/log request was refused. Explicit receipt evidence selected the correct tool. |
| fa-single-2-9 | گس مصرف شده برای 0x0fa55435320624ace5b3261e12331e3dbd105af6780c691475da6e8a2c62bd52 را از رسید استخراج کن لطفاً. | `["get_transaction_receipt"]` | `["calculate_transaction_fee"]` | **Corrected.** Receipt boundary. Fee substituted for gas used or effective gas price. Explicit receipt evidence selected the correct tool. |
| fa-single-2-10 | تعداد لاگ‌های رسید تراکنش به شناسه 0xeb4f1bb9376be0b2c9cf451d93e908416266666e16e928219d3a202f12f514a1 را بگو لطفاً. | `["get_transaction_receipt"]` | `["UNSUPPORTED"]` | **Corrected.** Receipt boundary. A receipt/log request was refused. Explicit receipt evidence selected the correct tool. |
| fa-single-3-3 | برای هش 0x6982e33a5a072b24804bdb8e53c49d6f1c1b383314d5b1e67b14a7b6e8b1a30c نتیجهٔ روی زنجیره را تأیید کن؟ | `["get_transaction_status"]` | `["UNSUPPORTED"]` | **Corrected.** Indirect status. An implicit inclusion/outcome question was refused; Python recognized the status phrase. |
| fa-single-3-8 | برای هش 0x383ff431878b06543884a8a2047dc4e66b28e73ffad8b7b914c18df0f34d3ec6 نتیجهٔ روی زنجیره را تأیید کن لطفاً. | `["get_transaction_status"]` | `["UNSUPPORTED"]` | **Corrected.** Indirect status. An implicit inclusion/outcome question was refused; Python recognized the status phrase. |
| fa-single-5-5 | موجودی حساب 0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc در قرارداد توکن 0x5fbdb2315678afecb367f032d93f642f64180aa3 را گزارش کن؟ | `["get_token_balance"]` | `["get_balance","get_token_balance"]` | **Corrected.** Native versus token balance. Qwen proposed native and token balance for one holder/contract operation; typed token cues retained only ERC-20 balance. |
| fa-single-5-7 | مانده توکنِ قرارداد 0x5fbdb2315678afecb367f032d93f642f64180aa3 را برای مالک 0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc چک کن لطفاً. | `["get_token_balance"]` | `["get_token_balance","get_balance"]` | **Corrected.** Native versus token balance. Qwen proposed native and token balance for one holder/contract operation; typed token cues retained only ERC-20 balance. |
| fa-single-5-10 | موجودی حساب 0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266 در قرارداد توکن 0x5fbdb2315678afecb367f032d93f642f64180aa3 را گزارش کن لطفاً. | `["get_token_balance"]` | `["get_balance","get_token_balance"]` | **Corrected.** Native versus token balance. Qwen proposed native and token balance for one holder/contract operation; typed token cues retained only ERC-20 balance. |
| fa-single-9-2 | پیام خطای ثبت شده تحت سناریوی rejected-020 را بگو؟ | `["get_rejected_attempt"]` | `["analyze_transaction_failure"]` | **Corrected.** Recorded rejection boundary. Mined failure substituted for recorded rejection; the explicit scenario recovered the historical tool. |
| fa-single-9-5 | اطلاعات خطای ثبت شده برای ارسال rejected-003 را گزارش کن؟ | `["get_rejected_attempt"]` | `["analyze_transaction_failure"]` | **Corrected.** Recorded rejection boundary. Mined failure substituted for recorded rejection; the explicit scenario recovered the historical tool. |
| fa-single-9-7 | پیام خطای ثبت شده تحت سناریوی rejected-005 را بگو لطفاً. | `["get_rejected_attempt"]` | `["analyze_transaction_failure"]` | **Corrected.** Recorded rejection boundary. Mined failure substituted for recorded rejection; the explicit scenario recovered the historical tool. |
| fa-single-9-10 | اطلاعات خطای ثبت شده برای ارسال rejected-008 را گزارش کن لطفاً. | `["get_rejected_attempt"]` | `["analyze_transaction_failure"]` | **Corrected.** Recorded rejection boundary. Mined failure substituted for recorded rejection; the explicit scenario recovered the historical tool. |
| fa-edge-11 | وضعیت هر دو مورد 0x2e9d3cdd926449400c15977c6bb1b587bc6519ed6b7cbae644a6b05df865604b و 0x7b3f271e0d5351860bd75e573b4500d5f5d186170c0ed9b914678e3a89f190eb رو جدا بگو. | `["get_transaction_status","get_transaction_status"]` | `["get_transaction_status"]` | **Corrected.** Fan-out multiplicity. Prompt asks for each tool once; scorer expects two occurrences. Only Python expands one status intent to two hashes. |

### Conversational raw miss

The nine final tool or binding misses have no history. The raw-only miss `en-session-2-2` has one preceding turn, reproduced below. The model input for the correction contains only the masked new user turn. [Workflow.select](../../experiments/m2_langgraph/policy.py#L135-L141) then restores the last validated transaction tool because the user explicitly corrects a single hash. Qwen did not have that tool context. Its refusal cannot establish that the model would misunderstand a fully contextualized correction.

**Previous user turn**
```text
Please read the status attached to 0x814b67b479e73e72790a27e6f35a9e336d1f25dfb15b10ca665548baa23fee21.
```

**Previous assistant response**
```text
Transaction: 0x814b67b479e73e72790a27e6f35a9e336d1f25dfb15b10ca665548baa23fee21
Status: SUCCESS
Evidence: VERIFIED
```

**Correction evaluated by the raw model**
```text
Actually, use this one: 0x887c9c3d769645f69ce6d504953e4cf5cf730a34f847690a1143e81f2fd2016b.
```

### Raw error patterns and language split

| Pattern | Count |
| --- | ---: |
| Receipt boundary | 9 |
| Recorded rejection boundary | 9 |
| Native versus token balance | 5 |
| Indirect status | 4 |
| Transaction detail versus status | 3 |
| Fan-out multiplicity | 2 |
| Context absent from model prompt | 1 |

| Measure | English | Persian | Combined |
| --- | ---: | ---: | ---: |
| Applicable tool requests | 102 | 102 | 204 |
| Raw misses | 11/102 (10.78%) | 22/102 (21.57%) | 33/204 |
| Raw misses repaired downstream | 10/11 | 21/22 | 31/33 |
| Raw misses still failing | 1 | 1 | 2 |
| New failures after a correct raw proposal | 2 | 5 | 7 |
| Final tool or binding failures | 3/102 | 6/102 | 9/204 |

Persian raw errors were twice as common in this corpus. Nine Persian receipt prompts alone account for nine misses. Several are variants of the same template, so the observations do not support a general bilingual accuracy claim or a precise estimate of model ability. Historical submission errors were confused with execution errors in both languages. Some raw native/token double proposals reflect an overlapping operation boundary even with clear addresses. The parser ambiguity in the historical case is concrete: [ROUTER_SCHEMA](../../m2_agent/prompts.py#L21-L27) accepts an array of individually permitted enum values and cannot express the mutually exclusive tool/refusal disposition by itself.

The two fan-out cases are different. [Prompt line 8](../../m2_agent/prompts.py#L8) directs Qwen to list each operation once, while [the raw metric](../../experiments/m2_langgraph/benchmark.py#L93-L96) expects two identical tool names because two hashes are requested. Both returns are correct under the routing prompt's operation-level representation. Python expands both correctly. Those are **scoring-contract incompatibilities**, not evidence of a semantic misunderstanding. The official 171/204 score remains recorded. A separate operation-type diagnostic may be useful if the architect approves a revised metric or a subject-aware raw schema.

## Prioritized remediation plan

| Priority | Smallest proposed change | Expected benefit | Limit and regression risk |
| --- | --- | --- | --- |
| P1 | Separate explicit requested fields from incidental qualifiers in capability matching. Apply this first to fee plus sender, and nonce plus recording language. Preserve distinct coordinated requests. | Removes four observed extra-call failures. Avoids unnecessary evidence reads. | An overbroad suppress rule can omit a genuinely requested sender or status. Test independent operations and shared hashes in both languages. |
| P1 | Resolve contract/wallet role pairs before adding native balance or status. Compare semantic intent, identifier roles, and viable plan; ask only when roles genuinely conflict. | Addresses the four Persian token failures without changing the underlying tools. | Do not infer roles from position alone. Competing contracts, multiple holders, missing required fields, and genuine mixed requests still need clarification or fully validated calls. |
| P1 | Make model dispositions mutually exclusive in the structured output schema and retain Python's defensive check. If adopted, allow one safe schema-only recovery before a targeted clarification. | Prevents the observed mixed historical/refusal output from looking structurally acceptable. | A stricter schema may increase malformed responses with a small model. A retry adds latency and must never relax refusal or endpoint controls. |
| P2 | Add short bilingual contrast examples and field-focused tool descriptions for receipt vs transaction, gas units vs paid fee, and recorded submission vs mined failure. Pass only previously validated operation metadata for explicit contextual corrections. | Addresses recurring raw boundary errors and the proven missing-context case. | Prompt changes have not been measured. More context can bias new requests or add latency. Validate on fresh phrasing and explicit topic switches. |
| P2 | Make the raw plan representation and scoring contract agree. Choose one operation plus subject bindings, or define a separate operation-type score. Keep the existing baseline for comparability and obtain architect approval before any threshold change. | Separates legitimate fan-out from wrong operation selection and makes missing bindings directly observable. | Richer plans can be harder for Qwen to emit. Any changed metric must be reported alongside the original and separately justified. |
| P3 | Only if a fresh matched test still shows a substantial semantic gap after the prior changes, compare another local model under the same trusted rules, context, constraints, and hardware with architect approval. | Could test whether remaining semantic errors are capacity-sensitive. | This audit did not isolate capacity from prompt design. A larger model may exceed the 4 GB hardware budget, add latency, or still produce unsafe proposals. It would not correct deterministic over-routing. |

## Uncertainties and disposition

- The nine final failures reproduce from frozen parsed proposals and source code; their primary execution paths are confirmed. The exact historical raw JSON serialization is unavailable. Diagnostic replay text is separate.
- Proposal arrays show external behavior, not a model's private reasoning. The apparent prompt and model contributions are hypotheses where no controlled alternative was executed. No comparative claim about a stronger local model is justified.
- The source evidence shows no primary extraction failure among the nine. The five requests without calls stopped because the selected plan was incompatible or malformed. The four with extra calls each bound the correct literal to every executed operation.
- The output rules and scores were not changed, and no correction was applied. The replay used only the local Ollama routing endpoint and did not construct a blockchain adapter. The original dataset and selected comparative result files were hash-checked before and after. The main implementation and project status were preserved.

**MIXED_CAUSES.** Begin with application capability selection and role disambiguation, then validate prompt and schema changes on a new frozen corpus. Final authorization belongs to the software architect.

