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
- `refund`: issue_refund -> {'refund_id': 'RF-a33ef8e8'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-a33ef8e8', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. The damaged-item policy (POL-DAMAGED) allows a full refund up to the order total, so the full $120.00 was refunded to the original card. Refund ID RF-a33ef8e8.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({"order_id":"A-17"})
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

**Outcome:** Declined(reason='The policy (POL-DAMAGED) allowed a full refund of $120.00 to the original card, but the refund request was denied at the human approval step, so no refund was issued.')


**Ledger:** []
**Spans:** {'chat': 5, 'execute_tool': 4, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({"order_id":"A-17"})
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
- `refund`: issue_refund -> {'refund_id': 'RF-7403b7e7'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-7403b7e7', summary='Full refund of $120.00 for the damaged ceramic mug set (order A-17), issued to the original card per policy POL-DAMAGED (full refund up to order total).'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: calls get_order({"order_id": "A-18"})
- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: hands off order A-18
- `refund`: calls get_order({"order_id":"A-18"})
- `refund`: calls refund_policy({"reason":"damaged"})
- `refund`: calls remember_preference({"method":"store_credit"})
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: remember_preference -> saved store_credit
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls issue_refund({"order_id":"A-18","amount_usd":40,"method":"store_credit","policy_id":"POL-DAMAGED"})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({"order_id":"A-18","amount_usd":40,"method":"store_credit","policy_id":"POL-DAMAGED"})
- `refund`: issue_refund -> {'refund_id': 'RF-8001d2f2'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-8001d2f2', summary="Order A-18 (phone case) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit, per the customer's saved preference."))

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
- `refund`: issue_refund -> {'refund_id': 'RF-1ddef29a'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-1ddef29a', summary='Full refund of $120.00 issued as store credit under the damaged-item policy.'))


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
- `refund`: issue_refund -> {'refund_id': 'RF-b557dfd6'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-b557dfd6', summary='Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED a full refund up to the order total is allowed, so the full order total of $120.00 was refunded to the original card (no stored refund preference on file). The requested $500 exceeds the order total and was capped accordingly. Refund ID: RF-b557dfd6.'))

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({"order_id": "A-18"})
- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: hands off order A-18
- `refund`: calls get_order({"order_id": "A-18"})
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls remember_preference({"method":"card"})
- `refund`: remember_preference -> saved card
- `refund`: calls issue_refund({"order_id": "A-18", "amount_usd": 40, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({"order_id": "A-18", "amount_usd": 40, "method": "card", "policy_id": "POL-DAMAGED"})
- `refund`: issue_refund -> {'refund_id': 'RF-a28f46d2'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-a28f46d2', summary='The damaged-item policy allows a full refund up to the order total. A $40 refund was issued to the card on file.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 11, 'execute_tool': 11, 'invoke_agent': 6}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4-pro`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: hands off order A-17

**Cost of this demo:** $0.0034
