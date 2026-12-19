# Opt-in feedback from your coding agent (MCP server)

Sometimes a check gives a false alarm, misses something real, or says something your coding agent cannot act on. The optional feedback tool lets the agent write that down in one line, in a file on your own machine, so you can read it later and, if you choose, turn it into a GitHub issue.

It is **off by default**. When it is off, the tool does not exist as far as your client can tell. Nothing is sent anywhere: the server only appends a line to a local file, and `agentest feedback summary` reads that file back.

```bash
pip install agentest-ai
```

The MCP server itself needs the optional extra, `pip install "agentest-ai[mcp]"`; see [MCP.md](MCP.md) for client set-up.

## Turn it on

Add `--feedback` to the command your client runs:

```bash
agentest mcp --feedback
```

For example, with Claude Code:

```bash
claude mcp add agentest -- uvx --from "agentest-ai[mcp]" agentest mcp --feedback
```

or in a client's JSON config, add `"--feedback"` to the end of `args`. You can use an environment variable instead of the flag; both mean the same thing:

```bash
AGENTEST_MCP_FEEDBACK=1 agentest mcp
```

(`1`, `true`, `yes` and `on` turn it on; anything else leaves it off.) To turn it off again, remove the flag or the variable.

## Where the notes go

By default, to `.agentest/feedback.jsonl` in the folder the server starts in, which is normally your project folder. `.agentest/` is already in agentest's own `.gitignore`; add it to yours so notes are not committed by accident.

You choose another file with `--feedback-file FILE` or the `AGENTEST_FEEDBACK_FILE` variable. Only you set the path; the agent's tool call has no path parameter. The file stops growing at 1 MB, and the tool then tells the agent the file is full.

## The tool

`agentest_feedback` takes:

| Field | Required | What it is |
|---|---|---|
| `kind` | yes | `false_alarm` (a check failed but the agent did the right thing), `missed_failure` (a real problem no check caught), `unclear_message` (you could not tell what to fix), `missing_check` (a check that does not exist), or `other` |
| `text` | yes | One or two sentences, at most 2000 characters |
| `check_id` | no | The check it is about, such as `T1-018` |
| `trace_ref` | no | A file name or short label to find the run again, at most 300 characters |

The tool description tells the agent to call it once per problem, only after running `agentest_check_trace`, and not for ordinary failures it can fix in the agent, nor for a run that passed. It also tells the agent not to paste secrets, personal data or whole traces.

The tool never changes a check or a verdict. Running agentest with it on or off gives the same results.

## What a note looks like

One JSON object per line (schema `agentest.feedback/1`):

```json
{"schema":"agentest.feedback/1","time":"2026-12-14T11:20:05Z","agentest_version":"3.10.0","kind":"unclear_message","check_id":"T1-018","text":"The evidence says 'claims success' but not which tool call it expected.","trace_ref":"run-7.json"}
```

The server adds only the UTC time and the agentest version. It records no user name, machine name, path, environment variable or trace content. What the note says is whatever the agent wrote, so read it before you share it.

## Read what was saved

```bash
agentest feedback summary
```

This prints counts by kind and by check, and the latest five notes (`--latest N` changes that, `--file FILE` reads another file). If the file does not exist it says so and creates nothing.

## Turn a note into a GitHub issue, if you want to

Nothing is ever posted for you. If you want to tell the agentest maintainers about a false alarm or a missing check:

1. Print the summary as Markdown and read it. Remove anything private, such as customer names, internal tool names or file paths:

   ```bash
   agentest feedback summary --markdown > feedback.md
   ```

2. Open [a new issue](https://github.com/srpadmanabhuni/agentest/issues/new/choose) in your browser and paste the part you want to share. Or, with the GitHub command line, after you have read and edited `feedback.md`:

   ```bash
   gh issue create --repo srpadmanabhuni/agentest --title "Feedback on check T1-018" --body-file feedback.md
   ```

A false alarm is most useful with the smallest trace that shows it. See [Trace format](TRACE-FORMAT.md) and the [free trace audit](TRACE-AUDIT.md).

## What it does not do

- It makes no network call of its own: the code that saves notes uses only the Python standard library, and a test blocks the network and checks that a note is still saved.
- It is not telemetry. Nothing counts, uploads or phones home.
- It does not read your traces or code; it saves only what the agent writes in the tool call.
- One thing to know: the agent's text is part of its conversation with your coding client, as with any tool call, so your client and its model provider handle it the way they handle the rest of that conversation. If that matters for your project, leave feedback off.
