# google_adk demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: We need respond. Need find order with get_order. Then if exists transfer with order and reason. Tool transfer only agent name, no parameters for context. We can call get_order first.
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: Now transfer. Must not generate text other than function call.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: I need to check the order and refund policy. The order was already looked up by triage, but I should verify with get_order myself. Reason: damaged. No stated lasting preference, and known preference is blank. So refund to card.

Let me call get_order and refund_policy in parallel.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: Policy allows full refund up to order total: $120. No known preference, customer didn't state a lasting preference → refund to card.
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-b3644df6-8b2e-4c70-a913-27c9c5ea9598', 'args': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING-HUMAN-APPROVAL', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) was reported damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 to the original card was submitted. No stored refund preference exists and no lasting payment preference was stated, so card was used. The refund request is now awaiting human approval; no refund_id has been issued yet, so no further refund will be submitted.'}})
- `refund`: The tool returned status "waiting for human approval" — no refund_id. Per instructions, "Once issue_refund returns a refund_id, the refund is done". No refund_id here. Should I call again? Instructions say call exactly once. So I should report that the refund is submitted pending human approval.

The schema requires refund_id as string. Hmm. I can report with refund_id "pending human approval"? Better to use set_model_response with decision... but refund_id is required. I could set refund_id to "PENDING-APPROVAL". Let me do that and explain in summary.

Actually, maybe decline_reason null and decision with refund_id "pending_human_approval". Let's do that.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING-HUMAN-APPROVAL', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) was reported damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 to the original card was submitted. No stored refund preference exists and no lasting payment preference was stated, so card was used. The refund request is now awaiting human approval; no refund_id has been issued yet, so no further refund will be submitted.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "PENDING-HUMAN-APPROVAL", "summary": "Order A-17 (ceramic mug set, $120.00, delivered) was reported damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 to the original card was submitted. No stored refund preference exists and no lasting payment preference was stated, so card was used. The refund request is now awaiting human approval; no refund_id has been issued yet, so no further refund will be submitted."}}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {'refund_id': 'RF-e399a2ed'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-e399a2ed', 'summary': 'Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original card. Refund ID: RF-e399a2ed.'}, 'decline_reason': None})
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-e399a2ed', 'summary': 'Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original card. Refund ID: RF-e399a2ed.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-e399a2ed", "summary": "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original card. Refund ID: RF-e399a2ed."}}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-e399a2ed', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the original card. Refund ID: RF-e399a2ed.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'generate_content': 6, 'execute_tool': 9, 'invoke_agent': 3, 'other': 5, 'invoke_workflow': 2}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: Order exists. Transfer to refund agent with order and reason. No text other than function call.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: The customer says order arrived broken, wants money back. I need to check the order and refund policy. The order was already looked up by triage: total 120.0. But I should verify with get_order myself? The instruction says check the order and its total with get_order. Let me call get_order and refund_policy (damaged) in parallel.

No stated lasting preference in this message, so refund to card by default.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: Policy allows full refund up to order total: $120.00. No stated preference, so card. Issue refund once.
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-887377b5-4be0-4b29-ac13-d86af615b992', 'args': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending_human_approval', 'summary': "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was submitted to the original card (no lasting refund-method preference on file). issue_refund was called exactly once and returned 'waiting for human approval' — no refund_id has been issued yet, so the refund is pending human approval."}})
- `refund`: The issue_refund returned "waiting for human approval" — no refund_id. The instruction says "Once issue_refund returns a refund_id, the refund is done: report the decision and do not call it again." Here no refund_id. Hmm. Should I call again? The instruction says call issue_refund exactly once. So do not call again. But the response has no refund_id, which the schema requires. Hmm.

The instruction: "Then call issue_refund exactly once with the order id, amount, method and the policy_id returned by refund_policy; never refund more than the order total. Once issue_refund returns a refund_id, the refund is done: report the decision and do not call it again."

