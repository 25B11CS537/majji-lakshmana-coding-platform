# NOVA — Autonomous Multilingual Voice Agent Guide

NOVA upgrades your existing VoiceAgent into a **domain-independent, embeddable AI voice automation engine** with a FastAPI backend, Shadow DOM floating widget, human-like neural voices, real Web Audio Voice Activity Detection (VAD), and a live AGENTRON 2026 demonstration website — while keeping your original Streamlit app intact.

---

## Run on Windows

### Option A — NOVA FastAPI Backend + Demo Website + Embeddable Widget (Recommended)
```powershell
.\venv\Scripts\python.exe -m uvicorn server.app:app --host 127.0.0.1 --port 8000
```
Local URLs (bound to `127.0.0.1` localhost only by default):
- **AGENTRON Ops Hub Demo:** http://127.0.0.1:8000/demo/
- **2nd Independent Embed Site (CampusDesk):** http://127.0.0.1:8000/embed-test/
- **Embeddable Widget Script:** http://127.0.0.1:8000/widget/voice-agent.js
- **Interactive API Docs:** http://127.0.0.1:8000/docs
- **Health Check:** http://127.0.0.1:8000/api/health

### Option B — Preserved Streamlit Prototype (Backup Demo)
```powershell
.\venv\Scripts\python.exe -m streamlit run app.py
```

### API Keys
Keys remain in `%USERPROFILE%\voiceagent.env` (`GEMINI_API_KEY`, `GROQ_API_KEY`). They are never exposed, logged, or hardcoded.

Optional environment variable to allow additional website origins in CORS:
```env
NOVA_ALLOWED_ORIGINS=http://127.0.0.1:5500,http://localhost:4173
```

---

## Embed NOVA Into Any Website (10-Line Integration)

Add the script tag and register the website's supported actions. No changes to the NOVA core engine are required:

```html
<script src="http://127.0.0.1:8000/widget/voice-agent.js"
        data-nova-api="http://127.0.0.1:8000"
        data-nova-name="NOVA"
        data-nova-lang="auto"
        data-nova-gender="female"
        data-nova-speed="1.0"
        data-nova-mode="auto"></script>

<script>
  window.NOVA.init({
    apiUrl: "http://127.0.0.1:8000",
    getContext: () => ({ currentPage: location.pathname }),
  }).registerAction({
    name: "navigate_page",
    category: "navigation",
    description: "Switch the site to a named page (home, orders, settings).",
    parameters: {
      type: "object",
      properties: {
        page: { type: "string", enum: ["home", "orders", "settings"] }
      },
      required: ["page"]
    },
    handler: ({ page }) => {
      document.querySelector(`[data-page="${page}"]`)?.click();
      return { ok: true, verified: true, page };
    }
  });
</script>
```

### Useful `window.NOVA` API methods
- `NOVA.init(options)` — configure API URL, name, language, gender, speed, hands-free/PTT mode, context callback, suggestion chips.
- `NOVA.registerAction({ name, description, parameters, category, requiresConfirmation, confirmationReason, handler })` — safely expose an action to Gemini (arbitrary JS/shell names are rejected by the backend).
- `NOVA.unregisterAction(name)` / `NOVA.listActions()`
- `NOVA.highlight(cssSelector, { durationMs })` — spotlight-highlight a field or section on the host website.
- `NOVA.setPageContext(fn)` — supply live host page state (framed as untrusted data for the LLM).
- `NOVA.open()` / `NOVA.close()` / `NOVA.stop()` / `NOVA.sendText(text)` / `NOVA.reset()`.

---

## Adapting to a New AGENTRON 2026 Problem Statement

1. **Keep untouched:** `voiceagent/`, `server/app.py`, `server/security.py`, `server/sessions.py`, and `widget/voice-agent.js`.
2. **Swap the domain actions:**
   - For a **web app**: embed `/widget/voice-agent.js` and register the new site's actions with `window.NOVA.registerAction(...)` (see `embed_test/index.html` for a minimal example).
   - For **backend Python tools**: register domain tools in `demo_domain/tools.py` (or a new `ToolRegistry`) using `@registry.register(...)`.
