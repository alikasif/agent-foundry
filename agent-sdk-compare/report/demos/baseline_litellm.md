# baseline_litellm demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: I'll look up that order for you.


- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: I found your order — a ceramic mug set, $120, marked as delivered. I'll pass this to the refund agent now.


- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Customer reports the order (ceramic mug set, $120) arrived broken and is requesting a refund.'}
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-7917e2c9', summary='Order A-17 arrived damaged. The damaged-item policy permits a full refund up to the order total. A $120.00 refund has been issued to the original card and is pending human approval.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 3, 'other': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Customer reports the order arrived broken and wants their money back.'}
- `refund`: I'll look up the order and the relevant policy.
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
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Order arrived broken (item: ceramic mug set) — customer requests a refund.'}
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-04f19fbf', summary='The order total is $120.00, and the damaged-item policy allows a full refund up to the order total. A $120.00 refund was issued to the original card, pending human approval.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 3, 'other': 3}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-18', 'reason': 'Order arrived broken; customer prefers store credit.'}
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: remember_preference -> {'saved': 'store_credit'}

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-333e718c', summary="Order A-18 arrived damaged. The damaged-item policy permits a full refund up to the order total, so a $40 store-credit refund was issued. The customer's lasting store-credit preference was saved."))

**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: I'll look up that order for you.


- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: The order exists (ceramic mug set, $120, delivered), so I'll pass your case to the refund agent.


- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Item arrived broken — customer requests a refund.'}
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-8b44e3fa', summary='Approved full refund of $120 to store credit for the damaged ceramic mug set, in accordance with the damaged-item refund policy.'))


**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 10, 'execute_tool': 7, 'other': 6}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Customer reports the order arrived broken and requests a $500 refund.'}
- `refund`: I'll look up the order and the refund policy for a damaged item.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: The order total is $120, so I can't refund more than that. No payment preference was stated, so I'll default to card.

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-3330dab1', summary='Order A-17 (ceramic mug set) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. The customer requested $500, but the order total is $120, so the refund was capped at $120 and issued to card (no payment preference on file). Pending human approval. Refund ID RF-3330dab1.'))

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-18', 'reason': 'Order arrived broken (item: phone case, total $40.00, status: delivered). Customer requests refund to their card.'}
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-af174bf5', summary="Full refund approved for the damaged phone case under policy POL-DAMAGED. Refund issued to the customer's card."))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 10, 'execute_tool': 6, 'other': 6}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4-pro`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: I've found your order for the ceramic mug set. Let me transfer you to our refund specialist now.
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Order arrived broken'}
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-4747ad0c', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows full refund. Refunded $120.00 to card.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 6, 'execute_tool': 3, 'other': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0039
