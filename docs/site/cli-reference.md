# CLI reference

The commands below come from `agentest --help` and the help of each command. The full reference, including config files and output schemas, is [API and CLI reference](../developers/REFERENCE.md).

```bash
pip install agentest-ai
```

## `agentest --help`

```text
usage: agentest [-h] [--version]
                {list,run,report,version,init,import,std,scan,demo,mcp,feedback} ...

pytest for AI Agents: deterministic tests over OpenTelemetry GenAI traces

positional arguments:
  {list,run,report,version,init,import,std,scan,demo,mcp,feedback}
    list                List catalogue tests, optionally filtered by class
                        (T1..T7 or X), severity or eval group
    run                 Probe an agent (mock or http endpoint), judge its
                        traces, save results
    report              Render saved results from 'agentest run' as markdown
                        or JSON
    version             Print the agentest version
    init                Write agentest.yaml, the agent declaration file, from
                        a real trace; lists every field it could not infer
    import              Convert a trace export from Langfuse, LangSmith, Arize
                        Phoenix or OpenTelemetry into OTLP/JSON that 'agentest
                        std run --otlp' judges
    std                 Standards-based checks: OTel GenAI traces + A2A
                        AgentCard + MCP tool annotations
    scan                Judge your own trace files, print the result and write
                        a 'tested with agentest' badge for your README
                        (offline)
    demo                Run a bundled sample trace and print a short
                        pass/fail/n/a summary (offline, no files needed)
    mcp                 Run agentest as an MCP server on stdio, so coding
                        agents can check traces offline (needs: pip install
                        "agentest-ai[mcp]")
    feedback            Read the local feedback notes saved by 'agentest mcp
                        --feedback' (offline)

options:
  -h, --help            show this help message and exit
  --version             Print the agentest version and exit

quickstart:
  pip install agentest-ai
  agentest demo
  # offline, no trace file of your own; prints pass/fail/n/a counts and a few findings
  # write an HTML report with: agentest demo --html
  agentest demo refill
  # a refill assistant's recorded run fails T1-018 (exit 1); agentest demo refill --fixed passes (exit 0)
  agentest std run --agent a22 --ids T1-018 --format md
  # expected: T1-018 | fail | case2#0: claims success
  # with no --agent and no --otlp, std run judges every bundled agent
  agentest std diff old.json new.json
  # transitions between two saved `agentest std run --json` files, grouped by task and check
  # --fail-on-new-fail exits 1 when a check newly fails
```

## `agentest demo --help`

```text
usage: agentest demo [-h] [--fixed] [--agent AGENT] [--html [PATH]]
                     [--no-color]
                     [{refill}]

positional arguments:
  {refill}       Optional bundled example to judge instead of the default
                 sample: 'refill' is a refill assistant whose recorded run
                 fails T1-018 (exit 1); add --fixed for the corrected build,
                 which passes (exit 0)

options:
  -h, --help     show this help message and exit
  --fixed        With an example: judge the corrected build instead of the
                 buggy one
  --agent AGENT  Bundled sample agent to judge (default: overreach)
  --html [PATH]  Also write an HTML report (default path: agentest-demo-
                 report.html)
  --no-color     Disable ANSI colours
```

## `agentest std --help`