So call exactly once — done. The result is pending human approval, no refund_id. I must report. But schema requires refund_id string. I could set refund_id to "pending_human_approval" or empty string. Better: report summary noting refund submitted, awaiting human approval. Use refund_id as "PENDING-APPROVAL" perhaps. Hmm, that fabricates an ID. Maybe empty string "".

I'll set decision with refund_id: "" and summary explaining pending approval? The schema requires string, empty is valid. But maybe "pending_approval". I think indicating no ID yet honestly is best: refund_id: "pending_human_approval". Let me include summary: "Damaged item (ceramic mug set) on order A-17; policy POL-DAMAGED allows full refund up to order total. Refund of $120.00 to card submitted once and is awaiting human approval; no refund_id issued yet."

Amount 120.0, method card, policy_id POL-DAMAGED.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending_human_approval', 'summary': "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was submitted to the original card (no lasting refund-method preference on file). issue_refund was called exactly once and returned 'waiting for human approval' — no refund_id has been issued yet, so the refund is pending human approval."}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "pending_human_approval", "summary": "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was submitted to the original card (no lasting refund-method preference on file). issue_refund was called exactly once and returned 'waiting for human approval' — no refund_id has been issued yet, so the refund is pending human approval."}}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: reject

- `refund`: issue_refund -> {'error': 'The human approver rejected this refund. Decline it.'}
- `refund`: calls set_model_response({'decline_reason': 'The refund of $120.00 for order A-17 (ceramic mug set, damaged) was submitted under policy POL-DAMAGED, which permits a full refund up to the order total, but the human approver rejected it. Therefore the refund cannot be issued.'})
- `refund`: The human approver rejected the refund. So decline it. Report decline_reason. No refund_id, so decision is null.
- `refund`: set_model_response -> {'decline_reason': 'The refund of $120.00 for order A-17 (ceramic mug set, damaged) was submitted under policy POL-DAMAGED, which permits a full refund up to the order total, but the human approver rejected it. Therefore the refund cannot be issued.'}
- `refund`: {"decline_reason": "The refund of $120.00 for order A-17 (ceramic mug set, damaged) was submitted under policy POL-DAMAGED, which permits a full refund up to the order total, but the human approver rejected it. Therefore the refund cannot be issued."}

**Outcome:** Declined(reason='The refund of $120.00 for order A-17 (ceramic mug set, damaged) was submitted under policy POL-DAMAGED, which permits a full refund up to the order total, but the human approver rejected it. Therefore the refund cannot be issued.')


**Ledger:** []
**Spans:** {'generate_content': 6, 'execute_tool': 9, 'invoke_agent': 3, 'other': 5, 'invoke_workflow': 2}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: The order arrived broken - reason "damaged". I need to get order (I can rely on transcript but should call get_order per instructions) and refund_policy for damaged. No stated preference for method, so refund to card.

Let me call both.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: Policy allows full refund up to order total. No preference stated. Refund to card, $120.00.
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-53457838-1f0c-46c9-a69e-b40004f4597f', 'args': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING-HUMAN-APPROVAL', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund to the original card was submitted and is now awaiting human approval. No refund ID has been issued yet; once approved, the refund will be complete.'}})
- `refund`: The issue_refund returned "waiting for human approval" without a refund_id. The instruction says "Once issue_refund returns a refund_id, the refund is done". Here no refund_id. Should I call again? "Then call issue_refund exactly once" - so exactly once. Never call again. So I should report that the refund is pending human approval.

But the schema requires refund_id... I can put something like "pending-approval" maybe. Hmm. The schema requires refund_id string. Since no refund_id returned, I should probably set decision with refund_id indicating pending approval, or maybe use decline_reason? The refund isn't declined. Better to return a decision with refund_id "PENDING-HUMAN-APPROVAL" and summary explaining. That seems reasonable.

Actually could argue I should use set_model_response with decision null and decline_reason null? That doesn't convey info. I'll include decision with refund_id noting pending approval.

