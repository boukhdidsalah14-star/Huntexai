# HUNTX AI — Software Product Asset for Acquisition

## Overview

HUNTX AI is a developed Solana-focused memecoin research and trading application. The source package includes an Expo / React Native mobile app, FastAPI backend, original spider-crawler experience, market and wallet research, signal/risk workflows, Phantom manual-trading integration, separate managed Spider Wallet automation code, subscription billing, remote push notifications and a HUNTX AI assistant.

This is a substantial software product candidate, not a claim of current revenue or production certification.

## Included software

- Android/iOS mobile application source and configuration.
- Original spider crawler and embedded mobile version.
- FastAPI backend, market-data and signal-analysis modules.
- Public Solana wallet overview and research workflows, with an in-app X search surface requiring buyer-owned X API credentials.
- Ten-day research trial and local-time high-priority signal slots.
- Phantom user-approved Jupiter swap and on-chain confirmation code.
- Privy-managed Spider Wallet provisioning, Jupiter execution worker, user risk limits, emergency pause and SOL withdrawal code.
- Stripe hosted checkout, signed webhook verification, subscription lifecycle and billing portal code.
- Expo remote push registration and worker logic for signals, trades, trial slots, system alerts and estimated P/L.
- Separate AI assistant page with selectable personas and device speech output.
- Render Blueprint, GitHub Actions Android/iOS/backend workflows, tests and buyer handover.

## Current engineering candidate

- Branch: `feature/customer-ready-platform-2026-12-25`
- Baseline: `release/android-test-2026-12-25`
- Repository: https://github.com/boukhdidsalah14-star/Huntexai

## Production status disclosure

The application contains implementation code for the features listed above, but the buyer must still configure and validate external providers and production services:
- Stripe merchant, price, webhook and customer portal setup.
- Privy app and restrictive Solana signing policy, Jupiter/RPC credentials, single-instance worker and funded test-wallet acceptance.
- Phantom SDK key and controlled funded-wallet manual trade test.
- EAS project, APNs/FCM and physical-device push tests.
- OpenAI API key/model and usage budget.
- Production app signing, store accounts, device QA, dependency remediation and independent security review.

The current Android workflow forces test mode and is not a store release. The iOS output is a simulator build, not an App Store/TestFlight package. Spider Wallet worker switches default to false. SPL token withdrawal is not included; current Spider Wallet withdrawal supports SOL. Assistant voice output is implemented; voice input uses device keyboard dictation.

## Buyer profile

A software company, crypto product studio or developer seeking a developed head start on a branded Solana/memecoin research and trading product, with the engineering capacity to configure providers, perform security and funded-wallet acceptance testing, and operate the business.

## Commercial and legal scope

No revenue, paying customers, retention, profitability, signal win rate, store approval or security certification is asserted. The GitHub repository is currently public; exclusive sale requires an agreed repository transfer/private-visibility plan. Repository ownership, contributor assignments, third-party asset licenses, and applicable IP transfer rights must be verified before sale.

Hosting, domains, database, provider accounts, API credentials, app-store accounts, customer data and seller personal accounts are excluded unless individually listed in the signed asset purchase agreement.

## Buyer diligence documents

- `docs/BUYER_TECHNICAL_HANDOVER.md`
- `docs/SALE_AND_BUYER_DUE_DILIGENCE.md`
- `docs/TRANSACTION_DATA_ROOM_INDEX.md`
- `README.md`