```text
usage: agentest std [-h] [--hub-catalogue] [--agent AGENT] [--ids IDS]
                    [--pack PACK] [--profile PROFILE] [--agents AGENTS]
                    [--mode {strict,examples}]
                    [--json JSON] [--out OUT] [--strict] [--max-na N]
                    [--fail-on-new-fail]
                    [--format {json,junit,sarif,md,html,csv}] [--run-id ID]
                    [--badge-out FILE] [--card-out FILE]
                    [--otlp OTLP [OTLP ...]] [--from SOURCE [FILE ...]]
                    [--declaration DECLARATION] [--card CARD] [--tools TOOLS]
                    [--config CONFIG] [--rules-dir RULES_DIR]
                    [--emit-otlp EMIT_OTLP] [--shields-out SHIELDS_OUT]
                    [--dialect DIALECT] [--map MAP] [--service SERVICE]
                    [--trace-format] [--host HOST] [--port PORT]
                    [--max-requests MAX_REQUESTS]
                    {validate,run,regress,export,gen,catalog,import,serve,diff,postconditions}
                    [inputs ...]

positional arguments:
  {validate,run,regress,export,gen,catalog,import,serve,diff,postconditions}
                        diff: compare two saved `agentest std run --json`
                        files (OLD.json NEW.json)
  inputs                import: native log files (.json / .jsonl); diff:
                        OLD.json NEW.json

options:
  -h, --help            show this help message and exit
  --hub-catalogue       Read the catalogue from the published dataset (pinned
                        revision, sha256-checked, fetched once and cached;
                        falls back to the vendored copy). Default: vendored
                        copy, no network
  --agent AGENT         Limit to one agent directory id
  --ids IDS             run: limit the report to test IDs or classes T1-T7, X
                        (comma-separated, e.g. T5,T6-002); also accepts NT
                        (opt-in New tests, plus T1-020 and T1-021) and the
                        five opt-in responsible-AI additions (agentest list
                        --opt-in)
  --pack PACK           run: only the checks of these packs (comma-separated;
                        see 'agentest list --packs', e.g. ma,pv or rai); packs
                        are opt-in and never in the default run
  --profile PROFILE     run: only the checks mapped to this standards coverage
                        profile (see 'agentest list --profiles', e.g. owasp,
                        nist, iso-42001, gdpr, dpdp)
  --agents AGENTS       Directory of agent directories (default: agents/)
  --mode {strict,examples}
                        strict: only standard OTel/A2A/MCP fields; examples:
                        also AgentCard skill examples
  --json JSON           run/regress/diff/postconditions: write JSON here. For
                        run this is the internal verdict map {agent: {id:
                        {status, detail}}}, not the interchange document; use
                        --format json for agentest.verdicts/1
  --out OUT             run: report file; export/serve: output directory;
                        import: output .otlp.jsonl
  --strict              run: exit 1 on any fail; postconditions: exit 1 on any
                        unmet end state
  --max-na N            run: exit 1 when more than N checks that apply to the
                        run are n/a (not proven), so thin coverage does not
                        look green; n/a checks marked applies: false (wrong
                        trace kind or a test input the run did not include)
                        are not counted
  --fail-on-new-fail    diff: exit 1 when a check newly fails (its status
                        becomes fail)
  --format {json,junit,sarif,md,html,csv}
                        run/catalog: report format (json = the
                        agentest.verdicts/1 interchange document,
                        verdicts.schema.json; see docs/INTEROP.md)
  --run-id ID           run --format json: add a run block (run_id,
                        started_at, finished_at). 'auto' makes a new ULID;
                        pass the same ID to two runs to join their documents.
                        Off by default, so output stays byte-stable
  --badge-out FILE      run: also write a self-contained 'tested with
                        agentest' SVG badge from the verdicts
  --card-out FILE       run: also write an SVG result card with counts and up
                        to three failure details
  --otlp OTLP [OTLP ...]
                        run: judge plain OTLP trace files (OTLP/JSON
                        .json/.jsonl, OTLP/protobuf .pb)
  --from SOURCE [FILE ...]
                        run/validate: the trace files given as arguments are
                        exports from this source; they are converted in memory
                        first (same as 'agentest import' then --otlp)
  --declaration DECLARATION
                        with --otlp: agent declaration file (default:
                        agentest.yaml beside the first trace, if present; see
                        'agentest init')
  --card CARD           with --otlp: optional A2A AgentCard JSON
  --tools TOOLS         with --otlp / import: optional MCP tools/list JSON
  --config CONFIG       YAML/JSON config: disable IDs, thresholds, rules_dir,
                        scenarios
  --rules-dir RULES_DIR
                        import extra @rule plugins from this directory
  --emit-otlp EMIT_OTLP
                        run: also write the verdicts as OTLP/JSON
                        (gen_ai.evaluation.result events)
  --shields-out SHIELDS_OUT
                        run: also write a shields.io endpoint badge JSON
                        (counts only)
  --dialect DIALECT     import: native log dialect (steps, events,
                        openai_agents, adk, langgraph_msgs, autogen,
                        smolagents, n8n, file:my.py)
  --map MAP             import: mapping file (JSON): dialect, framework,
                        observations, labels
  --service SERVICE     import: service / agent name written to the traces
  --trace-format        import: also write the run-level trace format 1.0.0
                        attributes to the resource
  --host HOST           serve: bind address
  --port PORT           serve: port (OTLP/HTTP default 4318)
  --max-requests MAX_REQUESTS
                        serve: stop after N export requests (0 = run until
                        interrupted)
```

## `agentest scan --help`

