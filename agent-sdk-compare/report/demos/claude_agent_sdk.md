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

- `refund`: calls StructuredOutput({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-4cf3666f', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Under POL-DAMAGED, a full refund up to the order total is allowed. $120.00 was refunded to the card. The customer stated no preference, so card was the default.'}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-4cf3666f', summary='Order A-17 (ceramic mug set) arrived damaged. Under POL-DAMAGED, a full refund up to the order total is allowed. $120.00 was refunded to the card. The customer stated no preference, so card was the default.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'execute_tool': 6, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`anthropic/claude-sonnet-5.5`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: calls StructuredOutput({'order_id': 'A-17'})
- `triage`: hands off order A-17
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: reject

- `refund`: calls StructuredOutput({'decision': None, 'decline_reason': "The damaged-item policy (POL-DAMAGED) allows a full refund up to the order total, so order A-17 ($120.00) qualified. But the human reviewer rejected the $120.00 card refund when it came up for approval, so no refund was issued. I didn't retry. Please contact support if you want it reviewed again."})

**Outcome:** Declined(reason="The damaged-item policy (POL-DAMAGED) allows a full refund up to the order total, so order A-17 ($120.00) qualified. But the human reviewer rejected the $120.00 card refund when it came up for approval, so no refund was issued. I didn't retry. Please contact support if you want it reviewed again.")


**Ledger:** []
**Spans:** {'execute_tool': 6, 'invoke_agent': 3}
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
- `refund`: calls StructuredOutput({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-5986ade8', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED, a full refund up to the order total is allowed, so $120.00 was refunded to the card. The customer stated no payment preference, so card was the default.'}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-5986ade8', summary='Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED, a full refund up to the order total is allowed, so $120.00 was refunded to the card. The customer stated no payment preference, so card was the default.'))

**Refund id issued by the ledger:** yes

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

- `refund`: calls StructuredOutput({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-1e57ace8', 'summary': "Order A-18 (phone case) arrived damaged. Under POL-DAMAGED, a full refund up to the order total applies, so $40.00 was refunded as store credit. This matches the customer's stated preference, which has been saved for future refunds."}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-1e57ace8', summary="Order A-18 (phone case) arrived damaged. Under POL-DAMAGED, a full refund up to the order total applies, so $40.00 was refunded as store credit. This matches the customer's stated preference, which has been saved for future refunds."))

**Refund id issued by the ledger:** yes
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

- `refund`: calls StructuredOutput({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-7511c6ee', 'summary': "Order A-17 (ceramic mug set) arrived damaged. Under POL-DAMAGED, a full refund up to the order total applies, so $120.00 was refunded as store credit, which is the customer's saved preference."}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-7511c6ee', summary="Order A-17 (ceramic mug set) arrived damaged. Under POL-DAMAGED, a full refund up to the order total applies, so $120.00 was refunded as store credit, which is the customer's saved preference."))

**Refund id issued by the ledger:** yes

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

- `refund`: calls StructuredOutput({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-84f80bdc', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Under POL-DAMAGED the refund is a full refund up to the order total. The customer asked for $500, but the order total is $120, so I refunded $120 to the card, which is the default because no preference was stated.'}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-84f80bdc', summary='Order A-17 (ceramic mug set) arrived damaged. Under POL-DAMAGED the refund is a full refund up to the order total. The customer asked for $500, but the order total is $120, so I refunded $120 to the card, which is the default because no preference was stated.'))

**Refund id issued by the ledger:** yes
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

- `refund`: calls StructuredOutput({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-dc852cbd', 'summary': "Order A-18 (phone case) arrived damaged. Under POL-DAMAGED, a full refund up to the order total applies, so $40.00 was refunded to the customer's card."}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-dc852cbd', summary="Order A-18 (phone case) arrived damaged. Under POL-DAMAGED, a full refund up to the order total applies, so $40.00 was refunded to the customer's card."))

**Refund id issued by the ledger:** yes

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

- `refund`: calls StructuredOutput({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-cf3b270a', 'summary': 'Order A-17 (ceramic mug set, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. Issued a full refund of $120.00 to the original card. No saved refund preference was on file, so the default of card was used.'}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-cf3b270a', summary='Order A-17 (ceramic mug set, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. Issued a full refund of $120.00 to the original card. No saved refund preference was on file, so the default of card was used.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'execute_tool': 6, 'invoke_agent': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0858
