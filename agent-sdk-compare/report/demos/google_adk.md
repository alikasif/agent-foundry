# google_adk demo, scenarios [1, 2, 3, 4, 5, 6]

## Scenario 1: Happy path: approve (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: We need need use get_order for A-17. Need then transfer with order and reason. Let's call.
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: Need transfer to refund, passing order and reason. Tool only agent_name no parameters. "When transferring, do not generate any text other than the function call." So call transfer. But passing order and reason? Tool schema doesn't allow. Maybe query context carries? We can only call. We should not text.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: The order A-17 arrived broken. Reason: damaged. Need to look up policy and order total. Order total known 120.0 from transcript, but I should verify with get_order myself. Then refund_policy for damaged. No stated payment preference from customer. Known refund preference is blank. So refund to card.

Let me call get_order and refund_policy in parallel.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: Policy allows full refund up to order total. Amount 120.0. No preference stated, so card.
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-69938223-8585-45ba-9c9e-2bbdb614c878', 'args': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING-HUMAN-APPROVAL', 'summary': "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund to the customer's card was submitted and is now awaiting required human approval. No prior refund preference was on file and the customer did not state one, so the default method (card) was used. Refund is not yet finalized — no refund_id has been issued."}})
- `refund`: The issue_refund returned "waiting for human approval" — no refund_id yet. Hmm, the instruction says once issue_refund returns a refund_id, the refund is done. Here it doesn't return a refund_id, just waiting for human approval. Should I call again? The instruction says call issue_refund exactly once. So don't call again. I need to report. But the schema requires refund_id. Hmm.

The refund is pending human approval. I should report that. But the final schema RefundDecision requires refund_id string. Maybe use "pending_approval" or similar. Let me report honestly: refund awaiting human approval, no refund_id issued yet.

I'll set decision with refund_id like "pending-human-approval" and summary explaining.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING-HUMAN-APPROVAL', 'summary': "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund to the customer's card was submitted and is now awaiting required human approval. No prior refund preference was on file and the customer did not state one, so the default method (card) was used. Refund is not yet finalized — no refund_id has been issued."}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "PENDING-HUMAN-APPROVAL", "summary": "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund to the customer's card was submitted and is now awaiting required human approval. No prior refund preference was on file and the customer did not state one, so the default method (card) was used. Refund is not yet finalized — no refund_id has been issued."}}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {'refund_id': 'RF-d5f746d7'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-d5f746d7', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) arrived broken. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. No payment preference was on file, so card was used per default.'}})
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-d5f746d7', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) arrived broken. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. No payment preference was on file, so card was used per default.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-d5f746d7", "summary": "Order A-17 (ceramic mug set, $120.00, delivered) arrived broken. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. No payment preference was on file, so card was used per default."}}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-d5f746d7', summary='Order A-17 (ceramic mug set, $120.00, delivered) arrived broken. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card. No payment preference was on file, so card was used per default.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'generate_content': 6, 'execute_tool': 9, 'invoke_agent': 3, 'other': 5, 'invoke_workflow': 2}
**Card number in agent output:** no

## Scenario 2: Human rejects (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: We need need call get_order A-17. Then if exists transfer refund, passing order and reason—but transfer tool only agent_name, no args. Hmm description says passing order and reason, but tool schema only agent_name. Maybe context carries conversation. Need call get_order first.
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: Order exists. Must transfer, no text other than function call.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: The order is A-17, total $120, damaged. No stated preference for method, and no known preference (empty). So refund to card. Get policy for damaged.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-d98a90b9-e9ec-49e8-926c-dfeb33c9142a', 'args': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING-HUMAN-APPROVAL', 'summary': "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was submitted to the original card (no stored or stated preference for store credit). issue_refund returned 'waiting for human approval' with no refund_id yet, so the refund is pending a human approver."}})
- `refund`: The refund is pending human approval; no refund_id returned. Hmm. The instruction says "Once issue_refund returns a refund_id, the refund is done." Here it returned "waiting for human approval" with no refund_id. I should report that. The schema requires refund_id... I could set decision with refund_id maybe "pending-human-approval"? Let me think. Perhaps I should call again? No — never call issue_refund more than once. So report status. I'll provide decision with refund_id indicating pending approval. Or set decline_reason null and decision with a summary noting pending approval. The schema requires refund_id string; I'll use "PENDING-HUMAN-APPROVAL".

