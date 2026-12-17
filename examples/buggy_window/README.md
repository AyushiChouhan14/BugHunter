# buggy_window

A two-line bug for a manual Bug Hunter run. Copy this directory somewhere
outside the Bug Hunter repo, `git init` and commit it, then:

```bash
python -m bughunter.cli --repo /path/to/copy --issue /path/to/copy/issue.md \
  --sandbox local --allow-local-sandbox
```

Docker is the default sandbox (`make sandbox-image` first). The local flag
runs pytest on your machine and is only for this toy.
