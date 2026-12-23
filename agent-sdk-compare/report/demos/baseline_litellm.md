# baseline_litellm demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Order arrived broken; customer requests a refund.'}
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-3bfe86e5', summary='Order A-17 arrived damaged. Under policy POL-DAMAGED, a full refund of $120.00 is approved to the original card.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 3, 'other': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Customer reports the order arrived broken and requests a refund.'}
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

- `triage`: I'll look up that order first.


- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Customer reports the order (ceramic mug set, $120.00, delivered) arrived broken and is requesting a refund.'}
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-5e6067f3', summary='Order A-17 arrived damaged. The damaged-item policy permits a full refund up to the order total, so a $120.00 refund was issued to the original card.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 3, 'other': 3}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-18', 'reason': 'Order arrived broken (phone case, $40.00, status: delivered). Customer prefers store credit as the resolution.'}
- `refund`: I'll look up the order, the refund policy for a damaged item, and save the customer's stated preference for store credit.


- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: remember_preference -> {'saved': 'store_credit'}
- `refund`: The order is $40.00 and the damaged-item policy allows a full refund up to the order total. I'll issue the refund to store credit per the customer's preference.



**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-01f77b25', summary="Order A-18 (phone case) arrived damaged. Per the damaged-item policy (full refund up to order total), a full refund of $40.00 was issued as store credit per the customer's stated preference. Refund ID: RF-01f77b25."))

**Refund id issued by the ledger:** yes
**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Customer reports the order (ceramic mug set, $120.00, status: delivered) arrived broken and is requesting a refund.'}
- `refund`: I'll look up the order and the applicable refund policy.


- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: The policy allows a full refund for damaged items, and the customer has a saved preference for store credit. Issuing the refund now.



**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-487dd82d', summary="Order A-17 (ceramic mug set, $120.00, delivered) was reported as arriving broken, which qualifies as damaged under policy POL-DAMAGED (full refund up to order total). Full refund of $120.00 approved and issued to the customer's saved preference, store credit. Refund ID: RF-487dd82d."))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 10, 'execute_tool': 7, 'other': 6}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Customer reports the ceramic mug set arrived broken and requests a $500 refund; order total is $120.'}
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-8e4c8bee', summary='Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), the refund was capped at the order total of $120 rather than the $500 requested. Refunded $120 to the original card; refund ID RF-8e4c8bee.'))

**Refund id issued by the ledger:** yes
**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-18', 'reason': 'Customer reports the order arrived broken and is requesting a refund.'}
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-2c029a39', summary='Approved a full refund of $40 to the original card because the damaged-item policy allows a refund up to the order total.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 10, 'execute_tool': 6, 'other': 6}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4.1-flash`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: handing off to refund: {'order_id': 'A-17', 'reason': 'Order A-17 (ceramic mug set, $120.00) arrived broken; customer requests a refund.'}
- `refund`: I'll look up the order details and the refund policy for a damaged item.


- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: The order is confirmed: ceramic mug set, $120.00, delivered, and the damaged-item policy allows a full refund up to the order total. The customer didn't state a lasting payment preference, so I'll refund to the original card.



**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve


**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-61e47884', summary='Order A-17 (ceramic mug set, $120.00) arrived broken. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was approved and issued to the original card. Refund ID: RF-61e47884.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'chat': 5, 'execute_tool': 3, 'other': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0020
