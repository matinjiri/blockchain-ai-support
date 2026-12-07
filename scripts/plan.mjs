import { call } from "./contracts.mjs";

export const STANDARD_PROFILE = {
  accountOffset: 0, prefix: "", counts: { SUCCESS: 100, FAILED: 100, PENDING: 20, REJECTED: 20 },
};
export const EXPANDED_PROFILE = {
  name: "additional-mined-v1", accountOffset: 5, prefix: "extra-",
  counts: { SUCCESS: 800, FAILED: 200, PENDING: 0, REJECTED: 0 },
};

export function plan(accounts, definitions, deployments, profile = STANDARD_PROFILE) {
  const [owner, empty, recipient, pendingSender, rejectedSender] = accounts.slice(profile.accountOffset);
  const token = (method, ...args) => call(definitions, deployments, "token", method, ...args);
  const scenario = (method, ...args) =>
    call(definitions, deployments, "scenarios", method, ...args);
  const eth = { to: recipient, value: "0x1", gas: "0x5208" };
  const success = [
    ["eth-transfer", owner, eth],
    ["token-transfer", owner, token("transfer", recipient, 1n)],
    ["token-approval", owner, token("approve", deployments.scenarios.address, 5n)],
    ["approved-token-transfer", owner, scenario("pull", owner, recipient, 1n)],
    ["valid-input", owner, scenario("validate", 1n)],
  ];
  const failure = [
    ["insufficient-allowance", empty, scenario("pull", empty, recipient, 1n),
      "ERC20InsufficientAllowance"],
    ["insufficient-token-balance", empty, token("transfer", recipient, 1n),
      "ERC20InsufficientBalance"],
    ["unauthorized-access", empty, scenario("ownerOnly"), "Unauthorized"],
    ["invalid-input", owner, scenario("validate", 0n), "InvalidInput"],
    ["explicit-revert", owner, scenario("explicitRevert"), "Error"],
    ["custom-error", owner, scenario("customError", 42n), "ScenarioError"],
    ["out-of-gas", owner, { ...scenario("exhaustGas"), gas: "0x55f0" }, "OUT_OF_GAS"],
  ];

  const groups = [
    ["SUCCESS", success],
    ["FAILED", failure],
    ["PENDING", [["pending-eth-transfer", pendingSender, eth]]],
    ["REJECTED", [
      ["intrinsic-gas-too-low", rejectedSender, { ...eth, gas: "0x5207" }],
      ["insufficient-eth-funds", rejectedSender, { ...eth, value: "0x100000000000000000000" }],
    ]],
  ];

  return groups.flatMap(([expected, cases]) =>
    Array.from({ length: profile.counts[expected] }, (_, index) => {
      const [scenarioName, from, fields, reason] = cases[index % cases.length];
      return {
        id: `${profile.prefix}${expected.toLowerCase()}-${String(index + 1).padStart(3, "0")}`,
        scenario: scenarioName, expected, expectedReason: reason ?? null,
        request: { from, value: "0x0", gas: "0x30d40", ...fields },
        contractAddress: fields.data ? fields.to : null,
      };
    }));
}
