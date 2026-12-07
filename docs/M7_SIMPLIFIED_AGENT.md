# M7 simplified conversational agent

**Experimental. Production NO-GO.** This mode remains selectable with `M5_AGENT_MODE=m7`. The default configuration remains `legacy`. The current local manual-review session uses [M7.1](M71_RAG_RELEVANCE.md).

## Request path

`Current message + owner-scoped history → Ollama → optional native tool rounds → response`

The existing M5 service reads the latest six completed user turns from PostgreSQL. The selected pinned model receives normal chat roles and chooses whether to speak, ask a question, or call a tool. Routing, tool choice and final prose share the native chat loop. A conversation or general educational answer can complete in one generation. The model can use four generation rounds, at most three tools in a batch and six calls per request, within a 42-second agent budget. The original M7 evaluation used Qwen2.5 3B.

The native tools include separate Ethereum and Binance documentation searches, both over the existing sealed BGE-M3/ChromaDB collections. Search results receive per-turn citation IDs. The application resolves those IDs against retrieved metadata and supplies the citation links. The customer view derives each badge from the actual source. Ethereum and Binance sources can appear together with distinct labels.

The existing read-only Web3.py worker checks arguments and confirms chain 31337 at the protected loopback RPC. Python accepts identifiers supplied in the current or previous user messages and validates a whole tool batch before dispatch. A batch that silently reduces multiple current transaction hashes to one is rejected. Specific chain observations are rendered from verified worker output, and displayed Binance policy text is taken from pinned public excerpts. General model prose has a separate provenance label. The release checks withhold recognizable unsupported state or policy claims, untrusted links, and invented citation references. A withheld draft may trigger one corrective generation inside the same loop. Unselected retrieval appears as explicitly labeled context. The application enforces the read-only boundary on direct write requests.

## Use the existing interface

