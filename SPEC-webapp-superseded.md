# Spec — Microsoft Planner → Gantt charts (per-bucket + total)

## 1. Problem statement
We are building a **live, interactive desktop/script app** that pulls task data from one or more Microsoft Planner plans via the Microsoft Graph API and renders it as interactive Gantt charts in the browser: **one Gantt chart per bucket** (each task = one horizontal bar / one row) plus **one combined "Total" Gantt** that overlays every task across all buckets. Success = a plan member runs the app, authenticates interactively, and the app fetches all buckets and tasks live, maps each task to a dated row, groups rows by bucket, and renders an interactive Gantt (zoom/pan, hover-for-details, true per-task progress fill) where **every task gets exactly one bar** — tasks lacking real dates have plausible dates synthesized and are visually marked as estimated, never dropped — and the model that drives the view is reproducible. When the source is a group with several plans, all of the group's plans are merged into **one combined document** with a single grand total. This spec covers data retrieval, interactive auth, data shaping, and the rendering requirements the UI must satisfy. It does **not** pick the final rendering library or the host language (Irine's decision); it specifies the contract and the interactivity/visual requirements each layer must satisfy.

## 2. Inputs

### 2.1 Configuration input
```jsonc
{
  "tenantId": "contoso.onmicrosoft.com or GUID",   // Entra ID tenant
  "clientId": "GUID of the registered app (public client; no secret)",
  "auth": {
    // Delegated interactive only (Q2 RESOLVED). No application/client-secret mode.
    "flow": "auth-code-pkce" | "device-code",       // default "auth-code-pkce"
    "redirectUri": "http://localhost:port"          // auth-code-pkce only
  },
  "source": {
    // Exactly one of planId OR groupId must be provided.
    "planId": "xqQg5FS2LkCp935s-FIFm2QAFkHM",   // single plan
    "groupId": "02bd9fd6-8f93-4758-87c3-1fb73740a315"  // all plans in a group → one combined document (Q6)
  },
  "render": {
    // Live interactive app (Q1 RESOLVED). The model is always built; the UI is always interactive.
    // A "json" dump of the GanttModel remains available for debugging/handoff, but the primary
    // deliverable is the running interactive view, not a static file.
    "displayTimeZone": "UTC",                       // R8; default UTC
    "noDateStrategy": "synthesize" | "exclude",     // default "synthesize" (Q4 RESOLVED); see R7
    "defaultDurationDays": 7,                        // synthesis duration; default 1 week (R6/R7, see note)
    "resolveAssigneeNames": false                    // R9, best-effort
  }
}
```

### 2.2 Upstream input (from Microsoft Graph — read-only)
The tool consumes three Graph collections. Concrete examples (trimmed from real Graph responses):

**Bucket** (`GET /planner/plans/{planId}/buckets`):
```json
{ "id": "hsOf2dhOJkqyYYZEtdzDe2QAIUCR", "name": "To do",
  "planId": "2txjA-BMZEq-bKi6Wfj5aGQAB1OJ", "orderHint": "85752723360752+" }
```

**Task** (`GET /planner/plans/{planId}/tasks`):
```json
{ "id": "01gzSlKkIUSUl6DF_EilrmQAKDhh",
  "planId": "xqQg5FS2LkCp935s-FIFm2QAFkHM",
  "bucketId": "gcrYAaAkgU2EQUvpkNNXLGQAGTtu",
  "title": "Draft the report",
  "percentComplete": 50,
  "priority": 5,
  "orderHint": "9223370609546166567W",
  "startDateTime": "2026-05-04T00:00:00Z",   // NULLABLE — frequently absent
  "dueDateTime": "2026-05-15T00:00:00Z",       // NULLABLE — frequently absent
  "createdDateTime": "2026-04-25T18:36:49.24Z",
  "completedDateTime": null,
  "assignments": {
    "fbab97d0-4932-4511-b675-204639209557": {
      "@odata.type": "#microsoft.graph.plannerAssignment",
      "orderHint": "RWk1" } }
}
```

## 3. Outputs

### 3.1 Intermediate data model (`GanttModel`) — the stable contract between fetch and render
The model represents **one document**. For a single `planId` it holds one plan; for a `groupId` it holds **all of the group's plans merged into one document** with a single grand total (Q6 RESOLVED). Every row is always present in a chart (synthesized when undated, Q4 RESOLVED), so `unscheduled[]` is empty under the default strategy.

