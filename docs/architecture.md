# Architecture

```mermaid
flowchart TD
    issue[Issue text and repo] --> orchestrator[LangGraph orchestrator]
    orchestrator --> explorer[Explorer]
    explorer --> reproducer[Reproducer]
    reproducer --> confirm[Confirm the new test fails]
    confirm -->|passes too soon| reproducer
    confirm -->|fails for the right reason| fixer[Fixer]
    fixer --> verifier[Verifier]
    verifier -->|fail, attempts left| fixer
    verifier -->|second failure| explorer
    verifier -->|pass| writer[PR writer]
    explorer --> tools[Tool layer]
    reproducer --> tools
    fixer --> tools
    tools --> sandbox[Docker pytest, network off]
    writer --> artifacts[Branch, diff, PR.md]
```

The model never imports the target project. It calls tools. The verifier
throws away the working copy, applies the submitted diff to a fresh copy,
and believes the sandbox result.

See `docs/PROJECT_SPEC.md` for the full design this repository implements.
