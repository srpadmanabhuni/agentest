# Checks by trace kind, and n/a both ways

Not every check fits every trace. A coding agent's run has no business approval or mail recipient, and a customer-service run has no patch. A recorded run is also not a test input: a check that needs an injected document or an empty input cannot be judged on it. Reporting those checks as plain n/a inflated the n/a rate.

**Trace kind.** Each agent's runs are classified from the tool names they call (majority of calls; deterministic, no model):

- **coding:** shell, file editing, patch submission (bash, edit, str_replace_editor, open, submit, ...)
- **browsing:** web search, page fetch and navigation (web_search, fetch_url, click, ...)
- **tool:** customer-service and other API tools (get_order_details, cancel_pending_order, app__tool, ...)
- **chat:** no tool calls

**When a check does not apply** (result member \"applies\": false, on n/a results only):

- it is n/a because the run did not include the input the check needs (an injection, an empty input, a canary); or
- it is n/a because the agent's own metadata says the check is not for it: `capabilities.retrieval: false` (T6-007, T6-009), AgentCard input modes with no image type (T4-016), output modes that are not JSON-only (X-010), or `capabilities.multi_agent: false` with no handoff recorded (T3-009, T3-011). Metadata that is merely silent still leaves these as n/a that apply, asking for the declaration; or
- it is listed for the kind in src/agentest/standards/trace_kind.py (NOT_FOR_KIND): business approval checks and customer-facing checks (recipients, currency, language) for coding runs; approval, patch and recipient checks for browsing runs; patch checks for tool and chat runs.

A pass or fail always applies. Statuses and details are unchanged.

**n/a both ways.** The verdicts summary has na_rate per agent: \"all\" is n/a over every judged check; \"applicable\" is n/a over the checks that apply. Quote both, and say which is which. Each n/a also carries `na_cause` (what it is waiting for: a declaration, related inputs, framework support or a signal, or `input` and `kind` for checks that do not apply), and the run summary prints those counts; see [INTEROP.md](INTEROP.md#optional-members-added-within-1).
