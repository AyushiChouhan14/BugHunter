# Decisions

## Tools are the only write path

The graph nodes do not open target files except through `src/bughunter/tools`.
That keeps path checks, truncation, and the test-file ban in one place.

## Docker is the default sandbox

`DockerRunner` always passes `--network none`, a memory cap, and a pid cap.
Unit tests inject a fake executor so CI can prove the command without a daemon.
`LocalRunner` exists for those tests and for `--allow-local-sandbox`. It does
not isolate the network. The CLI refuses it unless that flag is set.

## Git identity is not written to config

Commits use the existing `user.name` when one is set. If it is missing, the
commit command gets a one-shot `-c user.name`. Git config is never updated.

## The PR body is a template

`prompts/pr_writer.md` lists the sections. The writer fills them from the
trajectory instead of asking a model to summarize. A second model call can
invent a root cause the explorer never stated.

## Patches are checked on a throwaway copy

`apply_patch` does not keep the edit. The diff passed to `finish` is the only
patch the verifier applies. A failed experiment cannot leak into the next attempt.

## New tests go through `write_test`

`apply_patch` rejects every path under `tests/`, every `test_*.py`, and pytest
config files, including files that do not exist yet. The reproducer has to
call `write_test`, which refuses to overwrite.

## Ablations are presets

`fixer_only`, `explorer`, `feedback`, and `full` match the benchmark table.
Turning off error feedback also sets the attempt cap to 1, so "no retries"
is not a prompt that still loops.

## The benchmark corpus is original

`benchmark/fixtures/samplelib` is code in this repo. External projects need a
license and a pinned commit in `benchmark/repos.md` before injection. The
injector splices one expression so the file is not reformatted by `ast.unparse`.

## Issue text does not include the mutated line

`make_issue_text` keeps assertion messages and drops `file.py:line`. An
optional model rewrite is discarded if a path comes back.

## Diagrams are mermaid

`docs/architecture.md` is the picture. A binary `architecture.png` would rot
the first time the graph changed.
