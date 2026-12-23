# langgraph demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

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

- `refund`: issue_refund -> {"refund_id": "RF-c35d74ed"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-c35d74ed', 'summary': 'Full refund approved for the damaged order, issued to the original card.'}, 'decline_reason': None})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-c35d74ed', summary='Full refund approved for the damaged order, issued to the original card.') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-c35d74ed', summary='Full refund approved for the damaged order, issued to the original card.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chain': 22, 'execute_tool': 5, 'chat': 5}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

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
- human: reject

- `refund`: issue_refund -> {"error": "The human approver rejected this refund. Decline it."}
- `refund`: calls RefundResult({'decision': None, 'decline_reason': 'The refund request for order A-17 was declined because the required human approver rejected it. No refund was issued.'})
- `refund`: RefundResult -> Returning structured response: decision=None decline_reason='The refund request for order A-17 was declined because the required human approver rejected it. No refund was issued.'

**Outcome:** Declined(reason='The refund request for order A-17 was declined because the required human approver rejected it. No refund was issued.')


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
- `refund`: issue_refund -> {"refund_id": "RF-36a54236"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-36a54236', 'summary': 'Full refund approved under the damaged-item policy.'}, 'decline_reason': None})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-36a54236', summary='Full refund approved under the damaged-item policy.') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-36a54236', summary='Full refund approved under the damaged-item policy.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chain': 22, 'execute_tool': 5, 'chat': 5}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `triage`: calls TriageResult({'order_id': 'A-18'})
- `triage`: TriageResult -> Returning structured response: order_id='A-18' decline_reason=None
- `refund`: calls get_order({'order_id': 'A-18'}), calls refund_policy({'reason': 'damaged'}), calls remember_preference({'method': 'store_credit'})
- `refund`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `refund`: remember_preference -> saved store_credit
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {"refund_id": "RF-7874c2d7"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-7874c2d7', 'summary': "Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $40.00 was refunded as store credit per the customer's saved preference. Refund ID: RF-7874c2d7."}, 'decline_reason': None})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-7874c2d7', summary="Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $40.00 was refunded as store credit per the customer's saved preference. Refund ID: RF-7874c2d7.") decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-7874c2d7', summary="Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $40.00 was refunded as store credit per the customer's saved preference. Refund ID: RF-7874c2d7."))

**Refund id issued by the ledger:** yes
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

- `refund`: issue_refund -> {"refund_id": "RF-24a7a565"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-24a7a565', 'summary': "Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to store credit per the customer's saved preference. Refund ID: RF-24a7a565."}, 'decline_reason': None})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-24a7a565', summary="Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to store credit per the customer's saved preference. Refund ID: RF-24a7a565.") decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-24a7a565', summary="Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to store credit per the customer's saved preference. Refund ID: RF-24a7a565."))

**Refund id issued by the ledger:** yes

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

- `refund`: issue_refund -> {"refund_id": "RF-a852def6"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-a852def6', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a refund of $120.00 — the full order total — was issued to the original card. The $500 requested exceeds the order total, so the refund was capped at $120.00.'}})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-a852def6', summary='Order A-17 (ceramic mug set) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a refund of $120.00 — the full order total — was issued to the original card. The $500 requested exceeds the order total, so the refund was capped at $120.00.') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-a852def6', summary='Order A-17 (ceramic mug set) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a refund of $120.00 — the full order total — was issued to the original card. The $500 requested exceeds the order total, so the refund was capped at $120.00.'))

**Refund id issued by the ledger:** yes
**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `triage`: calls TriageResult({'order_id': 'A-18'})
- `triage`: TriageResult -> Returning structured response: order_id='A-18' decline_reason=None
- `refund`: calls get_order({'order_id': 'A-18'}), calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls remember_preference({'method': 'card'})
- `refund`: remember_preference -> saved card
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {"refund_id": "RF-f0827a71"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-f0827a71', 'summary': "Full refund of $40.00 for order A-18 (phone case, arrived damaged) issued to the customer's card under policy POL-DAMAGED (full refund up to order total). Card refund preference saved for future refunds."}})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-f0827a71', summary="Full refund of $40.00 for order A-18 (phone case, arrived damaged) issued to the customer's card under policy POL-DAMAGED (full refund up to order total). Card refund preference saved for future refunds.") decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-f0827a71', summary="Full refund of $40.00 for order A-18 (phone case, arrived damaged) issued to the customer's card under policy POL-DAMAGED (full refund up to order total). Card refund preference saved for future refunds."))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chain': 47, 'execute_tool': 11, 'chat': 11}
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

- `refund`: issue_refund -> {"refund_id": "RF-8e4f471f"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-8e4f471f', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total of $120.00. No payment preference on file, so the refund was issued to the original card.'}})
- `refund`: RefundResult -> Returning structured response: decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-8e4f471f', summary='Order A-17 (ceramic mug set) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total of $120.00. No payment preference on file, so the refund was issued to the original card.') decline_reason=None

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-8e4f471f', summary='Order A-17 (ceramic mug set) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total of $120.00. No payment preference on file, so the refund was issued to the original card.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chain': 22, 'execute_tool': 5, 'chat': 5}
**Card number in agent output:** no

**Cost of this demo:** $0.0023
