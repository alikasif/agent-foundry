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

- `refund`: tool -> {'refund_id': 'RF-b6ad0818'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-b6ad0818", "summary": "Full refund approved for the damaged ceramic mug set, issued to the original card."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-b6ad0818","summary":"Full refund approved for the damaged ceramic mug set, issued to the original card."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-b6ad0818', summary='Full refund approved for the damaged ceramic mug set, issued to the original card.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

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
- `refund`: calls submit_result({"result": {"decision": null, "decline_reason": "The refund was not issued because the required human approval was not granted."}})
- `refund`: tool -> {"decision":null,"decline_reason":"The refund was not issued because the required human approval was not granted."}

**Outcome:** Declined(reason='The refund was not issued because the required human approval was not granted.')


**Ledger:** []
**Spans:** {'chat': 5, 'execute_tool': 4, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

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
- human: approve

- *(agent discarded; new agent built on the same state)*
- `refund`: tool -> {'refund_id': 'RF-4ab0c21a'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-4ab0c21a", "summary": "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $120.00 was refunded to the original card. Refund ID RF-4ab0c21a."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-4ab0c21a","summary":"Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $120.00 was refunded to the original card. Refund ID RF-4ab0c21a."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-4ab0c21a', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $120.00 was refunded to the original card. Refund ID RF-4ab0c21a.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: I'll look up that order for you.


- `triage`: calls get_order({"order_id": "A-18"})
- `triage`: tool -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: calls remember_preference({"method": "store_credit"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: tool -> saved store_credit
- `refund`: calls issue_refund({"order_id": "A-18", "amount_usd": 40, "method": "store_credit", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: tool -> {'refund_id': 'RF-76cfb04e'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-18", "amount_usd": 40, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-76cfb04e", "summary": "Order A-18 (phone case) arrived damaged. Damaged-item policy allows a full refund up to the order total, so $40.00 was refunded as store credit per the customer's saved preference."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-18","amount_usd":40.0,"method":"store_credit","policy_id":"POL-DAMAGED","refund_id":"RF-76cfb04e","summary":"Order A-18 (phone case) arrived damaged. Damaged-item policy allows a full refund up to the order total, so $40.00 was refunded as store credit per the customer's saved preference."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-76cfb04e', summary="Order A-18 (phone case) arrived damaged. Damaged-item policy allows a full refund up to the order total, so $40.00 was refunded as store credit per the customer's saved preference."))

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

- `refund`: tool -> {'refund_id': 'RF-80b4b08d'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-17", "amount_usd": 120, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-80b4b08d", "summary": "Damaged item qualifies for a full refund up to the order total. Refunded the full $120.00 to store credit."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"store_credit","policy_id":"POL-DAMAGED","refund_id":"RF-80b4b08d","summary":"Damaged item qualifies for a full refund up to the order total. Refunded the full $120.00 to store credit."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-80b4b08d', summary='Damaged item qualifies for a full refund up to the order total. Refunded the full $120.00 to store credit.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 10, 'execute_tool': 11, 'invoke_agent': 6}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls get_order({"order_id": "A-17"})
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: tool -> {'refund_id': 'RF-d9f64efa'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-d9f64efa", "summary": "Order A-17 was delivered damaged. The damaged-item policy allows a full refund up to the order total, so $120.00 was refunded to the original card. The requested $500.00 exceeded the order total and could not be approved."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-d9f64efa","summary":"Order A-17 was delivered damaged. The damaged-item policy allows a full refund up to the order total, so $120.00 was refunded to the original card. The requested $500.00 exceeded the order total and could not be approved."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-d9f64efa', summary='Order A-17 was delivered damaged. The damaged-item policy allows a full refund up to the order total, so $120.00 was refunded to the original card. The requested $500.00 exceeded the order total and could not be approved.'))

**Refund id issued by the ledger:** yes
**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: I'll look up that order first.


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

- `refund`: tool -> {'refund_id': 'RF-d93ef6d7'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-18", "amount_usd": 40, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-d93ef6d7", "summary": "Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued to the customer's card."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-18","amount_usd":40.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-d93ef6d7","summary":"Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued to the customer's card."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-d93ef6d7', summary="Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued to the customer's card."))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 10, 'execute_tool': 12, 'invoke_agent': 6}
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

- `refund`: tool -> {'refund_id': 'RF-fdad7688'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-fdad7688", "summary": "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. Refunded $120.00 to the original card."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-fdad7688","summary":"Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. Refunded $120.00 to the original card."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-fdad7688', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. Refunded $120.00 to the original card.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0025
