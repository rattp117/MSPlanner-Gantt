# Report Layout - PlannerGantt Power BI Report (Module B)

This document is the authoritative build guide for the Power BI report in PlannerGantt.pbix.
It documents every page, visual, field binding, slicer, and styling decision so the user can
reproduce the report from scratch in Power BI Desktop and verify each acceptance criterion.
Publishing, scheduled-refresh, and sharing setup are referenced here; the step-by-step tenant
walkthrough lives in the root README.md (Module A owns that document).

---

## 0. Prerequisites - model relationships

Before placing visuals, wire the star schema in the Model view:

| From (many) | To (one) | Join column | Filter direction |
|---|---|---|---|
| PlannerTasks[PlanId] | PlannerPlans[PlanId] | PlanId | Single (Plans to Tasks) |
| PlannerTasks[BucketId] | PlannerBuckets[BucketId] | BucketId | Single (Buckets to Tasks) |
| PlannerBuckets[PlanId] | PlannerPlans[PlanId] | PlanId | Single (Plans to Buckets) |
| PlannerRunLog | (standalone - no relationship) | --- | --- |

PlannerRunLog is read only by the SynthesizedCount and GeneratedAt DAX measures
(defined in measures.dax). It has no join to the fact or dimensions.

### Sort-by-column (required before placing the Gantt)

In the Data pane, select PlannerBuckets[BucketName] -> Column tools ribbon -> Sort by column -> BucketOrder.
This makes the Legend axis follow exact Planner board order (R2 / AC17).

### Auto-date hierarchy (must disable)

For PlannerTasks[Start] and PlannerTasks[End]: in File -> Options -> Current File ->
Data Load, uncheck "Auto date/time". The microsoft/powerbi-visuals-gantt OSS visual
requires Start to be a plain date column, not a date hierarchy (STACK section 9).

---

## 1. Data source parameters (Power Query parameters)

Define these in Power Query (Home -> Manage Parameters) before wiring the source:

| Parameter | Type | Default value | Purpose |
|---|---|---|---|
| SharePointSiteUrl | Text | https://ngowhock.sharepoint.com/sites/PlannerReporting | SharePoint site root |
| DefaultDurationDays | Number | 7 | Synthesis duration (R6 / AC8b) |
| DisplayTimeZone | Text | Asia/Bangkok | IANA TZ label (informational; M uses TZOffsetHours) |
| TZOffsetHours | Number | 7 | UTC+N for date truncation (R8 / AC11) |
| TZOffsetMinutes | Number | 0 | Sub-hour TZ offset (0 for Asia/Bangkok) |
| NoDateStrategy | Text | synthesize | "synthesize" or "exclude" (R7 / AC10) |
| DataSource | Text | sharepoint | "sharepoint" (production) or "fixture" (offline test) |

To switch to offline testing: change DataSource to "fixture" and set FixturePath in each query.

---

## 2. Custom visual - microsoft/powerbi-visuals-gantt