3. **Mark risky actions as confirmation-gated:** Set `requiresConfirmation: true` (JS) or `requires_confirmation=True` (Python) for deletes, payments, refunds, or irreversible changes.
4. **Always return real verification:** Return `{ ok: true, verified: true, ... }` only after confirming the DOM or backend API actually updated.
5. **Swapping TTS providers later:** Subclass `TTSProvider` in `voiceagent/tts.py` and instantiate it in `server/app.py` (`_TTS = YourProvider()`).

---

## Architecture Summary

```text
VoiceAgent/
├── voiceagent/              # Core reusable engine (Gemini, Groq Whisper, TTSProvider, Memory, ToolRegistry, Executor)
├── server/                  # FastAPI backend, session isolation, CORS & schema security, REST + static mounts
├── widget/voice-agent.js    # Zero-dependency Shadow DOM widget, Canvas 7-state orb, Web Audio VAD, progressive TTS
├── demo_site/               # Premium midnight-navy AGENTRON Ops Hub demo website
├── embed_test/              # Independent 2nd website (CampusDesk) proving single-script embedding
├── app.py, ui_helpers.py, app_pages/, demo_domain/  # Preserved working Streamlit app & Python tools
├── tests/                   # Automated unit, backend, UI, and live verification suites
├── backup/                  # Original prototype backup
└── backup_nova_pre/         # Snapshot of Streamlit v2 before NOVA upgrade
```

---

## Running Automated Tests

```powershell
# Engine unit tests + NOVA FastAPI backend, security, TTS & multi-step client-action tests
.\venv\Scripts\python.exe -m unittest tests.test_engine tests.test_nova_backend -v

# Preserved Streamlit UI headless tests
.\venv\Scripts\python.exe -m unittest tests.test_app_ui -v

# Live end-to-end verification (dynamic Edge TTS voices, latency, real Gemini multi-step loop)
.\venv\Scripts\python.exe tests\run_nova_live.py
```

---

## Manual Browser Verification Checklist

Because automated headless tests cannot capture a physical microphone or listen to speakers, please verify these in Chrome/Edge at http://127.0.0.1:8000/demo/:
1. Click the bottom-right floating **NOVA** orb — panel expands smoothly and the mic bar clearly shows **`MIC OFF`**.
2. Click **Enable Hands-Free** — browser requests microphone permission (test allow & deny).
3. With **"Hey NOVA" wake word** checked (Chrome/Edge), verify the mic bar shows **`MIC LIVE · Waiting for "Hey NOVA"`** and the launcher orb pulses green when collapsed.
4. Say **"Hey NOVA"** (wait for chime + red recording LED) then speak a command — verify automatic VAD stops ~1.15s after you pause, executes real website actions, speaks naturally while pausing the mic (**`MIC PAUSED · Speaking (echo-safe)`**), and resumes listening after the 650ms cooldown.
5. Say **"Hey NOVA open the requests page"** in one breath — verify it executes directly without clipping.
6. Test instant spoken control commands:
   - **"Repeat that"** — replays last spoken reply without re-executing tools.
   - **"Cancel"** — cancels pending confirmation or active request cleanly.
   - **"Stop listening"** / **"Go to sleep"** — stops mic completely (`MIC OFF`).
7. Test **Mute / unmute**, **Voice style (Female/Male)**, and **Speed slider (0.75x–1.35x)**.
8. Test `"Open the requests page, create a maintenance request for machine number three, set its priority to high and show me the result."` — confirm navigation, creation, highlight, and modal popup.
9. Verify no unintended cancellations interrupt recording or speech playback when opening/closing settings, adding actions, or pausing between turns.
