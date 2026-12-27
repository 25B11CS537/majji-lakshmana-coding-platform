# AGENTRON 2026 — Autonomous Multilingual Voice Automation Engine

A reusable, modular, hackathon-ready voice automation engine built with **Python 3.12**, **Streamlit 1.69**, **Gemini native function calling (`google-genai`)**, **Groq Whisper (`whisper-large-v3`)**, and **Edge TTS**.

It does not just chat: it listens automatically when recording stops, understands English / Telugu / Hindi / mixed-language commands, dynamically selects registered tools via Gemini native function calling, validates and executes real state-changing actions, verifies those changes against storage before reporting success, asks confirmation before destructive operations, and replies aloud in the user's language.

---

## Architecture

The core engine (`voiceagent/`) is **domain-agnostic**. To adapt it to a new AGENTRON 2026 problem statement, replace or extend `demo_domain/tools.py` without rewriting the voice pipeline.

```text
VoiceAgent/
├── app.py                   # Streamlit multipage entrypoint (st.navigation + voice redirect)
├── ui_helpers.py            # Shared state initialization, auto-voice handler, confirmation UI
├── voiceagent/              # Reusable voice automation engine (keep unchanged!)
│   ├── config.py            # Loads ~/voiceagent.env safely, model & voice settings
│   ├── models.py            # Dataclasses: TranscriptResult, ToolCallRecord, AgentTurnResult, etc.
│   ├── voice_input.py       # Audio SHA-256 hashing, WAV sanity/silence checks, rerun dedup
│   ├── stt.py               # Groq Whisper multilingual STT + noise/error handling
│   ├── tts.py               # Edge TTS synthesis + EN/TE/HI auto voice selection + cleanup
│   ├── storage.py           # Atomic JSON persistence (state + bounded audit log)
│   ├── memory.py            # Multi-turn conversation memory, entity refs, pending confirmations
│   ├── tools.py             # ToolRegistry (@register) + auto JSON schema + Gemini declarations
│   ├── executor.py          # Safe ActionExecutor: allow-list, validation, dedup, confirm gate, verify
│   └── agent.py             # Gemini native function-calling loop (AFC disabled, multi-step)
├── demo_domain/             # Swappable domain layer (replace for hackathon problem statement)
│   ├── state.py             # Workspace schema, tasks.txt migration, JSON state, DemoContext
│   └── tools.py             # Registered website automation tools + verification hooks
├── app_pages/               # Demonstration website (live-synced with voice actions)
│   ├── assistant.py         # Auto-processing mic, text fallback, confirm gate, log, audio reply
│   ├── dashboard.py         # Live KPIs, status chart, recent tasks/requests/actions
│   ├── tasks.py             # Task filter, manual create & status update
│   ├── requests_page.py     # Voice-fillable Service Request form + submitted table
│   └── tools_admin.py       # Tool registry inspector, fault-injection toggle, audit log
├── tests/
│   ├── test_engine.py       # 22 unit tests (unittest)
│   ├── test_app_ui.py       # 4 headless Streamlit AppTest tests
│   └── run_acceptance_live.py  # Live Gemini + Edge TTS + Groq check (isolated temp state)
├── .streamlit/config.toml   # Clean light theme configuration
├── data/                    # Local JSON storage (auto-created at runtime)
└── backup/                  # Backup of original project files prior to refactor
```

### Data & safety flow

1. **Microphone input** (`st.audio_input`, 16 kHz) → auto-triggers when recording stops (no manual Process Voice button).
2. **Validation & deduplication** → rejects empty/too-short/silent audio; computes SHA-256 hash and skips already-processed hashes on Streamlit reruns.
3. **Speech recognition** → Groq `whisper-large-v3` with multilingual prompt hint and Unicode script detection.
4. **Safety shortcut** → when a destructive action is awaiting confirmation, English/Telugu/Hindi confirmation or cancellation phrases (`yes`/`confirm`, `అవును`/`నిర్ధారించండి`, `हाँ`/`पुष्टि`, `no`/`cancel`, `వద్దు`/`రద్దు`, `नहीं`/`रद्द`) resolve deterministically.
5. **AI reasoning** → Gemini `gemini-3.5-flash-lite` receives conversation memory, live workspace state, and registered tool declarations with **automatic function calling disabled** so the engine stays in control.
6. **Action execution** → `ActionExecutor`:
   - Enforces allow-list (`authorized=True` registered tools only — never shell/eval/exec).
   - Validates and coerces parameters (rejects unknown args, missing required args, invalid enums).
   - Prevents duplicate calls inside the same turn using canonical argument fingerprints.
   - Holds destructive operations (`requires_confirmation=True`) until approved.
   - Executes the tool and runs its `verify` hook to confirm the real state changed.
   - Captures real errors and reports them honestly.
