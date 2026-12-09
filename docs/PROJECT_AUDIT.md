# SchoolFlow Existing Project Audit

## Scope inspected

Reviewed the existing Flask application, SQLite initialization and routes, templates, CSS, JavaScript, dependency manifest, run scripts, README and project guide. The initial project already had a dashboard and several backend modules, but the front end exposed only event, approval, budget, calendar and report screens. Existing module APIs were not evidence that the modules were usable end to end.

## Findings before changes

| Area | Finding |
|---|---|
| Startup | The application used a predictable fallback secret and enabled Flask debug mode when launched directly. |
| Initialization order | Running the script directly started the web server before the advanced tables were initialized, so the first dashboard request could fail with missing-table errors. |
| Authentication | Demo passwords were stored and queried as plaintext. |
| Authorization | The decision endpoint could directly change an event to Approved or Rejected without traversing both approval stages. Some authenticated routes exposed data without checking event department/ownership. |
| Event creation | Input conversions could raise server errors; venue capacity and past dates were not validated; venue conflict checks were not protected against concurrent requests. |
| Registration | There was no cancellation/attendance management and no capacity check. Duplicate registration handling and cancellation/re-registration needed explicit semantics. |
| Tasks/resources | Task status changes had no event-scope authorization; resource requests could be created without suitable role/scope checks and approval did not account for date-based inventory. |
| Expenses/documents | Amount parsing and event access needed validation; document uploads had no size limit or explicit parser error response. |
| UI/API integration | Tasks, venues/resources, registrations, documents, feedback and analytics were not connected to the primary UI. |
| Documentation | The guide described a legacy approval bypass as an accepted compatibility behavior and had incomplete production/security caveats. |

## Changes implemented

- Added additive schema migrations and password-hash migration for existing local demo databases.
- Enforced backend role and department checks for event creation, approvals, tasks, expenses, documents and event-scoped records.
- Changed both approval URLs to execute the same ordered two-stage decision logic. An event cannot be approved at the first stage.
- Added transaction-protected venue conflict validation, date/time checks, event capacity validation and robust numeric input checks.
- Added participant cancellation, registration capacity, participant export and attendance-state tracking.
- Added venue listing/admin creation and inventory management/admin creation; resource request review, inventory checks and return status.
- Added validation and data-scope checks to tasks, analytics, feedback, expenses and document uploads.
- Added a 10 MB request-size limit and explicit document extraction errors.
- Added optional Tesseract OCR for images and scanned PDF pages containing embedded images; searchable PDF text still uses pypdf.
- Added document review status, reviewer metadata, an authorized text-correction endpoint, and a review editor in the UI.
- Added conditional integration tests that run actual image and scanned-PDF OCR when Tesseract and English traineddata are installed, plus access-control and human-review tests.
- Reworked the dashboard navigation to connect the main implemented APIs and added role-aware visibility, event detail/approval history, registrant management, tasks, documents, feedback, analytics, venue/resource panels and exports.
- Added a focused `unittest` API suite and updated architecture, limitations and demo documentation.

## Remaining gaps and boundaries

This is not a feature-complete enterprise school platform. It does not include full event edit/archive flows, a Draft/Returned/Published/Ongoing/Completed lifecycle, user administration, receipt attachment or expense approval, venue editing/deletion, complete resource CRUD, registration privacy controls beyond the prototype scope, email/Teams delivery, or Microsoft tenant integration. CSRF protections, rate limiting, MFA, upload malware scanning, production database operations and formal threat modeling remain future work. OCR requires an external Tesseract installation and English language data; accuracy has not been measured, so recognized text must be reviewed.

The local dashboard and sample records are for demonstration. The supplied IEEE paper's contents and claims were not reproduced or independently verified as experimental evidence.
