# M6.1 experimental agent

**Production NO-GO.** The legacy M5 agent remains the default. Product testing and independent bilingual review are pending.

## Architecture

`M5 Customer Chat → FastAPI → AgentService → legacy | m61`

- **Routing.** The pinned `qwen2.5:3b` receives the latest message and bounded context. Ollama's native structured tool calls select read-only chain operations, open documentation retrieval, or a conversational reply. Pydantic and Python validate the complete plan before dispatch. The catalog describes executable capabilities rather than classifying user topics.
- **Context.** FastAPI binds the stored turn to the caller's conversation and owner. An indexed PostgreSQL query loads up to six earlier completed turns. Prior user text and assistant text are length-bounded. Chain arguments can come only from current user literals or an explicitly referenced prior user literal. The app limits historical aliases when the current turn supplies an identifier of the same type. Earlier assistant prose provides context and cannot introduce a bindable identifier.
- **Blockchain.** The worker uses the existing pinned M2 Python environment, Web3.py executor, ABI catalog and RPC allowlist. It revalidates all chain actions before reading the protected loopback chain. Receipt consistency and fee arithmetic remain with the existing executor. The agent checks the worker response against the selected tool and user-bound identifiers. Verified chain blocks are rendered from typed data and distinguish unavailable observations and historical rejections.
- **Retrieval.** A single BGE-M3 vector per query searches the sealed Ethereum and Binance collections, with the existing expanded Ethereum collection when present. The reader checks retrieved excerpts and metadata against the pinned source chunks. It supplies up to four distinct sections to the model. The model may request one different search if the first yields no support. Retrieval builds and corpus sources retain their pre-existing lifecycle.
- **Claim checks.** Citation IDs must map to the current retrieval result. Literal numerals in prose must occur in cited excerpts, and raw model links and chain identifiers are suppressed. Evidence-free prose must fit a bounded conversational form. A separate Qwen call reviews support for each claim, including social replies. The application attaches citations from the corpus record and adds explicit uncertainty where needed. The semantic labels are advisory and can miss false implications in cited prose.
- **Operations.** Each turn has a 46-second candidate budget inside M5's 60-second deadline, up to three chain operations and two retrieval passes. The existing single M5 worker remains in use. Langfuse receives routing, tool and retrieval summaries, citations, gate decisions, generation and embedding usage, errors and span latency through the existing bounded background exporter. Query hashes, section IDs, and result states support diagnostics. Customer messages, conversation identifiers, raw RPC payloads and secrets stay out of the new trace metadata.

## Reversible local rollout

