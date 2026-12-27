"""Main entrypoint for the AGENTRON 2026 Voice Automation Engine."""

from __future__ import annotations

import streamlit as st

from demo_domain import PAGE_PATHS
from ui_helpers import init_session_state, render_sidebar_controls

st.set_page_config(
    page_title="AGENTRON Voice Automation",
    page_icon=":material/mic:",
    layout="wide",
)

init_session_state()

pages = {
    "Agent": [
        st.Page(
            "app_pages/assistant.py",
            title="Voice assistant",
            icon=":material/mic:",
            url_path="assistant",
            default=True,
            help=(
                "Speak or type commands in English, Telugu, or Hindi. "
                "Automatically transcribes voice, calls registered tools, "
                "verifies results, and responds aloud."
            ),
        ),
    ],
    "Demo workspace": [
        st.Page(
            "app_pages/dashboard.py",
            title="Dashboard",
            icon=":material/dashboard:",
            url_path="dashboard",
            help="Live KPI overview of tasks, service requests, and recent agent actions.",
        ),
        st.Page(
            "app_pages/tasks.py",
            title="Tasks",
            icon=":material/task_alt:",
            url_path="tasks",
            help="View, filter, create, and update persisted tasks managed by you or the voice agent.",
        ),
        st.Page(
            "app_pages/requests_page.py",
            title="Requests",
            icon=":material/assignment:",
            url_path="requests",
            help="Service request form that can be filled and submitted by voice, plus the requests table.",
        ),
        st.Page(
            "app_pages/tools_admin.py",
            title="Tools & audit",
            icon=":material/build:",
            url_path="tools",
            help="Inspect registered tools, safety gates, and the real action audit log.",
        ),
    ],
}

selected_page = st.navigation(pages, position="top")

# Handle programmatic voice-triggered navigation cleanly.
pending_target = st.session_state.pending_page_switch
if pending_target and pending_target in PAGE_PATHS:
    st.session_state.pending_page_switch = None
    target_path = PAGE_PATHS[pending_target]
    st.session_state.workspace["current_page"] = pending_target
    if getattr(selected_page, "url_path", "") != pending_target:
        st.switch_page(target_path)

current_key = getattr(selected_page, "url_path", "assistant") or "assistant"
st.session_state.workspace["current_page"] = current_key

render_sidebar_controls(current_key)
selected_page.run()
