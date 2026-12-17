from pathlib import Path

from bughunter.agents.explorer import ExplorerFinish
from bughunter.agents.loop import run_agent_loop
from bughunter.config import Settings
from bughunter.llm import FakeLLM, LLMResponse, parse_loose_tool_calls
from bughunter.run_context import RunContext
from bughunter.sandbox.local_runner import LocalRunner
from bughunter.state import initial_state


def test_json_in_text_becomes_a_tool_call():
    text = 'note\n{"tool": "grep", "args": {"pattern": "clamp", "path": "."}}\n'
    calls = parse_loose_tool_calls(text)
    assert len(calls) == 1
    assert calls[0].name == "grep"
    assert calls[0].arguments["pattern"] == "clamp"


def test_loop_stops_on_token_budget(tmp_path: Path):
    repo = tmp_path / "repo"
    work = tmp_path / "work"
    repo.mkdir()
    work.mkdir()
    settings = Settings(max_tokens=5)
    state = initial_state("bug", str(repo), settings)
    ctx = RunContext(
        origin=repo,
        work=work,
        settings=settings,
        llm=FakeLLM([LLMResponse(content="hello", prompt_tokens=10, completion_tokens=1)]),
        runner=LocalRunner(),
        out_dir=tmp_path / "out",
    )
    update = run_agent_loop(
        system_prompt="system",
        user_message="go",
        state=state,
        ctx=ctx,
        allowed=["list_dir"],
        max_tool_calls=4,
        finish_model=ExplorerFinish,
        phase="exploring",
    )
    assert update["failure_tag"] == "budget_exceeded"
    assert update["status"] == "failed"


def test_presets_match_the_ablation_table():
    fixer = Settings.preset("fixer_only")
    assert not fixer.use_explorer
    assert not fixer.use_reproducer
    assert fixer.max_patch_attempts == 1
    full = Settings.preset("full")
    assert full.use_explorer and full.use_reproducer and full.use_error_feedback
    assert full.max_patch_attempts == 4
