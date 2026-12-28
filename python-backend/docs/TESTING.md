# Testing Instructions & Quality Assurance Checklist

## Automated Tests (Zero-Dependency Runner & `pytest`)
Run directly with Python stdlib (no extra packages needed):
```bash
python3 tests/run_tests.py
```
Or, if you install `pytest` and `httpx`:
```bash
pytest -v
```
Each test suite uses a **temporary isolated SQLite database** so running tests never modifies your personal `database/ultron.db` or `documents/` folder.

### Covered Scenarios
- `tests/test_ultron_api.py`:
  - Health endpoint & security headers (`X-Content-Type-Options`, `X-Frame-Options`, CSP).
  - Seeded Aditya owner profile & 3 projects (`CosmoSpend`, `System Tracker` inspection note, `Automatic Barrier Gate`).
  - Chat persistence, conversation CRUD, Offline Core honest labeling, multilingual Marathi/Hindi recognition, System Tracker honesty check.
  - Memory CRUD, relevance-ranked retrieval, conflict detection, and **secret-in-memory rejection** (`sk-...`, `AIza...`, `password=...`).
  - Document upload, UTF-8 text extraction, chat context retrieval, disallowed extension rejection, path traversal defense.
  - Task CRUD & natural-language quick-add parsing (`"remind me to practise Python tomorrow"`).
  - Emergency stop kill switch toggle & audit log entries.
  - Owner passphrase setup (`scrypt`), unauthenticated `401` lock enforcement, wrong passphrase rejection, login cookie unlock, session revocation.
- `tests/test_providers.py`:
  - Unconfigured provider honest failure (`ok=False`, explicit env var message).
  - Model task classification (`coding`, `reasoning`, `document_analysis`, `vision`, `general`).
  - Auto routing safely falls back to `local_core` when no API key is present.
  - Simulated configured provider mocking HTTP response / failure fallback (no external network spend).

## Manual UI Verification Checklist
- [ ] Organic Plasma Core renders on deep obsidian background as an **irregular, asymmetrical red-orange molten entity** (NOT a circle or sphere).
- [ ] Clicking state preview chips smoothly shifts between `IDLE`, `LISTENING`, `THINKING`, `SPEAKING`, `HIGH INTENSITY`, `ERROR`, and `SILENT`.
- [ ] Sending a chat message persists across page refresh and displays `Offline Core` badge honestly when no API key is set.
- [ ] Switching Voice Profile (`Professional` / `Command`) persists across reloads.
- [ ] Clicking **Acoustic FFT Test** animates audio frequency meters (`AMP`, `LOW`, `MID`, `HIGH`) and drives plasma deformation via real `AnalyserNode`.
- [ ] All 10 navigation views render real data with zero console errors.
- [ ] Emergency Stop Tools button toggles state across Right Panel and Activity & Security view.
- [ ] Responsive drawer layout works cleanly on narrow/mobile widths.
