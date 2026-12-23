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
- `refund`: issue_refund -> {'refund_id': 'RF-2a809c6a'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-2a809c6a', summary='A full refund of $120.00 was approved for the damaged order and will be returned to the original card.'))

**Refund id issued by the ledger:** yes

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

**Outcome:** Declined(reason='The refund request was denied during human approval, so no refund was issued.')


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
- `refund`: issue_refund -> {'refund_id': 'RF-df417f85'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-df417f85', summary='Approved a full refund of $120 to the original card under the damaged-item policy.'))

**Refund id issued by the ledger:** yes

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
- `refund`: issue_refund -> {'refund_id': 'RF-aa37fb92'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-aa37fb92', summary='Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was approved, issued as store credit per your saved preference. Refund ID: RF-aa37fb92.'))

**Refund id issued by the ledger:** yes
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
- `refund`: issue_refund -> {'refund_id': 'RF-3d358a0a'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-3d358a0a', summary='Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED, a full refund up to the order total is allowed. Refunded the full $120.00 to store credit per your saved preference.'))

**Refund id issued by the ledger:** yes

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
- `refund`: issue_refund -> {'refund_id': 'RF-167385cc'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-167385cc', summary='Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), the refund is capped at the order total of $120.00 rather than the $500 requested. Refunded $120.00 to the original card. Refund ID RF-167385cc.'))

**Refund id issued by the ledger:** yes
**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({"order_id": "A-18"})
- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: hands off order A-18
- `refund`: calls get_order({"order_id": "A-18"})
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls issue_refund({"order_id": "A-18", "amount_usd": 40, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({"order_id": "A-18", "amount_usd": 40, "method": "card", "policy_id": "POL-DAMAGED"})
- `refund`: issue_refund -> {'refund_id': 'RF-3c1723d0'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-3c1723d0', summary='Full refund approved for the damaged item and issued to the original card.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 10, 'execute_tool': 10, 'invoke_agent': 6}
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
- `refund`: issue_refund -> {'refund_id': 'RF-8b06c17e'}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-8b06c17e', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. No lasting payment preference was on file.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0022
