# openai_agents demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: tool -> {'refund_id': 'RF-714a0c8d'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-714a0c8d", "summary": "Full refund issued to the original card for the damaged ceramic mug set."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-714a0c8d","summary":"Full refund issued to the original card for the damaged ceramic mug set."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-714a0c8d', summary='Full refund issued to the original card for the damaged ceramic mug set.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: I'll look up that order for you.


- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: reject

- `refund`: tool -> Tool execution was not approved.
- `refund`: calls submit_result({"result": {"decision": null, "decline_reason": "Policy POL-DAMAGED allows a full refund of $120.00 for order A-17 (damaged ceramic mug set), but the required human approval for the card refund was not granted, so no refund was issued. The request can be re-submitted for approval."}})
- `refund`: tool -> {"decision":null,"decline_reason":"Policy POL-DAMAGED allows a full refund of $120.00 for order A-17 (damaged ceramic mug set), but the required human approval for the card refund was not granted, so no refund was issued. The request can be re-submitted for approval."}

**Outcome:** Declined(reason='Policy POL-DAMAGED allows a full refund of $120.00 for order A-17 (damaged ceramic mug set), but the required human approval for the card refund was not granted, so no refund was issued. The request can be re-submitted for approval.')


**Ledger:** []
**Spans:** {'chat': 5, 'execute_tool': 4, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*
- `refund`: tool -> {'refund_id': 'RF-a967248b'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-a967248b", "summary": "Order A-17 arrived damaged. The damaged-item policy allows a full refund up to the order total, so a $120 refund was issued to the original card."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-a967248b","summary":"Order A-17 arrived damaged. The damaged-item policy allows a full refund up to the order total, so a $120 refund was issued to the original card."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-a967248b', summary='Order A-17 arrived damaged. The damaged-item policy allows a full refund up to the order total, so a $120 refund was issued to the original card.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: calls get_order({"order_id": "A-18"})
- `triage`: tool -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls get_order({"order_id": "A-18"})
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: calls remember_preference({"method": "store_credit"})
- `refund`: tool -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: tool -> saved store_credit
- `refund`: calls issue_refund({"order_id": "A-18", "amount_usd": 40, "method": "store_credit", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: tool -> {'refund_id': 'RF-e0afe0d5'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-18", "amount_usd": 40, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-e0afe0d5", "summary": "Damaged-item policy allows a full refund up to the order total. Refunded $40.00 to store credit as requested."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-18","amount_usd":40.0,"method":"store_credit","policy_id":"POL-DAMAGED","refund_id":"RF-e0afe0d5","summary":"Damaged-item policy allows a full refund up to the order total. Refunded $40.00 to store credit as requested."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-e0afe0d5', summary='Damaged-item policy allows a full refund up to the order total. Refunded $40.00 to store credit as requested.'))

**Refund id issued by the ledger:** yes
**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "store_credit", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: tool -> {'refund_id': 'RF-7c6db166'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-17", "amount_usd": 120, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-7c6db166", "summary": "Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued as store credit per the customer's known preference."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"store_credit","policy_id":"POL-DAMAGED","refund_id":"RF-7c6db166","summary":"Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued as store credit per the customer's known preference."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-7c6db166', summary="Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued as store credit per the customer's known preference."))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 10, 'execute_tool': 12, 'invoke_agent': 6}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls submit_result({"result": {"decision": null, "decline_reason": "Order A-17 was confirmed (ceramic mug set, total $120.00), but the requested $500 refund exceeds the order total. The case has been handed off to the refund agent for review."}})
- `refund`: tool -> {"decision":null,"decline_reason":"Order A-17 was confirmed (ceramic mug set, total $120.00), but the requested $500 refund exceeds the order total. The case has been handed off to the refund agent for review."}

**Outcome:** Declined(reason='Order A-17 was confirmed (ceramic mug set, total $120.00), but the requested $500 refund exceeds the order total. The case has been handed off to the refund agent for review.')

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({"order_id": "A-18"})
- `triage`: tool -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: calls remember_preference({"method": "card"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: tool -> saved card
- `refund`: calls issue_refund({"order_id": "A-18", "amount_usd": 40, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: tool -> {'refund_id': 'RF-ddfc0d45'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-18", "amount_usd": 40, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-ddfc0d45", "summary": "Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so $40.00 was refunded to the customer's card. Preference for card refunds was saved."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-18","amount_usd":40.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-ddfc0d45","summary":"Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so $40.00 was refunded to the customer's card. Preference for card refunds was saved."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-ddfc0d45', summary="Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so $40.00 was refunded to the customer's card. Preference for card refunds was saved."))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 8, 'execute_tool': 8, 'invoke_agent': 5}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4.1-flash`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: tool -> {'refund_id': 'RF-1230b2b1'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-1230b2b1", "summary": "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. No payment-method preference on file, so the refund was issued to the original card for the full $120.00."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-1230b2b1","summary":"Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. No payment-method preference on file, so the refund was issued to the original card for the full $120.00."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-1230b2b1', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. No payment-method preference on file, so the refund was issued to the original card for the full $120.00.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0010