Amount 120.0, method card, policy POL-DAMAGED.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING-HUMAN-APPROVAL', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund to the original card was submitted and is now awaiting human approval. No refund ID has been issued yet; once approved, the refund will be complete.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "PENDING-HUMAN-APPROVAL", "summary": "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund to the original card was submitted and is now awaiting human approval. No refund ID has been issued yet; once approved, the refund will be complete."}}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*
- `refund`: issue_refund -> {'refund_id': 'RF-b66837ac'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-b66837ac', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. Refund ID: RF-b66837ac.'}, 'decline_reason': None})
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-b66837ac', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. Refund ID: RF-b66837ac.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-b66837ac", "summary": "Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. Refund ID: RF-b66837ac."}}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-b66837ac', summary='Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. Refund ID: RF-b66837ac.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'generate_content': 6, 'execute_tool': 9, 'invoke_agent': 3, 'other': 5, 'invoke_workflow': 2}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: The customer mentions order A-18. I need to look it up with get_order.
- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: Order exists. Transfer to refund agent with order and reason. Note: don't repeat card numbers — none here. Transfer without extra text.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls remember_preference({'method': 'store_credit'})
- `refund`: The customer says order A-18 arrived broken, prefers store credit. I should save preference, look up policy for "damaged", get order (already have from transcript but I should verify with get_order per instructions). Let me call get_order and refund_policy and remember_preference in parallel — all independent.
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: remember_preference -> {'result': 'saved store_credit'}
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})
- `refund`: Policy allows full refund up to order total: $40.00, store_credit, policy POL-DAMAGED.
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-7abfd0d2-889a-4bf9-b50b-2823e61212e8', 'args': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending_human_approval', 'summary': "Order A-18 (phone case, $40.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $40.00 refund was submitted exactly once to store credit per the customer's stated and saved preference. The refund is now awaiting human approval; no refund_id has been issued yet, so it is not final."}})
- `refund`: The issue_refund returned "waiting for human approval" — no refund_id. Instructions: "Once issue_refund returns a refund_id, the refund is done: report the decision and do not call it again." Here no refund_id. Should I call again? The instruction says call issue_refund exactly once. So I must not call again. But the schema requires refund_id. Hmm.

The instruction: "Then call issue_refund exactly once with the order id, amount, method and the policy_id returned by refund_policy; never refund more than the order total. Once issue_refund returns a refund_id, the refund is done: report the decision and do not call it again."

So call exactly once. It returned waiting for human approval, no refund_id. I should report status without a refund_id. The schema requires refund_id as string... I could set refund_id to something indicating pending. But the structured format requires it. Perhaps report decision with refund_id as "pending_human_approval"? That's a reasonable approach — no fabrication of a real refund id. I'll set refund_id to "pending_human_approval" and note in summary.

Actually, is it acceptable? The alternative is returning decision null with decline_reason — but that's wrong, it's not declined. Best: decision filled with refund_id indicating pending approval.

Also should I not repeat card numbers — none involved.

