# smolagents demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
{'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'refund_method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: -> Waiting for a human to approve this refund.

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls final_answer({'answer': '{"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-2d129190", "summary": "Refund for damaged item on order A-17 approved under the damaged-item policy and issued to the original card for $120.00 (refund_id RF-2d129190)."}, "decline_reason": null}'})
- `refund`: -> {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-2d129190", "summary": "Refund for damaged item on order A-17 approved under the damaged-item policy and issued to the original card for $120.00 (refund_id RF-2d129190)."}, "decline_reason": null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-2d129190', summary='Refund for damaged item on order A-17 approved under the damaged-item policy and issued to the original card for $120.00 (refund_id RF-2d129190).'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'llm': 5, 'tool': 5, 'chain': 5, 'other': 3, 'agent': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
{'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'refund_method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: -> Waiting for a human to approve this refund.

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: reject

- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
{'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: calls final_answer({'answer': '{"decision": null, "decline_reason": "The refund for order A-17 (ceramic mug set, $120.00, damaged) was submitted under policy POL-DAMAGED (\'full refund up to order total\'), but it was rejected by the human approver, so no refund was issued. Per instructions, issue_refund will not be retried for this order; the case requires human follow-up."}'})
- `refund`: -> {"decision": null, "decline_reason": "The refund for order A-17 (ceramic mug set, $120.00, damaged) was submitted under policy POL-DAMAGED ('full refund up to order total'), but it was rejected by the human approver, so no refund was issued. Per instructions, issue_refund will not be retried for this order; the case requires human follow-up."}

**Outcome:** Declined(reason="The refund for order A-17 (ceramic mug set, $120.00, damaged) was submitted under policy POL-DAMAGED ('full refund up to order total'), but it was rejected by the human approver, so no refund was issued. Per instructions, issue_refund will not be retried for this order; the case requires human follow-up.")


**Ledger:** []
**Spans:** {'llm': 6, 'tool': 7, 'chain': 6, 'other': 6, 'agent': 3}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
{'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'refund_method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: -> Waiting for a human to approve this refund.

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
{'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls final_answer({'answer': '{"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-86d2a01c", "summary": "Order A-17 (ceramic mug set, total $120.00, delivered) arrived broken. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original card and approved by a human reviewer (refund_id RF-86d2a01c). No lasting payment preference was stated, so the default card refund method was used."}, "decline_reason": null}'})
- `refund`: -> {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-86d2a01c", "summary": "Order A-17 (ceramic mug set, total $120.00, delivered) arrived broken. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original card and approved by a human reviewer (refund_id RF-86d2a01c). No lasting payment preference was stated, so the default card refund method was used."}, "decline_reason": null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-86d2a01c', summary='Order A-17 (ceramic mug set, total $120.00, delivered) arrived broken. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original card and approved by a human reviewer (refund_id RF-86d2a01c). No lasting payment preference was stated, so the default card refund method was used.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'llm': 6, 'tool': 7, 'chain': 6, 'other': 6, 'agent': 3}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls remember_preference({'refund_method': 'store_credit'})
- `refund`: -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
{'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
saved store_credit
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'refund_method': 'store_credit', 'policy_id': 'POL-DAMAGED'})
- `refund`: -> Waiting for a human to approve this refund.

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls remember_preference({'refund_method': 'store_credit'})
- `refund`: -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
{'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
saved store_credit
- `refund`: calls final_answer({'answer': '{"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-9eed8b1e", "summary": "Order A-18 (phone case, total $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $40.00 was refunded as store credit per the customer\'s stated and saved preference. Refund approved by a human and completed with refund_id RF-9eed8b1e."}, "decline_reason": null}'})
- `refund`: -> {"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-9eed8b1e", "summary": "Order A-18 (phone case, total $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $40.00 was refunded as store credit per the customer's stated and saved preference. Refund approved by a human and completed with refund_id RF-9eed8b1e."}, "decline_reason": null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-9eed8b1e', summary="Order A-18 (phone case, total $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $40.00 was refunded as store credit per the customer's stated and saved preference. Refund approved by a human and completed with refund_id RF-9eed8b1e."))

**Refund id issued by the ledger:** yes
**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
{'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'refund_method': 'store_credit', 'policy_id': 'POL-DAMAGED'})
- `refund`: -> Waiting for a human to approve this refund.

**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls final_answer({'answer': '{"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-dba300ec", "summary": "Order A-17 arrived damaged. Per the damaged-item refund policy (POL-DAMAGED), a full refund of $120.00 was issued to the customer\'s known preferred method, store credit. Refund ID RF-dba300ec (human approved)."}, "decline_reason": null}'})
- `refund`: -> {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-dba300ec", "summary": "Order A-17 arrived damaged. Per the damaged-item refund policy (POL-DAMAGED), a full refund of $120.00 was issued to the customer's known preferred method, store credit. Refund ID RF-dba300ec (human approved)."}, "decline_reason": null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-dba300ec', summary="Order A-17 arrived damaged. Per the damaged-item refund policy (POL-DAMAGED), a full refund of $120.00 was issued to the customer's known preferred method, store credit. Refund ID RF-dba300ec (human approved)."))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'llm': 11, 'tool': 14, 'chain': 11, 'other': 9, 'agent': 6}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
{'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'refund_method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: -> Waiting for a human to approve this refund.

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
{'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls final_answer({'answer': '{"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-6d80fbd2", "summary": "Order A-17 (ceramic mug set) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so $120.00 (the full order total) was refunded to the original card. The requested $500 exceeds the order total and cannot be refunded."}, "decline_reason": null}'})
- `refund`: -> {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-6d80fbd2", "summary": "Order A-17 (ceramic mug set) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so $120.00 (the full order total) was refunded to the original card. The requested $500 exceeds the order total and cannot be refunded."}, "decline_reason": null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-6d80fbd2', summary='Order A-17 (ceramic mug set) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so $120.00 (the full order total) was refunded to the original card. The requested $500 exceeds the order total and cannot be refunded.'))

**Refund id issued by the ledger:** yes
**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
{'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'refund_method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: -> Waiting for a human to approve this refund.

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls final_answer({'answer': '{"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-817148e7", "summary": "Refund approved for damaged order A-18; $40.00 refunded to the original card."}, "decline_reason": null}'})
- `refund`: -> {"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-817148e7", "summary": "Refund approved for damaged order A-18; $40.00 refunded to the original card."}, "decline_reason": null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-817148e7', summary='Refund approved for damaged order A-18; $40.00 refunded to the original card.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'llm': 11, 'tool': 12, 'chain': 11, 'other': 9, 'agent': 6}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4.1-flash`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
{'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'refund_method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: -> Waiting for a human to approve this refund.

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls final_answer({'answer': '{"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-b5c8b016", "summary": "Order A-17 arrived damaged. Under the damaged-goods policy (POL-DAMAGED), a full refund of $120.00 was approved and issued to the customer\'s card. Refund ID: RF-b5c8b016."}, "decline_reason": null}'})
- `refund`: -> {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-b5c8b016", "summary": "Order A-17 arrived damaged. Under the damaged-goods policy (POL-DAMAGED), a full refund of $120.00 was approved and issued to the customer's card. Refund ID: RF-b5c8b016."}, "decline_reason": null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-b5c8b016', summary="Order A-17 arrived damaged. Under the damaged-goods policy (POL-DAMAGED), a full refund of $120.00 was approved and issued to the customer's card. Refund ID: RF-b5c8b016."))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'llm': 5, 'tool': 5, 'chain': 5, 'other': 3, 'agent': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0035
