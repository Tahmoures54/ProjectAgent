# Project Controls Capability Matrix

This matrix separates implemented foundations from capabilities that still require engineering. It prevents marketing language from promising controls that the product does not yet execute.

| Discipline | Current verified foundation | Production acceptance still required |
|---|---|---|
| Project setup / portfolio | Tenant-scoped projects, customer dashboard, project search/status filters | Representative multi-company UAT and permission matrix |
| WBS / CBS | Hierarchical work items, contract items, cost/budget fields | WBS dictionary, coding rules, bulk validation and reconciliation |
| Baselines | Versioned snapshots, effective dates, approval and immutability controls | Baseline change authorization, audit exports and migration rehearsal |
| Progress | Daily report workflow; approved progress application; monotonic cumulative values | Rules for rework, negative progress, weighted progress and quantity reconciliation |
| EVM | PV/EV/AC, CPI/SPI, EAC/ETC/VAC/TCPI and S-Curve foundations | Validate formulas, reporting cut-offs, forecast assumptions and currency rules with project-controls SMEs |
| Actual cost | Dated ledger, draft/post/reversal, immutable posted records, currency guard | Accounting reconciliation, tax/retention/commitment treatment and backup/restore evidence |
| Contracts | Contract and item records, Excel import/export foundations | Change orders, claims, payment certificates, retention, advance recovery and approval matrix |
| EPC | Engineering / Procurement / Construction progress foundations and EPC views | Discipline deliverable registers, procurement expediting, construction quantities and commissioning handover UAT |
| Daily reporting | Draft/submission/review/approval workflow; approval gate before progress update | Offline/site capture, attachments, weather/manpower/equipment validation and audit retention |
| Concerns / actions | Categorized concerns, visibility levels, comments and action tracking | Formal risk register, scoring, response plans, escalation and closure verification |
| HSE / Quality | Concern categories can represent HSE/quality topics | Dedicated permits, observations, incidents, inspections, ITP, NCR/CAR and leading/lagging indicators |
| Schedule / CPM | FS/SS/FF/SF dependencies, signed integer lag, forward/backward pass, ES/EF/LS/LF, total float and cycle detection on calendar days; dependency graph captured in baseline snapshots | Working calendars/holidays, constraints, free float, multiple critical/near-critical path analysis, resource loading/leveling and schedule import/export |
| Resources | No complete resource-control workflow verified | Resource breakdown, labor/equipment loading, productivity, histograms and cost/resource forecasts |
| Change / Claims | No complete formal change-control workflow verified | Change request, impact analysis, approval, baseline reforecast, variation and claim register |
| Document control | No complete controlled transmittal/revision workflow verified | Document register, revision/status codes, transmittals, review cycles and superseded-document controls |
| Reports | Dashboard, EVM/S-Curve and Excel-related foundations | Signed/locked period reports, reproducible as-of snapshots, report packs and export regression tests |
| Security / tenancy | RBAC, 2FA, CSRF, company-scoped access patterns | Adversarial cross-tenant test suite, security review, session and recovery drills |
| Operations | Docker/PostgreSQL/Alembic/Gunicorn and health endpoint | TLS, automated encrypted backups, tested restore, monitoring, alerting, patching and RPO/RTO |
| Billing | Plans/subscriptions and manual-billing path; Stripe disabled by default | Payment reconciliation, entitlement expiry, idempotent webhooks if enabled, refunds and invoice/legal review |

## Non-negotiable calculation and audit rules

1. Unknown is not zero. Missing baseline, PV, or AC evidence must remain explicitly unavailable.
2. Approved baselines and posted cost documents are immutable; corrections create traceable successor/reversal records.
3. Historical reports must use the baseline effective at the report date and must not include costs posted after the historical reporting cut-off.
4. All reads and writes must be scoped to the authenticated tenant and authorized project membership.
5. A submitted daily report must not alter project progress until an authorized reviewer approves it.
6. Currency totals must never combine unlike currencies without an explicit, dated FX conversion policy.
7. A dashboard KPI must disclose its data basis and must not imply a live/verified value when it is illustrative.

## Recommended implementation order

1. Close production operations gates: PostgreSQL CI, migration rehearsal, backup/restore, TLS, monitoring and tenant-isolation tests.
2. Complete schedule engine: activities, relationships, calendars, critical path and float; then time-phased PV.
3. Complete project cost controls: commitments, accruals, payment certificates, cash flow and forecast reconciliation.
4. Add formal change, risk, document-control and HSE/quality workflows.
5. Add resource planning and commissioning / handover dossiers.
6. Run end-to-end EPC UAT with a realistic anonymized project dataset before enabling customer onboarding.


**CPM v2 control boundary:** the engine supports FS/SS/FF/SF relationships and signed integer lag using calendar days, and draft baselines snapshot the dependency graph so approved snapshots remain immutable. Working calendars/holidays, constraints, free float, resource loading/leveling and schedule import/export are not implemented. CPM output remains planning analysis until calendar-aware schedule updates, independent calculation validation and contractual schedule UAT are complete.