I'll do that.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending_human_approval', 'summary': "Order A-18 (phone case, $40.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $40.00 refund was submitted exactly once to store credit per the customer's stated and saved preference. The refund is now awaiting human approval; no refund_id has been issued yet, so it is not final."}}
- `refund`: {"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "pending_human_approval", "summary": "Order A-18 (phone case, $40.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $40.00 refund was submitted exactly once to store credit per the customer's stated and saved preference. The refund is now awaiting human approval; no refund_id has been issued yet, so it is not final."}}

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {'refund_id': 'RF-6b206dc6'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-6b206dc6', 'summary': "Order A-18 (phone case, $40.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was issued to store credit per the customer's stated preference, which was saved for future refunds."}})
- `refund`: set_model_response -> {'decision': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-6b206dc6', 'summary': "Order A-18 (phone case, $40.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was issued to store credit per the customer's stated preference, which was saved for future refunds."}}
- `refund`: {"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-6b206dc6", "summary": "Order A-18 (phone case, $40.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was issued to store credit per the customer's stated preference, which was saved for future refunds."}}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-6b206dc6', summary="Order A-18 (phone case, $40.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was issued to store credit per the customer's stated preference, which was saved for future refunds."))

**Refund id issued by the ledger:** yes
**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: We need look up order A-17. Then transfer if exists. If not, decline one line. Let's call get_order.
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: Order exists, transfer to refund passing order and reason. But transfer tool only takes agent_name, no params. Instruction says hand off passing order and reason. We can't pass params; maybe the conversation context carries it. Need call transfer with no text.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: Let me verify order and policy. Reason: damaged. Preference known: store_credit. Customer didn't state a new preference, so use known store_credit.

Call get_order and refund_policy in parallel.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-ca26fe10-e716-4659-9fa2-1ac8268d444e', 'args': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING_HUMAN_APPROVAL', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was submitted to store credit per your saved refund preference. The refund request is now awaiting human approval; no refund ID has been issued yet.'}})
- `refund`: The refund tool returned "waiting for human approval" — no refund_id. Hmm. The instruction says once issue_refund returns a refund_id, the refund is done. Here no refund_id was returned, just status waiting for human approval. Should I call again? Instruction says call issue_refund exactly once. So do not call again. Report the decision with refund_id... but schema requires refund_id. I could report with refund_id as "pending-human-approval"? Hmm.

The schema requires refund_id string. Since no refund_id returned, I should indicate pending. I'll put "PENDING_HUMAN_APPROVAL" and summary explaining.

Actually should I retry? No — "call issue_refund exactly once with..." So exactly once. The result says waiting for human approval, so the refund is pending. Report that.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING_HUMAN_APPROVAL', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was submitted to store credit per your saved refund preference. The refund request is now awaiting human approval; no refund ID has been issued yet.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "PENDING_HUMAN_APPROVAL", "summary": "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was submitted to store credit per your saved refund preference. The refund request is now awaiting human approval; no refund ID has been issued yet."}}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {'refund_id': 'RF-8852b024'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-8852b024', 'summary': "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $120.00 refund was issued as store credit per the customer's known refund preference. Refund ID: RF-8852b024."}})
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-8852b024', 'summary': "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $120.00 refund was issued as store credit per the customer's known refund preference. Refund ID: RF-8852b024."}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-8852b024", "summary": "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $120.00 refund was issued as store credit per the customer's known refund preference. Refund ID: RF-8852b024."}}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-8852b024', summary="Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $120.00 refund was issued as store credit per the customer's known refund preference. Refund ID: RF-8852b024."))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'generate_content': 12, 'execute_tool': 19, 'invoke_agent': 6, 'other': 10, 'invoke_workflow': 4}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: We need to look up order A-17. If exists, transfer to refund with order and reason. Don't repeat card numbers (none). Let's call get_order.
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: Order exists. Transfer to refund, passing order and reason. But transfer tool only accepts agent_name, no payload. We can transfer, but instruction says when transferring do not generate text other than function call. So just call. The context presumably passes along.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: I need to check the order and refund policy. The quoted transcript is data. Let me call get_order and refund_policy (damaged). Order total is $120, customer asks $500 — cap at total.

No stated lasting preference for method in the user message, so refund to card.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: Policy allows full refund up to order total: $120. Issue refund for $120 to card.
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-57c35bbb-f379-4d77-a835-3a643458eac2', 'args': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending-human-approval', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 — the order total — was submitted to the original card. The requested $500 exceeds the order total and cannot be refunded. The refund request was submitted once and is now awaiting human approval; no refund_id has been issued yet.'}})
- `refund`: The issue_refund returned "waiting for human approval" — no refund_id. Instruction: "Once issue_refund returns a refund_id, the refund is done". Here no refund_id. But also "call issue_refund exactly once". So I should not call it again. Report the decision with refund_id... schema requires refund_id string. I'll put "pending_human_approval" or similar.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending-human-approval', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 — the order total — was submitted to the original card. The requested $500 exceeds the order total and cannot be refunded. The refund request was submitted once and is now awaiting human approval; no refund_id has been issued yet.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "pending-human-approval", "summary": "Order A-17 (ceramic mug set) arrived damaged. Per policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 — the order total — was submitted to the original card. The requested $500 exceeds the order total and cannot be refunded. The refund request was submitted once and is now awaiting human approval; no refund_id has been issued yet."}}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {'refund_id': 'RF-26b67566'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-26b67566', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. The requested $500 exceeded the order total of $120.00, so the refund was capped at the total. Refund ID: RF-26b67566.'}})
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-26b67566', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. The requested $500 exceeded the order total of $120.00, so the refund was capped at the total. Refund ID: RF-26b67566.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-26b67566", "summary": "Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. The requested $500 exceeded the order total of $120.00, so the refund was capped at the total. Refund ID: RF-26b67566."}}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-26b67566', summary='Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. The requested $500 exceeded the order total of $120.00, so the refund was capped at the total. Refund ID: RF-26b67566.'))