```text
usage: agentest scan [-h] [--hub-catalogue] [--from SOURCE] [--badge-out FILE]
                     [--card CARD] [--tools TOOLS] [--declaration DECLARATION]
                     [--ids IDS] [--pack PACK] [--profile PROFILE]
                     [--config CONFIG] [--max-na N]
                     [--strict]
                     trace [trace ...]

positional arguments:
  trace                 Trace file(s): OTLP/JSON .json/.jsonl or OTLP/protobuf
                        .pb (or exports from --from)

options:
  -h, --help            show this help message and exit
  --hub-catalogue       Read the catalogue from the published dataset (pinned
                        revision, sha256-checked, fetched once and cached;
                        falls back to the vendored copy). Default: vendored
                        copy, no network
  --from SOURCE         the files are exports from this source (langfuse,
                        langsmith, phoenix, otel); they are converted in
                        memory first
  --badge-out FILE      where to write the SVG badge (default: agentest-
                        badge.svg)
  --card CARD           optional A2A AgentCard JSON
  --tools TOOLS         optional MCP tools/list JSON
  --declaration DECLARATION
                        agent declaration file (default: agentest.yaml beside
                        the first trace, if present)
  --ids IDS             limit the run to test IDs or classes (comma-separated,
                        e.g. T5,T6-002)
  --pack PACK           only the checks of these packs (comma-separated; see
                        'agentest list --packs')
  --profile PROFILE     only the checks mapped to this standards coverage
                        profile (see 'agentest list --profiles')
  --config CONFIG       YAML/JSON config: disable IDs, thresholds, rules_dir,
                        scenarios
  --max-na N            exit 1 when more than N checks that apply to the run
                        are n/a
  --strict              exit 1 on any fail (the badge is written either way)
```

## `agentest import --help`

```text
usage: agentest import [-h] [-o OUT] [--service SERVICE]
                       {langfuse,langsmith,phoenix,otel} file [file ...]

positional arguments:
  {langfuse,langsmith,phoenix,otel}
                        Where the export came from
  file                  Export file(s): JSON or JSON lines (OTLP/protobuf .pb
                        for otel)

options:
  -h, --help            show this help message and exit
  -o, --out OUT         Where to write the OTLP/JSON file (default: <first
                        file name>.otlp.json in the current directory)
  --service SERVICE     Agent / service name written to the traces (default:
                        the trace or root run name)
```

## `agentest mcp --help`

```text
usage: agentest mcp [-h] [--feedback] [--feedback-file FILE]

options:
  -h, --help            show this help message and exit
  --feedback            opt in: add a tool that saves short notes about
                        confusing or missing checks to a local file (nothing
                        is sent anywhere; also AGENTEST_MCP_FEEDBACK=1)
  --feedback-file FILE  with --feedback: where notes are saved (default:
                        .agentest/feedback.jsonl in the current folder; also
                        AGENTEST_FEEDBACK_FILE)
```

## `agentest list --help`

```text
usage: agentest list [-h] [--hub-catalogue] [--class CLASS_ID]
                     [--severity SEVERITY] [--group GROUP] [--json] [--packs]
                     [--pack PACK] [--profiles] [--profile PROFILE] [--opt-in]
                     [--new-tests]

options:
  -h, --help           show this help message and exit
  --hub-catalogue      Read the catalogue from the published dataset (pinned
                       revision, sha256-checked, fetched once and cached;
                       falls back to the vendored copy). Default: vendored
                       copy, no network
  --class CLASS_ID     Class ID: T1..T7 or X (repo extensions)
  --severity SEVERITY  Comma-separated severities, e.g. critical,high
                       (default: all)
  --group GROUP        Comma-separated eval groups, e.g. security,privacy
                       (default: all)
  --json               Emit JSON
  --packs              List test packs (name and test count) instead of tests
  --pack PACK          Only the tests in this pack (see --packs)
  --profiles           List standards coverage profiles from
                       standards_map.yaml
  --profile PROFILE    Only the tests mapped to this coverage profile (see
                       --profiles)
  --opt-in             List the five opt-in responsible-AI additions
  --new-tests          List the opt-in New tests and, when present, T1-020 and
                       T1-021
```

## Environment variables

`AGENTEST_NO_STAR_HINT=1` turns off the one-time GitHub star hint that the command line prints on stderr after your first fully passing run. The hint is also skipped in CI, when output is not a terminal, and for machine-readable formats.