```json
{
  "source": { "kind": "plan" | "group", "groupId": "02bd...|null" },
  "plans": [
    { "id": "xqQg...", "title": "Q2 Launch" }
  ],
  "generatedAt": "2026-05-22T09:00:00Z",
  "buckets": [
    {
      "id": "gcrY...", "name": "To do", "order": 0,
      "planId": "xqQg...", "planTitle": "Q2 Launch",   // bucket carries its owning plan (Q6)
      "rows": [
        {
          "taskId": "01gz...",
          "planId": "xqQg...",
          "title": "Draft the report",
          "start": "2026-05-04",          // ISO date (no time); always non-null (synthesized if needed)
          "end": "2026-05-15",            // ISO date; always non-null
          "percentComplete": 50,
          "priority": 5,
          "assignees": ["fbab97d0-...-209557"],   // GUIDs; display names optional (R9)
          "dateStatus": "complete",       // complete | start-only | end-only | synthesized
          "synthesized": false,           // true when start and/or end were derived (R6/R7); drives "estimated" styling
          "synthesisBasis": null          // null | "created" | "due-minus-duration" | "start-plus-duration"
        }
      ]
    }
  ],
  // Combined grand total across every bucket of every plan in the document.
  "total": { "rows": [ /* every row, flattened, each tagged with bucketName, planId, planTitle */ ] },
  "synthesizedCount": 0,                  // count of rows where synthesized==true (Q4 surfacing)
  "unscheduled": []                       // only populated if noDateStrategy=="exclude"; empty by default
}
```

### 3.2 Rendered output — live interactive view (Q1 RESOLVED)
The primary deliverable is a **running interactive Gantt view** served/opened by the app (a local web view: the app starts a localhost server or opens a generated HTML bundle and the user interacts in the browser). The view contains **N+1 charts**: one per bucket (buckets in `orderHint` order; for a group, grouped/sectioned by plan then bucket — see R10/R15) plus one combined **"Total"** chart spanning every plan in the document.

The view MUST support:
- **Zoom / pan** along the time axis (e.g. switch granularity day/week/month and scroll the timeline).
- **Hover (or click) details** per bar: title, plan, bucket, start, end, percentComplete, assignees, and an "estimated" marker when `synthesized==true`.
- **True per-task progress fill** — each bar visually fills to `percentComplete` (not a coarse done/active flag).
- **Bucket grouping** — bars are grouped by bucket (and, for a group document, by plan then bucket); the Total view groups all plans together.
- **Estimated-bar styling** — bars with `synthesized==true` are visually distinguished (e.g. dashed border / hatched fill / "est." badge), and the view shows a `synthesizedCount` summary so the user knows how many bars are estimated.

These are renderer-agnostic requirements: they favor an interactive renderer with native progress fill and grouping (frappe-gantt / vis-timeline class) over a static text-to-SVG renderer like Mermaid, but **the final library choice is Irine's** — any library that satisfies the five bullets above is acceptable (§7 survey).

A **`json` dump** of the `GanttModel` (the shape in §3.1) remains available as a debug/handoff side output at `./out/gantt-model-<source>-<timestamp>.json`; it is not the primary deliverable.

### 3.3 Error response (CLI / library)
```json
{ "error": { "code": "AuthError | GraphError | NotFound | Throttled | ConfigError",
             "message": "human readable",
             "httpStatus": 403, "retryAfterSeconds": null } }
```
Exit codes: 0 success, 2 config error, 3 auth error, 4 Graph/data error.

## 4. Behavior rules

