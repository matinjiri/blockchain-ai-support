// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";

contract TransactionScenarios {
    error Unauthorized(address caller);
    error InvalidInput(uint256 value);
    error ScenarioError(uint256 code);

    address public immutable owner = msg.sender;
    IERC20 public immutable token;

    constructor(IERC20 testToken) {
        token = testToken;
    }

    function pull(address from, address to, uint256 amount) external {
        if (msg.sender != from) revert Unauthorized(msg.sender);
        require(token.transferFrom(from, to, amount), "Token transfer failed");
    }

    function ownerOnly() external view {
        if (msg.sender != owner) revert Unauthorized(msg.sender);
    }

    function validate(uint256 value) external pure {
        if (value == 0) revert InvalidInput(value);
    }

    function explicitRevert() external pure {
        revert("Controlled revert");
    }

    function customError(uint256 code) external pure {
        revert ScenarioError(code);
    }

    function exhaustGas() external pure {
        assembly {
            for { } 1 { } { }
        }
    }
}
