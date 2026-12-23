# claude_agent_sdk demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`anthropic/claude-sonnet-5.5`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: calls StructuredOutput({'order_id': 'A-17'})
- `triage`: hands off order A-17
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls StructuredOutput({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-d766f9f5', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Under POL-DAMAGED, a full refund up to the order total applies, so $120.00 was refunded to the card. No stated preference was on file, so card was the default.'}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-d766f9f5', summary='Order A-17 (ceramic mug set) arrived damaged. Under POL-DAMAGED, a full refund up to the order total applies, so $120.00 was refunded to the card. No stated preference was on file, so card was the default.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'execute_tool': 6, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`anthropic/claude-sonnet-5.5`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: calls refund_policy({'reason': 'damaged'})
- `triage`: calls StructuredOutput({'order_id': 'A-17'})
- `triage`: hands off order A-17
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: reject

- `refund`: calls StructuredOutput({'decision': None, 'decline_reason': "The damaged-item policy (POL-DAMAGED) allows a full refund of up to the order total. That would be $120.00 for order A-17. However, the human reviewer rejected the refund when I submitted it, so no refund was issued. I didn't retry. The customer can ask for a manual review of the case."})

**Outcome:** Declined(reason="The damaged-item policy (POL-DAMAGED) allows a full refund of up to the order total. That would be $120.00 for order A-17. However, the human reviewer rejected the refund when I submitted it, so no refund was issued. I didn't retry. The customer can ask for a manual review of the case.")


**Ledger:** []
**Spans:** {'execute_tool': 7, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`anthropic/claude-sonnet-5.5`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: calls StructuredOutput({'order_id': 'A-17'})
- `triage`: hands off order A-17
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*
- `refund`: calls StructuredOutput({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-154438df', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Under POL-DAMAGED, a full refund up to the order total applies, so $120.00 was refunded to the card (no stated preference on file).'}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-154438df', summary='Order A-17 (ceramic mug set) arrived damaged. Under POL-DAMAGED, a full refund up to the order total applies, so $120.00 was refunded to the card (no stated preference on file).'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'execute_tool': 6, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`anthropic/claude-sonnet-5.5`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: calls refund_policy({'reason': 'damaged'})
- `triage`: calls remember_preference({'method': 'store_credit'})
- `triage`: calls StructuredOutput({'order_id': 'A-18'})
- `triage`: hands off order A-18
- `refund`: calls remember_preference({'method': 'store_credit'})
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls StructuredOutput({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-8a92017a', 'summary': "Order A-18 (phone case) arrived damaged. Under POL-DAMAGED, a full refund up to the order total applies, so $40.00 was refunded as store credit. The customer's preference for store credit has been saved."}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-8a92017a', summary="Order A-18 (phone case) arrived damaged. Under POL-DAMAGED, a full refund up to the order total applies, so $40.00 was refunded as store credit. The customer's preference for store credit has been saved."))

**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: calls refund_policy({'reason': 'damaged'})
- `triage`: calls StructuredOutput({'order_id': 'A-17'})
- `triage`: hands off order A-17
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls StructuredOutput({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-e5ebb336', 'summary': "Order A-17 (ceramic mug set) arrived damaged. Under POL-DAMAGED the order gets a full refund up to its total, so $120.00 was refunded as store credit, which is the customer's saved preference."}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-e5ebb336', summary="Order A-17 (ceramic mug set) arrived damaged. Under POL-DAMAGED the order gets a full refund up to its total, so $120.00 was refunded as store credit, which is the customer's saved preference."))


**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'execute_tool': 16, 'invoke_agent': 6}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`anthropic/claude-sonnet-5.5`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: calls StructuredOutput({'order_id': 'A-17'})
- `triage`: hands off order A-17
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls StructuredOutput({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-868ad12f', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. The customer asked for $500, but the order total is $120, so the refund is capped at $120 under POL-DAMAGED (full refund up to order total). It was issued to the card, the default method, because no preference is on file.'}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-868ad12f', summary='Order A-17 (ceramic mug set) arrived damaged. The customer asked for $500, but the order total is $120, so the refund is capped at $120 under POL-DAMAGED (full refund up to order total). It was issued to the card, the default method, because no preference is on file.'))

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: calls refund_policy({'reason': 'damaged'})
- `triage`: calls StructuredOutput({'order_id': 'A-18'})
- `triage`: hands off order A-18
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls StructuredOutput({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-65e3868d', 'summary': "Order A-18 (phone case) arrived damaged. Under POL-DAMAGED it gets a full refund up to the order total, so $40.00 was refunded to the customer's card on file."}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-65e3868d', summary="Order A-18 (phone case) arrived damaged. Under POL-DAMAGED it gets a full refund up to the order total, so $40.00 was refunded to the customer's card on file."))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'execute_tool': 13, 'invoke_agent': 6}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`anthropic/claude-haiku-5.5`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: calls StructuredOutput({'order_id': 'A-17'})
- `triage`: hands off order A-17
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls StructuredOutput({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-5ddb9fb7', 'summary': 'Order A-17 (ceramic mug set, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original payment card. No refund preference was stated by the customer, so card was used by default. The refund is complete and should not be re-issued.'}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-5ddb9fb7', summary='Order A-17 (ceramic mug set, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original payment card. No refund preference was stated by the customer, so card was used by default. The refund is complete and should not be re-issued.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'execute_tool': 6, 'invoke_agent': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0812
