import pytest
from mcp import Client

from refund_core.policy_mcp import POLICY_SERVER_PARAMS


@pytest.mark.anyio
async def test_policy_mcp_lists_and_answers() -> None:
    async with Client(POLICY_SERVER_PARAMS) as client:
        tools = await client.list_tools()
        result = await client.call_tool("refund_policy", {"reason": "damaged"})

    assert [tool.name for tool in tools.tools] == ["refund_policy"]
    assert result.structured_content is not None
    assert result.structured_content["policy_id"] == "POL-DAMAGED"
