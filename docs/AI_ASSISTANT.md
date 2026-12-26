# HUNTX AI Command Center

Status: tested with scripted events and over real HTTP against a local stand-in. **Not yet run against the real OpenAI service** (no key).

Checked 2026-12-22 against developers.openai.com and the `openai-python` types: `gpt-6-luna` supports `/v1/responses`;
request fields and stream event names match. A live call is still the only proof that your account accepts it.

## Owner setup
1. At platform.openai.com create a project, add billing (the API is paid, separate from ChatGPT plans), set a monthly budget.
2. Create a secret key for that project.
3. Render → `huntx-ai-api` → Environment → add `OPENAI_API_KEY`. Never put it in GitHub, the app, or a chat.
4. Redeploy the backend with this branch (needs your approval to merge or deploy).
5. In the app: AI tab → send "Summarise the market". The reply must say **AI REPLY**.

## Settings (backend environment only)
| Name | Default |
|---|---|
| `OPENAI_API_KEY` | none (required) |
| `OPENAI_MODEL` | `gpt-6-luna` |
| `OPENAI_MODEL_HUNTX_NEURAL` / `_JARVIS` / `_OVERLORD` | `OPENAI_MODEL` |
| `OPENAI_MAX_OUTPUT_TOKENS` | 1500 |
| `OPENAI_REASONING_EFFORT` | low (`default` omits it) |
| `AI_DAILY_REQUESTS_TRIAL` / `_PREMIUM` | 10 / 100 |
| `AI_DAILY_TOKEN_LIMIT` (per user) | 100000 |
| `AI_GLOBAL_DAILY_TOKEN_LIMIT` (all users) | 1000000 |
| `AI_REQUESTS_PER_MINUTE` | 6 |

Token limits are checked before a request starts, so the last request can overshoot. Per-minute limits are per server process.

## Behaviour
- `POST /me/chat/stream` (server-sent events); `GET/DELETE /me/chat/sessions[/{id}]`; `GET /me/chat/status` (today's usage).
- History is stored in the HUNTX database. OpenAI is called with `store: false`. The last 20 messages are sent as context.
- Tools are read-only and limited to the signed-in account: market, token risk, public wallet, signals, portfolio, trading status.
- No tool can trade or change settings. "Emergency stop" is handled by the server without the model.
- If OpenAI is missing or fails, the built-in router answers, labelled `BUILT_IN`.
- Usage per request is recorded in `ai_usage`.

## Voice
Input (`expo-speech-recognition` 1.1.1) and spoken replies (`expo-speech`) use the phone's own speech services.
CI checks the microphone/speech permissions in both builds. **Voice has not been tested on any real phone.**

Limitations:
- Needs the installed app, not Expo Go.
- iPhone: no spoken replies while the ring/silent switch is on silent.
- Android: needs a speech recognition service (normally Google's). Phones without one can only type.
- French and Arabic depend on the languages the phone supports; recognition may use the phone vendor's online service.
- One utterance at a time; you review the text and press Send. No wake word, no interrupting by voice.
- Built-in replies are spoken in English.

Device test (run on one Android and one iPhone):
1. AI tab → VOICE → allow permissions → speak; the text appears in the box.
2. Send; the reply is spoken. Press VOICE during speech; speech stops.
3. Repeat in French and Arabic.
4. Deny the microphone permission; a clear message appears.
5. iPhone silent mode on: text shows, no sound (expected).

OpenAI's `tts-1`, `tts-1-hd` and `gpt-4o-mini-tts` shut down on 2027-01-06 (deprecation notice dated 2026-10-01).
OpenAI voices would need a Realtime API integration, which is not built.
The older `/assistant/command` endpoint remains as the fallback.
