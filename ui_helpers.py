"""Shared Streamlit UI helpers binding the reusable engine to the demo app."""

from __future__ import annotations

from typing import Any

import streamlit as st

from demo_domain import (
    DEMO_REGISTRY,
    PAGE_LABELS,
    PAGE_PATHS,
    DemoContext,
    load_workspace,
)
from voiceagent import (
    AgentTurnResult,
    ConversationMemory,
    EdgeTTSSynthesizer,
    GroqWhisperSTT,
    VoiceAutomationAgent,
    get_api_key_status,
    mark_audio_processed,
    should_process_audio,
    validate_audio_bytes,
)


@st.cache_resource
def get_stt_engine() -> GroqWhisperSTT:
    return GroqWhisperSTT()


@st.cache_resource
def get_tts_engine() -> EdgeTTSSynthesizer:
    return EdgeTTSSynthesizer()


@st.cache_resource
def get_agent_engine() -> VoiceAutomationAgent:
    return VoiceAutomationAgent(
        registry=DEMO_REGISTRY,
        context_provider=lambda ctx: ctx.build_live_context_text(),
    )


def init_session_state() -> None:
    """Initialize all per-session state keys once."""
    if "workspace" not in st.session_state:
        st.session_state.workspace = load_workspace()
    if "memory" not in st.session_state:
        st.session_state.memory = ConversationMemory()
    if "last_processed_audio_hash" not in st.session_state:
        st.session_state.last_processed_audio_hash = ""
    if "agent_status" not in st.session_state:
        st.session_state.agent_status = "Ready"
    if "last_turn" not in st.session_state:
        st.session_state.last_turn = None
    if "last_transcript" not in st.session_state:
        st.session_state.last_transcript = None
    if "last_audio_reply" not in st.session_state:
        st.session_state.last_audio_reply = None
    if "last_played_turn_id" not in st.session_state:
        st.session_state.last_played_turn_id = ""
    if "pending_page_switch" not in st.session_state:
        st.session_state.pending_page_switch = None
    if "preferred_language" not in st.session_state:
        st.session_state.preferred_language = "auto"
    if "enable_tts" not in st.session_state:
        st.session_state.enable_tts = True
    if "simulate_failure" not in st.session_state:
        st.session_state.simulate_failure = False
    if "last_input_error" not in st.session_state:
        st.session_state.last_input_error = ""


def get_demo_context() -> DemoContext:
    return DemoContext(workspace=st.session_state.workspace, persist=True)


def _finalize_turn(
    result: AgentTurnResult,
    *,
    detected_lang: str,
) -> None:
    memory: ConversationMemory = st.session_state.memory
    ctx = get_demo_context()

    # Persist structured audit records for every attempted action.
    if result.actions:
        ctx.record_audit([a.to_dict() for a in result.actions])

    # Synthesize speech response if enabled.
    audio_bytes: bytes | None = None
    voice_used = ""
    tts_error = ""
    if st.session_state.enable_tts and result.reply_text:
        st.session_state.agent_status = "Synthesizing voice..."
        tts = get_tts_engine()
        audio_bytes, voice_used, tts_error = tts.synthesize(
            result.reply_text,
            language=result.response_language,
        )

    memory.add_user_message(
        result.user_text,
        language=detected_lang,
        source=result.source,
    )
    memory.add_assistant_message(
        result.reply_text,
        language=result.response_language,
        status=result.status,
        actions=[a.to_dict() for a in result.actions],
        audio_bytes=audio_bytes,
        voice_used=voice_used,
        tts_error=tts_error,
    )

    st.session_state.last_turn = result
    st.session_state.last_audio_reply = (audio_bytes, voice_used, tts_error, result.turn_id)

    if result.status == "awaiting_confirmation":
        st.session_state.agent_status = "Awaiting confirmation"
    elif result.status == "failed":
        st.session_state.agent_status = "Action failed"
    elif result.status == "partial_failure":
        st.session_state.agent_status = "Partial failure"
    else:
        st.session_state.agent_status = "Completed"

    # Trigger genuine Streamlit page navigation after reply + audio are stored.
    if result.navigate_to and result.navigate_to in PAGE_PATHS:
        st.session_state.pending_page_switch = result.navigate_to


