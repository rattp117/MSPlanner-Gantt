# Spec — Microsoft Planner → Power BI Gantt (per-bucket + combined total)

> Supersedes the prior web-app spec (`SPEC-webapp-superseded.md`). The data-layer research (Graph shapes,
> nullable dates, GUID assignments, pagination, 429, orderHint, date-synthesis, multi-plan merge) is reused
> below and re-stated for the Power BI pipeline. All browser/frappe-gantt/app-shell content from the old spec
> is discarded — Power BI replaces the rendering and host layers entirely.

## 1. Problem statement
We are delivering a **Power BI report** that visualizes tasks from one or more Microsoft Planner plans as **Gantt
charts**: one row per task, **grouped by bucket**, **plus a combined total view across all plans**, with each bar
showing **% complete**. The report is **refreshed on a schedule** so it tracks Planner without manual rework, and is
**published to the Power BI service and shared in-org**. Data is ingested in a **delegated, member-run** context (a
plan member's own access, not a tenant-wide service principal). Every task must get a bar: tasks lacking real
start/due dates have dates **synthesized in the data-prep layer** (`createdDateTime` + a default duration) and are
**flagged and counted** so they are visually distinguishable and quantified. When the source is a group with several
plans, all plans are combined into **one report** with a single grand total while remaining distinguishable by plan.
Success = a member configures the source plan(s)/group, the pipeline lands clean tabular Planner data in a store on a
schedule, and the published report shows correct per-bucket and total Gantt views with progress fill, plan
distinguishability, estimated-bar styling, and a synthesized-count surface — reproducibly.

This spec covers: the **ingestion pipeline**, the **data-prep / synthesis logic**, the **tabular data model**
(the contract equivalent to the old `GanttModel`), and the **report structure**. It does not pick the exact DAX text
or theme colors (Irine/Maya), but it fixes every behavior and shape they must satisfy.

## 2. Inputs

### 2.1 Configuration / parameters
These are pipeline + report parameters (Power Automate flow parameters, Power Query parameters, and dataset
parameters). Exactly one of `planIds` or `groupId` is the source selector.

```jsonc
{
  "tenantId": "ngowhock.onmicrosoft.com or GUID",   // Entra ID tenant (single-tenant; data source must be same tenant as PBI service)
  "source": {
    // Exactly one of planIds OR groupId must be provided.
    "planIds": ["xqQg5FS2LkCp935s-FIFm2QAFkHM"],     // one or more explicit plans
    "groupId": "02bd9fd6-8f93-4758-87c3-1fb73740a315" // OR a group → all of the group's plans (needs Group.Read.All, R1/R12)
  },
  "dataPrep": {
    "displayTimeZone": "Asia/Bangkok",   // IANA TZ for date truncation (R8); default "UTC"
    "defaultDurationDays": 7,            // synthesis duration (R6); default 7 (one week)
    "noDateStrategy": "synthesize"       // "synthesize" (default) | "exclude" (R6/R7)
  },
  "store": {
    "kind": "sharepoint-list",           // chosen store, see §3; SharePoint Online list in-tenant
    "siteUrl": "https://ngowhock.sharepoint.com/sites/PlannerReporting",
    "listName": "PlannerTasks",          // task rows (fact)
    "bucketsListName": "PlannerBuckets", // bucket dimension
    "plansListName": "PlannerPlans",     // plan dimension
    "runLogListName": "PlannerRunLog"    // one row per refresh: counts incl. synthesizedCount (R7/§5)
  },
  "refresh": {
    "flowScheduleCron": "0 */6 * * *",   // Power Automate recurrence (e.g. every 6h); pipeline-side cadence (R16)
    "datasetRefreshSchedule": "06:00,18:00 Asia/Bangkok"  // Power BI scheduled refresh times (R16)
  }
}
```

### 2.2 Upstream input shapes (Microsoft Planner, via the Power Automate Planner connector)
The connector surfaces the same underlying Graph entities. Concrete examples (trimmed):

**Plan** (`Get plan details` / `List plans for a group`):
```json
{ "id": "xqQg5FS2LkCp935s-FIFm2QAFkHM", "title": "Q2 Launch", "owner": "02bd9fd6-...-740a315" }
```

**Bucket** (`List buckets`):
```json
{ "id": "hsOf2dhOJkqyYYZEtdzDe2QAIUCR", "name": "To do",
  "planId": "xqQg5FS2LkCp935s-FIFm2QAFkHM", "orderHint": "85752723360752+" }
```

**Task** (`List tasks` — the connector paginates internally; see R3):
```json
{ "id": "01gzSlKkIUSUl6DF_EilrmQAKDhh",
  "planId": "xqQg5FS2LkCp935s-FIFm2QAFkHM",
  "bucketId": "gcrYAaAkgU2EQUvpkNNXLGQAGTtu",
  "title": "Draft the report",
  "percentComplete": 50,                          // 0..100; null → 0 (R4)
  "priority": 5,                                   // null → 5 (R4)
  "orderHint": "9223370609546166567W",
  "startDateTime": "2026-05-04T00:00:00Z",         // NULLABLE — frequently absent
  "dueDateTime":   "2026-05-15T00:00:00Z",         // NULLABLE — frequently absent
  "createdDateTime": "2026-04-25T18:36:49.24Z",    // always present; synthesis anchor (R6)
  "completedDateTime": null,
  "assignments": {                                  // GUID-keyed map of assignee user IDs
    "fbab97d0-4932-4511-b675-204639209557": {
      "@odata.type": "#microsoft.graph.plannerAssignment", "orderHint": "RWk1" } }
}
```

Notes carried from the data-layer research:
- `startDateTime` / `dueDateTime` are nullable `DateTimeOffset`, returned in UTC with a `Z` suffix (R8).
- `assignments` is a **GUID-keyed object**, not an array; assignee IDs are the object keys (R4).
- `orderHint` is a **string** sorted by Planner's order-hint comparison, not numerically (R2).
- Task lists can exceed one connector page; pagination must be exhausted (R3).

## 3. Chosen ingestion pipeline

### 3.1 Decision: **Option (a) — Power Automate → SharePoint Online list store → Power BI scheduled refresh.** CHOSEN.

```
[Microsoft Planner]
   │  Power Automate cloud flow (recurrence trigger, R16), runs AS the signed-in plan member (delegated)
   │  Planner connector: List plans (for group, R1) → List buckets → List tasks (paginated, R3)
   ▼
[Data-prep INSIDE the flow]   ← date classification + synthesis + flag/count live HERE (R5/R6/R7), not in the visual
   │  • normalize timestamps to displayTimeZone, truncate to date (R8)
   │  • classify dateStatus, synthesize start/end, set Synthesized + SynthesisBasis (R6)
   │  • write one row per task to the store; write per-bucket and per-plan dimension rows
   │  • write a RunLog row with SynthesizedCount and total task count (R7)
   ▼
[SharePoint Online lists]  (PlannerTasks fact + PlannerBuckets / PlannerPlans dims + PlannerRunLog)  — same tenant
   ▼
[Power BI dataset]  Power Query pulls the SharePoint lists → star model (§4)
   │  Scheduled refresh in the Power BI service, cloud-to-cloud OAuth2, **no gateway** (R16)
   ▼
[Power BI report]  per-bucket Gantt + combined total, % fill, plan distinguishable, estimated styling (§5)
   ▼  published to the Power BI service, shared in-org (decision #4)
```

**Where each responsibility lives:**
- **Auth:** the Power Automate Planner connection authenticates as the signed-in member (delegated). No app secret.
- **Pagination / 429 / synthesis / TZ:** inside the flow's data-prep steps (R3, R8, R5–R7, R11).
- **Synthesized flag & count:** the flow writes `Synthesized`/`SynthesisBasis` per task row and a `SynthesizedCount`
  to `PlannerRunLog` (R7). The visual only reads them; it never computes dates.
- **Refresh:** two cadences (R16) — the flow recurrence repopulates the store, and the Power BI scheduled refresh
  pulls the store. SharePoint Online is a cloud source, so service refresh needs **no on-prem gateway**.

### 3.2 Justification (delegated, member-run)
- **No gateway, no admin-hosted infrastructure.** A SharePoint Online list is a cloud data source; the Power BI
  service refreshes it directly over OAuth2 within the same tenant — no on-premises data gateway and no always-on
  machine. This is the decisive advantage for a member with no infrastructure to run.
  ([Power BI: SharePoint Online cloud refresh needs no gateway](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-scheduled-refresh))
- **Delegated auth is first-class.** The standard Planner connector signs in as the member; their own
  membership in the plan's group is exactly the access required. No tenant-wide `Tasks.Read.All` application
  consent.
- **Data-prep belongs upstream (decision #7).** A flow + store cleanly hosts the synthesis/flag/count and date
  normalization so the dataset stays a thin star model and the visual stays presentation-only.

### 3.3 Alternative considered and rejected: **Option (b) — Microsoft Graph pulled directly via Power Query (M).**
Rejected for a delegated, member-run scenario because **scheduled refresh of an OAuth2 Graph source from the Power
BI service requires either a custom connector installed on an on-premises data gateway (an always-on Windows host
the member would have to run and maintain) or a brittle hardcoded-token/anonymous arrangement that breaks on token
expiry.** Multitenant OAuth2 from the service is unsupported, and community evidence shows OAuth2 custom-connector
refresh failing hours after publish.
([Schedule refresh with OAuth2 for Graph — gateway required](https://community.fabric.microsoft.com/t5/Power-Query/Schedule-refresh-with-OAuth2-authentication-for-Grant-type-quot/td-p/1498545),
[Graph custom connector needs a gateway to refresh](https://github.com/kerski/powerquery-connector-ms-planner-rest-api))
Option (b) also pushes pagination, 429 backoff, and date synthesis into M, which is harder to test and maintain than
flow actions. It is acceptable only if the org already runs a gateway and forbids storing Planner data in SharePoint
— neither holds here.

### 3.4 Tenant-admin setup flagged (decision #5)
The pipeline is designed to minimize admin involvement, but the following are **tenant-admin** steps, called out
separately so the team can request them up front:
- **[ADMIN] `Group.Read.All` admin consent** — only required for the **group source path** (R1/R12), to list a
  group's plans. The explicit-`planIds` path needs only the member's own delegated Planner access (no admin step).
- **[ADMIN, conditional] Standard-vs-premium connector / DLP policy** — if the tenant's Power Platform DLP policy
  restricts the Planner or SharePoint connectors, an admin must allow them in the relevant environment.
- **[ADMIN, conditional] SharePoint site provisioning** — a member can usually create the SharePoint site/lists;
  if site creation is locked down, an admin must provision the `PlannerReporting` site and grant the member
  contribute access.
- **No gateway, no app registration, no client secret** is required for the chosen pipeline (this is the point of
  choosing (a)). The only credential is the member's own delegated sign-in on the Planner and SharePoint
  connections and the Power BI dataset.
- **Premium note:** Pro is sufficient. Premium/Fabric is **not required**; if the team later wants finer-grained
  refresh frequency or a dataflow tier, that is a premium consideration but out of scope here.

## 4. Data model (the contract — equivalent to the old `GanttModel`)

A **star schema** the Power BI dataset materializes from the store. This shape is the frozen contract between the
pipeline (Module A) and the report (Module B).

### 4.1 `Tasks` (fact / row table) — one row per task
| Column | Type | Source / rule |
|---|---|---|
| `TaskId` | text (PK) | task `id` |
| `PlanId` | text (FK → Plans) | task `planId` |
| `BucketId` | text (FK → Buckets) | task `bucketId`; unmatched → synthetic `(no bucket)` bucket (R4) |
| `Title` | text | task `title` |
| `Start` | date | normalized + synthesized (R5/R6/R8); always non-null under default |
| `End` | date | normalized + synthesized (R5/R6/R8); always non-null under default; `End >= Start` |
| `PercentComplete` | int 0..100 | task `percentComplete`, null→0 (R4) |
| `Priority` | int | task `priority`, null→5 (R4) |
| `Assignees` | text | semicolon-joined GUID keys of `assignments` (R4); display names out of scope |
| `AssigneeCount` | int | count of assignment keys |
| `DateStatus` | text | `complete` \| `start-only` \| `end-only` \| `synthesized` (R5/R6) |
| `Synthesized` | bool | true if `Start` and/or `End` were derived (R6); drives estimated styling |
| `SynthesisBasis` | text/null | `null` \| `created` \| `start-plus-duration` \| `due-minus-duration` (R6) |
| `Excluded` | bool | true only under `noDateStrategy="exclude"` for no-date tasks (R7); such rows carry no bar |

### 4.2 `Buckets` (dimension)
| Column | Type | Source / rule |
|---|---|---|
| `BucketId` | text (PK) | bucket `id`; globally unique across plans (R15) |
| `PlanId` | text (FK → Plans) | bucket `planId` |
| `BucketName` | text | bucket `name`; synthetic `(no bucket)` if generated (R4) |
| `BucketOrder` | int | sequential index after sorting by `orderHint` ascending within the plan (R2) |

### 4.3 `Plans` (dimension)
| Column | Type | Source / rule |
|---|---|---|
| `PlanId` | text (PK) | plan `id` |
| `PlanTitle` | text | plan `title`; keeps plans distinguishable (R15) |
| `PlanOrder` | int | order of plans in the source (explicit `planIds` order, or group listing order) (R15) |

### 4.4 `RunLog` (refresh metadata — surfaces the synthesized count)
| Column | Type | Source / rule |
|---|---|---|
| `RunId` | text/datetime (PK) | flow run timestamp; equals `GeneratedAt` |
| `GeneratedAt` | datetime | flow run time (R13: only field that varies between identical-data runs) |
| `TaskCount` | int | total tasks ingested |
| `SynthesizedCount` | int | count of `Tasks` rows where `Synthesized = true` (R7) |
| `ExcludedCount` | int | count of `Tasks` rows where `Excluded = true` (R7) |
| `PlanCount` | int | number of plans in the document |

### 4.5 Relationships
- `Tasks[PlanId]` → `Plans[PlanId]` (many-to-one, single direction).
- `Tasks[BucketId]` → `Buckets[BucketId]` (many-to-one, single direction).
- `Buckets[PlanId]` → `Plans[PlanId]` (many-to-one, single direction).
- `RunLog` is standalone (no relationship); read by a card/measure for the synthesized count.
- A standard `Date` dimension may be marked as the model date table for the time axis; `Tasks[Start]`/`Tasks[End]`
  relate to it as needed for axis filtering (Irine's call — at minimum `Start`/`End` are date-typed so the Gantt
  visual can use them directly).

### 4.6 Combined total
The **combined total view** is not a separate table; it is the `Tasks` fact with **no bucket grouping applied**
(or grouped only by plan). Each task appears exactly once across the whole model (R10), so a total Gantt that lists
all `Tasks` rows is the grand total across all plans. Plan distinguishability comes from the `Plans` relationship
(legend/color or section by `PlanTitle`).

## 5. The Power BI report

### 5.1 Visual approach (named)
**Use a marketplace/AppSource Gantt custom visual that supports per-task progress fill and a category/group field**
— specifically the **"Gantt" certified custom visual by MAQ Software** (AppSource), which natively binds Task,
Start Date, End Date, % Completion, and a Legend/Group field, and renders true progress fill on each bar.

- **Estimated-bar styling note:** native Gantt custom visuals do not expose dashed/hatched per-bar borders driven by
  a boolean. We achieve "estimated" distinction by **(i)** a conditional **data color** on the bar via the
  `Synthesized` field (e.g. estimated bars in a muted/striped-substitute color), **(ii)** an `(est.)` suffix appended
  to the task label in the data-prep layer for synthesized rows, and **(iii)** a visible **`SynthesizedCount` card**.
  If a binary color + label suffix is judged insufficient, the fallback is a **matrix/measure-driven Gantt** (bars
  drawn as data-bar-formatted measures) where full conditional formatting is available — Irine decides; the contract
  fields (`Synthesized`, `SynthesisBasis`, `(est.)` label) support either.
- **[ADMIN/POLICY] Custom-visual approval:** AppSource/marketplace custom visuals may be blocked by the
  organizational visuals tenant setting. If "Allow only certified visuals" or an org-visuals allowlist is enforced,
  an **admin must approve/add** the chosen Gantt visual (the MAQ visual is certified, which usually satisfies the
  certified-only setting). This is flagged as a tenant-admin/policy dependency (decision #5/#7).

### 5.2 Pages / visuals
1. **Page "By Bucket"** — Gantt visual with **Bucket as the grouping/legend** (and Plan as a secondary group for the
   group source). Rows are tasks; bars span `Start`→`End`; **% Completion bound to `PercentComplete`** for true fill;
   bucket order follows `BucketOrder` (R2). For a group, sections read **Plan → Bucket** (R15). A slicer on
   `PlanTitle` lets the member focus a plan; plans are color/legend-distinguishable (R15).
2. **Page "Total"** — Gantt visual listing **all tasks with no bucket grouping** (or grouped by plan only), one bar
   per task = the grand total across all plans (R10). Plan remains distinguishable via legend color on `PlanTitle`.
3. **Shared header (both pages):** a **card** showing `SynthesizedCount` ("N estimated bars") fed from `RunLog`,
   and a `GeneratedAt` "last refreshed" card (R7/§4.4).
4. **Legend / styling:** synthesized bars colored distinctly (R6/§5.1); a small legend explains the estimated color
   and the plan colors.

### 5.3 Report behavior contract
- The report computes **no dates** and **no synthesis** — it reads `Start`/`End`/`Synthesized`/`SynthesisBasis`
  straight from the model (decision #7).
- Empty plan/bucket → empty Gantt, not an error (R14).
- Published to the Power BI service and shared with an in-org audience / workspace (decision #4).

## 6. Behavior rules (R-numbered)

Restated for the Power Automate → store → Power BI pipeline. R1–R15 are adapted from the superseded data-layer
research; R16 is new (refresh).

1. **R1 — Resolve source.** If `source.planIds` is set, ingest exactly those plans. If `source.groupId` is set, list
   **every** plan in the group and ingest all of them into the one document (R15). Exactly one selector must be
   present; otherwise the flow fails with a config error and writes no partial store. Group listing requires
   `Group.Read.All` (R12, §8).
2. **R2 — Bucket ordering.** Sort each plan's buckets by `orderHint` **ascending using Planner order-hint string
   comparison** (not numeric). `BucketOrder` = sequential index from 0 after sorting, within the plan.
3. **R3 — Task pagination.** Exhaust the Planner `List tasks` pagination (the connector's continuation / `nextLink`
   equivalent) until no more pages; collect all tasks with no duplicates and no truncation.
4. **R4 — Task → row mapping.** Build one `Tasks` row per task: `PercentComplete` null→0, `Priority` null→5,
   `Assignees` = the GUID **keys** of `assignments`, `AssigneeCount` = their count, `BucketId` = `task.bucketId`.
   A task whose `bucketId` matches no fetched bucket is assigned a synthetic `(no bucket)` bucket ordered **last**
   within its plan.
5. **R5 — Date classification.** Compute `DateStatus`: `complete` (both start+due present), `start-only`,
   `end-only`, or internal `none` (neither). Normalize timestamps to **calendar dates** in `displayTimeZone`
   (default UTC), dropping the time component after TZ conversion (R8). Day-granular bars.
6. **R6 — Bar derivation & synthesis (default `synthesize`; `defaultDurationDays` default 7).** Every task gets a
   non-null `Start` and `End`:
   - `complete` → `Start`=start, `End`=due; `Synthesized=false`, `SynthesisBasis=null`.
   - `start-only` → `End = Start + defaultDurationDays`; `Synthesized=true`, `SynthesisBasis="start-plus-duration"`.
   - `end-only` → `Start = End − defaultDurationDays`; `Synthesized=true`, `SynthesisBasis="due-minus-duration"`.
   - `none` → `Start = createdDateTime` (as date), `End = Start + defaultDurationDays`; `DateStatus="synthesized"`,
     `Synthesized=true`, `SynthesisBasis="created"`.
   - Any derived endpoint sets `Synthesized=true`. Synthesized rows get an `(est.)` label suffix (§5.1).
   - `defaultDurationDays` justification: a 1-week span reads as a plausible task on a timeline without collapsing
     to a 1-day sliver; configurable. `createdDateTime` anchor places the estimate where work originated.
7. **R7 — `exclude` opt-out + count.** Under default `synthesize`, no task is ever dropped and `ExcludedCount=0`.
   Under `noDateStrategy="exclude"`, a `none` task is written with `Excluded=true` and **no bar** (it is omitted from
   the Gantt by a model filter), and `ExcludedCount` increments. `start-only`/`end-only` are still synthesized even
   under `exclude` (they have a real anchor). `SynthesizedCount` always equals the count of `Synthesized=true` rows
   and is written to `RunLog` (§4.4) for the report card.
8. **R8 — Time-zone handling.** All Planner timestamps are UTC. Convert to `displayTimeZone` **before** truncating to
   a date, so a due time of `2026-05-15T01:00:00Z` in a UTC-08:00 zone lands on `2026-05-14`. Default UTC; no
   auto-detect.
9. **R9 — Assignee identifiers.** `Assignees` holds the GUID keys only. Display-name resolution is **out of scope**
   (§9); the model stores GUIDs and `AssigneeCount`. (Reserved rule kept for parity with prior research.)
10. **R10 — Combined total (across all plans).** The total view is every `Tasks` row, each appearing **exactly
    once**, with no bucket grouping (or plan-only grouping), preserving plan order then bucket order then in-bucket
    `orderHint`. For one plan it is that plan's total; for a group it is the grand total across all plans (R15).
11. **R11 — Throttling / 429.** On HTTP 429 from the Planner connector, honor `Retry-After` (seconds) before
    retrying; if absent, exponential backoff starting 2s, doubling, max 5 attempts, cap 60s. After 5 failures the
    flow run fails as throttled and **does not overwrite** the store with partial data (R13/R16).
12. **R12 — Permission / not-found failures.** A 403 on plans/buckets/tasks = insufficient consent or the member is
    not in the plan's group; the flow surfaces a clear error naming the likely missing scope (`Tasks.Read` always;
    `Group.Read.All` on the group-listing call). A 404 = wrong plan/group ID → not-found error. Either way the run
    fails cleanly without a partial store write.
13. **R13 — Deterministic store output.** Given identical Planner data and identical config, two flow runs produce
    **identical store rows** in `Tasks`/`Buckets`/`Plans` except `RunLog.GeneratedAt`/`RunId`. Ordering of buckets
    (R2) and the total (R10) is fully determined. The store write is **transactional-equivalent**: a run either
    fully replaces the dataset rows or leaves the prior good rows in place (no half-written state, per R11/R16).
14. **R14 — Empty results.** A plan with zero tasks still yields valid (empty) per-bucket and total Gantts in the
    report — not an error. A plan with zero buckets/tasks still appears in `Plans` (R15). Flow status is success.
15. **R15 — Group combine + distinguishability.** For a group source, all plans merge into **one** model. Plans stay
    distinguishable: every `Tasks`/`Buckets` row carries `PlanId`, joined to `Plans.PlanTitle`; the report groups
    Plan → Bucket and colors by plan; one combined total spans all plans. Bucket IDs are globally unique, so no
    cross-plan collision handling is needed. `Buckets` ordered by `PlanOrder` then `orderHint`. One document per
    group — never one per plan.
16. **R16 — Refresh mechanism (two cadences).** (a) The Power Automate flow runs on a recurrence
    (`flowScheduleCron`), re-ingesting Planner and replacing the store rows (full refresh; Planner has no documented
    task delta query). (b) The Power BI dataset has a **scheduled refresh** (`datasetRefreshSchedule`) in the
    service that pulls the SharePoint lists **cloud-to-cloud over OAuth2 with no gateway**. The dataset refresh
    should be scheduled to run after the flow's typical completion so it reads fresh store rows. A failed flow run
    (R11/R12) must not corrupt the store, so a dataset refresh always reads a consistent prior-or-new snapshot.

## 7. External dependencies
- **Microsoft Planner** (via the **Power Automate Planner connector**, standard connector) — `List plans for a
  group`, `Get plan`, `List buckets`, `List tasks`. Underlying Graph v1.0 model: `startDateTime`/`dueDateTime`
  nullable `DateTimeOffset`, `assignments` GUID-keyed.
- **Power Automate** (cloud flow, recurrence trigger) — hosts ingestion + data-prep (synthesis/flag/count/TZ).
  Justification: delegated member auth, no infrastructure, native Planner + SharePoint connectors.
- **SharePoint Online** (lists, in-tenant) — the store. Justification: cloud source the Power BI service refreshes
  with no gateway over OAuth2 in the same tenant.
  ([no-gateway SharePoint refresh](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-scheduled-refresh))
- **Power BI** (Pro; Premium **not** required) — dataset (Power Query over SharePoint lists), report, scheduled
  refresh, publish/share.
- **Gantt custom visual** — **MAQ Software "Gantt" (certified, AppSource)** as the primary; matrix/measure-driven
  Gantt as the documented fallback (§5.1). Subject to the org custom-visuals policy (§5.1/§8).

## 8. Setup / permissions
- **Member-run, delegated.** All connections (Planner, SharePoint, Power BI dataset credentials) authenticate as the
  signed-in plan member. **No Entra app registration, no client secret, no application-mode consent** is required
  for the chosen pipeline.
- **Delegated scope context (for reference):** the Planner connector uses `Tasks.Read`-class delegated access (the
  member's own); the **group source path** additionally needs **`Group.Read.All`**, which **requires admin consent**.
- **Same-tenant + same-account refresh:** the SharePoint store must be in the **same tenant** as the Power BI
  service, and the dataset's SharePoint credential should be the member's account (or a shared service account for
  resilience if the member may leave).
  ([same-tenant OAuth2 requirement](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-troubleshooting-refresh-scenarios))

### Tenant-admin steps (each flagged separately — decision #5)
| # | Step | When required |
|---|---|---|
| ADMIN-1 | Grant **`Group.Read.All`** admin consent | Only for the **group** source path (R1/R12) |
| ADMIN-2 | Allow **Planner + SharePoint connectors** in the Power Platform **DLP** policy | Only if DLP restricts them |
| ADMIN-3 | Provision the **SharePoint site/lists** + grant member contribute | Only if site creation is locked down |
| ADMIN-4 | Approve the **Gantt custom visual** / adjust the org-visuals tenant setting | Only if org blocks/limits custom visuals (the certified MAQ visual usually passes "certified only") |

**No gateway and no Premium capacity are required** for the chosen pipeline.

## 9. Out of scope
- **Write-back** to Planner (create/update/complete tasks) — read-only.
- **Task details** (`description`, `checklist`, `references`) and checklist sub-rows.
- **Dependencies / critical path** — Planner has no native dependency model; not invented.
- **Recurring-task expansion** — a recurring task renders as one row; no recurrence series expansion.
- **Application-mode / unattended auth** (`Tasks.Read.All` + client secret + admin consent) — delegated only.
- **Per-plan separate reports for a group** — one combined report per group only (decision #6/R15).
- **Graph-via-Power-Query ingestion (option b)** — rejected (§3.3); not built.
- **Assignee display-name resolution** — GUIDs only (R9).
- **Time-zone auto-detection** — `displayTimeZone` is a config string; default UTC (R8/Q-TZ).
- **Delta / incremental sync** — each flow run is a full refresh (R16); no Planner delta query exists.
- **On-prem gateway, Premium/Fabric features, dataflows tier** — not required; if later wanted, separate scope.
- **Final DAX text, exact theme colors, and the binary visual-vs-matrix Gantt choice** — Irine/Maya, within the
  field contract (§4/§5).

## 10. Risks & open questions
- **Q-TZ — Display time zone.** Default `UTC`; the example config uses `Asia/Bangkok` (the org's likely locale).
  **Who decides:** user. **Default if unanswered:** UTC. *No blocker.*
- **Q-THROTTLE — Planner throttling figure.** Microsoft publishes no Planner per-app limit; R11 backoff is a safe
  default that may need tuning for very large plans. **Who:** domain/ops if it surfaces. **Default:** R11 holds.
  *No blocker.*
- **Q-VISUAL-POLICY — Custom-visual approval.** Whether the org blocks non-certified or all marketplace visuals
  determines if ADMIN-4 is needed and whether the matrix fallback (§5.1) must be the primary. **Who:** Power BI
  tenant admin. **Default:** assume the certified MAQ Gantt is allowed; if not, use the matrix/measure-driven Gantt.
  *Load-bearing for the report module's visual choice — flag to user/admin early.*
- **Q-STORE — Store choice.** SharePoint Online list is chosen for zero-gateway, member-creatable simplicity.
  Dataverse is a viable alternative if the org standardizes on it (better typing/relationships) but may need
  premium licensing per user. **Who:** user/Irine. **Default:** SharePoint list. *No blocker; the §4 contract is
  store-agnostic.*
- **Q-FLOW-LIMITS — Large-plan flow runtime.** A plan with thousands of tasks plus per-row SharePoint writes can hit
  flow action-count/runtime limits; batching or a `Filter array`/`Select` + batch-create may be needed. **Who:**
  Irine at build. **Default:** per-row create; revisit if a plan is large. *No blocker for spec.*

## 11. Module split & parallel development

**Total functionals:** 7 — (1) Ingestion flow: source resolve + paginated fetch + 429 (R1/R3/R11/R12), (2) Data-prep:
TZ normalize + classify + synthesis + flag/count (R5/R6/R7/R8), (3) Store schema + deterministic write
(R4/R13/R15 store side), (4) Refresh wiring: flow recurrence + dataset scheduled refresh (R16), (5) Power BI data
model + relationships (§4), (6) Report "By Bucket" page (§5.2.1, R2/R10/R15 view side), (7) Report "Total" page +
synthesized-count surface (§5.2.2/3, R7/R10 view side). Over the >5 threshold.

**Recommendation:** **PARALLEL** (2 modules around a frozen store-table contract).

The natural seam is the **store schema (§4.1–§4.4)**: everything upstream is Power Automate flow logic that needs no
Power BI, and everything downstream is the dataset/report that needs no live Planner. The two sides communicate only
through the frozen store tables — the report develops against **seeded fixture rows** in SharePoint (or a local
equivalent), the pipeline develops against **recorded Planner connector responses**. This is the same
contract-seam split that worked in the prior spec (data core vs. presentation), now drawn at the store boundary.

| Module | Owned ACs | Owned files / artifacts | Depends on |
|---|---|---|---|
| **A — Ingestion & data-prep pipeline** (flow, synthesis, store write, flow-side refresh) | AC1, AC2, AC3, AC4, AC5, AC6, AC7, AC8, AC8b, AC9, AC10, AC10b-model, AC11, AC12, AC13, AC15a | `pipeline\PlannerIngest.flow.json` (exported flow), `pipeline\dataprep.notes.md`, `store\schema\*.csv` (list schemas), `config.example.jsonc` | Frozen store contract (§4) |
| **B — Power BI model & report** (dataset, relationships, both pages, count surface, dataset refresh) | AC10b-view, AC14, AC15b, AC16, AC17, AC18, AC19, AC20 | `report\PlannerGantt.pbix` (or `.pbip` project), `report\model.notes.md`, `report\theme.json` | Frozen store contract (§4) + fixture rows |

> AC10b is split per the one-AC-one-module rule: **AC10b-model** (the flow writes `SynthesizedCount`) → Module A;
> **AC10b-view** (the report renders estimated styling + shows the count card) → Module B. All other ACs belong to
> exactly one module.

**Shared surface (built first, sequentially, before the two modules start):**
- The **store-table contract** of §4.1–§4.4 (`Tasks`, `Buckets`, `Plans`, `RunLog` column lists + types) as
  SharePoint list definitions, plus a small set of **frozen fixture rows**: single plan, group with 2 plans,
  one row of each `SynthesisBasis` (`created`/`start-plus-duration`/`due-minus-duration`), and an empty plan. These
  fixtures are Module B's only input and Module A's expected output, pinning the contract for both pairs.

**Integration order (after both modules complete):**
- Point the Module B dataset at the **real** SharePoint store that Module A's flow populates (replace fixtures).
- Set the dataset scheduled refresh to run after the flow recurrence (R16) and verify end-to-end: AC17/AC18/AC19
  (per-bucket + total structure, plan distinguishability, % fill) and AC20 (refresh) against a live/recorded
  ingestion.
- Publish to the service and configure in-org sharing (decision #4).

## 12. Acceptance criteria

Each criterion is one observable behavior tied to an R rule, Given/When/Then.

- **AC1 (R1):** Given config with `planIds` only, When the flow runs, Then exactly those plans are ingested. Given
  both `planIds` and `groupId` (or neither), Then the flow fails with a config error and writes no rows. *(R1)*
- **AC2 (R1/R15):** Given `groupId` only resolving to two plans, When the flow runs, Then **one** combined dataset
  is produced with both plans in `Plans`, all their buckets in `Buckets` (each tagged with `PlanId`), and one
  combined total — not one dataset per plan. *(R1, R15)*
- **AC3 (R2):** Given three buckets with `orderHint` out of insertion order, When ingested, Then `Buckets` is sorted
  by order-hint string comparison and `BucketOrder` is sequential from 0 within the plan. *(R2)*
- **AC4 (R3):** Given a tasks response split across two pages, When ingested, Then all tasks from both pages are in
  `Tasks` with none duplicated. *(R3)*
- **AC5 (R4):** Given a task, When mapped, Then `Assignees` equals the GUID keys of `assignments`, `AssigneeCount`
  matches, and `BucketId` equals `task.bucketId`. *(R4)*
- **AC6 (R4):** Given a task whose `bucketId` matches no bucket, When mapped, Then it lands in a `(no bucket)` bucket
  ordered last within its plan. *(R4)*
- **AC7 (R5):** Given tasks with (both dates / start-only / due-only / neither), When classified, Then `DateStatus`
  = `complete` / `start-only` / `end-only` / `synthesized` respectively under the default strategy. *(R5)*
- **AC8 (R6):** Given a `start-only` task with `defaultDurationDays=7`, Then `End = Start + 7d`, `Synthesized=true`,
  `SynthesisBasis="start-plus-duration"`. Given an `end-only` task, Then `Start = End − 7d`,
  `SynthesisBasis="due-minus-duration"`. *(R6)*
- **AC8b (R6):** Given `defaultDurationDays` unset, When ingested, Then the synthesized duration is **7 days**. *(R6)*
- **AC9 (R6/R7):** Given a no-date task under default `synthesize`, Then `Start = createdDateTime` date,
  `End = Start + defaultDurationDays`, `DateStatus="synthesized"`, `Synthesized=true`, `SynthesisBasis="created"`,
  `Excluded=false`, and the row is present (not dropped). *(R6, R7)*
- **AC10 (R7):** Given a no-date task with `noDateStrategy="exclude"`, Then the row has `Excluded=true`, no bar, and
  `RunLog.ExcludedCount` increments. *(R7)*
- **AC10b-model (R7):** Given K synthesized rows, When the flow runs, Then `RunLog.SynthesizedCount == K`.
  *(R7 — Module A)*
- **AC10b-view (R7/§5.1):** Given a model with K synthesized rows, When the report renders, Then synthesized bars
  are styled distinctly (estimated color + `(est.)` label) and a card shows `SynthesizedCount == K`.
  *(R7/§5.1 — Module B)*
- **AC11 (R8):** Given `dueDateTime="2026-05-15T01:00:00Z"` and `displayTimeZone` UTC-08:00, When normalized, Then
  `End == 2026-05-14`. *(R8)*
- **AC12 (R11):** Given a 429 with `Retry-After: 3`, When fetching, Then the flow waits ~3s and retries; given >5
  consecutive 429s, Then the run fails as throttled and the store is **not** overwritten with partial data.
  *(R11, R13)*
- **AC13 (R13):** Given identical Planner data and config across two flow runs, Then `Tasks`/`Buckets`/`Plans` rows
  are identical except `RunLog.GeneratedAt`/`RunId`. *(R13)*
- **AC14 (R14):** Given a plan with zero tasks, When the report renders, Then per-bucket and total Gantts are empty
  with no error and the plan still appears in `Plans`. *(R14)*
- **AC15a (R12):** Given a 403 on the tasks/group call, When the flow runs, Then it fails with a message naming the
  likely missing scope (`Tasks.Read`, plus `Group.Read.All` on the group-listing call) and writes no partial store.
  Given a 404 on the plan/group, Then a not-found error. *(R12 — Module A)*
- **AC15b (§8/R16):** Given the published dataset whose SharePoint store is in the same tenant, When scheduled
  refresh runs, Then it succeeds **without an on-prem gateway**. *(R16/§8 — Module B)*
- **AC16 (R10):** Given a group document with two plans each having tasks, When the total view is built, Then every
  task appears **exactly once**, ordered plan → bucket → in-bucket `orderHint`. *(R10)*
- **AC17 (R2/R15/§5.2.1):** Given a group document, When the "By Bucket" page renders, Then bars are grouped Plan →
  Bucket, buckets follow `BucketOrder`, and plans are color/legend-distinguishable. *(R2, R15)*
- **AC18 (R10/§5.2.2):** Given a document with N buckets across its plan(s), When the report renders, Then the
  "By Bucket" page shows tasks grouped into those N buckets and the "Total" page shows one bar per task with no
  bucket grouping (grand total). *(R10, structural)*
- **AC19 (§5/decision #2):** Given a task with `PercentComplete=50`, When its bar renders in either Gantt page,
  Then the bar shows a progress fill at ~50% of its length (true fill). *(decision #2)*
- **AC20 (R16/decision #3):** Given the flow recurrence and the dataset scheduled refresh, When both run on
  schedule, Then updated Planner data flows to the store and into the published report without manual steps, and the
  report's `GeneratedAt` card advances. *(R16, decision #3)*