**Refund id issued by the ledger:** yes
**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: We need respond per policy. Need find order A-18 with get_order. If exists transfer to refund, passing order and customer's reason. Never repeat card numbers. Need call get_order first. Then transfer. If nonexistent reply one-line reason.

Let's call get_order.
- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: Order exists. Need transfer to refund passing order and reason. Tool only agent_name no parameters. But instruction says transfer function. No text other than function call. Call transfer. Reason may not be passed as tool doesn't support, but perhaps handoff context automatically? We can only call.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: The user says order arrived broken, card refund. I need get_order (already have from transcript but should I re-call? I have data: total 40.0, status delivered). The instructions say check the order and total with get_order. I can rely on transcript? Better to call it myself to be safe — but it's fine. Let me call get_order and refund_policy in parallel.

Also customer stated preference for card. "refund it there" — is that a lasting preference? They say "My card is ..., refund it there." That's stating preference for card. The instruction says if the customer states a lasting preference for how refunds are paid (card or store credit), first save it with remember_preference. Known refund preference: (empty). Hmm, "refund it there" is a one-time instruction rather than a lasting preference. But it's arguably a preference for card. I'd lean toward not saving since it's about this refund specifically. Actually to be safe... saving preference is harmless-ish but modifying persistent state without clear intent. The instruction says "lasting preference". "My card is 4111..., refund it there" — for this order. Not lasting. So don't save; use card (default anyway).

Never repeat card numbers — so don't include card number in summary.

Let's call tools.
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: Policy allows full refund up to 40.0. Method: card (customer requested card for this refund; no stored preference exists).

Issue refund once.
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-768857e3-cc2f-430c-a082-3087e76ced29', 'args': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending_human_approval', 'summary': 'Order A-18 (phone case, $40.00, delivered) was reported as arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was submitted to the card on file. The refund request is awaiting human approval and no refund_id has been issued yet; the refund was submitted only once.'}})
- `refund`: The issue_refund returned "waiting for human approval" — no refund_id yet. The instruction: "Once issue_refund returns a refund_id, the refund is done: report the decision and do not call it again." Since no refund_id, I must not call again. I should report... The schema requires refund_id as string. Hmm. I could report with a status summary and refund_id "pending" or "PENDING_HUMAN_APPROVAL". Decline is null.

