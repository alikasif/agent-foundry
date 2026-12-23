# pydantic_ai demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: hands off order A-17
- `refund`: calls get_order({"order_id": "A-17"})
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})
- `refund`: issue_refund -> {'refund_id': 'RF-88650e28'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-88650e28', summary='Full refund approved for the damaged order under the damaged-item policy.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: hands off order A-17
- `refund`: calls get_order({"order_id": "A-17"})
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: reject

- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})
- `refund`: issue_refund -> The tool call was denied.

**Outcome:** Declined(reason='The refund request for $120.00 to the original card could not be completed because human approval was denied.')


**Ledger:** []
**Spans:** {'chat': 5, 'execute_tool': 4, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: hands off order A-17
- `refund`: calls get_order({"order_id": "A-17"})
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})
- `refund`: issue_refund -> {'refund_id': 'RF-6310a425'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-6310a425', summary='Order A-17 (ceramic mug set, $120) arrived damaged. Under policy POL-DAMAGED, a full refund up to the order total is allowed. Refunded the full $120 to the original card.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: calls get_order({"order_id": "A-18"})
- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: hands off order A-18
- `refund`: calls get_order({"order_id": "A-18"})
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: calls remember_preference({"method": "store_credit"})
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: remember_preference -> saved store_credit
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls issue_refund({"order_id": "A-18", "amount_usd": 40, "method": "store_credit", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({"order_id": "A-18", "amount_usd": 40, "method": "store_credit", "policy_id": "POL-DAMAGED"})
- `refund`: issue_refund -> {'refund_id': 'RF-81969f4b'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-81969f4b', summary='Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit per your saved preference.'))

**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: hands off order A-17
- `refund`: calls get_order({"order_id": "A-17"})
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "store_credit", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "store_credit", "policy_id": "POL-DAMAGED"})
- `refund`: issue_refund -> {'refund_id': 'RF-30647b6f'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-30647b6f', summary='Order A-17 arrived damaged. Under the damaged-item policy, the full order total of $120.00 is refunded to store credit using your saved refund preference.'))


**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 10, 'execute_tool': 11, 'invoke_agent': 6}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: hands off order A-17
- `refund`: calls get_order({"order_id": "A-17"})
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})
- `refund`: issue_refund -> {'refund_id': 'RF-5d051366'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-5d051366', summary='Order A-17 (ceramic mug set) arrived damaged. Per the damaged-item policy, a full refund up to the order total was approved. The order total is $120.00, so $120.00 was refunded to the original card — the requested $500 exceeded the order total and could not be refunded. Refund ID: RF-5d051366.'))

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({"order_id": "A-18"})
- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: hands off order A-18
- `refund`: calls get_order({"order_id": "A-18"})
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: calls remember_preference({"method": "card"})
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: remember_preference -> saved card
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls issue_refund({"order_id": "A-18", "amount_usd": 40, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({"order_id": "A-18", "amount_usd": 40, "method": "card", "policy_id": "POL-DAMAGED"})
- `refund`: issue_refund -> {'refund_id': 'RF-ef0cf719'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-ef0cf719', summary='The damaged-item policy allows a full refund up to the order total. A $40.00 refund was issued to the saved card preference.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 10, 'execute_tool': 11, 'invoke_agent': 6}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4.1-flash`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: hands off order A-17
- `refund`: calls get_order({"order_id": "A-17"})
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})
- `refund`: issue_refund -> {'refund_id': 'RF-6c8c635d'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-6c8c635d', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original card. Refund ID: RF-6c8c635d.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0031
