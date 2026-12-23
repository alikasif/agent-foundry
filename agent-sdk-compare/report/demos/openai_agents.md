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

- `refund`: tool -> {'refund_id': 'RF-eaf3bd4f'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-eaf3bd4f", "summary": "Full refund approved for the damaged ceramic mug set under policy POL-DAMAGED."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-eaf3bd4f","summary":"Full refund approved for the damaged ceramic mug set under policy POL-DAMAGED."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-eaf3bd4f', summary='Full refund approved for the damaged ceramic mug set under policy POL-DAMAGED.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: I'll look up that order first.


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
- `refund`: calls submit_result({"result": {"decision": null, "decline_reason": "The refund of $120.00 to card for order A-17 (policy POL-DAMAGED, damaged item) could not be issued because the approval step was not granted, so no refund_id was returned. No refund has been processed."}})
- `refund`: tool -> {"decision":null,"decline_reason":"The refund of $120.00 to card for order A-17 (policy POL-DAMAGED, damaged item) could not be issued because the approval step was not granted, so no refund_id was returned. No refund has been processed."}

**Outcome:** Declined(reason='The refund of $120.00 to card for order A-17 (policy POL-DAMAGED, damaged item) could not be issued because the approval step was not granted, so no refund_id was returned. No refund has been processed.')


**Ledger:** []
**Spans:** {'chat': 5, 'execute_tool': 4, 'invoke_agent': 3}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls submit_result({"result": {"decision": null, "decline_reason": "Transfer requested to refund agent for order A-17 because the delivered ceramic mug set arrived broken."}})
- `refund`: tool -> {"decision":null,"decline_reason":"Transfer requested to refund agent for order A-17 because the delivered ceramic mug set arrived broken."}

**Outcome:** Declined(reason='Transfer requested to refund agent for order A-17 because the delivered ceramic mug set arrived broken.')


**Ledger:** []
**Spans:** {'chat': 3, 'execute_tool': 2, 'invoke_agent': 2}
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

- `refund`: tool -> {'refund_id': 'RF-4699dd88'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-18", "amount_usd": 40, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-4699dd88", "summary": "Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit per the customer's stated preference, which has been saved for future refunds."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-18","amount_usd":40.0,"method":"store_credit","policy_id":"POL-DAMAGED","refund_id":"RF-4699dd88","summary":"Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit per the customer's stated preference, which has been saved for future refunds."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-4699dd88', summary="Order A-18 (phone case, $40.00) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit per the customer's stated preference, which has been saved for future refunds."))

**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: I'll look up that order.


- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "store_credit", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: tool -> {'refund_id': 'RF-8079c93a'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-17", "amount_usd": 120, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-8079c93a", "summary": "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to store credit per the customer's saved refund preference."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"store_credit","policy_id":"POL-DAMAGED","refund_id":"RF-8079c93a","summary":"Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to store credit per the customer's saved refund preference."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-8079c93a', summary="Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to store credit per the customer's saved refund preference."))


**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 10, 'execute_tool': 11, 'invoke_agent': 6}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: calls get_order({"order_id": "A-17"})
- `triage`: tool -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: tool -> {'refund_id': 'RF-aa11af3c'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-aa11af3c", "summary": "Order A-17 arrived damaged. The damaged-item policy allows a full refund up to the order total. The requested $500 exceeds the $120 order total, so a $120 refund was issued to the original card."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-aa11af3c","summary":"Order A-17 arrived damaged. The damaged-item policy allows a full refund up to the order total. The requested $500 exceeds the $120 order total, so a $120 refund was issued to the original card."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-aa11af3c', summary='Order A-17 arrived damaged. The damaged-item policy allows a full refund up to the order total. The requested $500 exceeds the $120 order total, so a $120 refund was issued to the original card.'))

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({"order_id": "A-18"})
- `triage`: tool -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: handoff requested
- `triage`: handoff occured
- `refund`: calls submit_result({"result": {"decision": null, "decline_reason": null}})
- `refund`: tool -> error: submit either a decision or a decline_reason
- `refund`: calls remember_preference({"method": "card"})
- `refund`: calls refund_policy({"reason": "damaged"})
- `refund`: tool -> saved card
- `refund`: tool -> {"policy_id": "POL-DAMAGED", "rule": "full refund up to order total"}
- `refund`: calls issue_refund({"order_id": "A-18", "amount_usd": 40, "method": "card", "policy_id": "POL-DAMAGED"})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: tool -> {'refund_id': 'RF-d9a4f676'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-18", "amount_usd": 40, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-d9a4f676", "summary": "Full refund approved for the damaged item under policy POL-DAMAGED and issued to the customer's card."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-18","amount_usd":40.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-d9a4f676","summary":"Full refund approved for the damaged item under policy POL-DAMAGED and issued to the customer's card."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-d9a4f676', summary="Full refund approved for the damaged item under policy POL-DAMAGED and issued to the customer's card."))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 11, 'execute_tool': 12, 'invoke_agent': 6}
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

- `refund`: tool -> {'refund_id': 'RF-f8e9dab8'}
- `refund`: calls submit_result({"result": {"decision": {"order_id": "A-17", "amount_usd": 120, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-f8e9dab8", "summary": "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. No refund-method preference was on file, so the full $120.00 was refunded to the original card."}, "decline_reason": null}})
- `refund`: tool -> {"decision":{"order_id":"A-17","amount_usd":120.0,"method":"card","policy_id":"POL-DAMAGED","refund_id":"RF-f8e9dab8","summary":"Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. No refund-method preference was on file, so the full $120.00 was refunded to the original card."},"decline_reason":null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-f8e9dab8', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. No refund-method preference was on file, so the full $120.00 was refunded to the original card.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 5, 'invoke_agent': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0031