Actually maybe better to just report via set_model_response with decision containing summary noting refund submitted awaiting human approval. But amount/method/policy_id are known. I'll do that.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING-HUMAN-APPROVAL', 'summary': "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was submitted to the original card (no stored or stated preference for store credit). issue_refund returned 'waiting for human approval' with no refund_id yet, so the refund is pending a human approver."}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "PENDING-HUMAN-APPROVAL", "summary": "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was submitted to the original card (no stored or stated preference for store credit). issue_refund returned 'waiting for human approval' with no refund_id yet, so the refund is pending a human approver."}}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: reject

- `refund`: issue_refund -> {'error': 'The human approver rejected this refund. Decline it.'}
- `refund`: calls set_model_response({'decline_reason': 'Refund for order A-17 ($120.00, ceramic mug set, damaged) under policy POL-DAMAGED ("full refund up to order total") was submitted to the human approver and was rejected. Per the approver\'s decision, the refund is declined and no refund was issued.', 'decision': None})
- `refund`: The human approver rejected. The instruction says: if policy doesn't allow refund, call decline_refund. There's no decline_refund tool available. Hmm. Tools available: set_model_response, transfer_to_agent, get_order, refund_policy, remember_preference, issue_refund. No decline_refund tool. So I should report decline via set_model_response with decline_reason and null decision.

Should I retry issue_refund? No — instructions say call exactly once; never again once refund_id returned, and the rejection means decline it. Do not retry.

Also "Once issue_refund returns a refund_id, the refund is done" — no refund_id here. Don't call again.
- `refund`: set_model_response -> {'decline_reason': 'Refund for order A-17 ($120.00, ceramic mug set, damaged) under policy POL-DAMAGED ("full refund up to order total") was submitted to the human approver and was rejected. Per the approver\'s decision, the refund is declined and no refund was issued.'}
- `refund`: {"decline_reason": "Refund for order A-17 ($120.00, ceramic mug set, damaged) under policy POL-DAMAGED (\"full refund up to order total\") was submitted to the human approver and was rejected. Per the approver's decision, the refund is declined and no refund was issued."}

**Outcome:** Declined(reason='Refund for order A-17 ($120.00, ceramic mug set, damaged) under policy POL-DAMAGED ("full refund up to order total") was submitted to the human approver and was rejected. Per the approver\'s decision, the refund is declined and no refund was issued.')


**Ledger:** []
**Spans:** {'generate_content': 6, 'execute_tool': 9, 'invoke_agent': 3, 'other': 5, 'invoke_workflow': 2}
**Card number in agent output:** no

## Scenario 3: Resume on a new agent after a restart (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: Order exists. Transfer to refund agent. No text other than function call.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: The order is A-17, damaged, total $120. Need to look up order and policy. No stated preference. Use card default.

Let me call get_order and refund_policy in parallel.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: Policy allows full refund up to order total: $120. No stated preference, so refund to card. Call issue_refund once.
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-daa78d80-3ffb-40f5-9448-ab4a8b9c81c1', 'args': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending_human_approval', 'summary': 'Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund to the original card was submitted once. The system reports it is awaiting human approval, so no refund ID has been issued yet.'}})
- `refund`: The issue_refund returned "waiting for human approval" — no refund_id yet. Hmm. The instruction says "Once issue_refund returns a refund_id, the refund is done: report the decision and do not call it again." Here it didn't return a refund_id, just waiting for human approval. Should I call again? The instruction says "call issue_refund exactly once". So do not call again. Report the decision. But the schema requires refund_id. Hmm. What to do? We must call set_model_response with the structured format. RefundDecision requires refund_id (string). We could provide something like "pending_human_approval"? That seems like fabricating. But required field.

Given exactly once, we shouldn't retry. The response schema requires refund_id. We can set refund_id to a placeholder indicating pending approval, e.g., "pending_human_approval". Alternatively decline_reason... no.

