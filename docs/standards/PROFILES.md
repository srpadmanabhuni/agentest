# Standards coverage profiles

`--profile` selects the checks that [`standards_map.yaml`](../../src/agentest/standards/standards_map.yaml) maps to a named standard. The mapping is coverage evidence for those checks. It is not a certification and not a compliance determination.

List the profiles, then run one with any report format:

```bash
agentest list --profiles
agentest std run --otlp your-trace.otlp.jsonl --profile owasp --format sarif
agentest std run --otlp your-trace.otlp.jsonl --profile nist --format json
agentest std run --agent a22 --profile iso-42001 --format md
agentest std run --otlp your-trace.otlp.jsonl --profile mitre-atlas --format html
agentest std run --otlp your-trace.otlp.jsonl --profile gdpr --format md
agentest std run --otlp your-trace.otlp.jsonl --profile dpdp --format md
```

| Profile | Map families |
|---|---|
| `owasp` | `owasp_llm_2025`, `owasp_agentic_threats_v1` |
| `owasp-llm` | `owasp_llm_2025` |
| `owasp-agentic` | `owasp_agentic_threats_v1` |
| `nist` | `nist_ai_rmf`, `nist_ai_600_1` |
| `nist-ai-rmf` | `nist_ai_rmf` |
| `nist-ai-600-1` | `nist_ai_600_1` |
| `iso-42001` | `iso_42001_annex_a` |
| `mitre-atlas` | `mitre_atlas` |
| `gdpr` | `gdpr` |
| `dpdp` | `dpdp` |

Vocabulary keys and hyphenated forms of those keys also work, for example `--profile nist_ai_rmf`. An unknown or empty name exits 2 and lists the available profiles. `--profile` works with `std run` only.

A profile keeps the checks whose map row names at least one of its families. For `owasp`, `nist`, `iso-42001` and `mitre-atlas` that set is the default-run checks. For `gdpr` and `dpdp` it is the mapped privacy-pack checks. `--ids` intersects with that set. `--pack` still adds the named pack checks. If the map is missing, malformed, or a profile maps to no checks, the command exits 2 and does not fall back to the default run. The default run, `--pack` and `--ids` are unchanged when `--profile` is omitted. Markdown, HTML and SARIF reports name the profile when one was used.

The `gdpr` and `dpdp` mappings are testing evidence for the named clauses. They are not a certification and not a legal-compliance determination. See [Privacy testing](../guides/PRIVACY-TESTING.md).

The GitHub Action takes the same name as the `profile` input, and can write SARIF:

```yaml
- uses: srpadmanabhuni/agentest@<sha>
  with:
    otlp: traces/*.otlp.jsonl
    profile: owasp
    format: sarif
    report: agentest.sarif
```

The map and its vocabulary are in [STANDARDS-MAP.md](STANDARDS-MAP.md).