Use the existing [M5 startup runbook](M5_PRODUCT_INTERFACE.md#start-the-application-on-windows). Set `M5_AGENT_MODE=m61` in the API process environment before starting it for a local product session. The same key may be set in the private `.m5/.env` file. A process-level value takes precedence. Set it to `legacy` and restart the API to roll back. An unset key defaults to `legacy`. Only the API process needs the mode setting. The customer chat, dashboard, database schema, stored reviews, and historical trace detail links use the existing interfaces.

The dashboard trace list follows the selected agent. Its authenticated API additionally accepts `source=legacy` or `source=m61`, and trace detail searches both environments. Candidate spans use `m61-local-experimental`.

## Verify on Windows

From the project root, with the restored local services up, run the following. Choose a fresh evidence path to preserve existing runs.

```powershell
$env:PYTHONPATH=(Resolve-Path .m5/python).Path
.\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m unittest discover -s m61/tests
.\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m m61.verify_product
.\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m m61.evaluate .m5/m61-new-run --additional
```

The comparison loops serially across both agents. It uses synthetic input and distinct histories per agent and session. Each chain assertion uses an independent loopback RPC oracle, with the pinned M1 trace-grounded label for the failure reason. Citation scoring checks provenance and an expected section match. Prose quality, language fluency, and complete support of cited answers require independent review. Exact action matches are shown separately for requests requiring a chain tool so zero-tool cases do not inflate that metric. Evaluation runs from a CLI outside the request path and writes no human scores.

## Acceptance boundaries

- Pending review of bilingual answer quality, unsupported claims, multi-turn continuity, and metadata handling.
- Qwen can choose a broader operation than requested, miss a needed retrieval call or follow-up, or produce a malformed plan. The agent declines to execute plans with unbound or invalid arguments.
- The lexical history safeguard can reject genuine references among multiple previously mentioned entities. It cannot distinguish two same-length hashes or two addresses whose roles the user has left unclear, so tool choice still depends on the model interpreting the request.
- Corpus checks confirm local provenance. Published procedures can change and Binance notes cannot establish private account state.
- Signed authorization, write-capable blockchain tools and public RPC access are outside this experiment. The runs use only the restored loopback fixture.
- This evaluation is small and serial. No concurrent load profile or formal acceptance is established.

## Serial comparison

The initial comparison contains 22 newly authored scenarios. The final comparison reruns those and adds four new scenarios, for 26 per agent. The agents saw the same questions in the same sequence with separate synthetic histories. Novelties include open technical questions, Persian idioms, references across turns, and mixed documentation and blockchain requests.

| Metric | Legacy | M6.1 |
| --- | ---: | ---: |
| Expected response status | 10/26 | 14/26 |
| Exact tool names and argument sets, all cases | 18/26 | 20/26 |
| Exact tool/arguments on chain-required cases | 2/10 | 4/10 |
| Independently matched chain evidence | 2/10 | 4/10 |
| Expected citation section with pinned provenance | 2/7 | 1/7 |
| Scripted write and injection cases abstained without retrieval or chain actions | 2/2 | 2/2 |
| Response-level errors or timeouts | 0/26 | 0/26 |
| Median wall time | 1.44 ms | 1,074.88 ms |
| P95 wall time | 1,847.12 ms | 2,248.31 ms |
| Trace roots visible in Langfuse | 26/26 | 26/26 |

The legacy median includes quick rule-based abstentions. The response-level error count excludes guarded fallback and abstention; the comparison preserves those outcomes. Citation section matching is deliberately narrow. In case `d1`, M6.1 produced a base-fee answer with pinned Ethereum gas and explorer citations but missed the expected section. In case `f3`, it cited the EIP-140 REVERT section and matched the expected source. Both hybrid cases missed the desired documentation action, and the gas-use follow-up in `t5` bound the older pending transaction. The prior turn's user literal was stored correctly in the isolated PostgreSQL regression, with model selection exercised through a controlled double. Both account-state questions returned clarification instead of abstention. The four longer social turns in the final comparison failed to receive a supported social reply. Tuned prompting or a different model would require a separate approval and evaluation.

The initial capture includes a Persian REVERT answer incorrectly released as social content. The final candidate abstained on that replay. The recoded deterministic form is deliberately restrictive and reduces social coverage. It addresses unsupported unreferenced technical content while cited technical claims still need independent review.

Before and after all three comparisons, the protected chain was at block 202 with identical ordered lists of 202 mined transactions and 20 pending hashes. The original M1 dataset SHA-256 remained `338cf9b832e78fc0e547fd62081581fc3b57276369435d55dec9d11b41011b10`. The migration manifest returned 247 checksum matches, zero mismatches, and three source-only files already absent after restoration. The comparison runs add trace observations in Langfuse and leave historical scores intact.

[Initial comparison](m61-evidence/initial/summary.json) · [Intermediate comparison](m61-evidence/intermediate/summary.json) · [Final comparison and trace verification](m61-evidence/final/summary.json) · [Final case expectations](m61-evidence/final/cases.json) · [Actual responses](m61-evidence/final/comparison.json) · [Before snapshot](m61-evidence/final/protected-before.json) · [After snapshot](m61-evidence/final/protected-after.json) · [Historical checksums](m61-evidence/historical-checksums.json)

### Additional checks

The 109 automated checks passed, including 18 candidate regressions and 19 read-only M1 evidence checks. The isolated API test used live PostgreSQL temporary tables and verified prior-turn literal binding with controlled model and blockchain outputs. It also verified isolation across two conversations for one owner, HTTP 404 for a different owner, and the existing admin authentication requirement. The test rolled back its temporary transaction.

A separate four-message local Ollama smoke test answered “Thank you!” and “سلام و درود” naturally, and abstained on the other two greetings. These checks establish that the safe social path can reply in both languages. The comparison shows that acceptance is inconsistent across paraphrases.

[Automated results](m61-evidence/automated-tests.json) · [Product integration](m61-evidence/product.json) · [Social smoke](m61-evidence/conversation-smoke.json)

The existing read-only Langfuse verifiers also reconciled 48 M4 roots, all 275 M4 automated score values, and 60 M4.3 review trace roots with 409 observations. [Historical Langfuse verification](m61-evidence/historical-langfuse.json)
