# Failure analysis

Counts below are empty until a benchmark run. Do not invent them.

```bash
python benchmark/run_benchmark.py --config all --runs 2 --sandbox docker
python benchmark/analyze_failures.py benchmark/results/results.json
```

Paste the printed table here after that run. Run each config at least twice;
the model is not deterministic.

| Tag | Meaning |
| --- | --- |
| success | Hidden tests passed, the visible suite passed, existing tests were unchanged |
| wrong_file | A patch was produced and it does not touch the mutated file |
| patch_did_not_apply | No diff, an unsafe diff, or `git apply` failed |
| tests_regress | The visible suite failed, or an existing test file changed |
| hidden_test_fails | The visible suite passed and the held-out test did not |
| budget_exceeded | Step, token, wall-clock, or pytest timeout |
| repro_failed | The new test never failed on the unpatched code |
| llm_error | The provider call raised |

`wrong_file` is usually the localization miss. `patch_did_not_apply` is
usually a small model emitting a bad diff. `hidden_test_fails` is a patch
that satisfied the tests the agent could see and missed the held-out one.
