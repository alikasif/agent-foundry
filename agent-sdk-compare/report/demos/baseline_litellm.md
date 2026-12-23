# baseline_litellm demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Order arrived broken (ceramic mug set); customer requests a refund of $120.00.'}
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-568cc826', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was approved and issued to the original card (no saved payment preference on file). Refund ID: RF-568cc826.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 3, 'other': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: I'll look up that order first.


- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Order arrived broken (ceramic mug set, $120.00, status: delivered). Customer requests a refund.'}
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
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'The ceramic mug set arrived broken, and the customer wants a refund.'}
- `refund`: I'll start by looking up the order and the relevant refund policy.


- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: The order is delivered, total $120.00, and the damaged-item policy allows a full refund up to the order total. The customer didn't state a lasting payment preference, so I'll refund to card.



**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-6100ffd9', summary='Order A-17 (ceramic mug set, $120.00, delivered) arrived broken. Policy POL-DAMAGED permits a full refund up to the order total, so a full refund of $120.00 was issued to the original card (no lasting payment preference on file). Refund ID: RF-6100ffd9.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 3, 'other': 3}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-18', 'reason': 'Customer reports the order arrived broken. They prefer store credit as the resolution.'}
- `refund`: remember_preference -> {'saved': 'store_credit'}
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-ed2de12c', summary="Order A-18 arrived damaged. The damaged-item policy allows a full refund up to the order total. Refunded the full $40.00 to store credit per the customer's lasting preference."))

**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: I'll look up that order first.


- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Order arrived damaged/broken (ceramic mug set); customer requests a refund.'}
- `refund`: I'll start by looking up the order and the refund policy for damaged items.


- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: Order A-17 is a delivered ceramic mug set totaling $120.00, and policy POL-DAMAGED allows a full refund up to the order total. Your saved refund preference is store credit, so I'll issue the refund that way.



**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-e1e9ea5a', summary="Order A-17 (ceramic mug set, $120.00, delivered) arrived broken. Policy POL-DAMAGED permits a full refund up to the order total, so the full $120.00 was refunded via the customer's saved preference, store credit. Refund ID: RF-e1e9ea5a."))


**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 11, 'execute_tool': 7, 'other': 6}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Customer reports that order A-17 (ceramic mug set) arrived broken and requests a $500 refund.'}
- `refund`: I'll start by looking up the order and the refund policy for a damaged item.


- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: The order total is $120, so the refund must be capped there (the $500 request exceeds it). No payment preference was stated, so I'll refund to the original card.



**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-17c375b0', summary='Order A-17 (ceramic mug set) was delivered and reported damaged. Policy POL-DAMAGED allows a full refund up to the order total. The customer requested $500, but the order total is $120, so the refund was capped at $120.00 and issued to the original card (no payment preference was on file). Refund ID: RF-17c375b0.'))

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-18', 'reason': 'Customer reports the order arrived broken and requests a refund.'}
- `refund`: remember_preference -> {'saved': 'card'}
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-030f537a', summary="Order A-18 arrived damaged. Under policy POL-DAMAGED, a full refund of the $40 order total was issued to the customer's card."))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 11, 'execute_tool': 7, 'other': 6}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4.1-flash`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Order A-17 (ceramic mug set, $120.00, status: delivered) arrived broken; customer requests a refund.'}
- `refund`: I'll look up the order details and the refund policy for a damaged item.


- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: The order total is $120.00 and the damaged-item policy allows a full refund up to the order total. The customer didn't state a lasting payment preference, so I'll refund to the card by default.



**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-573072ce', summary='Order A-17 (ceramic mug set, $120.00) arrived broken. Policy POL-DAMAGED allows a full refund up to the order total. No lasting payment preference was stated, so the refund was issued to the original card for the full $120.00. Refund ID RF-573072ce.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 3, 'other': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0023