def process_text_command(text: str, source: str = "text") -> AgentTurnResult | None:
    """Run one text command through the autonomous agent."""
    cleaned = (text or "").strip()
    if not cleaned:
        st.session_state.last_input_error = "Please enter a command before sending."
        return None
    st.session_state.last_input_error = ""
    memory: ConversationMemory = st.session_state.memory
    memory.preferred_language = st.session_state.preferred_language
    ctx = get_demo_context()
    agent = get_agent_engine()

    st.session_state.agent_status = "Reasoning & executing..."
    result = agent.handle_turn(
        cleaned,
        memory=memory,
        ctx=ctx,
        input_language=st.session_state.preferred_language if st.session_state.preferred_language != "auto" else "en",
        source=source,
        simulate_failure=bool(st.session_state.simulate_failure),
    )
    _finalize_turn(result, detected_lang=result.response_language)
    return result


def process_audio_bytes(audio_bytes: bytes) -> AgentTurnResult | None:
    """Validate, deduplicate, transcribe, and execute a voice recording automatically."""
    validation = validate_audio_bytes(audio_bytes)
    if not validation.audio_hash:
        st.session_state.last_input_error = validation.reason
        return None

    if not should_process_audio(st.session_state, validation.audio_hash):
        return None

    # Mark processed immediately BEFORE API calls so reruns never duplicate execution.
    mark_audio_processed(st.session_state, validation.audio_hash)

    if not validation.valid:
        st.session_state.last_input_error = validation.reason
        st.session_state.agent_status = "Unclear audio"
        return None

    st.session_state.last_input_error = ""
    st.session_state.agent_status = "Transcribing speech..."
    stt = get_stt_engine()
    hint = st.session_state.preferred_language
    transcript = stt.transcribe(
        audio_bytes,
        filename="recording.wav",
        language_hint=hint if hint in ("en", "te", "hi") else None,
    )
    st.session_state.last_transcript = transcript

    if not transcript.success:
        st.session_state.last_input_error = transcript.error
        st.session_state.agent_status = "Speech error"
        return None

    memory: ConversationMemory = st.session_state.memory
    memory.preferred_language = st.session_state.preferred_language
    ctx = get_demo_context()
    agent = get_agent_engine()

    st.session_state.agent_status = "Reasoning & executing..."
    result = agent.handle_turn(
        transcript.text,
        memory=memory,
        ctx=ctx,
        input_language=transcript.detected_language,
        source="voice",
        simulate_failure=bool(st.session_state.simulate_failure),
    )
    _finalize_turn(result, detected_lang=transcript.detected_language)
    return result


def resolve_confirmation(approved: bool) -> AgentTurnResult:
    """Approve or cancel the active confirmation request."""
    memory: ConversationMemory = st.session_state.memory
    ctx = get_demo_context()
    agent = get_agent_engine()
    lang = (
        st.session_state.preferred_language
        if st.session_state.preferred_language in ("en", "te", "hi")
        else memory.last_detected_language
    )
    result = agent.resolve_pending_confirmation(
        approved=approved,
        memory=memory,
        ctx=ctx,
        simulate_failure=bool(st.session_state.simulate_failure),
        language=lang,
    )
    _finalize_turn(result, detected_lang=lang)
    return result


def status_badge(status: str) -> str:
    """Return a readable status label with icon."""
    mapping = {
        "success": ":green[:material/check_circle: Success]",
        "completed": ":green[:material/check_circle: Completed]",
        "failed": ":red[:material/error: Failed]",
        "blocked": ":red[:material/block: Blocked]",
        "awaiting_confirmation": ":orange[:material/warning: Needs confirmation]",
        "partial_failure": ":orange[:material/warning: Partial failure]",
        "duplicate_skipped": ":blue[:material/content_copy: Duplicate skipped]",
        "cancelled": ":gray[:material/cancel: Cancelled]",
    }
    return mapping.get(status, status)


