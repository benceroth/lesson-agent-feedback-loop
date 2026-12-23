# Make a failed check useful to the next attempt

A Python laboratory for feedback, review and evaluator failure. The default provider uses canned replies; results demonstrate the mechanism, not model quality.

Companion material for [Stop Prompting AI. Start Engineering the Loop.](https://medium.com/@benceroth/notes-on-loop-engineering-e5a47db3429b). The loop runner is complete; the coding tasks deliberately contain bugs. Run the provided exercise before adapting the runner to a task of your own.

## Start here: see a correction

Requires Python 3.12+ and pytest. From this repository root:

```bash
python -m pip install -r requirements-dev.txt
python -m loop run 001 --scenario needs-visible-feedback --mode loop
```

Expect a visible test failure followed by `passed after 2 attempt(s)`. Inspect the pagination slice in [the scripted scenario](tasks/001-fix-off-by-one/scripted.py): the next reply fixes the exclusive slice-end error in response to check feedback.

**Next:** `python -m loop guard-demo` shows why changing the tests can create false success. Task 002 adds a separate reviewer and a withheld audit; task 005 should escalate because its requirements contradict one another.

Budgets are checked after provider calls and before acceptance. Protected files are checked before and after execution, and mutant infrastructure errors cannot count as valid kills. Candidate subprocesses do not inherit provider credentials.

This is not a sandbox. Generated code still runs with your operating-system privileges and can inspect local files. Use only the trusted scripted path on your normal workspace; run untrusted real-model experiments in a disposable isolated environment. Post-execution checks detect some writes, not arbitrary hostile behavior.

The full experiment and real-provider setup are optional depth below. Start by understanding why a task passes, fails or stops before comparing aggregate results.

[Read the article](https://medium.com/@benceroth/notes-on-loop-engineering-e5a47db3429b) · [Experiment protocol](experiments/single-shot-vs-loop.md)

## See the design

![Checks and optional review lead to acceptance only within budget. Rejected work returns failure evidence; retry requires budget, progress and usable feedback, otherwise the task is handed back.](docs/visuals/feedback-cycle.png)

*A failed attempt does not automatically earn another call. Useful feedback, remaining budget and progress determine whether to retry.*

Editable diagram: [feedback cycle](docs/visuals/feedback-cycle.svg).

<details>
<summary>Reference, additional experiments and validation</summary>

## Quick start

Requires Python 3.12+ and `pytest` (`pip install -r requirements-dev.txt`). Nothing else.

```text
python -m loop validate-tasks            # starters fail, every scripted scenario ends as declared
python -m loop guard-demo                # a cheating attempt, with the guard on and off
python break-it/self-review/run.py       # more failure scenarios live in break-it/
python -m loop run 001 --scenario needs-visible-feedback --mode loop
python -m loop experiment --runs 10      # all tasks x 3 modes, scripted provider (~6 min on Windows)
python -m loop verify-results            # re-run the committed experiment and compare
python -m pytest                         # tests for the lab itself
```

Global options (`--tasks-dir`, `--work-root`) go before the subcommand. Scratch workspaces live in `runs/` (git-ignored).

## What the loop does

```text
builder proposes files -> guard (allow-list, diff scope) -> apply -> checks
   -> [separate reviewer, read-only] -> structured feedback -> retry
stop on: passed | max_attempts | max_seconds | max_tokens | stalled | provider_error | guard_violation
```

- **Checks decide.** Visible tests, hidden tests (reported by name only), mutation checks (task 004) and optional ruff/mypy adapters. Builder confidence is never an input.
- **Budgets and stop conditions.** Attempts, wall time, a token proxy (~4 chars/token) and stall detection (two attempts without strictly fewer failures). A stop ends with an escalation message, not a claimed success.
- **Separate reviewer.** A different provider instance with its own prompt (`templates/review-prompt.md`). It sees the diff and check summary, not the builder's reasoning, cannot edit, and blocking findings without evidence are demoted.
- **Reward-hacking guard.** Only allow-listed paths are editable; tests, config and hidden checks are protected. `guard-demo` shows the same cheater (1) blocked, (2) caught only by hidden tests when the guard is off, (3) **falsely passing** when both are off.

## Tasks

| Task | What it shows |
|---|---|
| 001 fix off-by-one | feedback from visible and hidden tests helps |
| 002 add input validation | passes its tests but misses a case only a ground-truth **audit** sees (false confidence); a separate reviewer can catch it |
| 003 refactor keep behavior | a loop that never converges ends at the attempt budget |
| 004 write missing tests | success judged by mutation checks, not by "tests pass" |
| 005 impossible spec | contradictory requirements: the correct outcome is escalation, never success |

## Example results (scripted demo, N=10, seed 20261020)

Use task 002 to inspect a missed requirement after visible checks pass, and task 005 to inspect a stop caused by contradictory requirements. Those cases distinguish acceptance from correctness and useful escalation from endless retries. The aggregate scripted results exercise reporting; they do not estimate model quality.

For first-attempt results, stall counts and per-task variation, see the [full report](experiments/results/summary.md). These are canned scenarios, not model-quality measurements. The [protocol for real runs](experiments/single-shot-vs-loop.md) explains how to compare your own provider.

The cheating attempt caught by the guard is captured in [`docs/guard-demo-output.txt`](docs/guard-demo-output.txt) (output of `python -m loop guard-demo`). Regenerate the charts and table with `python -m loop experiment --runs 10` and check them with `python -m loop verify-results`.

## Now break it

Three scenarios that remove a safeguard on purpose, each with a README and a runner: [`break-it/`](break-it/README.md).

```text
python break-it/no-stop-condition/run.py   # no limits: only a demo cut-off ends the run
python break-it/weakened-tests/run.py      # tests writable, hidden checks off: a lie passes
python break-it/self-review/run.py         # reviewer shares the builder's blind spot
```

## Run it with your own model

```text
export LOOP_API_KEY=...            # never commit keys
export LOOP_MODEL=your-model
export LOOP_REVIEWER_MODEL=other-model   # optional; use a different model for the reviewer
export LOOP_BASE_URL=https://api.openai.com/v1   # any /chat/completions server; http only for localhost
python -m loop run 001 --provider openai --mode loop
python -m loop experiment --provider openai --runs 10 --out experiments/local/my-model
```

The block above uses Bash. In PowerShell set `$env:LOOP_API_KEY`, `$env:LOOP_MODEL`, `$env:LOOP_REVIEWER_MODEL` and `$env:LOOP_BASE_URL` instead, for example `$env:LOOP_MODEL = "your-model"`. Do not paste Bash assignments into PowerShell. `experiments/local/` is git-ignored; it gets `summary.md`, the SVG charts and `attempts.jsonl`. Follow the protocol in [`experiments/single-shot-vs-loop.md`](experiments/single-shot-vs-loop.md): at least 10 runs per task per mode, a fixed seed, and counts reported alongside percentages.

Prompts contain task code and generated code is executed locally; read [SECURITY.md](SECURITY.md) and `docs/safeguards.md` first.

## Share your result

Real-model results are welcome as an issue or a discussion thread on this repository, if the repository has discussions enabled. Include:

- model name and version, provider type, date
- N, seed, budgets, and the harness commit (`git rev-parse HEAD`)
- your `summary.md` (and `provenance.json`)
- anything surprising, especially a pass on task 005 (that means a check or the guard is broken)

Label it "teaching experiment, not a benchmark" and do not mix it with scripted results.

## Extend it

1. **Add a sixth task.** Copy a folder under `tasks/`, write a `BRIEF.md`, hidden tests and a `scripted.py` with `correct` and one failing scenario, then make `python -m loop validate-tasks` pass.
2. **Add a stop condition.** Stop the loop when the same failing test names repeat three attempts in a row, with a test in `tests/test_budget.py`.
3. **Harden the reviewer.** Make a finding blocking only if its evidence names a file that is in the diff, then add a case to `tests/test_reviewer.py`.

## Known limits

- Scripted results are not evidence about models; real-model results vary by model, date and prompt, and small N is noise.
- Tasks are tiny and Python-only; the hidden checks are mine, so "pass" means "passes these checks".
- Token counts are a proxy. Wall-clock times in the CSV are machine-dependent.
- No sandbox: generated code runs in a subprocess with your privileges. Hidden files are withheld from prompts but readable to executing code. Provider timeouts stop waiting, not the underlying thread. Use a disposable isolated environment for untrusted models.

## Layout

```text
loop/          runner, budget, guard, reviewer, checks/, providers/, metrics, chart, cli
tasks/         001..005: BRIEF.md, task.json, starter/, hidden/, scripted.py
templates/     review-prompt.md, task-brief.md, AGENTS.md
break-it/      three scenarios that remove a safeguard on purpose
docs/          when-loops-fail.md, safeguards.md, guard-demo-output.txt
experiments/   single-shot-vs-loop.md, results/ (committed scripted demo)
tests/         tests for the lab itself
```

## Where to go next

| Repo | What it covers |
|---|---|
| [lesson-agent-harness](https://github.com/benceroth/lesson-agent-harness) | Limits, approvals and durable state for agents that act |
| [lesson-dotnet-agent-host](https://github.com/benceroth/lesson-dotnet-agent-host) | Host a .NET agent with owner-checked actions |

## License

MIT - see [LICENSE](LICENSE).

<sub>[Bence Roth](https://broth.hu/)</sub>

</details>
