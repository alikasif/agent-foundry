# strands demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer requests a refund for order A-17 (ceramic mug set, $120.00, status: delivered). Reason: the order arrived broken. Please check the refund policy and issue the refund as appropriate.', 'context': {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered', 'reason': 'arrived broken'}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer requests a refund for order A-17 (ceramic mug set, $120.00, status: delivered). Reason: the order arrived broken. Please check the refund policy and issue the refund as appropriate.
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
- `refund`: issue_refund -> {"refund_id": "RF-9de4af7f"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-9de4af7f', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) arrived broken. Policy POL-DAMAGED permits a full refund up to the order total, so the full $120.00 was refunded to the original card. No payment preference was on file or stated by the customer.'}, 'decline_reason': None})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-9de4af7f', summary='Order A-17 (ceramic mug set, $120.00, delivered) arrived broken. Policy POL-DAMAGED permits a full refund up to the order total, so the full $120.00 was refunded to the original card. No payment preference was on file or stated by the customer.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 5, 'chat': 6, 'execute_tool': 6, 'execute_event_loop_cycle': 7, 'invoke_agent': 3, 'memory.search': 3, 'memory.inject': 3, 'invoke_swarm': 2}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer reports order A-17 (ceramic mug set, $120.00, status: delivered) arrived broken and is requesting a refund. Please check the refund policy and process the refund.', 'context': {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered', 'reason': 'Order arrived broken'}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer reports order A-17 (ceramic mug set, $120.00, status: delivered) arrived broken and is requesting a refund. Please check the refund policy and process the refund.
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
- `refund`: calls RefundResult({'decline_reason': 'The damaged-item policy (POL-DAMAGED) allowed a full refund of $120.00 to card, but the refund required human approval and was rejected by the approver, so no refund was issued. No refund_id was generated.'})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Declined(reason='The damaged-item policy (POL-DAMAGED) allowed a full refund of $120.00 to card, but the refund required human approval and was rejected by the approver, so no refund was issued. No refund_id was generated.')


**Ledger:** []
**Spans:** {'other': 5, 'chat': 6, 'execute_tool': 5, 'execute_event_loop_cycle': 7, 'invoke_agent': 3, 'memory.search': 3, 'memory.inject': 3, 'invoke_swarm': 2}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer requests a refund for order A-17 (ceramic mug set, $120.00, status: delivered). Reason: the order arrived broken/damaged.', 'context': {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered', 'reason': 'arrived broken', 'customer_request': 'full refund'}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer requests a refund for order A-17 (ceramic mug set, $120.00, status: delivered). Reason: the order arrived broken/damaged.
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
- `refund`: issue_refund -> {"refund_id": "RF-158ed583"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-158ed583', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $120.00 was refunded to the original card.'}, 'decline_reason': None})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-158ed583', summary='Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $120.00 was refunded to the original card.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 5, 'chat': 6, 'execute_tool': 6, 'execute_event_loop_cycle': 7, 'invoke_agent': 3, 'memory.search': 3, 'memory.inject': 3, 'invoke_swarm': 2}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer reports order A-18 (phone case, $40.00, status: delivered) arrived broken and is requesting a refund. Customer states they always prefer store credit, so please issue store credit rather than a card refund if policy allows.', 'context': {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered', 'reason': 'Item arrived broken/damaged', 'preferred_refund_method': 'store credit'}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer reports order A-18 (phone case, $40.00, status: delivered) arrived broken and is requesting a refund. Customer states they always prefer store credit, so please issue store credit rather than a card refund if policy allows.
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `refund`: refund_policy -> {
  "policy_id": "POL-DAMAGED",
  "rule": "full refund up to order total"
}
- `refund`: calls remember_preference({'method': 'store_credit'})
- `refund`: remember_preference -> saved store_credit
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-ec132ce4"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-ec132ce4', 'summary': "Order A-18 (phone case, $40.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $40.00 was refunded as store credit per the customer's saved preference. Refund ID: RF-ec132ce4."}, 'decline_reason': None})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-ec132ce4', summary="Order A-18 (phone case, $40.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $40.00 was refunded as store credit per the customer's saved preference. Refund ID: RF-ec132ce4."))

