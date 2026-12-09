# SchoolFlow Microsoft Power Platform Blueprint

**Status:** Design proposal only. This folder contains no exported Power Apps solution, Dataverse schema package or Power Automate flow. Validate this design with the supervisor and tenant administrator before implementation.

## 1. Target architecture

- **Identity:** Microsoft Entra ID; use real staff/student identity groups and avoid shared accounts.
- **App:** Power Apps Canvas app with responsive layout and role-aware navigation.
- **Data:** Dataverse is preferred when relational security and auditing are required. SharePoint lists are a lower-complexity alternative, but relationships and access rules must be deliberately designed.
- **Automation:** Power Automate cloud flows for sequential approvals, notifications and escalation.
- **Documents:** Dataverse file columns or institution-approved SharePoint libraries with least-privilege permissions.
- **Analytics:** Power BI only if licensing, tenant policy and data governance permit it.

## 2. Dataverse table proposal

Use the publisher prefix chosen by the institution (shown here as `sf_`). Use Dataverse GUID primary keys and standard created/modified metadata. Apply the institution's retention and auditing policy.

| Table | Columns (suggested types) | Relationships / constraints |
|---|---|---|
| `sf_Event` | `sf_Name` Text(120), `sf_Description` Multiline, `sf_Objectives` Multiline, `sf_Category` Choice, `sf_Department` Lookup, `sf_Start` DateTime, `sf_End` DateTime, `sf_Venue` Lookup, `sf_Organizer` User, `sf_ExpectedParticipants` Whole Number, `sf_ActualParticipants` Whole Number, `sf_Budget` Currency, `sf_Status` Choice, `sf_CurrentStage` Choice | N:1 Venue, Department and Organizer; 1:N Approval, Task, Expense, Registration, Document and Resource Request |
| `sf_Venue` | `sf_Name` Text(100), `sf_Building` Text, `sf_Capacity` Whole Number, `sf_Available` Yes/No, `sf_Facilities` Multiline | 1:N Event |
| `sf_Approval` | `sf_Event` Lookup, `sf_StageNumber` Whole Number, `sf_ApproverRole` Choice, `sf_Approver` User, `sf_Decision` Choice, `sf_Comments` Multiline, `sf_DecidedAt` DateTime, `sf_Round` Whole Number | N:1 Event; alternate key on Event + Round + StageNumber |
| `sf_Registration` | `sf_Event` Lookup, `sf_Student` User, `sf_Status` Choice, `sf_RegisteredAt` DateTime, `sf_AttendanceAt` DateTime | N:1 Event; alternate key on Event + Student |
| `sf_Resource` | `sf_Name` Text(100), `sf_TotalQuantity` Whole Number, `sf_Notes` Multiline | 1:N Resource Request |
| `sf_ResourceRequest` | `sf_Event` Lookup, `sf_Resource` Lookup, `sf_Quantity` Whole Number, `sf_Status` Choice, `sf_RequestedBy` User, `sf_ReviewedBy` User, `sf_ReturnedAt` DateTime | N:1 Event and Resource |
| `sf_Task` | `sf_Event` Lookup, `sf_Title` Text(120), `sf_Description` Multiline, `sf_Assignee` User, `sf_DueDate` Date Only, `sf_Priority` Choice, `sf_Status` Choice | N:1 Event |
| `sf_Expense` | `sf_Event` Lookup, `sf_Item` Text(120), `sf_Category` Choice, `sf_Amount` Currency, `sf_ExpenseDate` Date Only, `sf_Receipt` File, `sf_ApprovalStatus` Choice | N:1 Event |
| `sf_Feedback` | `sf_Event` Lookup, `sf_Student` User, `sf_Rating` Whole Number (1–5), `sf_Comments` Multiline | N:1 Event; alternate key Event + Student |
| `sf_Notification` | `sf_Recipient` User, `sf_Message` Multiline, `sf_Read` Yes/No, `sf_Event` Lookup, `sf_SentAt` DateTime | N:1 Event, optional |

Use a separate audit/logging design only if standard Dataverse auditing does not satisfy the institution's event retention and reporting needs. Avoid storing secrets or unnecessary student personal data.

## 3. Security role matrix

| Role | Event | Approval | Registration | Finance/resources | Audit/config |
|---|---|---|---|---|---|
| System Administrator | Organization read/write | Organization read/write | Organization read/write | Organization read/write | Organization |
| Principal | School read; permitted event fields update | Stage 2 only | Aggregated/read per policy | School read; approve finance only if policy grants | School read |
| Department Head | Department read; submit on behalf only if allowed | Stage 1 for own department | Department read | Department read; approve resource requests for own department | Department read |
| Teacher / Coordinator | Own/department create and update before approval | Read own event history | Manage own event roster | Create own-event expenses/tasks/requests | Own event read |
| Student | Approved/public event read | No access | Own registrations only | No access | No access |

Use Dataverse security roles, business units/teams, column security and ownership. Canvas-app visibility is only a usability layer, not an authorization control. Validate record ownership and department scope server-side in flows/custom APIs where required.

## 4. Power Apps screen map

