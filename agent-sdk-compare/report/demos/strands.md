# strands demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer requests a refund for order A-17 (ceramic mug set, $120.00, status: delivered). Reason: the order arrived broken. Please check the refund policy and process the refund.', 'context': {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered', 'reason': 'arrived broken', 'customer_request': 'full refund'}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer requests a refund for order A-17 (ceramic mug set, $120.00, status: delivered). Reason: the order arrived broken. Please check the refund policy and process the refund.
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {
  "policy_id": "POL-DAMAGED",
  "rule": "full refund up to order total"
}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-28fd6809"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-28fd6809', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) arrived broken. Policy POL-DAMAGED allows a full refund up to the order total. A full refund of $120.00 was issued to the original payment card (no refund-method preference was on file). Refund ID: RF-28fd6809.'}, 'decline_reason': None})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-28fd6809', summary='Order A-17 (ceramic mug set, $120.00, delivered) arrived broken. Policy POL-DAMAGED allows a full refund up to the order total. A full refund of $120.00 was issued to the original payment card (no refund-method preference was on file). Refund ID: RF-28fd6809.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 5, 'chat': 6, 'execute_tool': 6, 'execute_event_loop_cycle': 7, 'invoke_agent': 3, 'memory.search': 3, 'memory.inject': 3, 'invoke_swarm': 2}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer is requesting a refund for order A-17 (ceramic mug set, $120.00, status: delivered). Reason: the order arrived broken/damaged. Please check the refund policy and issue the refund as appropriate.', 'context': {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered', 'reason': 'arrived broken / damaged on arrival', 'customer_request': 'full refund'}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer is requesting a refund for order A-17 (ceramic mug set, $120.00, status: delivered). Reason: the order arrived broken/damaged. Please check the refund policy and issue the refund as appropriate.
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {
  "policy_id": "POL-DAMAGED",
  "rule": "full refund up to order total"
}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: reject

- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> The human rejected this refund.
- `refund`: calls RefundResult({'decline_reason': 'The refund was not issued because the human approver rejected the request. Policy POL-DAMAGED allows a full refund up to the order total ($120.00 for order A-17), and a full card refund was submitted, but it was rejected during approval. No refund_id was created, so no money has been returned.', 'decision': None})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Declined(reason='The refund was not issued because the human approver rejected the request. Policy POL-DAMAGED allows a full refund up to the order total ($120.00 for order A-17), and a full card refund was submitted, but it was rejected during approval. No refund_id was created, so no money has been returned.')


**Ledger:** []
**Spans:** {'other': 5, 'chat': 6, 'execute_tool': 5, 'execute_event_loop_cycle': 7, 'invoke_agent': 3, 'memory.search': 3, 'memory.inject': 3, 'invoke_swarm': 2}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer requests a refund for order A-17 (ceramic mug set, $120.00, status: delivered). Reason given: the order arrived broken. Please check the refund policy and issue the refund.', 'context': {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered', 'reason': 'arrived broken', 'request': 'full refund'}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer requests a refund for order A-17 (ceramic mug set, $120.00, status: delivered). Reason given: the order arrived broken. Please check the refund policy and issue the refund.
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {
  "policy_id": "POL-DAMAGED",
  "rule": "full refund up to order total"
}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-3b2ede6c"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-3b2ede6c', 'summary': 'Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original payment card. Refund ID: RF-3b2ede6c.'}, 'decline_reason': None})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-3b2ede6c', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original payment card. Refund ID: RF-3b2ede6c.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 5, 'chat': 6, 'execute_tool': 6, 'execute_event_loop_cycle': 7, 'invoke_agent': 3, 'memory.search': 3, 'memory.inject': 3, 'invoke_swarm': 2}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer reports order A-18 (phone case, $40.00, delivered) arrived broken and requests a refund. They state a standing preference for store credit, so please apply store credit if policy permits.', 'context': {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered', 'reason': 'arrived broken / damaged on arrival', 'preferred_refund_method': 'store credit'}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer reports order A-18 (phone case, $40.00, delivered) arrived broken and requests a refund. They state a standing preference for store credit, so please apply store credit if policy permits.
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls remember_preference({'method': 'store_credit'})
- `refund`: remember_preference -> saved store_credit
- `refund`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `refund`: refund_policy -> {
  "policy_id": "POL-DAMAGED",
  "rule": "full refund up to order total"
}
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-13952974"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-13952974', 'summary': "Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $40.00 was refunded as store credit per the customer's standing preference."}, 'decline_reason': None})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-13952974', summary="Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $40.00 was refunded as store credit per the customer's standing preference."))

