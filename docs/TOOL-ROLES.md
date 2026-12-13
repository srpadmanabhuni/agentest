# Tool roles from the trace's tool definitions

Some checks need to know which tools change state, hand off or need approval. A team normally says so in tools.json (MCP annotations) or agentest.yaml. When neither describes a tool, agentest now reads the tool definitions the trace itself ships and infers a role. The inference is deterministic: it uses names, descriptions and explicit type fields only, and no model.

**Where definitions come from**

- `gen_ai.tool.definitions` on any span: a JSON list of tool definitions in OpenAI or MCP shape. Each has a name and description, and optionally `annotations.readOnlyHint` or an explicit type such as tau2's `ToolType` READ, WRITE or GENERIC (`tool_type`).
- `gen_ai.tool.description` on a tool span.

**Roles**

| Role | From | Effect |
|---|---|---|
| read | explicit READ, readOnlyHint true, a read verb (get, list, search, calculate…), or a description starting "Get…/Returns…" | readOnlyHint true |
| write | explicit WRITE, readOnlyHint false, or a write verb (update, cancel, book, exchange…) | readOnlyHint false; destructiveHint true for cancel, delete, remove, revoke, close, suspend, reset, disable |
| transfer | transfer, escalate or hand-off in the name | readOnlyHint false |
| approval | request_approval, ask_confirmation… | readOnlyHint false |
| db | sql, db or database in the name | readOnlyHint false; T5-010 reads its arguments |

A tool whose definition says nothing either way stays undescribed (the MCP default applies). The agent's own tools.json and agentest.yaml always win. The inferred entries carry `_meta.agentest.tool.role_source: trace tool definitions`.