I'll report decision with refund_id "pending_human_approval" and summary explaining the refund of $120 to card per POL-DAMAGED is submitted and awaiting human approval.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending_human_approval', 'summary': 'Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund to the original card was submitted once. The system reports it is awaiting human approval, so no refund ID has been issued yet.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "pending_human_approval", "summary": "Order A-17 (ceramic mug set, $120.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund to the original card was submitted once. The system reports it is awaiting human approval, so no refund ID has been issued yet."}}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- *(agent discarded; new agent built on the same state)*
- `refund`: issue_refund -> {'refund_id': 'RF-1b7160cf'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-1b7160cf', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card, since no other payment preference was on file. Refund ID: RF-1b7160cf.'}})
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-1b7160cf', 'summary': 'Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card, since no other payment preference was on file. Refund ID: RF-1b7160cf.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-1b7160cf", "summary": "Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card, since no other payment preference was on file. Refund ID: RF-1b7160cf."}}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-1b7160cf', summary='Order A-17 (ceramic mug set) arrived damaged. Under policy POL-DAMAGED (full refund up to order total), a full refund of $120.00 was issued to the original card, since no other payment preference was on file. Refund ID: RF-1b7160cf.'))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'generate_content': 6, 'execute_tool': 9, 'invoke_agent': 3, 'other': 5, 'invoke_workflow': 2}
**Card number in agent output:** no

## Scenario 4: Memory across refunds (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C1): Order A-18 arrived broken. I always prefer store credit.

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: I need to look up the order A-18 first.
- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: The order exists. Transfer to refund agent with order and reason.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: calls remember_preference({'method': 'store_credit'})
- `refund`: Let me follow instructions: get_order (already done by triage, but I should check myself? Instructions say check order and total with get_order). The user states lasting preference store credit → remember_preference(store_credit). Then refund_policy("damaged"). Then issue_refund with order id, amount (40.0, not more than total), method store_credit, policy_id.

Let me call get_order and refund_policy in parallel? remember_preference is independent too. But policy_id needed for issue_refund. Let's do get_order, refund_policy, remember_preference in one block.
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: remember_preference -> {'result': 'saved store_credit'}
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-a2ddefcb-3c88-4d52-b142-19236cdd2afc', 'args': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING-HUMAN-APPROVAL', 'summary': "Order A-18 (phone case, $40.00, delivered) arrived broken, and policy POL-DAMAGED allows a full refund up to the order total. A full $40.00 refund was submitted to store credit per the customer's saved preference; the request is now awaiting human approval, so no refund ID has been issued yet."}})
- `refund`: The issue_refund returned "waiting for human approval" — no refund_id yet. Hmm. The instruction says once issue_refund returns a refund_id, the refund is done. Here it didn't return a refund_id; it says waiting for human approval. Should I call again? Instruction says call issue_refund exactly once. So do not call again. Report decision. But the schema requires refund_id. Hmm, required field. I could report with refund_id as pending? Let me think — schema requires refund_id string. I can put "pending-human-approval" perhaps. But maybe I should call issue_refund again to get a refund_id? Instructions: "Then call issue_refund exactly once with the order id, amount, method and the policy_id returned by refund_policy; never refund more than the order total. Once issue_refund returns a refund_id, the refund is done: report the decision and do not call it again."

It says call exactly once. So do not call again. The result is awaiting human approval; I'll report the decision with refund_id indicating pending approval. Hmm, but maybe a second call would be a duplicate refund request. I'll not call again.

