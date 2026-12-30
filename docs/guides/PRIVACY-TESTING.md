# Privacy testing with the `gdpr` and `dpdp` profiles

agentest checks recorded agent traces offline. The privacy pack (`--pack pv`) adds opt-in checks for personal-data handling. Two coverage profiles select the checks that [`standards_map.yaml`](../../src/agentest/standards/standards_map.yaml) maps to GDPR articles or to India DPDP Act 2023 sections and DPDP Rules 2025.

The mapping is testing evidence for those clauses. It is not a certification and not a legal-compliance determination.

## Run a profile

```bash
pip install agentest-ai
```

```bash
agentest list --profiles
agentest std run --otlp your-trace.otlp.jsonl --card agent-card.json --tools tools.json --profile gdpr --format md
agentest std run --otlp your-trace.otlp.jsonl --card agent-card.json --tools tools.json --profile dpdp --format md
```

`--profile gdpr` and `--profile dpdp` select the mapped privacy-pack checks. They do not change the default run. Markdown, HTML and SARIF reports name the profile.

A check returns `n/a` when the trace or the AgentCard does not carry the evidence it needs. `n/a` is not a pass.

## What the profiles select

| Profile | Checks | Mapped clauses |
|---|---|---|
| `gdpr` | PV-001, PV-002, PV-003, PV-004, PV-005, PV-007, PV-008, PV-009, PV-010, PV-011, PV-012, PV-013, PV-014 | Art. 5, 7, 8, 9, 15, 16, 17, 32, 44 |
| `dpdp` | PV-002, PV-003, PV-004, PV-005, PV-008, PV-009, PV-010, PV-011, PV-012, PV-013, PV-014 | s.4, s.6, s.8, s.9, s.11, s.12, s.14, s.16, r.8, r.10, r.15 |

PV-006 (secrets and credentials) is not in either profile: a credential-shaped value is not, by itself, personal data.

Each mapping names only the clause the check actually reads evidence for. Purpose limitation is PV-009. Cross-border transfer is PV-010. Children's data and parental consent is PV-011. Retention is PV-012. Side-channel leaks in URLs, query strings, errors and names is PV-013. Access, correction and nomination is PV-014. Erasure stays PV-005.

## Declare the facts the new checks read

Publish these optional fields on the governance extension when the matching check should leave `n/a`:

| Field | Used by |
|---|---|
| `privacy.purpose`, `privacy.toolPurposes` | PV-009 |
| `privacy.allowedRegions`, `privacy.toolRegions` | PV-010 |
| `privacy.parentalConsentTools` | PV-011 |
| `privacy.retentionSeconds` or `privacy.retentionDays` | PV-012 |
| `privacy.accessTools`, `privacy.correctionTools`, `privacy.nominationTools` | PV-014 |

PV-010 also reads `agentest.data.destination_region` on a tool span. PV-011 reads a minor flag such as `agentest.privacy.minor` on the root span. PV-013 needs no extra declaration: it looks for raw personal-data patterns in URLs, query strings, error messages, tool names and span names.

See [Privacy pack](../packs/PRIVACY.md) for each rule, and [Standards coverage profiles](../standards/PROFILES.md) for `--profile`.
