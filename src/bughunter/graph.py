"""LangGraph wiring.

Nodes do the work. ``routing.py`` decides the next node, including the
four-attempt cap and the single re-explore after two failures.
"""

from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path

from langgraph.graph import END, StateGraph

from bughunter.agents.explorer import run_explorer
from bughunter.agents.fixer import run_fixer
from bughunter.agents.pr_writer import run_pr_writer
from bughunter.agents.reproducer import run_reproducer
from bughunter.agents.verifier import run_confirm, run_verifier
from bughunter.config import Settings
from bughunter.llm import LLM
from bughunter.routing import (
    route_after_confirm,
    route_after_explorer,
    route_after_fixer,
    route_after_reproducer,
    route_after_verifier,
    route_start,
)
from bughunter.run_context import RunContext
from bughunter.sandbox import make_runner
from bughunter.sandbox.results import TestRunner
from bughunter.state import AgentState, initial_state
from bughunter.trajectory import save_trajectory


def build_graph(ctx: RunContext):
    graph = StateGraph(AgentState)
    graph.add_node("start", lambda state: {"status": state["status"]})
    graph.add_node("explorer", lambda state: run_explorer(state, ctx))
    graph.add_node("reproducer", lambda state: run_reproducer(state, ctx))
    graph.add_node("confirm_repro", lambda state: run_confirm(state, ctx))
    graph.add_node("fixer", lambda state: run_fixer(state, ctx))
    graph.add_node("verifier", lambda state: run_verifier(state, ctx))
    graph.add_node("pr_writer", lambda state: run_pr_writer(state, ctx))
    graph.add_node("fail", _fail)

    graph.set_entry_point("start")
    graph.add_conditional_edges("start", route_start, {"explorer": "explorer", "fixer": "fixer"})
    graph.add_conditional_edges(
        "explorer",
        route_after_explorer,
        {"fail": "fail", "reproducer": "reproducer", "fixer": "fixer"},
    )
    graph.add_conditional_edges(
        "reproducer",
        route_after_reproducer,
        {"fail": "fail", "confirm_repro": "confirm_repro"},
    )
    graph.add_conditional_edges(
        "confirm_repro",
        route_after_confirm,
        {"fail": "fail", "fixer": "fixer", "reproducer": "reproducer"},
    )
    graph.add_conditional_edges(
        "fixer",
        route_after_fixer,
        {"fail": "fail", "verifier": "verifier"},
    )
    graph.add_conditional_edges(
        "verifier",
        route_after_verifier,
        {"pr_writer": "pr_writer", "fail": "fail", "explorer": "explorer", "fixer": "fixer"},
    )
    graph.add_edge("pr_writer", END)
    graph.add_edge("fail", END)
    return graph.compile()


def _fail(state: AgentState) -> dict:
    return {
        "status": "failed",
        "failure_tag": state.get("failure_tag") or "budget_exceeded",
        "verdict": state.get("verdict") or "Stopped without a verified fix.",
    }


def run_bughunter(
    origin: Path,
    issue: str,
    settings: Settings,
    llm: LLM,
    runner: TestRunner | None = None,
    out_dir: Path | None = None,
) -> AgentState:
    """Copy the repo, run the graph, and write ``trajectory.json`` under ``out_dir``."""
    origin = origin.resolve()
    if runner is None:
        runner = make_runner(settings)
    if out_dir is None:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        out_dir = Path.cwd() / "runs" / stamp
    out_dir.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="bughunter-work-"))
    ctx = RunContext(
        origin=origin,
        work=work,
        settings=settings,
        llm=llm,
        runner=runner,
        out_dir=out_dir,
    )
    try:
        final = build_graph(ctx).invoke(
            initial_state(issue, str(origin), settings),
            config={"recursion_limit": 60},
        )
        save_trajectory(out_dir / "trajectory.json", final)
        return final
    finally:
        shutil.rmtree(work, ignore_errors=True)
