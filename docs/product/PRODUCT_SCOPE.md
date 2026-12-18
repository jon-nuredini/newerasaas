# Product scope and commercial model | CL-PROD-003

## Confirmed product constraints
- Start with one installable desktop application; defer web, mobile and additional device platforms. Windows is the initial working target based on the founder's environment and prior discussion; validate the exact supported Windows versions during P00/P01.
- Offer Cloud AI and Local AI as selectable supported modes. Neither is just a demo at commercial launch. The model is replaceable and company memory/configuration is independent of the provider. No silent switching from local to cloud. Hybrid routing is deferred or separately approved.
- Sell access via a monthly recurring subscription, not a one-time license. Local inference remains a platform subscription, not perpetual free access. Payment provider, tiers, prices, trial, seat limits, usage allowances, grace period, refund rules and commercial jurisdiction details are NOT decided.
- A new product built from scratch; rental is a test domain, agency is the second, retail a stress fixture. Business Intelligence and proactive intelligence are flagship value.

## Deployment distinctions
| Mode | AI processing | Business data/API | Limitations |
|---|---|---|---|
| Cloud AI | Approved cloud provider | Proposed hosted service | Network, approved data routing, provider quotas |
| Local AI | Customer device or approved private inference endpoint | May still use hosted API/database | Local inference does not mean offline or on-prem storage; hardware, throughput and model quality vary |
| Fully on-prem/offline | Local processing and local business backend/storage | Local or synchronized by design | Deferred; requires explicit architecture for sync, licensing, backups and collaboration |

The platform must describe where inference, embeddings, documents, telemetry and data storage occur. For a Local AI request, prevent unauthorized cloud model/embedding requests; necessary network calls for cloud-hosted business data/auth/licensing must be separately disclosed and governed. Credentials and endpoint identity must be protected. If local inference is unavailable, explain the problem and offer a user-authorized mode change when allowed; never switch silently. Cloud mode must not require local GPU hardware.

## Desktop experience
Use a premium desktop-native interaction model: conversation workspace, adaptive sidebar, persistent workspaces, keyboard navigation, deliberate permission prompts, useful startup/failure states, and native integration only when justified. Shared rendering and domain layers must not depend directly on Windows APIs. Desktop shell and local runtime may evolve; do not start another client surface. Background proactive work may need a hosted worker to operate while the app is closed; any private/on-device-only detection has explicit availability limitations. No guarantee of offline operation.

## Subscription architecture requirements, not payment implementation
- Keep a server-authoritative entitlement decision separate from user role permissions. A subscribed tenant does not grant an employee all capabilities; both checks apply.
- During foundation define a minimal mock/test entitlement boundary; no real payments or pricing decisions. Keep provider IDs and commercial terms out of the core data model and agent. Do not store card information or make billing changes through general agent tools.
- Design for future plan/version, subscription lifecycle and usage measurement; do not overbuild a full licensing platform before validation. Define safe access behavior when status is unavailable or expires, including a separately approved export/read-access policy. A local client is not trusted for entitlement enforcement. Periodic verification and offline lease behavior remain open.
- Select a processor and actual billing policies later, before taking payments. Provider-specific merchant eligibility, legal/privacy and tax obligations must be verified then. No live billing integration without explicit founder approval and test evidence.

## Deferred scope
Separate browser client, mobile, Linux/macOS rollout, offline synchronization, fully on-prem deployment, model bundling choices, hybrid inference, marketplaces, pricing and payment selection. Revisit based on evidence, not just technical possibility.