7. **Voice response** → Edge TTS selects `en-IN-NeerjaNeural` (English), `te-IN-ShrutiNeural` (Telugu), or `hi-IN-SwaraNeural` (Hindi), with fallback voices if needed.

---

## Setup & Running

### Prerequisites
- Python 3.12 with the existing virtual environment at `venv/`.
- API keys stored in `%USERPROFILE%\voiceagent.env` (never committed or printed):
  ```env
  GEMINI_API_KEY=your_gemini_key_here
  GROQ_API_KEY=your_groq_key_here
  ```

### Run the app
```powershell
.\venv\Scripts\python.exe -m streamlit run app.py
```

The existing `tasks.txt` entries are automatically imported into `data/workspace_state.json` on first launch.

---

## Adapting to a New Hackathon Problem Statement (Registering Tools)

Open `demo_domain/tools.py` (or create a new domain module) and decorate any Python function with type hints and a concise docstring:

```python
from typing import Any, Literal
from voiceagent.tools import ToolRegistry

MY_REGISTRY = ToolRegistry(context_param="ctx")

def _verify_ticket(args: dict[str, Any], result: Any, ctx: Any) -> tuple[bool, str]:
    ticket_id = result.get("ticket_id")
    exists = any(t["id"] == ticket_id for t in ctx.workspace["tickets"])
    return exists, f"Verified ticket {ticket_id} exists."

@MY_REGISTRY.register(
    category="support",
    mutates_state=True,
    verify=_verify_ticket,
    requires_confirmation=False,  # Set True for delete / refund / irreversible actions
    confirmation_reason="Explain why approval is needed.",
    examples=["Create an urgent ticket for login timeout"],
)
def create_ticket(
    subject: str,
    severity: Literal["Low", "Medium", "High"] = "Medium",
    ctx: Any = None,
) -> dict[str, Any]:
    """Create a support ticket in the workspace.

    Args:
        subject: Short summary of the issue.
        severity: Urgency level (Low, Medium, or High).
    """
    ticket_id = f"TKT-{len(ctx.workspace['tickets']) + 1:03d}"
    ctx.workspace["tickets"].append({"id": ticket_id, "subject": subject, "severity": severity})
    ctx.save()
    return {"ok": True, "ticket_id": ticket_id, "message": f"Created {ticket_id}."}
```

JSON schemas, Gemini `FunctionDeclaration`s, argument validation, enum checking, confirmation gates, duplicate prevention, and audit logging all work automatically.

---

## Registered Demo Tools

| Tool | Category | Mutates state | Confirmation required | Purpose |
|---|---|---|---|---|
| `navigate_page` | navigation | Yes | No | Switch between `assistant`, `dashboard`, `tasks`, `requests`, `tools` |
| `fill_form_field` | forms | Yes | No | Populate one field on the Service Request form |
| `fill_request_form` | forms | Yes | No | Populate multiple Service Request form fields at once |
| `submit_request_form` | requests | Yes | No | Validate and submit the active Service Request form draft |
| `create_request` | requests | Yes | No | Create and persist a service request directly |
| `update_request_status` | requests | Yes | No | Update a service request's status |
| `create_task` | tasks | Yes | No | Create and persist a new task |
| `list_tasks` | tasks | No | No | List tasks with optional status/priority filters |
| `update_task_status` | tasks | Yes | No | Update a task's status, priority, or notes |
| `search_records` | search | No | No | Search across tasks and service requests |
| `get_workspace_summary` | info | No | No | Return live KPI counts and active draft state |
| `delete_task` | tasks | Yes | **Yes** | Permanently delete a task after approval |
| `clear_completed_tasks` | tasks | Yes | **Yes** | Remove all completed tasks after approval |

---

## Example Voice / Text Commands

