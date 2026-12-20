"""The refund-policy MCP server (stdio); policy ids exist only here."""

import sys
from typing import Literal

from mcp import StdioServerParameters
from mcp.server import MCPServer

from refund_core.policies import POLICIES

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