1. **R1 — Resolve source.** If `source.planId` is set, fetch that one plan. If `source.groupId` is set, call `GET /groups/{groupId}/planner/plans` and process **every** returned plan, merging them into **one combined document** (Q6 RESOLVED — see R15). Exactly one of the two must be present; otherwise raise `ConfigError`. (Per-group listing requires `Group.Read.All`-class consent — see R12.)
2. **R2 — Fetch buckets.** `GET /planner/plans/{planId}/buckets`. Sort buckets by `orderHint` ascending (Planner order-hint string comparison, not numeric). Assign `order` = index after sorting.
3. **R3 — Fetch tasks.** `GET /planner/plans/{planId}/tasks`. This returns up to a service page size; follow `@odata.nextLink` until absent to collect all tasks. Do not assume a single page.
4. **R4 — Map task to row.** For each task build a `row` with `taskId`, `title`, `percentComplete` (default 0 if null), `priority` (default 5 if null), `assignees` = keys of the `assignments` object. Bucket membership is `task.bucketId`. A task whose `bucketId` matches no fetched bucket goes into a synthetic bucket named `"(no bucket)"` placed last.
5. **R5 — Date completeness classification.** Compute `dateStatus`: `complete` (both start and due present), `start-only`, `end-only`, `none`. Normalize all timestamps to **calendar dates** in the configured display time zone (default UTC) — Gantt rows are day-granular, so the time component is dropped after TZ conversion (see R8).
6. **R6 — Bar derivation & date synthesis (Q4 RESOLVED — default `synthesize`).** Every task gets a bar with a non-null `start` and `end`. `defaultDurationDays` defaults to **7** (one week) — justification: Planner buckets are typically week-grained workstreams, so a 1-week estimate reads as a plausible task span on a timeline without collapsing to a near-invisible 1-day sliver; it is configurable for teams that prefer tighter/looser estimates. Derivation by classification:
   - `complete` (both present): bar spans `start`→`end`. `synthesized=false`, `synthesisBasis=null`.
   - `start-only`: derive `end = start + defaultDurationDays`. `synthesized=true`, `synthesisBasis="start-plus-duration"`. (The real `start` is kept; only `end` is estimated.)
   - `end-only`: derive `start = end − defaultDurationDays`. `synthesized=true`, `synthesisBasis="due-minus-duration"`. (The real `end` is kept; only `start` is estimated.)
   - `none` (neither present): derive `start = createdDateTime` (date), `end = start + defaultDurationDays`. `synthesized=true`, `synthesisBasis="created"`. Set `dateStatus="synthesized"`. Justification for anchoring on `createdDateTime`: it is always present on a Planner task and places the estimated bar where the work actually originated on the timeline, which is more meaningful than anchoring on the run time (`generatedAt`).
   - Any row with a derived endpoint sets `synthesized=true` so the renderer can apply "estimated" styling (R/§3.2).
   - **Opt-out:** if `noDateStrategy=="exclude"`, R7 applies to `none` tasks instead of synthesis.
