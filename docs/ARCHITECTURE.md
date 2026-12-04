# Architecture

The attached Blockchain AI Support Agent High-Level Architecture v1 supplies the component layout. The written project brief defines milestone scope and acceptance criteria.

```mermaid
flowchart LR
    User --> UI[Web Chat UI]
    UI <--> API[FastAPI]
    API <--> Agent[Python Agent Core]
    API --> PG[PostgreSQL]
    Agent <--> Ollama[Ollama and Qwen2.5 3B]
    Agent <--> Tools[Read-only Blockchain Tools]
    Tools --> W3[Web3.py]
    W3 --> Chain[Local Hardhat Blockchain]
    Chain --> Contracts[Solidity Smart Contracts]
    Agent <--> KB[RAG Knowledge Base]
    Agent --> PG[PostgreSQL]
    Agent -. asynchronous telemetry .-> Langfuse[Langfuse Observability]
    Fixtures[M1 Ground Truth] -. offline inputs .-> Eval[AI Evaluation]
    Generator[M1 Transaction Generator] --> Chain
    Chain --> Fixtures
    Eval <--> PG
```

| Component | Responsibility |
| --- | --- |
| Web Chat UI and FastAPI | User conversation and API boundary |
| Python Agent Core and Ollama | Validate inputs, route tools, compose grounded responses, and run inference through the local model |
| Tool Calling and Input Validation | Validate tool arguments and enforce read-only blockchain access |
| Web3.py | Read Ethereum state and transaction evidence from Hardhat |
| Hardhat and Solidity | Provide a local Ethereum RPC and controlled contract scenarios |
| RAG Knowledge Base | Retrieve blockchain domain knowledge and its sources |
| PostgreSQL | Store application records, test cases, and evaluation results |
| AI Evaluation | Compare responses and tool use against ground truth offline and store results in PostgreSQL |
| Langfuse Observability | Collect telemetry asynchronously outside the response path |

M1 implements the chain, contracts, and a separate Node.js fixture harness. The harness owns account use, deployments, transaction submissions, mining controls, and evidence export. The historical dataset is verified on protected port 8545. New fixtures, state-changing tests, and optional replay run on an owned disposable node on port 8546. Both use the loopback interface and chain ID 31337. M2 adds the Python and Web3.py read-only path and a local CLI. The CLI is the M2 entry point. The Web UI, FastAPI, knowledge retrieval, datastore, and observability retain their planned milestone boundaries.

The diagram gives low gas as a pending example. M1 pauses automining to keep valid submissions in the mempool. Gas exhaustion during execution produces a mined failure, while intrinsic gas below the protocol minimum produces a rejected submission. The written brief specifies 20 pending and 20 rejected attempts.

## Dataset

The JSON envelope contains a schema version, network identity, deployment hashes and addresses, and scenario rows. Each row includes the attempted RPC request, expected and observed outcomes, and raw transaction and receipt where available. Wei amounts and gas quantities use decimal strings to preserve precision. A mined row uses the block timestamp. A pending or rejected row uses the UTC observation time. Contract address identifies the called contract, when applicable.

| Outcome | Evidence |
| --- | --- |
| SUCCESS | Mined receipt with status 1 |
| FAILED | Mined receipt with status 0. Trace evidence supplies verified failure details. |
| PENDING | RPC returns the transaction with a null block number and no receipt |
| REJECTED | Submission returns a JSON-RPC error for an invalid request, with no transaction hash |
| NOT_FOUND | Both lookups for a transaction hash return null |
| RPC_ERROR | An RPC failure or inconsistent lookup leaves the transaction outcome unresolved |

The 240 scenario rows cover the first four outcomes. The same dataset includes two separate lookup observations for NOT_FOUND and RPC_ERROR. The verifier repeats those lookups independently. The generator aborts on unexpected failures to avoid exporting an incomplete or mislabeled dataset. Inconsistent lookup pairs use RPC_ERROR with the available raw results. Schema v2 adds matched RPC request and response records for rejected attempts. The historical schema v1 dataset retains its original evidence.



## M2 execution path

User input enters the CLI and the Python agent. Ollama chooses named tools and selects among explicitly provided identifiers when a role is ambiguous. Pydantic validates the complete plan before execution. The Web3.py adapter checks chain ID and allows only read methods on the protected endpoint. Python validates transaction and receipt consistency, computes exact amounts, and decodes provenance-checked ABI data. It binds evidence to each entity and renders verified sections directly. Ollama proposes intent and tool choices through validated identifiers. See [M2 revised architecture](M2_REVISED_ARCHITECTURE.md).
