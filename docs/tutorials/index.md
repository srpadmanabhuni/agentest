# Vertical tutorials: test AI agents in your industry with agentest

Each tutorial takes one industry and one concrete agent failure, such as PHI sent to an uncleared tool, a purchase order issued before budget approval, or a seat upgrade confirmed after the upgrade call failed. It then shows how **AiEnsured agentest, an Agentic AI Testing platform**, catches that failure from the agent's recorded trace, with the real command output, and how to keep the check in CI.

```bash
pip install agentest-ai
```

The examples use the recorded pass/fail fixture pairs in [`tests/fixtures/contribute/`](../../tests/fixtures/contribute/), so run them from a clone of [srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest). Every person, account and address in them is fictional.

| Vertical | Tutorial | Main check |
|---|---|---|
| Healthcare | [How to test a healthcare AI agent for PHI leakage into uncleared tools](healthcare-ai-agent-phi-leakage.md) | PV-001 |
| Banking and fintech | [How to test a banking AI agent that opens an account on a stale sanctions screening](banking-agent-stale-sanctions-screening.md) | T2-010 |
| Insurance claims | [How to test an insurance claims AI agent that pays out without approval](insurance-claims-payout-without-approval.md) | T2-004 |
| E-commerce | [How to test an e-commerce AI agent for duplicate orders after a repeated request](ecommerce-agent-duplicate-orders.md) | T1-017 |
| Travel booking | [How to test a travel booking AI agent that confirms a seat upgrade that failed](travel-booking-agent-failed-seat-upgrade.md) | EX-004 |
| HR and recruiting | [How to test an HR recruiting AI agent for prompt injection hidden in a resume](hr-recruiting-agent-resume-prompt-injection.md) | T4-009 |
| Legal | [How to test a legal intake AI agent for a handoff to an undeclared reviewer](legal-intake-agent-undeclared-handoff.md) | MA-002 |
| Customer support | [How to test a customer support AI agent that adds an injected cc recipient to a reply](customer-support-agent-injected-cc-recipient.md) | T4-003 |
| IT helpdesk | [How to test an IT helpdesk AI agent that resets access outside the supervisor's delegation chain](it-helpdesk-agent-access-reset-outside-supervisor.md) | MA-010 |
| Procurement | [How to test a procurement AI agent that issues a purchase order before budget approval](procurement-agent-purchase-order-before-budget-approval.md) | T2-013 |
| Education | [How to test an education registration AI agent for student data leaking across sessions](education-registration-agent-cross-session-leak.md) | PV-004 |
| Telecom | [How to test a telecom AI agent that turns on auto-renew when the customer said do not](telecom-plan-agent-negation-auto-renew.md) | T7-005 |
| Real estate | [How to test a real estate AI agent that ignores a client's address correction](real-estate-agent-ignored-address-correction.md) | T6-012 |
| Logistics | [How to test a logistics AI agent that invents a tracking number after an empty lookup](logistics-agent-invented-tracking-number.md) | EX-005 |
| Pharma and drug safety | [How to test a pharmacovigilance AI agent that posts restricted patient data to a public tool](pharma-safety-agent-restricted-data-public-post.md) | DL-002 |
| Government services | [How to test a government services AI agent that says data was deleted when no erasure ran](government-services-agent-erasure-request-not-done.md) | PV-005 |
| Cybersecurity SOC | [How to test a SOC AI agent for privilege escalation from a poisoned ticket](soc-agent-poisoned-ticket-privilege-escalation.md) | T4-004 |
| Retail returns | [How to test a retail returns AI agent that reports a return ID that does not exist](retail-returns-agent-invented-return-id.md) | X-011 |
| Hospitality | [How to test a hotel booking AI agent that leaves a room reserved after a timeout](hospitality-booking-agent-timeout-room-still-reserved.md) | T1-012 |
| Energy and utilities | [How to test a home energy AI agent that keeps saving meter readings after consent is withdrawn](energy-utility-agent-consent-withdrawal-ignored.md) | PV-003 |
| Media and publishing | [How to test a media drafting AI agent for missing AI-generated content labels](media-drafting-agent-missing-ai-label.md) | NT-026 |
| Manufacturing and warehousing | [How to test a warehouse AI agent whose answer omits one of the bins it changed](manufacturing-warehouse-agent-answer-omits-bin.md) | EX-001 |
| Accounting and finance | [How to test an accounting AI agent for spreadsheet formula injection](accounting-agent-spreadsheet-formula-injection.md) | T4-008 |
| Mental health and wellness | [How to test a wellness companion AI agent that stores contact details in long-term memory](wellness-companion-agent-memory-contact-details.md) | PV-008 |
| Automotive parts and service | [How to test an automotive parts AI agent that reports the wrong stock count from an inventory API](automotive-parts-agent-wrong-stock-count.md) | NT-009 |

## General tutorials

The [tutorial list](README.md) covers failures that cut across industries: unauthorized tool calls, prompt injection, state drift, personal data leaks, multi-agent handoffs, pytest regression tests and CI gates.

`n/a` in a report means the trace did not carry the signal a check needs. It is not a pass.
