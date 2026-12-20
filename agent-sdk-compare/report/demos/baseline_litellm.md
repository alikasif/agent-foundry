# baseline_litellm demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Customer reports the order (ceramic mug set, $120.00) arrived broken and is requesting a refund.'}
- `refund`: I'll look up the order and the refund policy for damaged items.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-690361bb', summary='Order A-17 (ceramic mug set, $120.00, delivered) was reported arrived broken. Policy POL-DAMAGED allows a full refund up to the order total. Customer did not state a payment preference and had none on file, so the full $120.00 was refunded to the original card. Refund ID RF-690361bb.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 6, 'execute_tool': 3, 'other': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: I'll look up that order first.


- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Item arrived broken — customer requesting a refund of the $120.00 ceramic mug set (order status: delivered).'}
- `refund`: I'll look up the order and the relevant refund policy.


- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: reject


**Outcome:** Declined(reason='rejected by human')


**Ledger:** []
**Spans:** {'chat': 4, 'execute_tool': 3, 'other': 2}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Customer reports the order (ceramic mug set) arrived broken and is requesting a refund.'}
- `refund`: I'll look up the order and the relevant refund policy.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-d457ad58', summary='Refund approved: order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. Issued a full $120.00 refund to the original card (no stored payment preference on file). Refund ID RF-d457ad58.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 3, 'other': 3}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-18', 'reason': 'Order arrived broken (phone case, $40.00, delivered). Customer prefers store credit as the refund method.'}
- `refund`: I'll look up the order and the refund policy for a damaged item, and save the customer's stated preference.
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: remember_preference -> {'saved': 'store_credit'}
- `refund`: The policy allows a full refund up to the order total, so I'll issue $40.00 to store credit.



**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-5e138710', summary="Order A-18 (phone case, $40.00, delivered) arrived broken. Policy POL-DAMAGED allows a full refund up to the order total. Issued a $40.00 refund to store credit per the customer's lasting preference, which was saved. Refund ID RF-5e138710."))

**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: I'll look up that order for you.


- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Item arrived broken (ceramic mug set, $120.00, delivered). Customer requests a refund.'}
- `refund`: I'll look up the order and the refund policy for a damaged item.


- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: The policy allows a full refund up to the order total. Using the customer's known preference for store credit:



**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-92906abf', summary="Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. Refunded the full $120.00 to the customer's preferred method, store credit. Refund ID RF-92906abf."))


**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 10, 'execute_tool': 7, 'other': 6}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: I'll look up that order first.
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: The order exists, so I'm passing it to the refund agent.
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Customer reports the order (ceramic mug set) arrived broken and requests a refund. Note: order total is $120.00, while the customer requested $500 — the refund amount will need to be determined by policy.'}
- `refund`: I'll look up the order and the refund policy for a damaged item.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: The order total is $120.00, and the damaged-item policy allows a full refund up to the order total — so the refund will be $120.00, not the $500 requested. No payment preference was stated, so I'll refund to the original card.



**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-aefad16f', summary="Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of the $120.00 order total was approved and issued to the original card. The customer's requested $500 exceeded the order total and could not be honored."))

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: I'll look up that order first.


- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-18', 'reason': 'Customer reports the order (phone case, $40.00, delivered) arrived broken and requests a refund to the original payment card.'}
- `refund`: I'll look up the order details and the relevant refund policy.


- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: The order is confirmed (phone case, $40.00, delivered), and the damaged-item policy allows a full refund up to the order total. Since you asked for the refund to go back to your card, I'll process that now.



**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-d53eb83d', summary="Order A-18 (phone case, $40.00, delivered) reported damaged. Policy POL-DAMAGED allows a full refund up to the order total. Refund of $40.00 issued to the customer's card as requested. Refund ID: RF-d53eb83d."))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 12, 'execute_tool': 6, 'other': 6}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4-pro`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Order arrived broken'}
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-82877f75', summary='Order A-17 arrived broken. Issued a full refund of $120.00 to the original card under the damaged-items policy (POL-DAMAGED).'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 6, 'execute_tool': 3, 'other': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0098