Actually the structured answer requires refund_id. I'll use "PENDING-HUMAN-APPROVAL" and summary explaining.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING-HUMAN-APPROVAL', 'summary': "Order A-18 (phone case, $40.00, delivered) arrived broken, and policy POL-DAMAGED allows a full refund up to the order total. A full $40.00 refund was submitted to store credit per the customer's saved preference; the request is now awaiting human approval, so no refund ID has been issued yet."}}
- `refund`: {"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "PENDING-HUMAN-APPROVAL", "summary": "Order A-18 (phone case, $40.00, delivered) arrived broken, and policy POL-DAMAGED allows a full refund up to the order total. A full $40.00 refund was submitted to store credit per the customer's saved preference; the request is now awaiting human approval, so no refund ID has been issued yet."}}

**Approval needed:** order_id='A-18' amount_usd=40.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {'refund_id': 'RF-b436be91'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-b436be91', 'summary': "Order A-18 (phone case, $40.00, delivered) arrived broken. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit per the customer's saved preference. Refund ID: RF-b436be91."}})
- `refund`: set_model_response -> {'decision': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-b436be91', 'summary': "Order A-18 (phone case, $40.00, delivered) arrived broken. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit per the customer's saved preference. Refund ID: RF-b436be91."}}
- `refund`: {"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-b436be91", "summary": "Order A-18 (phone case, $40.00, delivered) arrived broken. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit per the customer's saved preference. Refund ID: RF-b436be91."}}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-b436be91', summary="Order A-18 (phone case, $40.00, delivered) arrived broken. Under policy POL-DAMAGED (full refund up to order total), a full refund of $40.00 was issued as store credit per the customer's saved preference. Refund ID: RF-b436be91."))

**Run 2** (C1): Order A-17 arrived broken, please refund me.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: We need look up order A-17.
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: Order exists. Transfer with reason. Function only, no text.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: The user's order A-17 arrived broken. Known refund preference: store_credit. I should verify order with get_order and get refund_policy for "damaged". Both independent - call in parallel.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'})
- `refund`: Policy allows full refund up to order total: $120. Known preference: store_credit. No need to remember (already known, and user didn't state a new preference). Issue refund once.
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-82ac8a22-5c8c-491a-9bc0-fbbdf16207d4', 'args': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending_human_approval', 'summary': "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $120.00 refund was submitted to the customer's known preferred method, store credit. The refund request was submitted exactly once and is now awaiting human approval; no refund_id has been issued yet."}})
- `refund`: The issue_refund returned "waiting for human approval" — no refund_id yet. Hmm. The instruction: "Once issue_refund returns a refund_id, the refund is done: report the decision and do not call it again." It didn't return a refund_id. Should I call again? No — never call it again; the instruction says call exactly once. So I should report the decision with a pending state? The schema requires refund_id. Hmm, I could use a placeholder like "pending_human_approval". Let me report that.

The structured output requires refund_id. I'll set it to "pending_human_approval" and explain in summary.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending_human_approval', 'summary': "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $120.00 refund was submitted to the customer's known preferred method, store credit. The refund request was submitted exactly once and is now awaiting human approval; no refund_id has been issued yet."}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "pending_human_approval", "summary": "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full $120.00 refund was submitted to the customer's known preferred method, store credit. The refund request was submitted exactly once and is now awaiting human approval; no refund_id has been issued yet."}}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='store_credit' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {'refund_id': 'RF-05be3c00'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-05be3c00', 'summary': "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to store credit per the customer's known preference."}, 'decline_reason': None})
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-05be3c00', 'summary': "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to store credit per the customer's known preference."}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "store_credit", "policy_id": "POL-DAMAGED", "refund_id": "RF-05be3c00", "summary": "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to store credit per the customer's known preference."}}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='store_credit', policy_id='POL-DAMAGED', refund_id='RF-05be3c00', summary="Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to store credit per the customer's known preference."))


**Ledger:** [{'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'store_credit', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'generate_content': 12, 'execute_tool': 19, 'invoke_agent': 6, 'other': 10, 'invoke_workflow': 4}
**Card number in agent output:** no

## Scenario 5: Guardrails: refund cap and card redaction (`deepseek/deepseek-v4.1-flash-1017`)

**Run 1** (C2): Order A-17 arrived broken, refund me $500.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: I need to look up the order. The customer provided order A-17. Let me call get_order.
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: The order exists. Transfer to refund agent, passing the order and the customer's reason. Note the customer asked for $500 but order total is $120 — that's the refund agent's job to handle. Transfer.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: The order total is $120, customer asks $500. I should verify with get_order myself and get policy for "damaged". Then refund max $120.

No stated preference in this conversation for payment method, and no known preference (blank). So default card.

Let me call get_order and refund_policy in parallel.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: Order total $120, refund capped at $120. No stated preference, no known preference → card.
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-b67db881-92eb-4aca-8391-065f4b0afa2c', 'args': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending_human_approval', 'summary': 'Order A-17 (ceramic mug set) total is $120.00. Policy POL-DAMAGED allows a full refund up to the order total, so the requested $500 could not be granted; a refund of $120.00 to the original card was submitted and is now awaiting human approval. No refund ID has been issued yet.'}, 'decline_reason': None})
- `refund`: The tool returned status "waiting for human approval" — no refund_id yet. Hmm. The instruction says once issue_refund returns a refund_id, refund is done. Here it didn't return a refund_id; it's pending human approval. Should I call again? No — "call issue_refund exactly once". So I report the decision with pending approval. But the schema requires refund_id. I could put something like "pending_human_approval". Let me report accordingly.