7. **R7 — `exclude` opt-out (non-default).** Only when `noDateStrategy=="exclude"`: a `none` task is omitted from charts and listed in `unscheduled[]`, and a count is shown as a footnote on the relevant chart. (`start-only`/`end-only` are still synthesized per R6 even under `exclude`, because they have a real anchor date.) Under the **default** `synthesize`, `unscheduled[]` is empty and **no task is ever dropped**. `synthesizedCount` always reflects the number of rows with `synthesized==true`.
8. **R8 — Time-zone handling.** Graph returns all timestamps in UTC (ISO 8601, `Z`). Convert to the configured display TZ before truncating to a date, so a due time of `2026-05-15T01:00:00Z` shown in a UTC-8 zone lands on May 14. Default TZ = UTC; configurable but **out of scope to auto-detect** (open question Q3).
9. **R9 — Assignee display names (optional).** `assignments` keys are user GUIDs only. Display names are not in the task payload. If `render` requests names, resolve each unique GUID once via `GET /users/{id}?$select=displayName`; cache per run; on failure fall back to the GUID. This is best-effort and must not fail the whole run.
10. **R10 — Total view (combined across all plans).** Build `total.rows` by concatenating every bucket's rows from **every plan in the document** (including synthetic/no-bucket, excluding `unscheduled`), each tagged with its `bucketName`, `planId`, and `planTitle`, preserving plan order then bucket `order` then in-bucket `orderHint` order. One row per task — a task appears exactly once in the total view. For a single-plan document this is the per-plan total; for a group document it is the **grand total across all the group's plans** (Q6 RESOLVED).
11. **R11 — Throttling / 429.** On HTTP 429, read the `Retry-After` header (seconds) and wait that long before retrying; if the header is absent, use exponential backoff starting at 2s, doubling, max 5 attempts, cap 60s. After 5 failed attempts raise `Throttled`. Planner is known to throttle aggressively and has **no published per-app limit**, so backoff is mandatory, not optional.
12. **R12 — Permission failures.** A `403` on plans/buckets/tasks means insufficient consent or the signed-in user is not a member of the underlying group. Surface as `GraphError` with `httpStatus:403` and a message naming the likely missing scope: `Tasks.Read` (always) and, on the group-listing call, `Group.Read.All`. A `404` means the plan/group ID is wrong → `NotFound`.
13. **R13 — Deterministic output.** Given identical Graph data and config, two runs produce byte-identical `GanttModel` JSON except `generatedAt`. Ordering is fully determined by R2/R10.
14. **R14 — Empty results.** A plan with zero tasks still produces a valid (empty) chart per bucket and an empty Total chart; not an error. For a group, a plan with zero buckets/tasks contributes no charts but still appears in `plans[]`.
15. **R15 — Combined-document layout for groups (Q6 RESOLVED).** When `source.kind=="group"`, all plans are merged into a single `GanttModel`/document. Plans remain **distinguishable**: every bucket and row carries `planId`/`planTitle`, and the view groups by **plan → bucket** (e.g. a plan-titled section containing that plan's per-bucket charts), with one combined **Total** chart spanning all plans. Bucket IDs are globally unique in Graph, so no cross-plan ID collision handling is needed; `buckets[]` is ordered by plan order, then by each plan's bucket `orderHint`. The app produces **one document per group**, never one-per-plan.

## 5. Interfaces (signatures)

Language-agnostic contract (Irine may bind to Python, TS, or PowerShell — signatures shown in TypeScript-style pseudocode):

```ts
// Auth layer — delegated interactive only (Q2). MSAL public-client; no secret.
interface TokenProvider {
  // flow: auth-code + PKCE (default) or device-code. Triggers interactive sign-in on first call,
  // then silent token refresh from the MSAL cache.
  getToken(scopes: string[]): Promise<string>;   // scopes: ["Tasks.Read"] (+ "Group.Read.All" for group path)
}

// Fetch layer — pure I/O, returns raw Graph shapes
interface PlannerClient {
  listPlansForGroup(groupId: string): Promise<RawPlan[]>;
  getPlan(planId: string): Promise<RawPlan>;
  listBuckets(planId: string): Promise<RawBucket[]>;          // follows nextLink
  listTasks(planId: string): Promise<RawTask[]>;              // follows nextLink, handles 429 (R11)
  resolveUserName(userId: string): Promise<string | null>;    // R9, best-effort
}

// Shape layer — pure function, no I/O (so it is unit-testable in isolation).
// Accepts one-or-many plans; for a group, pass each plan's fetched buckets+tasks and the
// builder merges them into one combined document (R10/R15).
function buildGanttModel(
  source: { kind: "plan" | "group"; groupId?: string },
  plans: Array<{ plan: RawPlan; buckets: RawBucket[]; tasks: RawTask[] }>,
  opts: { displayTimeZone: string; noDateStrategy: "synthesize" | "exclude";
          defaultDurationDays: number; }   // defaultDurationDays default 7
): GanttModel;

// Render layer — produces the live interactive view from the model (Q1).
// Returns the bundle/markup the app serves or opens; interactivity (zoom/pan, hover, progress
// fill, bucket+plan grouping, estimated styling) is the renderer's responsibility (§3.2).
function renderInteractive(model: GanttModel): RenderBundle;   // e.g. HTML+JS bundle or mounted view
function dumpModelJson(model: GanttModel): string;             // debug/handoff side output (§3.2)
```

Graph endpoints used (v1.0, base `https://graph.microsoft.com/v1.0`):
- `GET /groups/{groupId}/planner/plans`
- `GET /planner/plans/{planId}` (title)
- `GET /planner/plans/{planId}/buckets`
- `GET /planner/plans/{planId}/tasks`
- `GET /users/{userId}?$select=displayName` (optional, R9)
- `GET /planner/tasks/{taskId}/details` — **only if** description/checklist needed (out of scope by default, see §10)

## 6. Files to touch
- `C:\Users\Demo\planner-gantt\SPEC.md` — this spec (revised).
- `C:\Users\Demo\planner-gantt\src\auth.*` — `TokenProvider`: MSAL public-client, delegated auth-code+PKCE / device-code, token cache (Q2).
- `C:\Users\Demo\planner-gantt\src\plannerClient.*` — `PlannerClient`: paginated fetch + 429 handling.
- `C:\Users\Demo\planner-gantt\src\model.*` — `GanttModel` types + `buildGanttModel` (pure; multi-plan merge + date synthesis).
- `C:\Users\Demo\planner-gantt\src\render\*` — interactive renderer: builds the live view (zoom/pan, hover, progress fill, plan+bucket grouping, estimated styling) from the model, plus `dumpModelJson`.
- `C:\Users\Demo\planner-gantt\src\app.*` — **app shell**: starts the local server / opens the view, serves the model to the front end, supports a manual refresh (re-fetch + re-render).
- `C:\Users\Demo\planner-gantt\web\*` — front-end assets (HTML host page + chosen Gantt library wiring) for the interactive view.
- `C:\Users\Demo\planner-gantt\src\cli.*` — config parse, orchestration, exit codes, launches the app shell.
- `C:\Users\Demo\planner-gantt\config.example.jsonc` — config template (§2.1), no secrets committed.
- `C:\Users\Demo\planner-gantt\README.md` — app-registration / delegated-consent walkthrough + how to run the app.

## 7. External dependencies
- **Microsoft Graph REST API v1.0** — task/bucket/plan model confirmed stable; `startDateTime`/`dueDateTime` are nullable `DateTimeOffset`.
- **MSAL** (Microsoft Authentication Library) — official OAuth2/token library; **public-client, delegated flow** (auth-code+PKCE or device-code) per Q2. Pick the binding matching the chosen language (MSAL.NET, MSAL Python, MSAL.js, or the `Microsoft.Graph` PowerShell SDK which wraps it). Justification: hand-rolling interactive OAuth2 + token refresh is error-prone; MSAL is the supported path. No client secret/certificate is needed (no application mode).
- **An interactive Gantt renderer** — required (Q1), not chosen (Irine; survey below). It MUST satisfy the §3.2 interactivity requirements: zoom/pan, hover details, **true per-task progress fill**, **bucket (and plan) grouping**, and distinct **estimated-bar styling**. This favors the interactive class (frappe-gantt / vis-timeline) over static text-to-SVG (Mermaid).
- **A local app host** — to serve/open the live view (a lightweight local web server, an embedded webview, or an Electron-class shell, per the chosen language). Justification: the deliverable is a running interactive app, not a file.

### Rendering candidates (survey — Irine decides; do NOT pre-pick). Must meet §3.2.
| Library | License | Output | Progress fill | Grouping | Interactivity | Notes |
|---|---|---|---|---|---|---|
| **frappe-gantt** | MIT | interactive SVG (web) | **Native `progress`** | tasks list; grouping via custom rows | zoom (day/week/month), drag, popup | Strong fit; browser host page; group/plan sections need light wrapping. |
| **vis-timeline** | dual **MIT + Apache-2.0** | interactive HTML canvas | progress via item styling | **`groups` = bucket/plan** maps cleanly | zoom/pan native, hover tooltips | Strong fit for plan→bucket grouping; mature, heavier. |
| **DHTMLX Gantt** | GPLv2 (Std) / commercial from ~$699 | interactive web | Excellent | Excellent | Excellent | GPL contagion risk for closed source; cost for PRO. Overkill unless dependencies/critical-path wanted. |
| **Mermaid `gantt`** | MIT | text→SVG (static) | Crude (`done`/`active` only) | `section` per bucket | **None** | Does **not** meet §3.2 (no zoom/pan, no true progress fill). Out of contention for the live app; usable only as a static fallback if interactivity is later dropped. |

## 8. Acceptance criteria
- **AC1** (R1): Given config with `planId` only, When run, Then exactly that one plan is fetched. Given both `planId` and `groupId`, Then `ConfigError` (exit 2). *(covers R1)*
- **AC2** (R1/R15): Given `groupId` only with two plans, When run, Then **one combined document** is produced containing both plans in `plans[]`, every plan's buckets in `buckets[]` (each tagged with its `planId`/`planTitle`), and a single combined Total — not one document per plan. *(covers R1, R15)*
- **AC3** (R2): Given three buckets with `orderHint` values out of insertion order, When model built, Then `buckets[]` is sorted by order-hint and each `order` index is sequential from 0. *(covers R2)*
- **AC4** (R3): Given a tasks response split across two pages via `@odata.nextLink`, When fetched, Then all tasks from both pages are present and none duplicated. *(covers R3)*
- **AC5** (R4): Given a task, When mapped, Then its row's `assignees` equals the GUID keys of `assignments` and the row lands in the bucket matching `bucketId`. *(covers R4)*
- **AC6** (R4): Given a task whose `bucketId` matches no bucket, When mapped, Then it appears in a "(no bucket)" bucket ordered last. *(covers R4)*
- **AC7** (R5): Given tasks with each of (both dates / start-only / due-only / neither), When classified, Then `dateStatus` is `complete` / `start-only` / `end-only` / `synthesized` respectively under the default strategy (the internal `none` classification resolves to a synthesized row). *(covers R5)*
- **AC8** (R6): Given a `start-only` task with default `synthesize` and `defaultDurationDays=7`, Then its bar spans `start`→`start+7d` with `synthesized=true` and `synthesisBasis="start-plus-duration"`. Given an `end-only` task, Then its bar spans `end−7d`→`end` with `synthesisBasis="due-minus-duration"`. *(covers R6)*
- **AC8b** (R6): Given `defaultDurationDays` is unset, When the model is built, Then the synthesized duration is **7 days**. *(covers R6 default)*
- **AC9** (R6/R7): Given a no-date task under the **default** `synthesize`, When model built, Then it has a bar with `start=createdDateTime` date, `end=start+defaultDurationDays`, `dateStatus="synthesized"`, `synthesized=true`, `synthesisBasis="created"`, and `unscheduled[]` stays empty (task not dropped). *(covers R6, R7)*
- **AC10** (R7): Given a no-date task with the non-default `noDateStrategy="exclude"`, When model built, Then the task is absent from charts, present in `unscheduled[]`, and the chart footnote count increments. *(covers R7 opt-out)*
- **AC10b** (R7/§3.2): Given a model with K synthesized rows, When built, Then `synthesizedCount==K`, and each synthesized row is rendered with distinct "estimated" styling while non-synthesized rows are not. *(covers Q4 surfacing / §3.2 estimated styling)*
- **AC11** (R8): Given `dueDateTime="2026-05-15T01:00:00Z"` and display TZ UTC-08:00, When normalized, Then `end == "2026-05-14"`. *(covers R8)*
- **AC12** (R9): Given names requested and a user resolve returns 404, Then the row keeps the GUID and the run still succeeds. *(covers R9)*
- **AC13** (R10/R15): Given a group document with two plans, each having buckets with tasks, When the total view is built, Then every task across both plans appears exactly once in `total.rows`, tagged with `bucketName`/`planId`/`planTitle`, ordered plan-then-bucket-then-orderHint. *(covers R10, R15)*
- **AC14** (R11): Given a 429 with `Retry-After: 3`, When fetching, Then the client waits ~3s and retries; given repeated 429s past 5 attempts, Then `Throttled` (exit 4). *(covers R11)*
- **AC15** (R12): Given a 403 on tasks, Then `GraphError` with `httpStatus:403` and a message naming `Tasks.Read` (and `Group.Read.All` if the failure was on the group-listing call). Given a 404 on the plan, Then `NotFound`. *(covers R12)*
- **AC16** (R13): Given identical inputs across two runs, Then `GanttModel` JSON is identical except `generatedAt`. *(covers R13)*
- **AC17** (R14): Given a plan with zero tasks, Then output renders empty per-bucket and Total charts with exit 0. *(covers R14)*
- **AC18** (R10/R15/§3.2): Given a document with N total buckets across its plan(s), When the view renders, Then it shows N per-bucket charts (grouped by plan for a group document) plus exactly one combined "Total" chart. *(covers §3.2 structural requirement)*
- **AC19** (Q2/Auth): Given no cached token, When the app starts, Then it triggers an interactive delegated sign-in (auth-code+PKCE or device-code) requesting `Tasks.Read` (+ `Group.Read.All` only on the group path) and never requires a client secret/admin consent for `Tasks.Read`. On a subsequent run with a valid cache, Then sign-in is silent. *(covers Q2)*
- **AC20** (Q1/§3.2 interactivity): Given the rendered view, When the user changes the time granularity or scrolls the timeline, Then the chart zooms/pans without re-fetching. *(covers §3.2 zoom/pan)*
- **AC21** (Q1/§3.2 hover): Given the rendered view, When the user hovers/clicks a bar, Then a details popup shows title, plan, bucket, start, end, percentComplete, assignees, and an "estimated" marker iff `synthesized==true`. *(covers §3.2 hover details)*
- **AC22** (Q1/§3.2 progress): Given a task with `percentComplete=50`, When its bar renders, Then the bar shows a progress fill at ~50% of its length (true fill, not a binary done/active flag). *(covers §3.2 progress fill)*
- **AC23** (Q1/§3.2 grouping): Given a group document, When the view renders, Then bars are visually grouped by plan, then by bucket within each plan; the Total chart groups all plans together. *(covers §3.2 bucket+plan grouping)*

## 9. Risks & open questions
- **Q1 — Output: live app or static export? RESOLVED → LIVE INTERACTIVE APP.** The deliverable is a running app that fetches from Graph and renders an interactive Gantt (zoom/pan, hover details, true per-task progress fill, plan+bucket grouping, combined Total). Rationale retained: this adds a UI/render layer and an app shell (§6) and rules out a pure static text-to-SVG renderer; it favors an interactive renderer with native progress fill (frappe-gantt / vis-timeline class) over Mermaid, but the final library choice stays with Irine — the spec now states the rendering requirements explicitly (§3.2) so any chosen library must fit.
- **Q2 — Auth context? RESOLVED → DELEGATED, desktop/script run by a plan member.** Interactive auth-code + PKCE (or device-code) via MSAL public client; scope `Tasks.Read` (plus `Group.Read.All` only on the groupId path). No client secret and no admin consent for `Tasks.Read`. Rationale retained: a single member needs only their own delegated access. Application / `Tasks.Read.All` mode is **out of scope** now (§10).
- **Q3 — Display time zone.** OPEN. Default UTC. If users expect local-time bars, who supplies the TZ? Default: configurable string (`render.displayTimeZone`), no auto-detect. *Decision: user; default holds if unanswered. No blocker.*
- **Q4 — No-date tasks treatment? RESOLVED → SYNTHESIZE (reverses prior `exclude` default).** Every task gets a bar. Synthesis rule (R6): `none` → `start=createdDateTime`, `end=start+defaultDurationDays`; `start-only` → `end=start+defaultDurationDays`; `end-only` → `start=end−defaultDurationDays`. `defaultDurationDays` defaults to **7 (one week)** and is configurable; rationale in R6. Synthesized bars are flagged (`synthesized=true`, `synthesisBasis`), styled as "estimated", and counted (`synthesizedCount`). `exclude` is retained only as a non-default opt-out.
- **Q5 — percentComplete on the bar.** RESOLVED by Q1: the renderer MUST show a true per-task progress fill (§3.2, AC22); this removes Mermaid from contention for the live app. *No remaining open question.*
- **Q6 — Multiple plans (groupId path) layout? RESOLVED → ONE COMBINED DOCUMENT PER GROUP.** When a group has several plans, merge them into a single document/view with a combined grand Total across all the group's plans; plans stay distinguishable via `planId`/`planTitle` and plan→bucket grouping (R15). Never one-document-per-plan.
- **Q7 — Throttling figure.** OPEN. Microsoft does not publish a Planner per-app limit; the backoff in R11 is a safe default but real-world tuning may be needed for large tenants. *No blocker; default holds.*

### Auth reference (for §2 / Q2 — delegated only, RESOLVED)
| Context | Mode | Flow | Scopes | Admin consent? |
|---|---|---|---|---|
| **Desktop / script, run by a plan member (this app)** | **Delegated** | **Auth-code + PKCE (interactive) or device-code** | `Tasks.Read` (+ `Group.Read.All` only on the groupId path) | Not for `Tasks.Read`; `Group.Read.All` needs admin consent |
| Unattended service / daemon | Application | Client-credentials | `Tasks.Read.All` | **Out of scope** (§10) — listed for context only |
| Personal Microsoft account | — | — | — | **Not supported** by Planner Graph endpoints |

## 10. Out of scope
- Writing back to Planner (create/update/complete tasks) — read-only tool.
- Task **details** (`description`, `checklist`, `references`) and rendering checklist sub-items as Gantt sub-rows — fetched only if a future requirement asks; default skips `/planner/tasks/{id}/details`.
- Task **dependencies / critical path** — Planner has no native dependency model; not invented here.
- **Recurring tasks** expansion — Planner v1.0 surfaces a recurring task as a single task instance; we render it as one row and do not expand a recurrence series.
- **Application-mode / unattended auth** — `Tasks.Read.All` with a client secret/certificate and admin consent (reads all tenant plans) is out of scope (Q2 RESOLVED → delegated only). The app authenticates as the signed-in plan member.
- **Per-plan separate documents for a group** — out of scope (Q6 RESOLVED → one combined document per group). We do not emit one file/view per plan.
- **Static-only export as the deliverable** — out of scope (Q1 RESOLVED → live interactive app). A `json` model dump is a debug side output only; a static text-to-SVG (Mermaid) artifact is not produced.
- **Delta / incremental sync & background auto-refresh** — Planner offers no documented delta query for tasks; each fetch is full. The app provides a **manual refresh** (re-fetch + re-render); timed/automatic polling is out of scope.
- Choosing the final language and rendering library / app-host technology (Irine's call), provided it meets §3.2.
- Caching/persisting Graph data between runs (the MSAL token cache is the only persisted state).

## 11. Module split & parallel development

**Total functionals:** 6 — (1) Auth/token (delegated MSAL), (2) Planner fetch client (pagination + 429 + multi-plan), (3) Data shaping (`buildGanttModel`: merge + synthesis), (4) Interactive renderer (the live Gantt view), (5) App shell (host server / open view / manual refresh), (6) CLI/orchestration. Q1 added functionals (4) and (5) — the UI/render layer and app shell — pushing the count from 4 to 6, over the >5 threshold.

**Recommendation:** PARALLEL (2 modules around the shared `GanttModel` type).

The crossing-over point in this design is the `GanttModel` contract (§3.1): everything upstream of it is data/IO that needs **no browser**, and everything downstream is UI that needs **no live Graph**. With Q1 making the UI a substantial, independently testable layer (frontend wiring, zoom/pan, hover, progress fill, plan+bucket grouping, estimated styling — AC18, AC20–AC23), the two sides are now large enough and independent enough to justify two Luna+Vera pairs. They communicate only through the frozen `GanttModel` JSON: the UI develops against fixture models, the core develops against fixture Graph responses. This avoids the re-integration churn that would have hurt at 4 functionals because the split is along the one natural seam, not across it.

| Module | Owned ACs | Owned files | Depends on |
|---|---|---|---|
| **A — Fetch & Shape core** (auth, Planner client, model builder, CLI) | AC1, AC2, AC3, AC4, AC5, AC6, AC7, AC8, AC8b, AC9, AC10, AC10b (model side: flag/count), AC11, AC12, AC13, AC14, AC15, AC16, AC19 | `src\auth.*`, `src\plannerClient.*`, `src\model.*`, `src\cli.*`, `config.example.jsonc` | Shared `GanttModel` type |
| **B — Interactive view & app shell** (renderer, web assets, host) | AC10b (render side: estimated styling), AC17, AC18, AC20, AC21, AC22, AC23 | `src\render\*`, `src\app.*`, `web\*` | Shared `GanttModel` type |

> AC10b spans both modules by design (it has a model-side assertion — `synthesizedCount==K` — owned by A, and a render-side assertion — distinct estimated styling — owned by B). To keep AC ownership unambiguous per the one-AC-one-module rule, **split it**: assign the count/flag half to A and the styling half to B (or have Vera write it as two cases, AC10b-model in A and AC10b-view in B). All other ACs belong to exactly one module.

**Shared surface** (built first, sequentially, before the two modules start):
- The `GanttModel` TypeScript/JSON contract from §3.1 (types: `GanttModel`, `Bucket`, `Row`, `dateStatus`, `synthesisBasis`, `source`) plus a small set of **frozen fixture model JSON files** covering: single plan, group with 2 plans, synthesized rows of each `synthesisBasis`, empty plan. These fixtures are module B's only input and module A's expected output, so they pin the contract for both pairs.

**Integration order** (after the two modules complete):
- Wire the CLI/app shell (A) to call `renderInteractive` (B) with the real built model; replace B's fixtures with live output.
- Run the end-to-end ACs against a live (or recorded) Graph response: AC18/AC23 (structure & grouping) and AC20–AC22 (interactivity) on a model produced by A.