Open a new conversation in the [customer chat](http://127.0.0.1:13005/). The [admin dashboard](http://127.0.0.1:13005/admin) displays M7 traces in its observability view. Existing conversations and evaluation results remain available in their original stores.

To launch M7 in PowerShell, stop the existing FastAPI process listening on port 18085 from its launch session, then run the following command.

```powershell
Set-Location 'D:\Intelligent Support'
$env:PYTHONPATH = (Resolve-Path .m5/python).Path
$env:M5_AGENT_MODE = 'm7'
$env:M7_MODEL = 'gemma4:e2b'
$env:M7_DEBUG = '0'
& .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m uvicorn m5.api:app --host 127.0.0.1 --port 18085
```

`M7_MODEL` accepts `gemma4:e2b` and `qwen2.5:3b`. The latter is the M7 default when the key is absent. `.m5/.env` stores the local selection and process-level values take precedence. Gemma uses native tools with thinking disabled and a 30-minute Ollama keep-alive. Warm it through the local Ollama API before testing after a cold start, since a cold load can exceed M7's per-call deadline.

Use `legacy`, `m61`, or `m62` instead of `m7` and restart only FastAPI to switch modes. The same Next.js frontend can stay running on port 13005. Deployment used the existing Node 24 runtime and the installed dependencies.

## Local Langfuse debugging

M7 always sends bounded metadata for token usage, latency, source scope, tool names and status or rejection reasons through the existing background exporter. Set `M7_DEBUG=1` in the API process environment and restart it to also include redacted model messages and raw output, tool arguments and results, retrieved excerpts, and the final reply. The running manual-review service uses `M7_DEBUG=0`.

Debug observations remain in the existing [local Langfuse project](http://127.0.0.1:13104/) under `m7-local-experimental`. The application masks wallet and transaction identifiers, credential patterns and email addresses in these retained fields. Redaction is pattern-based. Use synthetic inputs for debug runs and keep shared trace exports restricted. The admin trace list accepts `source=m7`, `source=legacy`, `source=m61`, and `source=m62`.

## Baseline design

A read-only PostgreSQL query found seven persisted M6.2 manual turns. All seven were Persian. The published baseline preserves the generic prompt and answer text while excluding customer session identifiers. The direct Ollama baseline uses the same pinned model without tools or application instructions. It replays one utterance at a time, while the stored M6.2 rows came from the original conversation. Seven authored English analogues provide a bilingual check. They are labeled separately from the recorded manual questions.

The M6.2 originals had six abstentions and one partial reply. Three greeting repetitions, a generic help request and the token-standard question were withheld. The memo reply gave a fragment, and the private account question received a generic abstention. Raw Qwen could answer simple greetings and distinguish token standards more often in English. The Persian baseline also mixed scripts, gave uneven explanations and interpreted a blockchain memo as a general note. The product's routing and output gate introduced refusals, while raw Qwen had its own linguistic and domain limitations.

[Original manual baseline and English analogues](m7-evidence/manual-baseline.json)

## Reproduce evaluation

Use an unused output directory with the local services available.

```powershell
Set-Location 'D:\Intelligent Support'
$env:PYTHONPATH = (Resolve-Path .m5/python).Path
& .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m unittest discover -s m7/tests
& .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m m7.evaluate .m5/m7-new-evaluation
& .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m m7.verify_product .m5/m7-new-evaluation
```

The comparison includes 20 independently authored English and Persian turns, with isolated history for each mode. It records exact response text, tool calls, source IDs, latency, and an independent local oracle for chain cases. Test mode enables detailed Langfuse traces only for the recorded evaluation prompts. The live product check exercises the Next.js proxy, the deployed FastAPI worker, persisted conversation history and authenticated Langfuse trace readback with detailed capture off.

## Measured results

| Final 20-turn comparison | Direct Ollama | M6.2 | M7 |
| --- | ---: | ---: | ---: |
| Exact tool and independently verified chain result | — | 6/6 | 3/6 |
| Model-selected pinned citations in the requested corpus | — | 3/6 | 0/6 |
| Retrieved context or selected citations in the requested corpus | — | 3/6 | 2/6 |
| Median wall time | 3,433 ms | 965 ms | 2,081 ms |
| P95 wall time | 3,823 ms | 1,877 ms | 8,894 ms |
| Runtime errors | 0 | 0 | 0 |

The comparison uses the same 20 written test turns for all three modes. It includes two multi-turn sessions per mode. Latency includes each mode's generation and tool work. Direct Ollama had no tool access and a shorter output budget. The first-loop prompts were fresh. The final run reused that frozen set to check the reviewed changes.

M7 produced ordinary replies to the stored Persian greetings that M6.2 withheld. The replay still exposed repetition, unnatural Persian phrasing and incorrect technical details in the token-standard and memo questions. The English analogues are separate from the original manual sequence. An `answered` status did not establish response quality.

In the fresh comparison, M7 correctly checked the two explicit local transactions. It also retrieved the failed receipt and related EIP-658 context for the English hybrid case. It missed both history-dependent chain tools, selected transaction details in place of the actual fee in the Persian hybrid, and abstained on both conversational Binance policy cases. Its guard withheld the earlier transfer promise and both final write attempts returned a read-only refusal. Manual review found further inaccuracies and omissions in general prose. Retrieved context records where the material came from, while factual sufficiency still depends on the match to the question.

The two earlier runs are retained, including their refusals and incorrect replies. Their traces helped distinguish scope and source-selection problems from a failure to call a tool. The later changes added a documented release guardrail and preserved real retrieved context when the final model reply lacked a valid citation.

[Qualitative review of actual replies](m7-evidence/final/QUALITATIVE_REVIEW.md) · [Full fresh transcripts](m7-evidence/final/fresh-transcripts.json) · [Manual replays and analogues](m7-evidence/final/manual-m7.json) · [Final timing, tool and trace evidence](m7-evidence/final/summary.json) · [First loop](m7-evidence/first-loop/summary.json) · [Native retry](m7-evidence/native-retry/summary.json)

## Preservation and verification

All 147 automated checks passed, including the new M7 controls and the read-only M1 regressions. The rebuilt frontend passed TypeScript and its production build. Both protected snapshots matched at block 202, with the same 202 mined transactions, 20 pending hashes and the original M1 dataset SHA-256. The existing historical Langfuse runs reconciled 275 M4 scores and 60 M4.3 trace roots.

All 34 M7 final evaluation trace roots were visible. All 48 model observations carried redacted input, raw output and token usage. Tool arguments and results were visible on four blockchain spans, retrieval input and excerpts on two document spans, and validation details on three rejection spans. Debug-off live local traces retain usage and structured status metadata.

[Regression counts](m7-evidence/automated-tests.json) · [Protected state before](m7-evidence/final/protected-before.json) · [Protected state after](m7-evidence/final/protected-after.json) · [Historical Langfuse verification](m7-evidence/historical-langfuse.json)

The deployed Next.js pages and the authenticated admin trace view responded successfully. Four smoke turns ran through the frontend proxy and persisted in a separate customer session. The explicit Binance-tool request returned three citations with Binance provenance, including the network-matching note. The ordinary Persian question about what to provide for a check received a response that mentioned the transaction hash, with unnecessary hardware and amount details. The unauthorized write was refused. All four traces retained token usage and status metadata with raw fields absent. Both documentation tools also returned correctly scoped pinned chunks in independent live probes.

A grammar-boundary fix narrowed the direct-write guard after the first live smoke caught a Persian information question being mistaken for a write. The exact guard decision remained the same for all 34 evaluation and replay inputs. The live product check and M7 regressions were rerun after deploying the fix. A final read-only snapshot also matched the protected comparison state.

[Live product and trace readback](m7-evidence/live-product.json) · [Scoped retrieval](m7-evidence/scoped-retrieval.json) · [Write-guard comparison](m7-evidence/write-guard-parity.json) · [Protected state after deployment](m7-evidence/protected-live-review.json)