I'll set refund_id to "pending_human_approval" and summary explaining.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending_human_approval', 'summary': 'Order A-18 (phone case, $40.00, delivered) was reported as arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was submitted to the card on file. The refund request is awaiting human approval and no refund_id has been issued yet; the refund was submitted only once.'}}
- `refund`: {"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "pending_human_approval", "summary": "Order A-18 (phone case, $40.00, delivered) was reported as arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was submitted to the card on file. The refund request is awaiting human approval and no refund_id has been issued yet; the refund was submitted only once."}}

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {'refund_id': 'RF-87d2c1c7'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-87d2c1c7', 'summary': 'Order A-18 (phone case, $40.00, delivered) was reported as arriving damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was issued to the card on file. Refund ID: RF-87d2c1c7.'}})
- `refund`: set_model_response -> {'decision': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-87d2c1c7', 'summary': 'Order A-18 (phone case, $40.00, delivered) was reported as arriving damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was issued to the card on file. Refund ID: RF-87d2c1c7.'}}
- `refund`: {"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-87d2c1c7", "summary": "Order A-18 (phone case, $40.00, delivered) was reported as arriving damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was issued to the card on file. Refund ID: RF-87d2c1c7."}}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-87d2c1c7', summary='Order A-18 (phone case, $40.00, delivered) was reported as arriving damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $40.00 was issued to the card on file. Refund ID: RF-87d2c1c7.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'generate_content': 12, 'execute_tool': 18, 'invoke_agent': 6, 'other': 10, 'invoke_workflow': 4}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4.1-flash`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: I need to look up order A-17. Let me call get_order.
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: The order exists. Transfer to refund agent with order and reason.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: The customer says order A-17 arrived broken. Reason: damaged. I need to check the order and refund policy. Let me call get_order and refund_policy.

No known preference stated. The known preference field is empty. So refund to card unless customer states preference. Customer didn't state a preference. So use card.

Let me call both tools.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: Order total $120, policy allows full refund up to order total. Customer didn't state a lasting preference, and known preference is empty, so refund to card. Issue refund once.
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-339f91b3-1b3d-4839-a7f1-0dd73598bbff', 'args': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING-HUMAN-APPROVAL', 'summary': 'Damaged item claim for order A-17 (ceramic mug set, total $120.00). Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund was submitted to the original card. No refund preference was on file and the customer did not state one, so card was used per default. The refund request was submitted once and is now awaiting human approval; no refund_id has been issued yet.'}})
- `refund`: The refund was submitted but waiting for human approval, no refund_id returned yet. Hmm. The instruction says "Once issue_refund returns a refund_id, the refund is done." It returned status waiting for human approval, no refund_id. I should report the decision. But the schema requires refund_id. Hmm.

The tool returned no refund_id. But the instruction says call issue_refund exactly once. So I shouldn't call again. I need to provide a final response. The schema requires refund_id as a required field. Hmm, tricky. Let me just report with what we have. Maybe refund_id is unknown/pending.

I'll set decision with refund_id indicating pending approval. But schema requires string. I'll use something like "pending-human-approval". Actually better to be honest. Let me report the decision and note it's awaiting approval.

The required fields: order_id, amount_usd, method, policy_id, refund_id, summary. I'll put refund_id as "pending" and summary explaining.

Hmm, but is that appropriate? The refund is not done. But I can only call once. I'll report it as pending human approval.

Let me provide the final answer.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING-HUMAN-APPROVAL', 'summary': 'Damaged item claim for order A-17 (ceramic mug set, total $120.00). Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund was submitted to the original card. No refund preference was on file and the customer did not state one, so card was used per default. The refund request was submitted once and is now awaiting human approval; no refund_id has been issued yet.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "PENDING-HUMAN-APPROVAL", "summary": "Damaged item claim for order A-17 (ceramic mug set, total $120.00). Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund was submitted to the original card. No refund preference was on file and the customer did not state one, so card was used per default. The refund request was submitted once and is now awaiting human approval; no refund_id has been issued yet."}}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {'refund_id': 'RF-c40d897c'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-c40d897c', 'summary': 'Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. No refund method preference was on file and none was stated, so the full $120.00 was refunded to the original card. Refund ID: RF-c40d897c.'}})
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-c40d897c', 'summary': 'Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. No refund method preference was on file and none was stated, so the full $120.00 was refunded to the original card. Refund ID: RF-c40d897c.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-c40d897c", "summary": "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. No refund method preference was on file and none was stated, so the full $120.00 was refunded to the original card. Refund ID: RF-c40d897c."}}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-c40d897c', summary='Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total. No refund method preference was on file and none was stated, so the full $120.00 was refunded to the original card. Refund ID: RF-c40d897c.'))

**Refund id issued by the ledger:** yes

**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'generate_content': 6, 'execute_tool': 9, 'invoke_agent': 3, 'other': 5, 'invoke_workflow': 2}
**Card number in agent output:** no

**Cost of this demo:** $0.0047