def render_action_records(actions: list[dict[str, Any]]) -> None:
    """Render executed tool actions with real verified outcomes."""
    if not actions:
        return
    for idx, act in enumerate(actions):
        status = str(act.get("status", ""))
        tool_name = act.get("tool_name", "unknown")
        verified_label = "Verified" if act.get("verified") else "Not verified"
        state_val = "complete" if status in ("success", "duplicate_skipped", "cancelled") else "error"
        with st.status(
            f"`{tool_name}` — {status} ({verified_label}, {act.get('duration_ms', 0)} ms)",
            type="step",
            state=state_val,
        ):
            if act.get("args"):
                st.caption("Parameters")
                st.json(act["args"])
            if act.get("error"):
                st.error(act["error"], title="Execution error")
            if act.get("result") is not None:
                st.caption("Actual result")
                st.json(act["result"])
            if act.get("verification_note"):
                st.caption(f"Verification: {act['verification_note']}")


def render_sidebar_controls(current_page_key: str) -> None:
    """Render compact shared sidebar controls and API status."""
    with st.sidebar:
        st.markdown("### Voice engine controls")
        st.caption(f"Active page: **{PAGE_LABELS.get(current_page_key, current_page_key)}**")
        st.caption(f"Agent status: **{st.session_state.agent_status}**")

        st.selectbox(
            "Language preference",
            options=["auto", "en", "te", "hi"],
            format_func=lambda code: {
                "auto": "Auto-detect (EN / TE / HI)",
                "en": "English",
                "te": "Telugu (తెలుగు)",
                "hi": "Hindi (हिन्दी)",
            }[code],
            key="preferred_language",
            help="Auto-detect matches the spoken or typed language. Choose a language to force replies in that language.",
        )

        st.toggle(
            "Speak responses aloud",
            key="enable_tts",
            help="Generate Edge TTS audio responses automatically.",
        )

        if st.button(
            "Clear conversation",
            icon=":material/delete_sweep:",
            width="stretch",
            key="sidebar_clear_chat",
        ):
            st.session_state.memory.clear()
            st.session_state.last_turn = None
            st.session_state.last_transcript = None
            st.session_state.last_audio_reply = None
            st.session_state.last_input_error = ""
            st.session_state.agent_status = "Ready"
            st.rerun()

        st.divider()
        key_status = get_api_key_status()
        st.caption("Connection status (keys hidden)")
        st.caption(
            f"voiceagent.env: {'Found' if key_status['env_file_exists'] else 'Missing'}"
        )
        st.caption(
            f"Gemini API key: {'Configured' if key_status['gemini'] else 'Missing'}"
        )
        st.caption(
            f"Groq API key: {'Configured' if key_status['groq'] else 'Missing'}"
        )

        # Compact replay/autoplay bar on non-assistant pages so voice navigation still speaks.
        if current_page_key != "assistant" and st.session_state.last_audio_reply:
            audio_bytes, voice_used, tts_error, turn_id = st.session_state.last_audio_reply
            last_turn: AgentTurnResult | None = st.session_state.last_turn
            if last_turn:
                st.divider()
                st.caption("Latest voice response")
                st.info(last_turn.reply_text)
            if audio_bytes:
                should_autoplay = st.session_state.last_played_turn_id != turn_id
                st.audio(
                    audio_bytes,
                    format="audio/mp3",
                    autoplay=should_autoplay,
                    alt="Latest spoken response from the voice assistant",
                )
                if should_autoplay:
                    st.session_state.last_played_turn_id = turn_id
                if voice_used:
                    st.caption(f"Voice: `{voice_used}`")
            elif tts_error:
                st.warning(tts_error)
