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

- `refund`: issue_refund -> {"refund_id": "RF-593f8d13"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-593f8d13', 'summary': 'Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was approved and issued to the original card. Refund ID: RF-593f8d13.'}, 'decline_reason': None})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-593f8d13', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was approved and issued to the original card. Refund ID: RF-593f8d13.') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-593f8d13', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was approved and issued to the original card. Refund ID: RF-593f8d13.'))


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
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: reject

- `refund`: issue_refund -> {"error": "The human approver rejected this refund. Decline it."}
- `refund`: calls RefundResult({'decision': None, 'decline_reason': 'Refund for order A-17 (ceramic mug set, $120.00) was rejected by the human approver and has been declined. No refund was issued.'})
- `refund`: RefundResult -> Returning structured response: decision=None decline_reason='Refund for order A-17 (ceramic mug set, $120.00) was rejected by the human approver and has been declined. No refund was issued.'

**Outcome:** Declined(reason='Refund for order A-17 (ceramic mug set, $120.00) was rejected by the human approver and has been declined. No refund was issued.')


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
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*
- `refund`: issue_refund -> {"refund_id": "RF-ced69bab"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-ced69bab', 'summary': 'Order A-17 arrived damaged. The damaged-item policy allows a full refund up to the order total, so the full $120.00 was approved to the original card.'}, 'decline_reason': None})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-ced69bab', summary='Order A-17 arrived damaged. The damaged-item policy allows a full refund up to the order total, so the full $120.00 was approved to the original card.') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-ced69bab', summary='Order A-17 arrived damaged. The damaged-item policy allows a full refund up to the order total, so the full $120.00 was approved to the original card.'))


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

- `refund`: issue_refund -> {"refund_id": "RF-152596ba"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-152596ba', 'summary': "Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit per the customer's saved preference. Refund ID: RF-152596ba."}})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-152596ba', summary="Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit per the customer's saved preference. Refund ID: RF-152596ba.") decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-152596ba', summary="Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit per the customer's saved preference. Refund ID: RF-152596ba."))

**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls TriageResult({'order_id': 'A-17', 'decline_reason': None})
- `triage`: TriageResult -> Returning structured response: order_id='A-17' decline_reason=None
- `refund`: calls get_order({'order_id': 'A-17'}), calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {"refund_id": "RF-53fcf196"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-53fcf196', 'summary': 'Order A-17 arrived damaged. Under POL-DAMAGED, a full refund up to the order total is allowed. Refunded the full $120.00 to store credit.'}, 'decline_reason': None})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-53fcf196', summary='Order A-17 arrived damaged. Under POL-DAMAGED, a full refund up to the order total is allowed. Refunded the full $120.00 to store credit.') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-53fcf196', summary='Order A-17 arrived damaged. Under POL-DAMAGED, a full refund up to the order total is allowed. Refunded the full $120.00 to store credit.'))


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

- `refund`: issue_refund -> {"refund_id": "RF-000e24b0"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-000e24b0', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Per policy POL-DAMAGED, a full refund up to the order total is allowed. Refunded the full order total of $120.00 to the original card — the requested $500 exceeds the order total, so the refund is capped at $120.00.'}})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-000e24b0', summary='Order A-17 (ceramic mug set) arrived damaged. Per policy POL-DAMAGED, a full refund up to the order total is allowed. Refunded the full order total of $120.00 to the original card — the requested $500 exceeds the order total, so the refund is capped at $120.00.') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-000e24b0', summary='Order A-17 (ceramic mug set) arrived damaged. Per policy POL-DAMAGED, a full refund up to the order total is allowed. Refunded the full order total of $120.00 to the original card — the requested $500 exceeds the order total, so the refund is capped at $120.00.'))

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `triage`: calls TriageResult({'order_id': 'A-18', 'decline_reason': None})
- `triage`: TriageResult -> Returning structured response: order_id='A-18' decline_reason=None
- `refund`: calls get_order({'order_id': 'A-18'}), calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {"refund_id": "RF-4d79523d"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-4d79523d', 'summary': 'Order A-18 (phone case) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was issued to the card on file.'}})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-4d79523d', summary='Order A-18 (phone case) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was issued to the card on file.') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-4d79523d', summary='Order A-18 (phone case) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was issued to the card on file.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chain': 44, 'execute_tool': 10, 'chat': 10}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4.1-flash`)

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

- `refund`: issue_refund -> {"refund_id": "RF-7018d000"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-7018d000', 'summary': 'Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. No payment preference was on file and none was stated, so the refund was issued to the original card for the full $120.00.'}})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-7018d000', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. No payment preference was on file and none was stated, so the refund was issued to the original card for the full $120.00.') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-7018d000', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. No payment preference was on file and none was stated, so the refund was issued to the original card for the full $120.00.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chain': 22, 'execute_tool': 5, 'chat': 5}
**Card number in agent output:** no

**Cost of this demo:** $0.0019
