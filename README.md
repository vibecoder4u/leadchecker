# LeadChecker

LeadChecker is a multi-tenant, multi-industry AI lead acquisition and conversion platform.

## Product principle

**One shared platform, configurable industry playbooks.** We support gyms, salons, coaching institutes, clinics, shops, real estate and other service businesses without creating separate applications for each industry.

## Core workflows

1. Lead capture: website forms, CSV imports, connected systems, webhooks and approved partner integrations.
2. Prospect discovery: permitted public business data and authorized data providers. Discovered prospects must remain distinct from people who have expressed interest.
3. Qualification: configurable criteria, AI-assisted summaries and transparent lead scores.
4. Conversion: consent-aware email/WhatsApp workflows, staff tasks, appointment booking and follow-up reminders.
5. Measurement: source attribution, pipeline, response times, appointments, conversions and revenue outcomes.

## Architecture

- Multi-tenant application with tenant-scoped data access.
- Shared lead, activity, campaign, integration and analytics domain.
- Industry configuration packs for fields, qualification rules, stages, templates and workflows.
- Provider adapters for discovery, messaging, calendar, email and billing.
- Human approval and opt-out controls for outbound communications.
- AI is an assistant for classification, summarization and drafting; deterministic rules enforce permissions and workflow state.

## Initial implementation milestones

- [ ] Multi-industry product shell and demo dashboard.
- [ ] Tenant-aware database schema and row-level security.
- [ ] CSV lead import and validation.
- [ ] Configurable industry playbooks.
- [ ] Lead qualification and scoring.
- [ ] Inbound capture forms and webhooks.
- [ ] Consent-aware follow-up queue.
- [ ] Appointment and conversion tracking.
- [ ] Billing, usage limits and subscription plans.

## Development

The first release is a working product foundation with realistic demo data. External discovery, messaging and payment providers must be configured explicitly; no fake integrations or fabricated lead results are presented as live data.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/INDUSTRY_PLAYBOOKS.md](docs/INDUSTRY_PLAYBOOKS.md).
