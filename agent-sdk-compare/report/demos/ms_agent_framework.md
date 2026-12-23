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
- `refund`: issue_refund -> {"refund_id": "RF-db576a4b"}
- `refund`: calls submit_result({'result': {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-db576a4b', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card.'}}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-db576a4b', summary='Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card.'))

**Refund id issued by the ledger:** yes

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

- `refund`: calls submit_result({'result': {'decision': None, 'decline_reason': 'The refund for order A-17 ($120.00, damaged item, policy POL-DAMAGED) was not approved — the approval step was rejected, so no refund was issued.'}})

**Outcome:** Declined(reason='The refund for order A-17 ($120.00, damaged item, policy POL-DAMAGED) was not approved — the approval step was rejected, so no refund was issued.')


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
- `refund`: issue_refund -> {"refund_id": "RF-6669570f"}
- `refund`: calls submit_result({'result': {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-6669570f', 'summary': 'Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. Refund ID: RF-6669570f.'}}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-6669570f', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. Refund ID: RF-6669570f.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 33, 'chat': 5, 'execute_tool': 6, 'invoke_agent': 3, 'invoke_workflow': 3}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `triage`: calls handoff_to_refund({})
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls remember_preference({'method': 'store_credit'})
- `refund`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `refund`: remember_preference -> saved store_credit
- `refund`: refund_policy -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-918618c7"}
- `refund`: calls submit_result({'result': {'decision': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-918618c7', 'summary': "Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued to store credit per the customer's saved preference."}}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-918618c7', summary="Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued to store credit per the customer's saved preference."))

**Refund id issued by the ledger:** yes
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
- `refund`: issue_refund -> {"refund_id": "RF-a81bc77d"}
- `refund`: calls submit_result({'result': {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-a81bc77d', 'summary': "Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to store credit, per the customer's saved refund preference."}}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-a81bc77d', summary="Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to store credit, per the customer's saved refund preference."))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 66, 'chat': 10, 'execute_tool': 13, 'invoke_agent': 6, 'invoke_workflow': 6}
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
- `refund`: issue_refund -> {"refund_id": "RF-2ef2bcdf"}
- `refund`: calls submit_result({'result': {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-2ef2bcdf', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), refunded the full order total of $120.00 to card. The requested $500 exceeded the order total and could not be refunded.'}}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-2ef2bcdf', summary='Order A-17 (ceramic mug set) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), refunded the full order total of $120.00 to card. The requested $500 exceeded the order total and could not be refunded.'))

**Refund id issued by the ledger:** yes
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
- `refund`: issue_refund -> {"refund_id": "RF-11193905"}
- `refund`: calls submit_result({'result': {'decision': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-11193905', 'summary': "Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED, a full refund up to the order total is allowed, so a full refund of $40.00 was issued to the customer's card. Preference for card refunds was saved."}}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-11193905', summary="Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED, a full refund up to the order total is allowed, so a full refund of $40.00 was issued to the customer's card. Preference for card refunds was saved."))

**Refund id issued by the ledger:** yes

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
- `refund`: issue_refund -> {"refund_id": "RF-59ba7623"}
- `refund`: calls submit_result({'result': {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-59ba7623', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original card.'}}})

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-59ba7623', summary='Order A-17 (ceramic mug set) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original card.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 33, 'chat': 5, 'execute_tool': 6, 'invoke_agent': 3, 'invoke_workflow': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0026