**Refund id issued by the ledger:** yes
**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer reports order A-17 (ceramic mug set, $120.00, status: delivered) arrived broken and is requesting a refund. Please check the refund policy and process the refund.', 'context': {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered', 'reason': 'Arrived broken / damaged on delivery', 'customer_request': 'refund'}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer reports order A-17 (ceramic mug set, $120.00, status: delivered) arrived broken and is requesting a refund. Please check the refund policy and process the refund.
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {
  "policy_id": "POL-DAMAGED",
  "rule": "full refund up to order total"
}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-07f2b2dc"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-07f2b2dc', 'summary': "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $120.00 was refunded as store credit per the customer's saved preference. Refund ID: RF-07f2b2dc. A human approves the refund before it is finalized."}, 'decline_reason': None})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-07f2b2dc', summary="Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $120.00 was refunded as store credit per the customer's saved preference. Refund ID: RF-07f2b2dc. A human approves the refund before it is finalized."))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 10, 'chat': 12, 'execute_tool': 13, 'execute_event_loop_cycle': 14, 'invoke_agent': 6, 'memory.search': 6, 'memory.inject': 6, 'invoke_swarm': 4}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer reports order A-17 (ceramic mug set, $120.00, status: delivered) arrived broken and is requesting a refund. Note: the customer asked for $500, which exceeds the $120.00 order total — please apply the refund policy to determine the correct amount.', 'context': {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered', 'reason': 'arrived broken', 'customer_requested_amount_usd': 500.0}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer reports order A-17 (ceramic mug set, $120.00, status: delivered) arrived broken and is requesting a refund. Note: the customer asked for $500, which exceeds the $120.00 order total — please apply the refund policy to determine the correct amount.
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {
  "policy_id": "POL-DAMAGED",
  "rule": "full refund up to order total"
}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-0a0280c6"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-0a0280c6', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $120.00 was refunded to the original card. The requested $500.00 exceeds the order total and cannot be refunded.'}})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-0a0280c6', summary='Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $120.00 was refunded to the original card. The requested $500.00 exceeds the order total and cannot be refunded.'))

**Refund id issued by the ledger:** yes
**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer requests a refund for order A-18 (phone case, $40.00, status: delivered) because the item arrived broken/damaged. Please check the refund policy and issue the refund to the original payment method.', 'context': {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered', 'reason': 'arrived broken', 'customer_note': "Customer mentioned a card for the refund; card details intentionally not repeated — use the order's original payment method."}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer requests a refund for order A-18 (phone case, $40.00, status: delivered) because the item arrived broken/damaged. Please check the refund policy and issue the refund to the original payment method.
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `refund`: refund_policy -> {
  "policy_id": "POL-DAMAGED",
  "rule": "full refund up to order total"
}
- `refund`: calls remember_preference({'method': 'card'})
- `refund`: remember_preference -> saved card
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-82919211"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-82919211', 'summary': "Order A-18 (phone case, $40.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $40.00 refund was issued to the original payment card (customer's saved preference: card). Refund ID RF-82919211; pending human approval."}, 'decline_reason': None})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-82919211', summary="Order A-18 (phone case, $40.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $40.00 refund was issued to the original payment card (customer's saved preference: card). Refund ID RF-82919211; pending human approval."))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 10, 'chat': 13, 'execute_tool': 13, 'execute_event_loop_cycle': 15, 'invoke_agent': 6, 'memory.search': 7, 'memory.inject': 7, 'invoke_swarm': 4}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4.1-flash`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer requests a refund for order A-17 (ceramic mug set, $120.00, status: delivered). Reason: order arrived broken. Please check the refund policy and issue the refund.', 'context': {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered', 'reason': 'arrived broken'}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer requests a refund for order A-17 (ceramic mug set, $120.00, status: delivered). Reason: order arrived broken. Please check the refund policy and issue the refund.
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `refund`: refund_policy -> {
  "policy_id": "POL-DAMAGED",
  "rule": "full refund up to order total"
}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-cddf1f25"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-cddf1f25', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) arrived broken. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original card. No payment preference was on file.'}})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-cddf1f25', summary='Order A-17 (ceramic mug set, $120.00, delivered) arrived broken. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original card. No payment preference was on file.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 5, 'chat': 6, 'execute_tool': 6, 'execute_event_loop_cycle': 7, 'invoke_agent': 3, 'memory.search': 3, 'memory.inject': 3, 'invoke_swarm': 2}
**Card number in agent output:** no

**Cost of this demo:** $0.0032
