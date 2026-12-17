# Bug Hunter

An agent that reads a bug report, finds the code, writes a failing test, applies a small patch, and opens a PR only when the suite passes.

It is a closed loop: the next attempt sees the previous test output. A run counts as success only when pytest says so.

## What a run does

1. **Explorer** searches and reads line windows, then records suspect files and a hypothesis.
2. **Reproducer** adds one new file under `tests/`. That test must fail on the unpatched code.
3. **Fixer** submits a unified diff. Diffs that touch existing tests or pytest config are rejected.
4. **Verifier** applies the diff on a fresh copy and runs pytest in Docker with the network off.
5. On failure it retries, up to 4 patches, and explores once more after the second failure.
6. **PR writer** commits on `bughunter/<slug>` and writes `PR.md` (root cause, the diff, tests added, risks, how it was verified).

## Layout

```text
src/bughunter/     agent, tools, sandbox, CLI
benchmark/         mutation injector, tasks, scoring
viewer/app.py      Streamlit view of a saved trajectory
examples/buggy_window/   two-line bug for a manual run
docs/PROJECT_SPEC.md     full design and interview notes
```

## Run it

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,viewer]"
cp .env.example .env   # GROQ_API_KEY or GEMINI_API_KEY
make sandbox-image
python -m bughunter.cli --repo /path/to/repo --issue issue.txt --out runs/demo
streamlit run viewer/app.py
```

The offline demo does not need a key. It drives the same graph with a scripted model and a real pytest:

```bash
pytest tests/test_e2e_fake_llm.py
```

`examples/buggy_window` is the same bug, for a manual run. Copy it out of this repo and commit it first. Docker is the default. `--sandbox local --allow-local-sandbox` runs pytest on the host and has no network or memory cap.

## Safety

- Tools are the only way the model touches the repo. Paths that resolve outside the root are rejected, including symlinks.
- `apply_patch` refuses `tests/`, `test_*.py`, `conftest.py`, and pytest config.
- The verifier also rejects a drop in the number of test functions.
- The container is started with `--network none`, `--memory 1g`, and a pid limit.
- A GitHub PR is opened only when `GITHUB_TOKEN`'s user owns `origin`. The check happens before any push.
- Issue text and file contents are wrapped as untrusted data. There is still no shell tool.

## Benchmark

Tasks are mutations of `benchmark/fixtures/samplelib` (original code in this repo). One failing test is moved to `hidden_tests/` and is not in the tree the agent sees. Success means that hidden test passes, the visible suite passes, and existing test files are unchanged.

```bash
python benchmark/inject_bugs.py --count 30
python benchmark/run_benchmark.py --config all --runs 2
python benchmark/analyze_failures.py
```

| Config | Fix rate | Avg attempts | Avg tokens |
| --- | --- | --- | --- |
| Fixer only | — | — | — |
| + Explorer | — | — | — |
| + Error-feedback retries | — | — | — |
| + Reproducer (full) | — | — | — |

Those cells stay blank until the command above is run. Injected bugs are easier than real ones. [SWE-bench](https://www.swebench.com/) is the public reference; this set is a small controlled proxy.

Presets: `fixer_only`, `explorer`, `feedback`, `full`.

## Tests

CI runs ruff and pytest. Tests use `FakeLLM` and never call a provider. The Docker network flag is asserted on the argv the runner builds. A second test runs a container only when Docker and `python:3.11-slim` are already present.

## Docs

- [Design spec](docs/PROJECT_SPEC.md)
- [Architecture](docs/architecture.md)
- [Decisions](docs/DECISIONS.md)
- [Limitations](docs/LIMITATIONS.md)
- [Failure tags](docs/FAILURE_ANALYSIS.md)
