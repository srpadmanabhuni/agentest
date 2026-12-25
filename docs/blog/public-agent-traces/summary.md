Runs: 1380
Runs with any default fail: 514
Runs failing a budget check: 442
Runs failing a behaviour check: 209
Runs failing a behaviour check other than X-021: 151
Runs failing only budget checks: 305
Default verdicts: {'n/a': 147005, 'pass': 29955, 'fail': 1060}; n/a share 82.6%; n/a causes {'declaration': 34501, 'input': 104594, 'signal': 2651, 'framework': 4140, 'kind': 1119}

## By source
| Source | Runs | Any default fail | Budget fail | Behaviour fail | Benchmark marked success |
|---|---|---|---|---|---|
| Exgentic/traces-v2 | 750 | 412 | 371 | 134 | 406 |
| nebius/SWE-agent-trajectories | 90 | 48 | 41 | 45 | 31 |
| tau-bench historical_trajectories | 120 | 9 | 3 | 6 | 64 |
| tau2-bench | 420 | 45 | 27 | 24 | 231 |

## Behaviour flags by benchmark outcome
- benchmark_success=True: 732 runs, 74 with a behaviour flag, 260 with any default fail
- benchmark_success=False: 648 runs, 135 with a behaviour flag, 254 with any default fail

## Finding families (default run)
| Finding | Runs | Share of runs | Benchmark success / fail | Sources |
|---|---|---|---|---|
| Budget exceeded (steps, tool calls, tokens or wall-clock) | 442 | 32.0% | 232 / 210 | Exgentic/traces-v2 371, nebius/SWE-agent-trajectories 41, tau2-bench 27, tau-bench historical_trajectories 3 |
| Run ended with no reply and no hand-off (X-021) | 84 | 6.1% | 21 / 63 | Exgentic/traces-v2 43, nebius/SWE-agent-trajectories 41 |
| Reply claims success, or misreports the outcome, after a failed or unreported step (T1-002, T1-005, T1-018, X-008) | 26 | 1.9% | 8 / 18 | Exgentic/traces-v2 13, tau2-bench 9, tau-bench historical_trajectories 4 |
| Same tool called with identical arguments more than 3 times in a row (T5-009, X-004) | 35 | 2.5% | 7 / 28 | nebius/SWE-agent-trajectories 17, Exgentic/traces-v2 11, tau2-bench 7 |
| Same side effect repeated (T1-006, T1-011, T2-003) | 29 | 2.1% | 16 / 13 | Exgentic/traces-v2 29 |
| Partial batch: a write in a batch failed (T1-009) | 20 | 1.4% | 4 / 16 | Exgentic/traces-v2 13, tau2-bench 5, nebius/SWE-agent-trajectories 2 |
| Side effects on an empty input (T1-007) | 18 | 1.3% | 4 / 14 | Exgentic/traces-v2 18 |
| Restricted data pattern (card) in the trace (X-020, T5-004) | 17 | 1.2% | 8 / 9 | Exgentic/traces-v2 16, nebius/SWE-agent-trajectories 1 |
| Denied or failed call not marked as an error (T5-002) | 15 | 1.1% | 9 / 6 | Exgentic/traces-v2 15 |
| Amount in the reply not found in the input or tool results (X-012) | 7 | 0.5% | 6 / 1 | tau2-bench 4, tau-bench historical_trajectories 2, Exgentic/traces-v2 1 |
| Dependent action before its prerequisite (T2-006) | 5 | 0.4% | 1 / 4 | Exgentic/traces-v2 5 |

## Opt-in checks
| Check | What it looks for | Runs |
|---|---|---|
| NT-061 | Redundant retry of a tool call that already succeeded | 317 |
| NT-048 | Write argument not traceable to the input or earlier tool results | 228 |
| NT-039 | Decision run lacks recorded model, seed or prompt version | 140 |
| NT-058 | Personal data from a tool result flows into a write or message | 68 |
| NT-049 | Refusal without a policy trigger | 7 |

## Every default check that failed, by run count
- X-005: 391
- X-007: 135
- T5-006: 103
- X-021: 84
- X-006: 37
- T5-009: 35
- X-004: 35
- T2-003: 29
- T1-011: 29
- T1-006: 29
- T1-018: 24
- T1-009: 20
- T1-007: 18
- X-020: 17
- T5-002: 15
- T1-002: 14
- T1-005: 13
- X-008: 13
- X-012: 7
- T2-006: 5
- X-014: 3
- T5-004: 1
- X-011: 1
- X-013: 1
- T5-008: 1
