# HUNTX AI

Solana-focused Android/iOS application scaffold using Expo React Native and FastAPI.

## Implemented in this repository
- Dark neon mobile dashboard.
- Animated spider/radar path traversing network nodes.
- Standard and premium feature sections.
- Locally persisted 10-day trial start timestamp in the prototype UI.
- FastAPI health/root/docs endpoints.
- SQLAlchemy user/trial/subscription-entitlement model and feature entitlement endpoints.
- Render Docker deployment configuration.

## Access model
- Trial lasts 10 days from first local app launch / server account activation.
- Trial features: spider search, meme discovery, wallet analysis, token research, market intelligence, portfolio tools.
- At trial expiry, standard features are locked unless subscription is active.
- Paid subscribers from day one have standard access plus signals, automatic trading, advanced trading, and premium analytics.

## Current status / limitations — not production-ready
- Render API is deployed on the Free tier: https://huntx-ai-api.onrender.com
- Android APK and iOS IPA have **not** been built or signed.
- Mobile preview entitlement buttons are demo controls, not real billing.
- API prototype currently lacks production authentication/authorization, verified payment webhooks, durable managed database configuration, real data-provider integrations, and audit/risk infrastructure. Do not expose it as a production entitlement authority until these are implemented.
- Trading signals are not validated; no orders are placed. Live auto-trading must remain disabled until secure exchange authorization, risk limits, user consent, and test coverage are implemented.
- iOS distribution requires Apple signing credentials; cloud EAS builds require an Expo account/token and project configuration.

## Safety
Never request seed phrases or private keys. Use delegated least-privilege API access, disable withdrawals, apply hard risk limits, and perform paper/sandbox tests before any live trading.
