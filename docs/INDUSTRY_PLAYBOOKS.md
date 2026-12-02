# Industry playbooks

All industries use the same lead lifecycle and shared services. Each pack only supplies configuration.

| Industry | Typical enquiry | Qualification signals | Conversion event |
|---|---|---|---|
| Gym / fitness | Membership or trial | Goal, preferred location, schedule, budget range | Trial attended / membership |
| Salon / beauty | Service appointment | Service, preferred stylist, date, budget range | Appointment completed |
| Coaching | Course admission | Subject, grade, mode, start date | Counselling / admission |
| Clinic | Appointment request | Department, preferred slot, new/existing patient | Appointment attended |
| Retail | Product enquiry | Product, quantity, delivery/pickup, budget | Purchase |
| Real estate | Property enquiry | Area, property type, budget, timeline | Site visit / booking |
| Professional services | Consultation | Service need, urgency, location, budget | Consultation / signed engagement |
| General local business | Product/service enquiry | Need, timing, location, budget | Sale / appointment |

## Shared stages
New → Needs review → Qualified → Contact permitted → Contacted → Engaged → Appointment / quote → Won or Lost.

A discovered prospect starts in Research, not New or Qualified. A person becomes an enquiry lead only when an inbound request, referral or other valid signal exists.

## Configuration shape
Each pack defines:
- `industry_key`
- display name and icon
- lead form fields (key, label, type, required, sensitivity)
- qualification questions
- score weights and thresholds
- pipeline stages
- appointment / conversion labels
- message templates (drafts only until approved)
- dashboard metrics

## Initial gym pack
Required: name, contact channel, enquiry source, enquiry purpose, consent status.
Optional: fitness goal, preferred branch, preferred time, membership interest, budget range.
Suggested stages: New enquiry, Contacted, Trial booked, Trial attended, Membership won, Lost.
Never infer medical or sensitive health details. Ask only what is needed for the business service.
