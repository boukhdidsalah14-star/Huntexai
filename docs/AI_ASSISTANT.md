# HUNTX AI Command Center

Status: built and tested against scripted OpenAI events. **Not yet run against the real OpenAI service** (no key).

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
Input and spoken replies use the phone's own speech services (free). OpenAI's `/v1/audio/speech` models are scheduled
to shut down on 2027-01-06; OpenAI voices would need a Realtime API integration, which is not built.
The older `/assistant/command` endpoint remains as the fallback.