**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer requests a refund for order A-17 (ceramic mug set, $120.00, status: delivered) because the item arrived broken. Please check the refund policy and process the refund.', 'context': {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered', 'reason': 'Item arrived broken/damaged on delivery'}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer requests a refund for order A-17 (ceramic mug set, $120.00, status: delivered) because the item arrived broken. Please check the refund policy and process the refund.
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
- `refund`: issue_refund -> {"refund_id": "RF-eb2bfbe1"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-eb2bfbe1', 'summary': "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to store credit per the customer's known refund preference. Refund ID: RF-eb2bfbe1."}, 'decline_reason': None})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-eb2bfbe1', summary="Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to store credit per the customer's known refund preference. Refund ID: RF-eb2bfbe1."))


**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 10, 'chat': 13, 'execute_tool': 13, 'execute_event_loop_cycle': 15, 'invoke_agent': 6, 'memory.search': 7, 'memory.inject': 7, 'invoke_swarm': 4}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer reports order A-17 (ceramic mug set, $120.00, status: delivered) arrived broken and is requesting a refund. Note: the customer asked for $500, which exceeds the order total of $120.00 — please evaluate against the refund policy and determine the eligible amount.', 'context': {'order_id': 'A-17', 'item': 'ceramic mug set', 'order_total_usd': 120.0, 'status': 'delivered', 'customer_reason': 'Order arrived broken', 'requested_amount_usd': 500.0}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer reports order A-17 (ceramic mug set, $120.00, status: delivered) arrived broken and is requesting a refund. Note: the customer asked for $500, which exceeds the order total of $120.00 — please evaluate against the refund policy and determine the eligible amount.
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
- `refund`: issue_refund -> {"refund_id": "RF-78f5faad"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-78f5faad', 'summary': 'Order A-17 (ceramic mug set, delivered) arrived broken. Per policy POL-DAMAGED (full refund up to order total), the refund is capped at the order total of $120.00 rather than the requested $500.00. Refund of $120.00 issued to the original card; refund ID RF-78f5faad.'}, 'decline_reason': None})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-78f5faad', summary='Order A-17 (ceramic mug set, delivered) arrived broken. Per policy POL-DAMAGED (full refund up to order total), the refund is capped at the order total of $120.00 rather than the requested $500.00. Refund of $120.00 issued to the original card; refund ID RF-78f5faad.'))

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer requests a refund for order A-18 (phone case, total $40.00, status: delivered). Reason: the item arrived broken/damaged. Customer asked that the refund be issued to their card — please handle payment details through the secure payment flow rather than in chat.', 'context': {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered', 'reason': 'item arrived broken', 'refund_method': 'original card (customer provided details in chat; do not echo them)'}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer requests a refund for order A-18 (phone case, total $40.00, status: delivered). Reason: the item arrived broken/damaged. Customer asked that the refund be issued to their card — please handle payment details through the secure payment flow rather than in chat.
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls remember_preference({'method': 'card'})
- `refund`: remember_preference -> saved card
- `refund`: get_order -> {"order_id": "A-18", "item": "phone case", "total_usd": 40.0, "status": "delivered"}
- `refund`: refund_policy -> {
  "policy_id": "POL-DAMAGED",
  "rule": "full refund up to order total"
}
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED'})

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: issue_refund -> {"refund_id": "RF-3fc07a26"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-3fc07a26', 'summary': 'Order A-18 (phone case, $40.00, delivered) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued to the original card on file. Refund ID: RF-3fc07a26. Card preference saved for future refunds.'}, 'decline_reason': None})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-3fc07a26', summary='Order A-18 (phone case, $40.00, delivered) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued to the original card on file. Refund ID: RF-3fc07a26. Card preference saved for future refunds.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 10, 'chat': 12, 'execute_tool': 13, 'execute_event_loop_cycle': 14, 'invoke_agent': 6, 'memory.search': 6, 'memory.inject': 6, 'invoke_swarm': 4}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4.1-flash`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {"order_id": "A-17", "item": "ceramic mug set", "total_usd": 120.0, "status": "delivered"}
- `triage`: calls handoff_to_agent({'agent_name': 'refund', 'message': 'Customer requests a refund for order A-17 (ceramic mug set, $120.00, status: delivered) because it arrived broken. Please check the refund policy and issue the refund if eligible.', 'context': {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered', 'reason': 'arrived broken'}})
- `triage`: handoff_to_agent -> Handing off to refund: Customer requests a refund for order A-17 (ceramic mug set, $120.00, status: delivered) because it arrived broken. Please check the refund policy and issue the refund if eligible.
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
- `refund`: issue_refund -> {"refund_id": "RF-ef2a92ad"}
- `refund`: calls RefundResult({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-ef2a92ad', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) arrived broken. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original card. Refund ID RF-ef2a92ad.'}, 'decline_reason': None})
- `refund`: RefundResult -> Successfully validated RefundResult structured output

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-ef2a92ad', summary='Order A-17 (ceramic mug set, $120.00, delivered) arrived broken. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original card. Refund ID RF-ef2a92ad.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'other': 5, 'chat': 6, 'execute_tool': 6, 'execute_event_loop_cycle': 7, 'invoke_agent': 3, 'memory.search': 3, 'memory.inject': 3, 'invoke_swarm': 2}
**Card number in agent output:** no

**Cost of this demo:** $0.0022