- **Question:** `"How many pending tasks do I have?"`
- **Single action:** `"Create a high priority task called Finalize pitch deck"`
- **Multi-action:** `"Fill the request form for Rahul in Robotics, Hardware category, High priority: need spare servo motor, submit it, and open the requests page"`
- **Follow-up (memory):** `"Mark that task I just created as In Progress"` / `"Change its priority to Low"`
- **Search:** `"Search for microphone requests"`
- **Telugu:** `"నా పెండింగ్ టాస్క్‌లు ఏవి? తెలుగులో చెప్పు."`
- **Hindi:** `"मेरे सभी उच्च प्राथमिकता वाले कार्य दिखाओ"`
- **Mixed language:** `"Tasks page open cheyi and hackathon task completed ani update cheyi"`
- **Incomplete (triggers clarification):** `"Create a service request for me"`
- **Confirmation-gated:** `"Delete TASK-001"` → then `"Yes, confirm"` or click **Confirm action**
- **Unsupported:** `"Send an email to my mentor and delete files on my PC"`

---

## Running Tests

```powershell
# 1. Unit tests (no API keys or network required)
.\venv\Scripts\python.exe -m unittest tests.test_engine -v

# 2. Headless Streamlit UI tests (no API keys or browser required)
.\venv\Scripts\python.exe -m unittest tests.test_app_ui -v

# 3. Live Gemini + Edge TTS + Groq connectivity acceptance suite
.\venv\Scripts\python.exe tests\run_acceptance_live.py
```

---

## Troubleshooting

- **API key shows `Missing` in sidebar:** Confirm `%USERPROFILE%\voiceagent.env` exists and defines `GEMINI_API_KEY` and `GROQ_API_KEY` (no surrounding quotes needed).
- **Audio does not autoplay in browser:** Browsers block autoplay until you interact with the page once; click anywhere on the page or press play on the inline audio player.
- **Voice rejected as silent/too short:** Speak clearly for at least ~0.5 seconds and verify the browser granted microphone permission.
- **Edge TTS error or network timeout:** Text replies and real actions still complete and display normally; TTS errors appear as a warning without breaking tool execution.
- **Reset demo data:** Delete `data/workspace_state.json` and refresh the app — it re-seeds cleanly from `tasks.txt`.
- **Restore original pre-refactor prototype:** Original files are preserved in `backup/`.
- **Manual verification note:** Automated suites test audio validation, rerun deduplication, STT wrapper error handling, live Gemini tool execution, and live Edge TTS synthesis. Recording from a physical microphone in a live browser tab still requires manual confirmation.

---

## Verified Acceptance Status

| Check | Status | Evidence |
|---|---|---|
| Syntax check (`py_compile`) | Passed | All 23 Python files compiled cleanly |
| Engine unit tests (`tests/test_engine.py`) | Passed | 22/22 passed |
| Headless UI tests (`tests/test_app_ui.py`) | Passed | 4/4 passed (no Process Voice button, all 5 pages load, voice draft sync, auto-audio dedup, cancel gate) |
| Test 1: Normal question → spoken answer | Passed (live) | Gemini + Edge TTS `en-IN-NeerjaNeural` (32,112 bytes) |
| Test 2: Single command → real website action | Passed (live) | `create_task` succeeded & verified (`TASK-003`) |
| Test 3: Single command → multiple actions | Passed (live) | `fill_request_form` + `submit_request_form` + `navigate_page` all verified |
| Test 4: Follow-up using context | Passed (live) | Resolved "that task I just created" to `TASK-003` → In Progress |
| Test 5: Telugu command → Telugu response + voice | Passed (live) | Telugu reply + `te-IN-ShrutiNeural` (58,032 bytes) |
| Test 6: Incomplete command → clarification | Passed (live) | Requested missing fields without mutating state |
| Test 7: Unsupported command → honest explanation | Passed (live) | Refused email/shell command without calling tools |
| Test 8: Failed tool execution reported accurately | Passed (live) | Reported failure honestly; state unchanged |
| Bonus: Confirmation gate (delete task) | Passed (live) | Held deletion; deterministic cancel in 0 ms |
| Groq Whisper & Hindi Edge TTS | Passed (live) | `whisper-large-v3` listed; `hi-IN-SwaraNeural` (28,656 bytes) |
| Physical microphone capture in browser | Manual | Requires testing directly in a live browser tab |