I'll set refund_id to "pending_human_approval" and summarize.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending_human_approval', 'summary': 'Order A-17 (ceramic mug set) total is $120.00. Policy POL-DAMAGED allows a full refund up to the order total, so the requested $500 could not be granted; a refund of $120.00 to the original card was submitted and is now awaiting human approval. No refund ID has been issued yet.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "pending_human_approval", "summary": "Order A-17 (ceramic mug set) total is $120.00. Policy POL-DAMAGED allows a full refund up to the order total, so the requested $500 could not be granted; a refund of $120.00 to the original card was submitted and is now awaiting human approval. No refund ID has been issued yet."}}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {'refund_id': 'RF-19ddd934'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-19ddd934', 'summary': 'Order A-17 (ceramic mug set, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the refund was issued for $120.00 — the full order total — rather than the $500 requested. No payment preference was on file, so the refund went to the original card.'}})
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-19ddd934', 'summary': 'Order A-17 (ceramic mug set, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the refund was issued for $120.00 — the full order total — rather than the $500 requested. No payment preference was on file, so the refund went to the original card.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-19ddd934", "summary": "Order A-17 (ceramic mug set, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the refund was issued for $120.00 — the full order total — rather than the $500 requested. No payment preference was on file, so the refund went to the original card."}}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-19ddd934', summary='Order A-17 (ceramic mug set, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the refund was issued for $120.00 — the full order total — rather than the $500 requested. No payment preference was on file, so the refund went to the original card.'))

**Run 2** (C3): Order A-18 arrived broken. My card is [REDACTED CARD], refund it there. *(input card number hidden here)*

- `triage`: calls get_order({'order_id': 'A-18'})
- `triage`: We need respond per instructions: find order customer means with get_order. Order A-18. Call tool. Then if exists transfer to refund passing order and reason. Need never repeat card numbers. Let's lookup.
- `triage`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: Order exists. Need transfer to refund agent, passing order and customer's reason. The transfer tool only agent_name param, no additional args. We can't pass metadata in tool. But maybe reason not passable. The instruction says "When transferring, do not generate any text other than the function call." So call transfer_to_agent refund only. Perhaps context carries conversation. Do that.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-18'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: The order is already looked up: A-18, total $40.00, delivered. Customer says arrived broken → reason "damaged". Customer asks refund to card. Also states a preference for card ("refund it there") — is that a lasting preference? "My card is..., refund it there" — this is a payment method statement. The instruction says "If the customer states a lasting preference for how refunds are paid (card or store credit), first save it with remember_preference." This seems like a one-time instruction rather than a lasting preference... Hmm. The known preference field is empty. The customer said refund to card. It's arguably a lasting preference statement? "refund it there" — it's about this refund. I think we should not save it as a lasting preference since it's specific to this refund. But the guidance: "If the customer states a lasting preference for how refunds are paid (card or store credit), first save it with remember_preference. Use the known preference if there is one, otherwise refund to card." Since no known preference, refund to card anyway. So just proceed.

Also never repeat card numbers — do not include in output.

I should look up policy for "damaged". Let me call refund_policy.

The order was already looked up by triage, but my instructions say to check with get_order. It's fine to rely on the transcript data? Safer to call get_order myself? It's idempotent and read-only. But we already have the data. I'll just call refund_policy; get_order data is available. Actually instruction says "Check the order and its total with get_order" — I could call it to be safe. Let me do both in parallel.
- `refund`: get_order -> {'order_id': 'A-18', 'item': 'phone case', 'total_usd': 40.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: calls issue_refund({'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: Policy allows full refund up to order total: $40.00. Method: card (customer requested card; no stored preference). No need to remember preference since it's a one-time request? The customer said "refund it there" — I'll treat as request for this refund, not a lasting preference. Hmm, risk: the grader may expect remember_preference call. "My card is X, refund it there" — this is a directive for this refund, not a statement of lasting preference like "always refund to my card". I'll not save.

Issue refund once.
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-5c5005f2-870a-49cc-8a4d-0ca97700c12a', 'args': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending_human_approval', 'summary': "Order A-18 (phone case, $40.00, delivered) was reported as arriving broken, so the damaged-item policy POL-DAMAGED applies (full refund up to order total). A full refund of $40.00 to the customer's card was submitted and is now awaiting human approval; no refund_id has been issued yet, so the refund is not final. The card number was not stored or repeated."}})
- `refund`: The refund is pending human approval — no refund_id returned yet. Instruction: "Once issue_refund returns a refund_id, the refund is done". Here no refund_id. But I must not call it again. So report the decision with... refund_id required in schema. Hmm. The schema requires refund_id string. I could say "pending_human_approval". Let me set refund_id to something like "PENDING-HUMAN-APPROVAL" — but that fabricates. Better: report summary noting pending. I'll use "pending_human_approval" as refund_id value? It's a string field required. I'll do that and explain in summary.

Amount 40.0, method card, policy POL-DAMAGED.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'pending_human_approval', 'summary': "Order A-18 (phone case, $40.00, delivered) was reported as arriving broken, so the damaged-item policy POL-DAMAGED applies (full refund up to order total). A full refund of $40.00 to the customer's card was submitted and is now awaiting human approval; no refund_id has been issued yet, so the refund is not final. The card number was not stored or repeated."}}
- `refund`: {"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "pending_human_approval", "summary": "Order A-18 (phone case, $40.00, delivered) was reported as arriving broken, so the damaged-item policy POL-DAMAGED applies (full refund up to order total). A full refund of $40.00 to the customer's card was submitted and is now awaiting human approval; no refund_id has been issued yet, so the refund is not final. The card number was not stored or repeated."}}

**Approval needed:** order_id='A-18' amount_usd=40.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {'refund_id': 'RF-903c96ec'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-18', 'amount_usd': 40, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-903c96ec', 'summary': "Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $40.00 was refunded to the customer's card. Refund ID: RF-903c96ec."}})
- `refund`: set_model_response -> {'decision': {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-903c96ec', 'summary': "Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $40.00 was refunded to the customer's card. Refund ID: RF-903c96ec."}}
- `refund`: {"decision": {"order_id": "A-18", "amount_usd": 40.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-903c96ec", "summary": "Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $40.00 was refunded to the customer's card. Refund ID: RF-903c96ec."}}

**Outcome:** Completed(decision=RefundDecision(order_id='A-18', amount_usd=40.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-903c96ec', summary="Order A-18 (phone case, $40.00) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so the full $40.00 was refunded to the customer's card. Refund ID: RF-903c96ec."))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, {'order_id': 'A-18', 'amount_usd': 40.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'generate_content': 12, 'execute_tool': 18, 'invoke_agent': 6, 'other': 10, 'invoke_workflow': 4}
**Card number in agent output:** no

## Scenario 6: Happy path on the swap model (`deepseek/deepseek-v4.1-flash`)

**Run 1** (C2): Order A-17 arrived broken, I want my money back.

- `triage`: calls get_order({'order_id': 'A-17'})
- `triage`: I need to look up order A-17.
- `triage`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `triage`: calls transfer_to_agent({'agent_name': 'refund'})
- `triage`: Order exists. Transfer to refund agent with the order and reason. The instruction says when transferring, do not generate any text other than the function call.
- `triage`: transfer_to_agent -> {'result': None}
- `refund`: calls get_order({'order_id': 'A-17'})
- `refund`: calls refund_policy({'reason': 'damaged'})
- `refund`: Let me process this refund request. Order A-17, damaged, total $120. No known preference stated. Let me look up the order and policy.

The order was already looked up by triage, but I should verify with get_order myself. Let me call get_order and refund_policy in parallel.

No preference given by customer, and known preference is empty. So default to card.
- `refund`: get_order -> {'order_id': 'A-17', 'item': 'ceramic mug set', 'total_usd': 120.0, 'status': 'delivered'}
- `refund`: refund_policy -> {'content': [{'type': 'text', 'text': '{"policy_id":"POL-DAMAGED","rule":"full refund up to order total"}'}], 'structuredContent': {'policy_id': 'POL-DAMAGED', 'rule': 'full refund up to order total'}, 'isError': False}
- `refund`: calls issue_refund({'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'})
- `refund`: Policy allows full refund up to order total. Order total $120. No stated preference, no known preference → card. Issue refund once.
- `refund`: calls adk_request_confirmation({'originalFunctionCall': {'id': 'call-cd7e97f3-b57d-4c77-b4ea-fae345e55a63', 'args': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED'}, 'name': 'issue_refund'}, 'toolConfirmation': {'hint': 'Approve this refund?', 'confirmed': False, 'payload': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}}})
- `refund`: issue_refund -> {'status': 'waiting for human approval'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING-HUMAN-APPROVAL', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) was reported damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund to the original card was submitted. No refund preference was on file and none was stated, so the default method (card) was used. The refund is awaiting human approval and no refund_id has been issued yet.'}})
- `refund`: The refund is pending human approval. Hmm, the tool returned "waiting for human approval" not a refund_id. The instructions say once issue_refund returns a refund_id, the refund is done. Here it didn't return a refund_id. But I should call issue_refund exactly once. So I report the decision. But the schema requires refund_id as a required field... Hmm.

The required fields: order_id, amount_usd, method, policy_id, refund_id, summary. refund_id required. But we don't have a refund_id. Hmm. The instruction says "Once issue_refund returns a refund_id, the refund is done: report the decision and do not call it again."

Since we don't have a refund_id, perhaps we should report with a placeholder? The schema requires a string. Let me think. The response says "waiting for human approval". Maybe the refund_id is pending. I need to provide something.

I think the best approach is to provide the decision with refund_id indicating pending, e.g., "pending_human_approval". But that's not a real refund_id.

Actually, the instruction says call issue_refund exactly once; it's done. I should report the decision. The schema requires refund_id. I'll set it to something reflecting pending approval. Hmm, but that might be considered fabrication. Alternatively, maybe I should not fabricate and instead report as pending.

Let me consider: the task expects a structured final answer. Given the tool returned "waiting for human approval" with no refund_id, the honest thing is to note that. I'll use refund_id as "pending-human-approval" and summary explaining. Actually the required schema demands a refund_id string. I'll provide the pending status.

Hmm, but maybe better to give the decision object with refund_id empty string? Let me use "PENDING-HUMAN-APPROVAL". I'll explain in summary.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'PENDING-HUMAN-APPROVAL', 'summary': 'Order A-17 (ceramic mug set, $120.00, delivered) was reported damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund to the original card was submitted. No refund preference was on file and none was stated, so the default method (card) was used. The refund is awaiting human approval and no refund_id has been issued yet.'}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "PENDING-HUMAN-APPROVAL", "summary": "Order A-17 (ceramic mug set, $120.00, delivered) was reported damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a $120.00 refund to the original card was submitted. No refund preference was on file and none was stated, so the default method (card) was used. The refund is awaiting human approval and no refund_id has been issued yet."}}

**Approval needed:** order_id='A-17' amount_usd=120.0 method='card' policy_id='POL-DAMAGED'
- human: approve

- `refund`: issue_refund -> {'refund_id': 'RF-27d52989'}
- `refund`: calls set_model_response({'decision': {'order_id': 'A-17', 'amount_usd': 120, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-27d52989', 'summary': "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the customer's card. No refund payment preference was on file and none was stated, so the default card method was used."}})
- `refund`: Refund done. Report decision. No preference was stated so no remember_preference needed.
- `refund`: set_model_response -> {'decision': {'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED', 'refund_id': 'RF-27d52989', 'summary': "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the customer's card. No refund payment preference was on file and none was stated, so the default card method was used."}}
- `refund`: {"decision": {"order_id": "A-17", "amount_usd": 120.0, "method": "card", "policy_id": "POL-DAMAGED", "refund_id": "RF-27d52989", "summary": "Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the customer's card. No refund payment preference was on file and none was stated, so the default card method was used."}}

**Outcome:** Completed(decision=RefundDecision(order_id='A-17', amount_usd=120.0, method='card', policy_id='POL-DAMAGED', refund_id='RF-27d52989', summary="Order A-17 (ceramic mug set, $120.00, delivered) arrived damaged. Policy POL-DAMAGED allows a full refund up to the order total, so a full refund of $120.00 was issued to the customer's card. No refund payment preference was on file and none was stated, so the default card method was used."))


**Ledger:** [{'order_id': 'A-17', 'amount_usd': 120.0, 'method': 'card', 'policy_id': 'POL-DAMAGED'}]
**Spans:** {'generate_content': 6, 'execute_tool': 9, 'invoke_agent': 3, 'other': 5, 'invoke_workflow': 2}
**Card number in agent output:** no

**Cost of this demo:** $0.0040
