# langgraph demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls TriageResult({'order_id': 'A-17'})
- `triage`: TriageResult -> Returning structured response: order_id='A-17' decline_reason=None
- `refund`: calls get_order({'order_id': 'A-17'}), calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {"refund_id": "RF-f3b2e3f9"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-f3b2e3f9', 'summary': 'Order A-17 arrived damaged. Under the damaged-item policy, a full refund of $120.00 to the original card has been approved.'}, 'decline_reason': None})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-f3b2e3f9', summary='Order A-17 arrived damaged. Under the damaged-item policy, a full refund of $120.00 to the original card has been approved.') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-f3b2e3f9', summary='Order A-17 arrived damaged. Under the damaged-item policy, a full refund of $120.00 to the original card has been approved.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chain': 22, 'execute_tool': 5, 'chat': 5}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls TriageResult({'order_id': 'A-17'})
- `triage`: TriageResult -> Returning structured response: order_id='A-17' decline_reason=None
- `refund`: calls get_order({'order_id': 'A-17'}), calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: reject

- `refund`: issue_refund -> {"error": "The human approver rejected this refund. Decline it."}
- `refund`: calls RefundResult({'decision': None, 'decline_reason': 'The refund request for order A-17 ($120.00, damaged item, POL-DAMAGED) was rejected by the human approver, so no refund was issued.'})
- `refund`: RefundResult -> Returning structured response: decision=None decline_reason='The refund request for order A-17 ($120.00, damaged item, POL-DAMAGED) was rejected by the human approver, so no refund was issued.'

**Outcome:** Declined(reason='The refund request for order A-17 ($120.00, damaged item, POL-DAMAGED) was rejected by the human approver, so no refund was issued.')


**Ledger:** []
**Spans:** {'chain': 22, 'execute_tool': 5, 'chat': 5}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls TriageResult({'order_id': 'A-17', 'decline_reason': None})
- `triage`: TriageResult -> Returning structured response: order_id='A-17' decline_reason=None
- `refund`: calls get_order({'order_id': 'A-17'}), calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*
- `refund`: issue_refund -> {"refund_id": "RF-476c5751"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-476c5751', 'summary': 'Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. Refund ID: RF-476c5751.'}})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-476c5751', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. Refund ID: RF-476c5751.') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-476c5751', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. Refund ID: RF-476c5751.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chain': 22, 'execute_tool': 5, 'chat': 5}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `triage`: calls TriageResult({'order_id': 'A-18', 'decline_reason': None})
- `triage`: TriageResult -> Returning structured response: order_id='A-18' decline_reason=None
- `refund`: calls get_order({'order_id': 'A-18'}), calls refund_policy({'reason': 'damaged'}), calls remember_preference({'method': 'store_credit'})
- `refund`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `refund`: remember_preference -> saved store_credit
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {"refund_id": "RF-aa386618"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-aa386618', 'summary': "Order A-18 (phone case, $40.00) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit, matching the customer's saved preference. Refund ID: RF-aa386618."}, 'decline_reason': None})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-aa386618', summary="Order A-18 (phone case, $40.00) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit, matching the customer's saved preference. Refund ID: RF-aa386618.") decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-aa386618', summary="Order A-18 (phone case, $40.00) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit, matching the customer's saved preference. Refund ID: RF-aa386618."))

**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls TriageResult({'order_id': 'A-17'})
- `triage`: TriageResult -> Returning structured response: order_id='A-17' decline_reason=None
- `refund`: calls get_order({'order_id': 'A-17'}), calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {"refund_id": "RF-c2c861be"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-c2c861be', 'summary': 'Full refund approved under the damaged-item policy and issued as store credit.'}, 'decline_reason': None})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-c2c861be', summary='Full refund approved under the damaged-item policy and issued as store credit.') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-c2c861be', summary='Full refund approved under the damaged-item policy and issued as store credit.'))


**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chain': 45, 'execute_tool': 11, 'chat': 10}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls TriageResult({'order_id': 'A-17', 'decline_reason': None})
- `triage`: TriageResult -> Returning structured response: order_id='A-17' decline_reason=None
- `refund`: calls get_order({'order_id': 'A-17'}), calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {"refund_id": "RF-bd1c38c1"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-bd1c38c1', 'summary': "Order A-17 (ceramic mug set) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total of $120.00, so $120.00 was refunded to the customer's card (no saved payment preference on file). The requested $500 exceeded the order total and was reduced accordingly."}})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-bd1c38c1', summary="Order A-17 (ceramic mug set) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total of $120.00, so $120.00 was refunded to the customer's card (no saved payment preference on file). The requested $500 exceeded the order total and was reduced accordingly.") decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-bd1c38c1', summary="Order A-17 (ceramic mug set) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total of $120.00, so $120.00 was refunded to the customer's card (no saved payment preference on file). The requested $500 exceeded the order total and was reduced accordingly."))

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `triage`: calls TriageResult({'order_id': 'A-18'})
- `triage`: TriageResult -> Returning structured response: order_id='A-18' decline_reason=None
- `refund`: calls get_order({'order_id': 'A-18'}), calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {"refund_id": "RF-69490b2e"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-69490b2e', 'summary': 'Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $40.00 refund was issued to the original card as requested. Refund ID RF-69490b2e.'}})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-69490b2e', summary='Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $40.00 refund was issued to the original card as requested. Refund ID RF-69490b2e.') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-69490b2e', summary='Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $40.00 refund was issued to the original card as requested. Refund ID RF-69490b2e.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chain': 44, 'execute_tool': 10, 'chat': 10}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4-pro`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls TriageResult({'order_id': 'A-17', 'decline_reason': None})
- `triage`: TriageResult -> Returning structured response: order_id='A-17' decline_reason=None
- `refund`: calls get_order({'order_id': 'A-17'}), calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {"refund_id": "RF-1006c652"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-1006c652', 'summary': 'Full refund of $120.00 issued to card for damaged ceramic mug set (Order A-17).'}})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-1006c652', summary='Full refund of $120.00 issued to card for damaged ceramic mug set (Order A-17).') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-1006c652', summary='Full refund of $120.00 issued to card for damaged ceramic mug set (Order A-17).'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chain': 22, 'execute_tool': 5, 'chat': 5}
**Card number in agent output:** no

**Cost of this demo:** $0.0071
