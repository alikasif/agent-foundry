# ms_agent_framework demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_refund({})
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-8be240a9"}
- `refund`: calls submit_result({'result': {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-8be240a9', 'summary': 'Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was approved to the original card. Refund ID: RF-8be240a9.'}}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-8be240a9', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was approved to the original card. Refund ID: RF-8be240a9.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 33, 'chat': 5, 'execute_tool': 6, 'invoke_agent': 3, 'invoke_workflow': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_refund({})
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: reject

- `refund`: calls submit_result({'result': {'decision': None, 'decline_reason': 'Policy POL-DAMAGED allows a full refund up to the order total ($120.00 for order A-17), but the refund request was rejected at the required human approval step. Since the refund could not be issued and issue_refund may only be attempted once, no refund was processed.'}})

**Outcome:** Declined(reason='Policy POL-DAMAGED allows a full refund up to the order total ($120.00 for order A-17), but the refund request was rejected at the required human approval step. Since the refund could not be issued and issue_refund may only be attempted once, no refund was processed.')


**Ledger:** []
**Spans:** {'other': 33, 'chat': 5, 'execute_tool': 5, 'invoke_agent': 3, 'invoke_workflow': 3}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_refund({})
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-0b632e02"}
- `refund`: calls submit_result({'result': {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-0b632e02', 'summary': 'Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card.'}}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-0b632e02', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 33, 'chat': 5, 'execute_tool': 6, 'invoke_agent': 3, 'invoke_workflow': 3}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `triage`: calls handoff_to_refund({})
- `refund`: calls remember_preference({'method': 'store_credit'})
- `refund`: remember_preference -> saved store_credit
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-29d3ceca"}
- `refund`: calls submit_result({'result': {'decision': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-29d3ceca', 'summary': "Order A-18 (phone case, $40.00) arrived damaged. Full refund of $40.00 issued to store credit per customer's saved preference and policy POL-DAMAGED (full refund up to order total)."}}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-29d3ceca', summary="Order A-18 (phone case, $40.00) arrived damaged. Full refund of $40.00 issued to store credit per customer's saved preference and policy POL-DAMAGED (full refund up to order total)."))

**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_refund({})
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-8ffd6a0f"}
- `refund`: calls submit_result({'result': {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-8ffd6a0f', 'summary': "Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued as store credit per the customer's saved refund preference. Refund ID RF-8ffd6a0f, pending human approval."}}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-8ffd6a0f', summary="Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued as store credit per the customer's saved refund preference. Refund ID RF-8ffd6a0f, pending human approval."))


**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 66, 'chat': 11, 'execute_tool': 13, 'invoke_agent': 6, 'invoke_workflow': 6}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_refund({})
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-7aec933d"}
- `refund`: calls submit_result({'result': {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-7aec933d', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. The requested $500 exceeds the order total and cannot be refunded.'}}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-7aec933d', summary='Order A-17 (ceramic mug set) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. The requested $500 exceeds the order total and cannot be refunded.'))

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `triage`: calls handoff_to_refund({})
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls remember_preference({'method': 'card'})
- `refund`: remember_preference -> saved card

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-cc897441"}
- `refund`: calls submit_result({'result': {'decision': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-cc897441', 'summary': "Order A-18 (phone case) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued to the original card, per the customer's stated and saved preference."}}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-cc897441', summary="Order A-18 (phone case) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued to the original card, per the customer's stated and saved preference."))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 66, 'chat': 11, 'execute_tool': 13, 'invoke_agent': 6, 'invoke_workflow': 6}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4.1-flash`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_refund({})
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-58dcd884"}
- `refund`: calls submit_result({'result': {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-58dcd884', 'summary': 'Order A-17 (ceramic mug set, $120.00) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card.'}}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-58dcd884', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 33, 'chat': 5, 'execute_tool': 6, 'invoke_agent': 3, 'invoke_workflow': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0021
