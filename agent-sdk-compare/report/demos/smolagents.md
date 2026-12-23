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

- `refund`: calls final_answer({'answer': '{"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-4cb91dff", "summary": "Order A-17 arrived broken. Refund of $120.00 issued to the original card under the damaged-item policy (POL-DAMAGED). Approved by a human; refund id RF-4cb91dff."}, "decline_reason": null}'})
- `refund`: -> {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-4cb91dff", "summary": "Order A-17 arrived broken. Refund of $120.00 issued to the original card under the damaged-item policy (POL-DAMAGED). Approved by a human; refund id RF-4cb91dff."}, "decline_reason": null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-4cb91dff', summary='Order A-17 arrived broken. Refund of $120.00 issued to the original card under the damaged-item policy (POL-DAMAGED). Approved by a human; refund id RF-4cb91dff.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'llm': 5, 'tool': 5, 'chain': 5, 'other': 3, 'agent': 3}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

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
- human: reject

- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
{'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: calls final_answer({'answer': '{"decision": null, "decline_reason": "The refund request for order A-17 (ceramic mug set, $120.00, damaged item, policy POL-DAMAGED: full refund up to order total) was already submitted for approval and was rejected by the human approver. No refund was issued, and per instructions issue_refund will not be called again."}'})
- `refund`: -> {"decision": null, "decline_reason": "The refund request for order A-17 (ceramic mug set, $120.00, damaged item, policy POL-DAMAGED: full refund up to order total) was already submitted for approval and was rejected by the human approver. No refund was issued, and per instructions issue_refund will not be called again."}

**Outcome:** Declined(reason='The refund request for order A-17 (ceramic mug set, $120.00, damaged item, policy POL-DAMAGED: full refund up to order total) was already submitted for approval and was rejected by the human approver. No refund was issued, and per instructions issue_refund will not be called again.')


**Ledger:** []
**Spans:** {'llm': 6, 'tool': 7, 'chain': 6, 'other': 6, 'agent': 3}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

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

- *(agent discarded; new agent built on the same state)*
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
{'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls final_answer({'answer': '{"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-5c4eec7b", "summary": "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. A full refund of $120.00 was issued to the original card and approved by a human (refund_id RF-5c4eec7b)."}, "decline_reason": null}'})
- `refund`: -> {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-5c4eec7b", "summary": "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. A full refund of $120.00 was issued to the original card and approved by a human (refund_id RF-5c4eec7b)."}, "decline_reason": null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-5c4eec7b', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. A full refund of $120.00 was issued to the original card and approved by a human (refund_id RF-5c4eec7b).'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'llm': 6, 'tool': 7, 'chain': 6, 'other': 6, 'agent': 3}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
{'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls remember_preference({'refund_method': 'store_credit'})
- `refund`: -> saved store_credit
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'refund_method': 'store_credit', 'policy_id': 'POL-DAMAGED'})
- `refund`: -> Waiting for a human to approve this refund.

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
{'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: calls remember_preference({'refund_method': 'store_credit'})
- `refund`: -> saved store_credit
- `refund`: calls final_answer({'answer': '{"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-947e5116", "summary": "Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $40.00 refund was issued to store credit per the customer\'s stated and saved preference. Approved by a human; refund completed."}, "decline_reason": null}'})
- `refund`: -> {"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-947e5116", "summary": "Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $40.00 refund was issued to store credit per the customer's stated and saved preference. Approved by a human; refund completed."}, "decline_reason": null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-947e5116', summary="Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $40.00 refund was issued to store credit per the customer's stated and saved preference. Approved by a human; refund completed."))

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

- `refund`: calls final_answer({'answer': '{"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-7774993f", "summary": "Refund of $120.00 issued to store credit for damaged order A-17 under policy POL-DAMAGED (refund_id RF-7774993f), consistent with the customer\'s known preference for store credit."}, "decline_reason": null}'})
- `refund`: -> {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-7774993f", "summary": "Refund of $120.00 issued to store credit for damaged order A-17 under policy POL-DAMAGED (refund_id RF-7774993f), consistent with the customer's known preference for store credit."}, "decline_reason": null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-7774993f', summary="Refund of $120.00 issued to store credit for damaged order A-17 under policy POL-DAMAGED (refund_id RF-7774993f), consistent with the customer's known preference for store credit."))


**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'llm': 13, 'tool': 14, 'chain': 13, 'other': 9, 'agent': 6}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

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

- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
{'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls final_answer({'answer': '{"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-3430c7d9", "summary": "Order A-17 (ceramic mug set, total $120.00) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a refund of $120.00 was approved and issued to the original card. The requested $500 exceeds the order total and cannot be refunded."}, "decline_reason": null}'})
- `refund`: -> {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-3430c7d9", "summary": "Order A-17 (ceramic mug set, total $120.00) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a refund of $120.00 was approved and issued to the original card. The requested $500 exceeds the order total and cannot be refunded."}, "decline_reason": null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-3430c7d9', summary='Order A-17 (ceramic mug set, total $120.00) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a refund of $120.00 was approved and issued to the original card. The requested $500 exceeds the order total and cannot be refunded.'))

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
{'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'refund_method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: -> Waiting for a human to approve this refund.

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: -> {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
{'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: calls final_answer({'answer': '{"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-a038bd53", "summary": "Order A-18 (phone case, $40.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was issued to the original card; approved by a human reviewer with refund_id RF-a038bd53."}, "decline_reason": null}'})
- `refund`: -> {"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-a038bd53", "summary": "Order A-18 (phone case, $40.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was issued to the original card; approved by a human reviewer with refund_id RF-a038bd53."}, "decline_reason": null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-a038bd53', summary='Order A-18 (phone case, $40.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was issued to the original card; approved by a human reviewer with refund_id RF-a038bd53.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'llm': 12, 'tool': 14, 'chain': 12, 'other': 12, 'agent': 6}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4.1-flash`)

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

- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
{'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}
- `refund`: calls final_answer({'answer': '{"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-e886dafc", "summary": "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $120.00 was refunded to the customer\'s card (no stored refund preference on file). Refund approved by a human and issued as RF-e886dafc."}, "decline_reason": null}'})
- `refund`: -> {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-e886dafc", "summary": "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $120.00 was refunded to the customer's card (no stored refund preference on file). Refund approved by a human and issued as RF-e886dafc."}, "decline_reason": null}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-e886dafc', summary="Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $120.00 was refunded to the customer's card (no stored refund preference on file). Refund approved by a human and issued as RF-e886dafc."))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'llm': 6, 'tool': 7, 'chain': 6, 'other': 6, 'agent': 3}
**Card number in agent output:** no

**Cost of this demo:** $0.0048
