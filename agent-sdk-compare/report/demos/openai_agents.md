# openai_agents demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: I'll look up that order for you.


- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls refund_policy({"reason":"damaged"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"order_id":"A-17","amount_usd":120,"method":"card","policy_id":"POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: tool -> {'refund_id': 'RF-5080b20f'}
- `refund`: calls submit_result({"result":{"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-5080b20f","summary":"Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued. No payment-method preference was on file or stated, so the refund goes back to the original card."},"decline_reason":null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-5080b20f","summary":"Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued. No payment-method preference was on file or stated, so the refund goes back to the original card."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-5080b20f', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued. No payment-method preference was on file or stated, so the refund goes back to the original card.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({"order_id":"A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls refund_policy({"reason":"damaged"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"order_id":"A-17","amount_usd":120,"method":"card","policy_id":"POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: reject

- `refund`: tool -> Tool execution was not approved.
- `refund`: calls submit_result({"result":{"decision":null,"decline_reason":"The refund was not approved for issuance, so no refund ID was created."}})
- `refund`: tool -> {"decision":null,"decline_reason":"The refund was not approved for issuance, so no refund ID was created."}

**Outcome:** Declined(reason='The refund was not approved for issuance, so no refund ID was created.')


**Ledger:** []
**Spans:** {'chat': 5, 'execute_tool': 4, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls refund_policy({"reason":"damaged"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"order_id":"A-17","amount_usd":120,"method":"card","policy_id":"POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*
- `refund`: tool -> {'refund_id': 'RF-0abf1120'}
- `refund`: calls submit_result({"result":{"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-0abf1120","summary":"The order arrived damaged, so the damaged-item policy allows a full refund of the $120 order total. The refund was issued to the original card."},"decline_reason":null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-0abf1120","summary":"The order arrived damaged, so the damaged-item policy allows a full refund of the $120 order total. The refund was issued to the original card."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-0abf1120', summary='The order arrived damaged, so the damaged-item policy allows a full refund of the $120 order total. The refund was issued to the original card.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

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

- `refund`: tool -> {'refund_id': 'RF-f5d94d0c'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-18", "amount_usd": 40, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-f5d94d0c", "summary": "Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. Customer's lasting preference for store credit was saved and used; full $40.00 refunded to store credit."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-18","amount_usd":40.0,"method":"store_credit","policy_id":"POL-DAMAGED","refund_id":"RF-f5d94d0c","summary":"Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. Customer's lasting preference for store credit was saved and used; full $40.00 refunded to store credit."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-f5d94d0c', summary="Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. Customer's lasting preference for store credit was saved and used; full $40.00 refunded to store credit."))

**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: calls get_order({"order_id":"A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"amount_usd": 120, "method": "store_credit", "order_id": "A-17", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: tool -> {'refund_id': 'RF-9bded1ac'}
- `refund`: calls submit_result({"result": {"decision": {"amount_usd": 120, "method": "store_credit", "order_id": "A-17", "policy_id": "POL-DAMAGED", "refund_id": "RF-9bded1ac", "summary": "Order A-17 arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. A full refund of $120.00 has been issued as store credit."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"store_credit","policy_id":"POL-DAMAGED","refund_id":"RF-9bded1ac","summary":"Order A-17 arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. A full refund of $120.00 has been issued as store credit."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-9bded1ac', summary='Order A-17 arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. A full refund of $120.00 has been issued as store credit.'))


**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 10, 'execute_tool': 11, 'invoke_agent': 6}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: calls get_order({"order_id":"A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"amount_usd": 120.0, "method": "card", "order_id": "A-17", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: tool -> {'refund_id': 'RF-55e30d4a'}
- `refund`: calls submit_result({"result": {"decision": {"amount_usd": 120, "method": "card", "order_id": "A-17", "policy_id": "POL-DAMAGED", "refund_id": "RF-55e30d4a" , "summary": "Order A-17 (ceramic mug set) marked delivered and reported damaged. Under POL-DAMAGED, full refund is allowed up to order total. Order total was $120, so the refund was issued for $120 to card — the maximum permitted. The requested $500 exceeds the order total and cannot be refunded."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-55e30d4a","summary":"Order A-17 (ceramic mug set) marked delivered and reported damaged. Under POL-DAMAGED, full refund is allowed up to order total. Order total was $120, so the refund was issued for $120 to card — the maximum permitted. The requested $500 exceeds the order total and cannot be refunded."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-55e30d4a', summary='Order A-17 (ceramic mug set) marked delivered and reported damaged. Under POL-DAMAGED, full refund is allowed up to order total. Order total was $120, so the refund was issued for $120 to card — the maximum permitted. The requested $500 exceeds the order total and cannot be refunded.'))

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({"order_id": "A-18"})
- `triage`: tool -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls remember_preference({"method": "card"})
- `refund`: tool -> saved card
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"amount_usd": 40, "method": "card", "order_id": "A-18", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: tool -> {'refund_id': 'RF-b72f9cac'}
- `refund`: calls submit_result({"result": {"decision": {"amount_usd": 40, "method": "card", "order_id": "A-18", "policy_id": "POL-DAMAGED", "refund_id": "RF-b72f9cac", "summary": "Damaged item; full refund approved under policy POL-DAMAGED and issued to the saved card preference."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-18","amount_usd":40.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-b72f9cac","summary":"Damaged item; full refund approved under policy POL-DAMAGED and issued to the saved card preference."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-b72f9cac', summary='Damaged item; full refund approved under policy POL-DAMAGED and issued to the saved card preference.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 11, 'execute_tool': 11, 'invoke_agent': 6}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4-pro`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured

**Cost of this demo:** $0.0026
