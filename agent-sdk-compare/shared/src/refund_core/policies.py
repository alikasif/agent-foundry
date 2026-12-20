"""The refund policies; the MCP server serves them and the guardrails check ids."""

POLICIES: dict[str, dict[str, str]] = {
    "damaged": {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"},
    "change_of_mind": {"policy_id": "POL-CHANGE-OF-MIND", "rule": "store credit only"},
}

POLICY_IDS = frozenset(policy["policy_id"] for policy in POLICIES.values())