1. **Home / My work:** role-filtered event summaries, assigned tasks and notification links.
2. **Event list:** search, filter and permitted event actions.
3. **Event form:** event details, venue/date availability, participant estimate and budget.
4. **Event detail:** status, schedule, participants, approvals, files, tasks, expenses and resources.
5. **Approval inbox:** current approver's queue, read-only request details, decision/comment controls.
6. **Calendar:** approved/public events; show only records the current user can read.
7. **Venue & resource administration:** admin-managed inventory and availability.
8. **Registrations & attendance:** own registration view for students; authorized roster and attendance for staff.
9. **Tasks, budget and expenses:** event-scoped management screens.
10. **Feedback and analytics:** student feedback form; aggregate reporting for permitted staff.
11. **Administration:** users/role assignment and settings, limited to tenant-approved administrators.

## 5. Power Automate flow specifications

### Flow A — Sequential event approval

- **Trigger:** Dataverse row added/updated where event status becomes `Submitted`.
- **Preconditions:** Required fields valid; venue/time check passed; no existing active approval round.
- **Actions:** Create Stage 1 row; start and wait for Department Head approval; persist reviewer, decision, comments and timestamp; if rejected, set event `Rejected` and notify organizer; if approved, create Stage 2 and start Principal approval; persist outcome; set event `Approved` only on final approval.
- **Concurrency:** Set trigger/flow concurrency deliberately; use a unique event + round + stage key and conditional updates to avoid duplicate approvals.
- **Escalation:** Send reminder after institution-configured duration; escalate only to an authorized alternate. Do not silently auto-approve.
- **Failure handling:** Scope pattern `Try / Catch / Finally`; in Catch, capture flow run ID and sanitized error, set `Automation Error` state, notify the owner/support group, and preserve the original event for retry. Never create success-shaped status after an exception.

### Flow B — Event status notifications

- Trigger on event status transition or approval-row decision.
- Notify organizer and permitted reviewers using institution-approved Outlook/Teams connectors.
- Include event title, status, stage, comments, and a deep link to the authorized app screen.
- Avoid sending sensitive student information in message bodies.

### Flow C — Event reminders

- Scheduled flow runs daily using the institution's time zone.
- Select upcoming approved events and notify organizer/assigned task owners.
- Prevent duplicate reminders with a reminder history key such as Event + reminder type + date.

### Flow D — Resource request review

- Trigger on a new resource request.
- Check requested quantity against date-overlapping approved allocations and inventory in a transaction-safe service.
- Route to designated facilities approver; allocate only after approval.
- On rejection or return, update the request and inventory allocation; notify requester.
- If inventory consistency cannot be guaranteed in a flow, use a Dataverse custom API/plugin rather than concurrent read-modify-write actions.

## 6. Example notification templates

- **Approval needed:** “Event ‘{Event Name}’ is waiting for your Stage {Stage} review. Open the SchoolFlow request to review the schedule, venue and budget.”
- **Decision recorded:** “The Stage {Stage} review for ‘{Event Name}’ is {Decision}. Reviewer comment: {Comment}. Sign in to view the full approval history.”
- **Task due:** “Task ‘{Task Title}’ for ‘{Event Name}’ is due on {Due Date}. Update its status in SchoolFlow.”
- **Event reminder:** “‘{Event Name}’ is scheduled for {Start Date/Time} at {Venue}. Check the event page for current tasks and resources.”

## 7. AI Builder document-processing proposal

Document extraction is optional and should only be introduced after supervisor and tenant-admin approval. Identify the document types, lawful purpose, data classification and retention before building a model. Use AI Builder to extract only fields needed for the event workflow; retain the original in approved storage with least privilege; show extracted values as **unverified**; require a human to confirm/edit before they influence a decision. Measure extraction quality on representative, consented test data and report limitations. No AI Builder model or accuracy result is included in this project.

## 8. Environment variables and configuration

Use Power Platform environment variables for non-secret configuration such as:

- `sf_ApprovalReminderHours` — approved reminder interval.
- `sf_OrganizerNotificationChannel` — allowed channel identifier.
- `sf_DocumentLibraryId` — institution-approved storage location reference.
- `sf_SupportGroupId` — automation failure notification target.
- `sf_SchoolTimeZone` — institution's configured time zone.

Use connection references and tenant-managed secrets/credentials for connectors. Never store client secrets, user passwords, API keys or personal credentials in app formulas, exported files or this blueprint.

## 9. Prerequisites and deployment checklist

- [ ] Supervisor and tenant administrator approve the target architecture and data classification.
- [ ] Confirm Power Apps/Power Automate/Dataverse/AI Builder licensing and connector entitlements.
- [ ] Decide Dataverse versus SharePoint based on security, relationships, scale and tenant policy.
- [ ] Define environment strategy (development, test, production), owners, DLP policies and solution publisher.
- [ ] Define Entra ID groups and least-privilege Dataverse roles; verify student data access with test identities.
- [ ] Create tables, relationships, choices, alternate keys, auditing and retention rules through a managed solution.
- [ ] Configure environment variables, connection references and approval escalation owners.
- [ ] Test overlap/quantity concurrency, duplicate flow triggers, connector failures, retries and audit records.
- [ ] Conduct accessibility and privacy reviews; test with synthetic data before authorized pilot data.
- [ ] Create managed solution deployment, rollback, backup and support procedures.
- [ ] Obtain explicit sign-off before production use.
