# HUNTX Command Center — Stage 2

## Purpose

Add a separate futuristic assistant page to the existing HUNTX mobile app without replacing the spider crawler or changing the market/trading screens.

## Mobile experience

- Dedicated AI navigation tab.
- Three selectable original presentation identities: HUNTX Neural, JARVIS-inspired, and Overlord / Ultron-inspired.
- Two selectable visual shells: animated orb and abstract synthetic face.
- Text command input and native microphone speech recognition.
- Spoken replies through the device's standard text-to-speech voice.
- Voice-command locales: English, French, and Arabic (Algerian Arabic locale).
- Recent conversation is kept in the current screen session; assistant persona/language/avatar/voice-output settings are saved locally, with persona/language synced to the signed-in account.

## Backend behaviour

- GET /assistant/identities lists supported identities.
- POST /assistant/command is authenticated and requires standard entitlement.
- Trial use is capped by ASSISTANT_TRIAL_DAILY_LIMIT (default 20 commands/day); premium use is not capped.
- Market briefings and new-launch summaries call the shared crawler for Ethereum mainnet + Solana.
- Token contract risk evaluation and public wallet overview currently support Solana addresses only.
- Position summaries use HUNTX paper-position records and, when premium, confirmed trade history.
- Data state, source, and fetch time are surfaced; unavailable provider results are not filled with fabricated values.
- Assistant preferences are stored in assistant_prefs; wallet secrets, recovery phrases, and credentials are rejected.

## Trading safety

- Voice/chat commands cannot create BUY, SELL, or swap orders.
- Resume/unpause is not allowed from chat; the user must explicitly act in Auto Trader.
- A recognized emergency-stop command only turns the server-side emergency stop on, blocking new buys.
- No seed phrase, private key, or signing credential is collected or sent to the assistant.

## Known limits

- This is a deterministic intent router grounded in current HUNTX endpoints, not an open-ended LLM assistant.
- English/French/Arabic common command phrases are recognized, but assistant text and spoken replies are currently English.
- The native speech module requires a rebuilt standalone/development app and OS microphone/speech permissions; it is not available inside Expo Go.
- Spoken voices are the device's system voices. The visual/persona styles are original and do not imitate a specific actor's voice.
- Ethereum token risk evaluation, Ethereum wallet inspection, arbitrary web research, and long-term conversational memory are not included in this stage.