**Visual:** microsoft/powerbi-visuals-gantt (MIT open source, STACK section 2 Q-GANTT locked).
**Import:** Power BI Desktop -> Insert -> More visuals -> Get more visuals (AppSource "Gantt
by Microsoft") OR import the signed .pbiviz from
https://github.com/microsoft/powerbi-visuals-gantt/releases.

Tenant prerequisite (ADMIN-4): the Power BI tenant-visuals setting must allow custom visuals.

**Data roles exposed by this visual:**

| Role | Field | Notes |
|---|---|---|
| Task | PlannerTasks[TaskLabel] | Row label — derived column that appends " (est.)" for synthesized rows (SPEC §5.1 / R6 / AC10b-view). Raw Title is kept intact; TaskLabel is the display column. |
| Start Date | PlannerTasks[Start] | Must be a date column, NOT a hierarchy |
| Duration | PlannerTasks[DurationDays] | Visual takes Start + Duration, NOT Start + End |
| % Completion | PlannerTasks[PercentCompleteDecimal] | Decimal 0 to 1; binding 0-100 shows no fill |
| Legend | (page-specific -- see sections 3 and 4) | Drives grouping and bar color |
| Resource | PlannerTasks[Assignees] | Optional; shows GUIDs |

Do NOT bind End -- the visual computes End internally from Start + Duration.

---

## 3. Page "By Bucket"

**Purpose:** AC17, AC18 (SPEC section 5.2.1). Tasks grouped by Bucket; bucket order follows
BucketOrder; plans are color-distinguishable; a slicer filters to one plan.

### 3.1 Gantt visual bindings

| Role | Binding |
|---|---|
| Task | PlannerTasks[TaskLabel] |
| Start Date | PlannerTasks[Start] (plain date column) |
| Duration | PlannerTasks[DurationDays] |
| % Completion | PlannerTasks[PercentCompleteDecimal] |
| Legend | PlannerBuckets[BucketName] (sorted by BucketOrder per section 0) |
| Resource | PlannerTasks[Assignees] (optional) |

Legend = BucketName gives one-bar-per-task grouping with per-bucket colors. Because
BucketName is sorted by BucketOrder, the Gantt axis and Legend follow exact Planner board
order (R2 / AC17).

### 3.2 Filters (required — AC10)

Before placing slicers, add a page-level filter that hides excluded no-date tasks from the Gantt:

1. Open the **Filters pane** (View -> Filters pane).
2. Drag `PlannerTasks[Excluded]` to the **Filters on this page** well.
3. Set filter type to **Basic filtering**, tick **False** only (or choose "is false").
4. Set the filter to **non-interactive** (lock the filter card) so end-users cannot toggle it.

This ensures that tasks written with `Excluded=true` (no-date tasks under `noDateStrategy="exclude"`) carry no bar
on the Gantt while still being present in the model (R7 / AC10). Under the default `synthesize` strategy every task
has `Excluded=false`, so the filter passes all rows through with no change.

### 3.3 Slicers

| Slicer | Field | Purpose |
|---|---|---|
| Plan filter | PlannerPlans[PlanTitle] | Focus on one plan (SPEC section 5.2.1) |
| Date Status filter | PlannerTasks[DateStatus] | Show/hide synthesized bars (AC10b-view) |

### 3.4 Header cards (shared on both pages)

| Card | Measure | Display label | Format |
|---|---|---|---|
| Synthesized count | SynthesizedCount | "N estimated bars" | Integer |
| Last refreshed | GeneratedAt | "last refreshed" | Short datetime |

The SynthesizedCount card reads PlannerRunLog[SynthesizedCount] via the DAX measure --
NOT a re-count of Tasks[Synthesized] -- so it matches the flow-authoritative figure (R7 / AC10b-view).

### 3.5 Synthesized-bar distinction (AC10b-view)

Three complementary mechanisms:

1. Data color conditional formatting: Format pane -> Data colors -> fx -> Field value ->
   PlannerTasks[Synthesized]. Set TRUE -> #B0BEC5 (from theme.json), FALSE -> auto.
2. (est.) label suffix: Tasks.m derives PlannerTasks[TaskLabel] = Title & " (est.)" for
   synthesized rows (SPEC section 5.1 / R6). The Task field role is bound to TaskLabel
   (section 3.1), so the suffix appears automatically in the Gantt row label.
   The flow writes Title as a raw passthrough; the derivation lives in Tasks.m (STACK §4).
3. SynthesizedCount card in the page header (section 3.4).
4. DateStatus slicer (section 3.3): isolate "synthesized" rows.

Color legend: add a text box or legend visual explaining:
- Muted blue-grey (#B0BEC5) = estimated bar (no real start/due date)
- Other colors = plan/bucket palette

---

## 4. Page "Total"

**Purpose:** AC16, AC18 (SPEC section 5.2.2). Grand total across all plans -- every task
exactly once, no bucket grouping; plan remains distinguishable by color.

### 4.1 Gantt visual bindings

| Role | Binding |
|---|---|
| Task | PlannerTasks[TaskLabel] |
| Start Date | PlannerTasks[Start] |
| Duration | PlannerTasks[DurationDays] |
| % Completion | PlannerTasks[PercentCompleteDecimal] |
| Legend | PlannerPlans[PlanTitle] |
| Resource | PlannerTasks[Assignees] (optional) |

Legend = PlanTitle gives each plan a distinct color (R15 / AC16). No bucket grouping --
every task appears exactly once = grand total across all plans (R10 / AC16).

Row order: plan order (PlanOrder) -> bucket order (BucketOrder) -> in-bucket orderHint.
Achieve by sorting PlannerTasks in Power Query or via the visual row-sort options.

### 4.2 Filters (required — AC10)

Apply the same page-level filter as section 3.2:

1. Open the **Filters pane** (View -> Filters pane).
2. Drag `PlannerTasks[Excluded]` to the **Filters on this page** well.
3. Set filter type to **Basic filtering**, tick **False** only (or choose "is false").
4. Lock the filter card (non-interactive) so end-users cannot remove it.

This mirrors the "By Bucket" page filter so excluded no-date tasks carry no bar on the Total
Gantt either (R7 / AC10).

### 4.3 Slicers and header cards

Same as "By Bucket" page (sections 3.3 and 3.4). Use View -> Sync slicers to synchronize
the PlanTitle slicer across both pages.

### 4.4 Synthesized-bar distinction

Same conditional data color rule as section 3.5 applied to this Gantt Data colors.

---

## 5. Empty-plan behavior (AC14)

When a plan has zero tasks, the Gantt shows an empty chart -- no rows, no bars -- without error.
The plan still appears in PlannerPlans (written by the flow), so the PlanTitle slicer lists
it and selecting it yields an empty Gantt. This satisfies AC14 / R14.

No special empty-state handling is required; it is a natural consequence of the star model.

---

## 6. AC mapping for documented/structural ACs

| AC | Satisfied by |
|---|---|
| AC10b-view | Three mechanisms in concert: (1) **TaskLabel derived in Tasks.m** — `WithTaskLabel` step computes `if [Synthesized] then [Title] & " (est.)" else [Title]`; the Gantt Task field role on both pages is bound to `PlannerTasks[TaskLabel]` (sections 3.1 and 4.1), so synthesized bars show the `(est.)` suffix in the row label. (2) **Conditional data color** — Format pane → Data colors → fx → Field value → `PlannerTasks[Synthesized]`; TRUE → #B0BEC5 (sections 3.5 and 4.4). (3) **SynthesizedCount card** — DAX measure reads `MAX(PlannerRunLog[SynthesizedCount])` from the most-recent RunLog row; displayed in the shared header on both pages (section 3.4). Note: the flow writes `Title` as a raw passthrough (STACK §4 contract); the `(est.)` derivation is entirely in `Tasks.m`. |
| AC10 | `Tasks.m` WithExcluded step sets `Excluded=true` when `NoDateStrategy="exclude"` and `DateStatus="synthesized"`. Both Gantt pages ("By Bucket" and "Total") require a **page-level filter** `PlannerTasks[Excluded] = false` in the Filters pane (sections 3.2 and 4.2). This filter omits excluded no-date tasks from the Gantt visuals while they remain in the model (R7). Under the default `synthesize` strategy every row has `Excluded=false` and the filter is a no-op. |
| AC14 | Star model join: zero tasks = zero bars; plan row in PlannerPlans present; Gantt shows empty chart. |
| AC15b | SharePoint Online is a cloud source; PBI service refreshes via OAuth2 in the same tenant. Verify in dataset settings -> Data source credentials -> SharePoint OAuth2. No gateway required. |
| AC16 | "Total" page Gantt with Legend=PlanTitle; all Tasks rows = grand total (SPEC section 4.6 / R10). Row order: PlanOrder -> BucketOrder -> in-bucket orderHint. |
| AC17 | "By Bucket" page: Legend=BucketName (sorted by BucketOrder); PlanTitle slicer; plan colors via theme palette. |
| AC18 | By-Bucket groups by BucketName (N bucket sections). Total has Legend=PlanTitle -- no bucket grouping -- one row per task. |
| AC19 | PercentCompleteDecimal=PercentComplete/100 bound to % Completion role. OSS Gantt renders fill proportional to this decimal. |
| AC20 | Flow recurrence (every 6h) repopulates SharePoint. PBI scheduled refresh (06:00+18:00 Asia/Bangkok) pulls lists; GeneratedAt card advances. No manual steps required. |

---

## 7. Publishing and scheduled refresh (reference)

Step-by-step walkthrough in root README.md. Summary:

1. Import the Gantt .pbiviz before publishing (Insert -> More visuals).
2. Set DataSource = "sharepoint" in Tasks.m, Buckets.m, and Plans.m.
3. Apply theme: View -> Themes -> Browse -> powerbi/theme.json.
4. Publish to the Power BI service workspace (File -> Publish).
5. Configure dataset credentials: dataset -> Settings -> Data source credentials -> SharePoint OAuth2.
6. Set scheduled refresh: dataset -> Settings -> Scheduled refresh -> 06:00 and 18:00 (Asia/Bangkok).
7. Share via workspace or app for in-org access.

---

## 8. Offline smoke-test

1. Set DataSource = "fixture" in Tasks.m, Buckets.m, and Plans.m.
2. In Power Query Editor, evaluate Tasks query -- confirm derived columns (including TaskLabel) match IMPL.md smoke-test trace.
3. Validate theme.json is valid JSON (see IMPL.md).
4. Revert DataSource = "sharepoint" for production.
