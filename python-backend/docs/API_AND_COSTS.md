# Required APIs, Providers & Estimated Costs

> Mandatory rule: Always identify paid APIs and potential costs **before** enabling them. All API keys belong strictly in the backend `.env` file and are never sent to the browser.

## 1. AI Brain Providers (Optional — pick one to start)

| Provider | Env Var | Recommended Starter Model | Pricing Tier | Notes |
| --- | --- | --- | --- | --- |
| **Offline Core** (built-in) | *(none)* | `ultron-local-core-v1` | **Free (offline)** | Clearly labeled deterministic assistant grounded in SQLite memory, projects, tasks & documents. **Not an LLM.** |
| **Google Gemini** | `GEMINI_API_KEY` | `gemini-2.5-flash` | **Free tier available** via Google AI Studio (rate-limited; paid pay-as-you-go optional) | Best starting option for a student project on a budget; strong EN/HI/MR multilingual & coding quality. |
| **OpenAI** | `OPENAI_API_KEY` | `gpt-4o-mini` | **Paid API** (requires billing credits) | Fast, inexpensive per token; verify current rates on OpenAI's pricing page before heavy use. |
| **Anthropic Claude** | `ANTHROPIC_API_KEY` | `claude-3-5-sonnet-latest` | **Paid API** (requires billing credits) | Excellent coding/architecture reasoning; paid API credits required. |

> **Cost tip**: Set monthly spend caps in whichever cloud console you choose. ULTRON logs token counts (`prompt_tokens`, `completion_tokens`, `total_tokens`) from real provider responses inside **AI Models → Usage Ledger** so you can track consumption. Cost estimates are calculated only from published indicative rates and labeled as *estimates*.

## 2. Voice (Phase 4 Baseline — Built In)

- **Speech Synthesis & Recognition**: Uses the browser's built-in **Web Speech API** (`SpeechSynthesis` & `SpeechRecognition` / `webkitSpeechRecognition`). **Cost: Free** (offline/OS-dependent voices; Chrome/Edge offer best English/Hindi/Marathi recognition).
- **Audio Analysis**: Uses built-in **Web Audio API** (`AudioContext` + `AnalyserNode`). **Cost: Free**.
- **Optional Future Upgrade**: Neural cloud TTS (e.g., ElevenLabs, Google Cloud TTS, OpenAI TTS) would require a paid API key and enables raw PCM streaming into `AnalyserNode` for waveform-exact lip-sync.

## 3. Optional Future Services

| Feature | Recommended Provider | Cost |
| --- | --- | --- |
| Weather widget | OpenWeatherMap free tier (`ULTRON_OPENWEATHER_API_KEY`) | Free tier (optional) |
| Web Search (Phase 5) | DuckDuckGo / Tavily / Brave Search API | Free tier available; Brave/Tavily have quotas |
| Cloud hosting (later) | Google Cloud Run / Render / Fly.io | Free tiers vary; local-first needs **\$0** |
| PDF/DOCX extraction (Phase 5) | `pypdf` / `python-docx` (pure Python, lightweight) | Free (open source) |

## 4. Quick Setup for Google Gemini (Recommended First Live LLM)

1. Generate an API key in Google AI Studio.
2. Copy `.env.example` to `.env`.
3. Paste the key into `GEMINI_API_KEY=...` (do **not** wrap in quotes or share it in chat).
4. Restart ULTRON (`python3 run.py`).
5. Open **AI Models** and click **Test Connection** to verify real connectivity.
