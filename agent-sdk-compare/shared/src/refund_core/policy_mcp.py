"""The refund-policy MCP server (stdio); policy ids exist only here."""

import sys
from typing import Literal

from mcp import StdioServerParameters
from mcp.server import MCPServer

POLICIES: dict[str, dict[str, str]] = {
    "damaged": {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"},
    "change_of_mind": {"policy_id": "POL-CHANGE-OF-MIND", "rule": "store credit only"},
}

POLICY_SERVER_PARAMS = StdioServerParameters(
    command=sys.executable, args=["-m", "refund_core.policy_mcp"]
)

mcp = MCPServer("policy")


@mcp.tool()
def refund_policy(reason: Literal["damaged", "change_of_mind"]) -> dict[str, str]:
    """Return the refund policy (policy_id and rule) for a refund reason."""
    return POLICIES[reason]


if __name__ == "__main__":
    mcp.run()
