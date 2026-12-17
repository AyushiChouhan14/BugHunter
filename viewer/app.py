"""Trajectory viewer.

Run ``streamlit run viewer/app.py`` after ``pip install -e ".[viewer]"``.
The page only reads a saved JSON file. It does not call a model.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bughunter.trajectory import load_trajectory  # noqa: E402


def main() -> None:
    import streamlit as st

    st.set_page_config(page_title="Bug Hunter", layout="wide")
    st.title("Bug Hunter trajectory")
    st.caption("Each row is one tool call from a saved run.")

    uploaded = st.sidebar.file_uploader("trajectory.json", type="json")
    default = st.sidebar.text_input("or path", value="")
    payload = None
    if uploaded is not None:
        payload = __import__("json").loads(uploaded.getvalue().decode())
    elif default.strip():
        payload = load_trajectory(Path(default.strip()))
    if payload is None:
        st.info("Load a trajectory.json written by the CLI.")
        return
    _render(st, payload)


def _render(st, payload: dict) -> None:
    columns = st.columns(4)
    columns[0].metric("Status", payload.get("status", ""))
    columns[1].metric("Attempts", payload.get("attempts", 0))
    columns[2].metric("Tool calls", payload.get("tool_steps", 0))
    columns[3].metric("Tokens", payload.get("tokens_used", 0))
    if payload.get("elapsed_s") is not None:
        st.write(f"Wall clock: {payload['elapsed_s']}s")
    if payload.get("failure_tag"):
        st.warning(f"Failure: {payload['failure_tag']}")
    if payload.get("verdict"):
        st.write(payload["verdict"])
    if payload.get("notes"):
        st.subheader("Notes")
        for note in payload["notes"]:
            st.write("- " + note)
    patch = payload.get("current_patch")
    if patch:
        st.subheader("Patch")
        st.code(patch, language="diff")
    st.subheader("Steps")
    for index, step in enumerate(payload.get("trajectory", []), start=1):
        phase = step.get("phase", "")
        name = step.get("name", "")
        with st.expander(f"{index}. {phase} · {name}"):
            st.code(__import__("json").dumps(step.get("args", {}), indent=2), language="json")
            st.text(step.get("result_summary", ""))


if __name__ == "__main__":
    main()
