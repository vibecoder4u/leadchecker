# LeadChecker architecture

## Tenancy and isolation
Every customer account is a tenant. Every tenant-owned row carries `tenant_id`; API requests derive tenant identity from the authenticated session, never from an arbitrary client-supplied tenant ID. PostgreSQL row-level security is the final isolation boundary. Platform support access is explicit, audited and time-limited.

## Shared domain
- Tenant and membership
- Business profile and industry configuration
- Lead and lead source
- Consent record and communication preference
- Lead activity / timeline
- Qualification result and scoring explanation
- Campaign and follow-up task
- Appointment and conversion
- Integration connection and webhook event
- Subscription, usage and audit event

## Industry packs
An industry pack is configuration, not a separate codebase. It defines custom fields, lead stages, qualification questions, scoring weights, suggested follow-up sequences and appointment types. A tenant selects one primary pack and can add custom fields.

Initial packs: gym, salon, coaching, clinic, retail, real estate, professional services and general local business.

## Acquisition channels
1. Inbound: hosted forms, website widget, CSV import, API and signed webhooks.
2. Connected sources: explicitly authorized ad lead forms, CRM integrations, referral partners and approved provider APIs.
3. Prospect research: permitted public business records and licensed data sources, with source and collection timestamp stored.

A prospect discovered from a public source is not labelled an interested lead. It enters a separate review/prospect state until a lawful, appropriate engagement or opt-in occurs.

## Conversion and communications
- Maintain source, purpose, timestamp and channel-specific consent.
- Enforce opt-out and suppression lists before every send.
- Respect provider templates, messaging windows and local law.
- Start with draft/review mode; enable automation only after tenant approval.
- Keep retries idempotent and log provider delivery outcomes.
- Never automate unsolicited bulk messaging or scrape private consumer data.

## AI boundaries
AI can summarize, classify, extract structured fields, recommend a next action and draft a message. Deterministic application code enforces tenant access, consent, rate limits, billing, opt-outs and state transitions. AI output is validated against schemas and never directly triggers a message without policy checks.

## Provider adapters
Define interfaces for lead sources, messaging, email, calendars, AI models, payments and storage. The core domain must not depend on one vendor. Credentials are encrypted server-side and never returned to browser clients.

## Suggested deployment
- Web: Next.js or equivalent frontend.
- API: FastAPI service.
- Database: managed PostgreSQL with RLS.
- Jobs: Redis-backed worker or managed queue.
- Files: private object storage for imports/exports.
- Secrets: deployment secret store.
- Observability: structured logs, audit trail and error reporting.

## Build sequence
1. Product shell and domain model.
2. Tenant authentication and RLS.
3. CSV/import + inbound forms/webhooks.
4. Industry playbooks and deterministic lead scoring.
5. AI qualification and message drafting.
6. Consent-aware messaging adapters and task queue.
7. Appointment/conversion analytics.
8. Billing, quotas, onboarding and production hardening.
