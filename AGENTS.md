# Engineering instructions

- Implement only the approved milestone and record acceptance evidence in `docs/PROJECT_STATUS.md`.
- Keep blockchain work on the loopback Hardhat chain with chain ID 31337. The M1 harness uses unlocked local development accounts. Future agent tools must be read-only.
- Derive transaction labels and reasons from RPC observations, receipts, and trace evidence. Use null when evidence is unavailable.
- Keep evaluation and Langfuse outside the critical request path. Obtain approval before adding infrastructure or external services.
- Preserve the existing R&D files under `D:\AI-Agent-Test`. Keep secrets and disposable node logs out of version control.
- Run automated tests and independently verify the live dataset before marking M1 READY_FOR_REVIEW.

- Treat port 8545 and `output/m1-dataset.json` as protected M1 evidence. Run transaction-producing tests, generation, and optional replay on a separate owned Hardhat process on port 8546. Preserve the protected evidence before and after remediation.

- Keep agent tool execution behind the read-only RPC allowlist. Treat all model routing outputs as untrusted and validate the entire plan and literal arguments before executing any tool.
