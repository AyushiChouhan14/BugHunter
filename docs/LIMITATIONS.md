# Limitations

- Python and pytest only. Other languages and runners are out of scope.
- Injected bugs are easier than real bugs. SWE-bench is the public reference;
  this benchmark is a small controlled proxy. Do not quote a fix rate until
  you have run `benchmark/run_benchmark.py` and filled the table from that CSV.
- Small and mid-size repos only. There is no code index beyond grep and AST
  symbol search.
- Free-tier models are rate limited and often emit diffs that do not apply.
  The verifier rejects those and counts the attempt.
- Bugs with no tests, or with flaky tests, are not handled. The success
  signal is pytest.
- The local sandbox is not a sandbox. Network and memory limits exist only
  on the Docker path.
- A malicious issue or a malicious file can still ask the model to edit the
  wrong code. The damage is limited to files the patch tool accepts, inside
  the repo, and the verifier runs the suite afterward. There is no shell tool
  and the container has no network. That does not make prompt injection
  harmless; it makes the blast radius the diff.
- `pyproject.toml` and `pytest.ini` cannot be patched, so a bug that lives
  only in project config will not be fixed.
- Opening a GitHub PR uses the token in a one-shot push URL. It is not
  written to git config, but it is visible to process listing on the machine.
- Hidden tests are one extracted function. A mutation that fails collection
  for the whole module is discarded, so the benchmark under-represents
  syntax-breaking edits.
