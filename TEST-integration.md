# Test Report — Integration: Module A (Ingestion) + Module B (Power BI Model/Report)
# Revision 2 — Post Luna Module B revision 2

## Summary

- Total integration checks: 11
- Passed: 11
- Failed: 0
- Status: **PASS**

All 10 prior seam checks re-confirmed. The previously-failing AC10b-view `(est.)` label
suffix check now passes: `Tasks.m` derives `TaskLabel` correctly, `report-layout.md` binds
both Gantt pages to `TaskLabel`, and the stale "flow appends `(est.)`" claim is gone.
OBS-1 (missing `Plans.m`) is resolved: the file exists, reads the correct 3 columns with
correct types, and adds no re-derivation. One new non-blocking observation is raised: the
`expectedPlans` fixture key referenced by `Plans.m` in fixture mode is absent from
`expected-store-rows.json`; Luna documented this as Known Limitation 6 in `IMPL.md`.
Production (SharePoint) mode is unaffected.

---

## Test files

| Path | Tests added / re-run | Covers which ACs / seam checks |
|---|---|---|
| `TEST-integration.md` (this report — offline static analysis + fixture trace) | 11 (10 carried forward + 1 new Plans.m check) | AC10b-view (label + Plans.m), AC2, AC3, AC6, AC10b-model, AC16, AC17, AC15b, AC20, seam structure |

All checks are offline: M source analysis, fixture arithmetic replay, and cross-document
consistency review. No live Power Automate or Power BI runtime is available.

---

## AC coverage (integration-scope only)

Module-level AC coverage is in `TEST-moduleA.md` (21 tests, all PASS) and
`TEST-moduleB.md` (27 tests, all PASS). Each seam-touching AC is re-verified here at the
contract boundary.

| AC | Seam check | Result |
|---|---|---|
| AC10b-view (`(est.)` label suffix) | test_est_label_suffix_derived_in_tasks_m | PASS |
| AC10b-view (color + count card, remainder) | test_synthcount_card_and_color_seam_consistent | PASS |
| AC10b-model / AC10b-view (count agreement) | test_synthesizedcount_logic_equivalent | PASS |
| AC6 (orphan join) | test_nobucket_convention_identical | PASS |
| AC3 / AC17 (BucketOrder chain) | test_bucketorder_chain_end_to_end | PASS |
| AC16 (total page — every task once) | test_group_fixture_total_page_all_tasks_once | PASS |
| AC17 (By-Bucket grouping on group fixture) | test_group_fixture_by_bucket_plan_bucket_grouping | PASS |
| AC15b (no gateway — cross-doc) | test_no_gateway_claim_consistent_across_docs | PASS |
| AC20 (refresh ordering — cross-doc) | test_refresh_schedule_consistent_across_docs | PASS |
| (column handoff structure) | test_column_handoff_exact_match | PASS |
| (OBS-1: Plans.m column contract) | test_plans_m_reads_correct_columns_no_rederivation | PASS |

---

## Detailed test results

### test_est_label_suffix_derived_in_tasks_m
*(Previously `test_est_label_suffix_not_implemented_in_flow_or_m` — FAIL. Now PASS.)*

**What was tested:** Whether the `(est.)` label suffix required by SPEC §5.1 / R6 /
AC10b-view is implemented in the pipeline, and whether the implementation is in the
correct layer (Power Query `Tasks.m`, not the flow), with the Gantt Task role bound to
the derived column on both report pages.

**SPEC requirements:**
- SPEC §5.1: "(ii) an `(est.)` suffix appended to the task label in the data-prep layer for synthesized rows"
- SPEC R6: "Synthesized rows get an `(est.)` label suffix (§5.1)."
- SPEC §12 AC10b-view: "synthesized bars are styled distinctly (estimated color + `(est.)` label)"

**Sub-check A — `Tasks.m` derives `TaskLabel` correctly:**

`Tasks.m` step `WithTaskLabel` (lines 182–191):
```m
WithTaskLabel = Table.AddColumn(
    WithSynthesisBasis,
    "TaskLabel",
    each if [Synthesized] then [Title] & " (est.)" else [Title],
    type text
)
```
The derivation is conditional on `[Synthesized]`, which is already set by `WithSynthesized`
(`each [DateStatus] <> "complete"`). The expression is `[Title] & " (est.)"` for synthesized
rows and plain `[Title]` for non-synthesized rows. The column type is declared `type text`.

`TaskLabel` is then included in `TypedFinal` with `{ "TaskLabel", type text }`, so it
survives the final type-enforcement step.

The raw `Title` column is preserved intact in `TypedFinal` with its own entry
`{ "Title", type text }`. The contract column `Title` is undisturbed. `TaskLabel` is an
additive derived column.

**Result: PASS**

**Sub-check B — Fixture trace: 3 synthesized get suffix, 3 non-synthesized do not:**

Source: `fixtures/expected-store-rows.json`, single-plan fixture, 6 rows.

| TaskId (short) | Title | StartDateTimeRaw | DueDateTimeRaw | DateStatus | Synthesized | Expected TaskLabel | Match? |
|---|---|---|---|---|---|---|---|
| 01gz | "Draft the report" | "2026-05-04T00:00:00Z" | "2026-05-15T00:00:00Z" | complete | false | "Draft the report" | PASS |
| 02ha (start-only) | "Review slides" | "2026-05-10T00:00:00Z" | null | start-only | true | "Review slides (est.)" | PASS |
| 03ib (due-only) | "Stakeholder sign-off" | null | "2026-05-20T00:00:00Z" | end-only | true | "Stakeholder sign-off (est.)" | PASS |
| 04jc (no-dates) | "Write release notes" | null | null | synthesized | true | "Write release notes (est.)" | PASS |
| 05kd (AC11 TZ) | "Final delivery" | "2026-05-10T00:00:00Z" | "2026-05-15T01:00:00Z" | complete | false | "Final delivery" | PASS |
| 06le (orphan) | "Orphaned task" | "2026-05-01T00:00:00Z" | "2026-05-08T00:00:00Z" | complete | false | "Orphaned task" | PASS |

Exactly 3 rows (02ha, 03ib, 04jc) receive the ` (est.)` suffix. These are the same 3 rows
that `expectedRunLog.SynthesizedCount = 3` accounts for. The count and the label-suffix
set are in agreement. PASS.

**Sub-check C — `report-layout.md` binds Task role to `TaskLabel` on both pages:**

`report-layout.md` §2 (visual roles table):
```
| Task | PlannerTasks[TaskLabel] | Row label — derived column that appends " (est.)"
  for synthesized rows (SPEC §5.1 / R6 / AC10b-view). Raw Title is kept intact;
  TaskLabel is the display column. |
```

`report-layout.md` §3.1 (By-Bucket page Gantt bindings):
```
| Task | PlannerTasks[TaskLabel] |
```

`report-layout.md` §4.1 (Total page Gantt bindings):
```
| Task | PlannerTasks[TaskLabel] |
```

Both pages bind the Gantt Task role to `TaskLabel`. PASS.

**Sub-check D — Stale "flow appends `(est.)`" claim is gone:**

The prior report identified this stale claim in the old `report-layout.md` §3.5 item 2:
> "the flow appends '(est.)' to Title for synthesized tasks"

The revised `report-layout.md` §3.5 item 2 now reads:
> "Tasks.m derives PlannerTasks[TaskLabel] = Title & \" (est.)\" for synthesized rows
> (SPEC section 5.1 / R6). The Task field role is bound to TaskLabel (section 3.1), so
> the suffix appears automatically in the Gantt row label. The flow writes Title as a raw
> passthrough; the derivation lives in Tasks.m (STACK §4)."

The `report-layout.md` §6 AC10b-view mapping also explicitly states:
> "Note: the flow writes `Title` as a raw passthrough (STACK §4 contract); the `(est.)`
> derivation is entirely in `Tasks.m`."

No remaining "flow appends" claim for `(est.)`. PASS.

**Sub-check E — Flow `Title` field is still raw passthrough (was NOT modified):**

`flow/Refresh-PlannerToSharePoint.json` — `Append_Task_Row.inputs.value.Title` (line 750):
```json
"Title": "@{item()?['title']}"
```
`flow/Refresh-PlannerToSharePoint.json` — `NC_Append_Task_Row.inputs.value.Title` (line 966):
```json
"Title": "@{item()?['title']}"
```
Both are unchanged raw passthroughs. The flow contract is intact: flow writes raw `Title`;
Power Query derives `TaskLabel`. PASS.

**Overall result: PASS**

---

### test_plans_m_reads_correct_columns_no_rederivation
*(New check — previously OBS-1 "Plans.m absent". Now resolved.)*

**What was tested:** Whether `powerbi/queries/Plans.m` exists, reads exactly the 3
flow-written columns (`PlanId`, `PlanTitle`, `PlanOrder`) with correct types per
`list-schema.md` §3, and adds no re-derivation.

**File existence:** `powerbi/queries/Plans.m` — confirmed present.

**Source routing:** parameterized on `DataSource` ("sharepoint" | "fixture"), mirroring
the `Buckets.m` pattern. Production mode reads `SharePoint.Tables(SharePointSiteUrl,
[ApiVersion = 15])` and selects `PlansListName` from the navigator. PASS.

**Column selection (production path):**
```m
Table.SelectColumns(RawSource, { "PlanId", "PlanTitle", "PlanOrder" })
```
Reads exactly the 3 columns listed in `list-schema.md` §3. PASS.

**Type enforcement:**
```m
Table.TransformColumnTypes(Normalized, {
    { "PlanId",    type text },
    { "PlanTitle", type text },
    { "PlanOrder", Int64.Type }
})
```
`PlanId` → text (matches §3: "Single line of text"). `PlanTitle` → text (matches §3: "Single
line of text"). `PlanOrder` → Int64.Type (matches §3: "Number (integer, 0-based)"). PASS.

**No re-derivation:** The query adds no `Table.AddColumn` steps. Header comment states:
"DO NOT re-derive anything — the flow owns all three columns (shared-surface contract,
list-schema.md §3, STACK §4)." PASS.

**Correct fixture key reference:** Fixture mode reads `FixtureJson[expectedPlans]`. The
`fixtures/expected-store-rows.json` file does not contain an `expectedPlans` key. This
means Plans.m fixture mode would raise a Power Query error. Luna documented this in IMPL.md
Known Limitation 6. Production (SharePoint) mode is unaffected. See OBS-1 below.

**Result: PASS** (production contract is correct; fixture gap is non-blocking — see OBS-1)

---

### test_column_handoff_exact_match

**What was tested:** Every column the flow writes is consumed correctly by the M queries,
no column the model reads is missing from the flow's writes, and the addition of `TaskLabel`
did not disturb the existing column handoff.

**PlannerTasks — flow writes 11 columns, M reads 11 raw columns + derives 9:**

| Flow-written | M-read (raw) | Type match |
|---|---|---|
| `TaskId` | `TaskId` (type text) | PASS |
| `PlanId` | `PlanId` (type text) | PASS |
| `BucketId` | `BucketId` (type text) | PASS |
| `Title` | `Title` (type text) | PASS |
| `StartDateTimeRaw` | `StartDateTimeRaw` (nullable text) | PASS |
| `DueDateTimeRaw` | `DueDateTimeRaw` (nullable text) | PASS |
| `CreatedDateTimeRaw` | `CreatedDateTimeRaw` (type text) | PASS |
| `PercentComplete` | `PercentComplete` (Int64.Type) | PASS |
| `Priority` | `Priority` (Int64.Type) | PASS |
| `Assignees` | `Assignees` (type text) | PASS |
| `AssigneeCount` | `AssigneeCount` (Int64.Type) | PASS |

Derived columns added by `Tasks.m` (not in the SharePoint list):
`DateStatus`, `Start`, `End`, `Synthesized`, `SynthesisBasis`, `TaskLabel` (new), `DurationDays`,
`PercentCompleteDecimal`, `Excluded`. All 9 appear in `TypedFinal`. The addition of
`TaskLabel` is correctly placed between `SynthesisBasis` and `DurationDays` in the chain
and does not remove or rename any prior column.

**PlannerBuckets — flow writes 4 columns, Buckets.m reads 4 columns — unchanged:**

| Flow-written | M-read | Type match |
|---|---|---|
| `BucketId` | `BucketId` (type text) | PASS |
| `PlanId` | `PlanId` (type text) | PASS |
| `BucketName` | `BucketName` (type text) | PASS |
| `BucketOrder` | `BucketOrder` (Int64.Type) | PASS |

**PlannerPlans — flow writes 3 columns, Plans.m reads 3 columns:**

| Flow-written | M-read | Type match |
|---|---|---|
| `PlanId` | `PlanId` (type text) | PASS |
| `PlanTitle` | `PlanTitle` (type text) | PASS |
| `PlanOrder` | `PlanOrder` (Int64.Type) | PASS |

**PlannerRunLog — flow writes 6 columns, DAX reads 2 — unchanged:**
Flow writes `RunId`, `GeneratedAt`, `TaskCount`, `SynthesizedCount`, `ExcludedCount`,
`PlanCount`. DAX `SynthesizedCount` measure reads `PlannerRunLog[SynthesizedCount]` and
`PlannerRunLog[GeneratedAt]`. Both columns present. PASS.

**Result: PASS**

---

### test_nobucket_convention_identical

**What was tested:** The `__nobucket__{PlanId}` synthetic BucketId format is exactly
identical on the task-row side (what tasks store) and the bucket-row side (what the
synthetic bucket row carries), so the `PlannerTasks[BucketId]` → `PlannerBuckets[BucketId]`
join never breaks for orphan tasks.

**Flow `Compute_StoredBucketId` (task side, line 657):**
```
@{if(outputs('Is_BucketId_Known'), item()?['bucketId'], concat('__nobucket__', outputs('Extract_PlanId')))}
```

**Flow `Append_NoBucket_Bucket` (bucket side, line 1022):**
```
"BucketId": "@{concat('__nobucket__', outputs('Extract_PlanId'))}"
```

Both use `concat('__nobucket__', Extract_PlanId)`. Fixture confirmation: task row 06 has
`BucketId = "__nobucket__xqQg5FS2LkCp935s-FIFm2QAFkHM"` and `expectedBuckets[2]` has
`BucketId = "__nobucket__xqQg5FS2LkCp935s-FIFm2QAFkHM"`. `Tasks.m` and `Buckets.m` both
read `BucketId` as `type text` with no transformation. The join is a plain text equality
match on the same format. `TaskLabel` is derived after the column-handoff step and does not
touch `BucketId`. PASS.

**Result: PASS**

---

### test_bucketorder_chain_end_to_end

**What was tested:** The BucketOrder chain is consistent from the flow's ordinal sort
through the M read to the report Sort-by-column. Specifically: the flow computes
BucketOrder, writes it as an integer; Buckets.m reads it as-is (no re-sort); and
`report-layout.md` §0 sets Sort-by-column `BucketName = BucketOrder`.

**Flow side (R2/AC3):**
- `Sort_Buckets_By_OrderHint_Ordinal`: ordinal ascending sort on `orderHint`.
- `Build_BucketOrderMap`: assigns `BucketOrder = indexOf(sortedArray, item())` — 0-based.
- Written to `PlannerBuckets[BucketOrder]` as a number.
- Synthetic `(no bucket)` row: `BucketOrder = length(sorted array)` = count of real buckets, last.

**Buckets.m side:** reads `BucketOrder` directly as `Int64.Type`. No `List.Sort`, no
re-computation. Header comment: "DO NOT re-synthesize BucketOrder — the flow owns it
(shared-surface contract)." Unchanged from prior report.

**Report side (`report-layout.md` §0):**
- "Select `PlannerBuckets[BucketName]` → Column tools ribbon → Sort by column → `BucketOrder`."
- §3.1: Legend = `BucketName` (sorted by BucketOrder per §0).

No changes to Buckets.m or report-layout.md §0 in this revision. `TaskLabel` addition in
Tasks.m does not affect the Buckets chain.

**Result: PASS**

---

### test_synthesizedcount_logic_equivalent

**What was tested:** The flow's `SynthesizedCount` and Tasks.m's `Synthesized` column are
derived from the same logical condition, so the DAX card count and the count of styled
bars cannot disagree for any fixture.

**Flow `Compute_IsSynthesized`:**
```
@{or(empty(item()?['startDateTime']), empty(item()?['dueDateTime']))}
```
True when startDateTime OR dueDateTime is null/absent.

**Tasks.m `WithSynthesized` (unchanged):**
```m
each [DateStatus] <> "complete"
```
`DateStatus = "complete"` only when both raw dates are non-null. `Synthesized = true` when
at least one raw date is null — logically identical to the flow's condition.

**`TaskLabel` does not affect this check:** `WithTaskLabel` is derived from `[Synthesized]`
after `WithSynthesized` is computed. It consumes `Synthesized` but does not alter it.

**Verification against K=3 (single-plan fixture):**
Tasks 02 (start-only), 03 (due-only), 04 (no-dates) → Synthesized=true, TaskLabel gets
suffix. Flow counts 3 → RunLog.SynthesizedCount=3. DAX card shows 3. Styled bars=3.
Cannot disagree.

**Result: PASS**

---

### test_synthcount_card_and_color_seam_consistent

**What was tested:** The `SynthesizedCount` card and the conditional bar color (#B0BEC5)
are internally consistent across the seam.

**Card path:** Flow writes `RunLog[SynthesizedCount]` = 3 (K synthesized tasks). DAX reads
`MAX(PlannerRunLog[SynthesizedCount])` for the latest run. `report-layout.md` §3.4: card
labeled "N estimated bars" bound to `SynthesizedCount` measure. Unchanged.

**Color path:** `Tasks.m` derives `Synthesized` column. `theme.json` carries
`_synthesizedDataColor.trueSynthesized = "#B0BEC5"` (file parses as valid JSON — confirmed
in this revision). `report-layout.md` §3.5 item 1: conditional data color `Tasks[Synthesized]
= TRUE → #B0BEC5`.

Both mechanisms are consistent with the seam contract and unchanged from the prior passing
check. The new `TaskLabel` column is the third mechanism and does not interfere with the
card or color paths.

**Result: PASS**

---

### test_no_gateway_claim_consistent_across_docs

**What was tested:** `README.md` (Module A) and `report-layout.md` (Module B) agree that
scheduled dataset refresh requires no on-premises gateway, that the SharePoint store is
a same-tenant cloud source, and that the credential is OAuth2.

**README.md** (Module A): consistent — no on-prem gateway, same-tenant required, OAuth2.

**report-layout.md §6 AC15b mapping:** "SharePoint Online is a cloud source; PBI service
refreshes via OAuth2 in the same tenant. No gateway required." Unchanged in this revision.

No contradiction found. The revision did not touch the gateway-related content.

**Result: PASS**

---

### test_refresh_schedule_consistent_across_docs

**What was tested:** `README.md` and `report-layout.md` agree on the scheduled refresh
times and ordering principle.

Both documents specify 06:00 and 18:00 (Asia/Bangkok) and agree the dataset refresh runs
after the flow recurrence. `report-layout.md` §7 step 6 unchanged in this revision.
SPEC §2.1 `datasetRefreshSchedule = "06:00,18:00 Asia/Bangkok"` matches.

**Result: PASS**

---

### test_group_fixture_total_page_all_tasks_once

**What was tested:** On the group-2plan fixture, every task appears exactly once on the
Total page (AC16 / R10).

Group-2plan fixture: 5 distinct tasks across 2 plans. Flow upsert key is `TaskId`. Total
page Gantt binds Legend = `PlannerPlans[PlanTitle]`; every `PlannerTasks` row renders as
exactly one bar. The `TaskLabel` addition does not affect task count or uniqueness — it
is a per-row derived label, not a grouping field.

**Result: PASS**

---

### test_group_fixture_by_bucket_plan_bucket_grouping

**What was tested:** On the group-2plan fixture, the By-Bucket page groups correctly
(Plan → Bucket, BucketOrder follows Planner board order, plans are distinguishable) per AC17.

BucketOrder computations and task-to-bucket assignment are unchanged from the prior passing
check. The Gantt Legend on the By-Bucket page is `PlannerBuckets[BucketName]` (sorted by
BucketOrder); the Task field is now `TaskLabel`. The grouping axis (Legend) is unaffected
by the TaskLabel change. Plan distinction via PlanTitle slicer and theme palette unchanged.

**Result: PASS**

---

## Failures

None.

---

## Regressions detected

None. The 9 previously-passing seam checks all hold in this revision:

- Column handoff: `TaskLabel` is correctly additive; all 11 flow-written columns and all
  prior derived columns remain unchanged in name and type.
- `Synthesized`/`SynthesizedCount` agreement: `WithSynthesized` is unchanged; `TaskLabel`
  derives from `Synthesized` without modifying it.
- BucketOrder chain: `Buckets.m` is unchanged; `report-layout.md` §0 Sort-by-column is
  unchanged.
- Gantt binding spec: Start, Duration, `PercentCompleteDecimal`, and Legend bindings are
  unchanged on both pages. The Task role change from `Title` → `TaskLabel` is the
  intentional fix for AC10b-view, not a regression.
- `theme.json`: valid JSON; `_synthesizedDataColor.trueSynthesized = "#B0BEC5"` present.

---

## Non-blocking observations

### OBS-1: `Plans.m` fixture mode references a missing `expectedPlans` key

`Plans.m` fixture mode (line 29):
```m
PlanRows = FixtureJson[expectedPlans]
```

`fixtures/expected-store-rows.json` top-level keys: `list`, `rows`, `expectedRunLog`,
`expectedBuckets`. No `expectedPlans` key is present. If `DataSource = "fixture"` is set
in Plans.m, Power Query would raise a record-field-not-found error.

Luna has documented this in `IMPL.md` Known Limitation 6: "For offline fixture testing of
Plans.m, add an `expectedPlans` array to the fixture with the appropriate plan rows. The
Plans.m file is otherwise correct for SharePoint production mode."

Production mode (`DataSource = "sharepoint"`) is unaffected — it reads the live SharePoint
list directly. Severity: low. The fixture gap should be closed for completeness, but it
does not block the integration or the live deployment.

**Action (optional, non-blocking):** Add an `expectedPlans` array to
`fixtures/expected-store-rows.json` with the single-plan fixture plan row
(`PlanId = "xqQg5FS2LkCp935s-FIFm2QAFkHM"`, `PlanTitle = "Q2 Launch"`, `PlanOrder = 0`).

### OBS-2: `STACK.md` describes `(no bucket)` row as owned by `Buckets.m` (carried forward)

`STACK.md` §3/§4/§9 describe the synthetic `(no bucket)` row as "added in `Buckets.m`".
The actual implementation has the flow writing it and `Buckets.m` reading it passively.
Runtime behavior is correct; only `STACK.md` is stale. No functional impact. Severity:
informational.

---

## LIVE-ONLY verifications the user must perform post-deploy

The following acceptance criteria cannot be verified offline. They require a live tenant
with the flow running, the dataset published, and the Gantt visual rendered in a browser.

| # | AC | What to verify | How |
|---|---|---|---|
| L1 | AC15b | Scheduled dataset refresh succeeds without an on-prem gateway | In Power BI service → dataset settings → Data source credentials → set SharePoint OAuth2; run a manual refresh; confirm it completes without a gateway error. |
| L2 | AC19 | Gantt bars show proportional % fill | Open the "By Bucket" or "Total" page in the browser; find a task with `PercentComplete=50`; visually confirm the bar is approximately half-filled. A task with `PercentComplete=100` should be fully filled. |
| L3 | AC20 | Scheduled refresh advances `GeneratedAt` | After the flow recurrence runs (every 6h), wait for the next Power BI scheduled refresh (06:00 or 18:00 Asia/Bangkok); verify the "last refreshed" card on the report shows the new `GeneratedAt` timestamp. |
| L4 | AC17 live | "By Bucket" page renders correctly in the browser | With live data: buckets appear in the correct Planner board order; plans are color-distinguishable; the PlanTitle slicer filters correctly; the BucketName Sort-by-column is applied. |
| L5 | AC18 live | Both pages render correctly | "By Bucket" page groups tasks into N bucket sections; "Total" page shows one bar per task with no bucket grouping. |
| L6 | AC10b-view live (`(est.)` suffix) | Synthesized bars show the `(est.)` label suffix | In a live or fixture-loaded report, the Gantt row labels for synthesized tasks (Synthesized=true) should display `"<title> (est.)"`. For the fixture: "Review slides (est.)", "Stakeholder sign-off (est.)", "Write release notes (est.)". Non-synthesized tasks should show plain titles. Confirm the Task field role is bound to `TaskLabel` (not `Title`) in the visual's field well. |
| L7 | AC10b-view live (color) | Synthesized bars are visually distinct in muted blue-grey | Bars for tasks with `Synthesized=true` appear in #B0BEC5; the SynthesizedCount card shows 3 (for the single-plan fixture). |
| L8 | Publish + share | Report is accessible in-org | Publish to the Power BI service workspace; configure app sharing (or workspace sharing); confirm a colleague can open the report URL without error. |
| L9 | ADMIN-4 | Custom visual is unblocked | If the "Allow custom visuals" tenant setting is not already enabled, confirm ADMIN-4 is done before importing the `.pbiviz`. If blocked, use the matrix/measure-driven Gantt fallback documented in `report-layout.md`. |

Note: L6 was previously reported as "will not appear until the fix is applied." The fix
has been applied in Tasks.m. After connecting to a live SharePoint store or loading the
fixture (once `expectedPlans` is added), the suffix should appear in the rendered report.

---

## Recommendation

**Ready to ship.**

All 11 integration seam checks pass. The previously-failing AC10b-view `(est.)` label
suffix is now correctly implemented: `Tasks.m` derives `TaskLabel` from `Synthesized` and
`Title`; both Gantt pages on both report pages bind the Task field role to `TaskLabel`;
the stale "flow appends `(est.)`" claim is removed from `report-layout.md`; and the flow
`Title` field remains an unchanged raw passthrough as required by the store contract.

OBS-1 (missing `Plans.m`) is resolved. `Plans.m` exists, reads the correct 3 columns with
correct types, and adds no re-derivation. The one new non-blocking gap (missing
`expectedPlans` key in the fixture file for Plans.m fixture mode) is documented in IMPL.md
and does not affect production operation.

The two non-blocking observations (fixture key gap; stale `STACK.md` description) may be
addressed in a follow-up but are not blocking deployment. Live-only verifications L1–L9
above must be performed post-deploy to complete the AC10b-view visual confirmation (L6/L7)
and the refresh/gateway ACs (L1–L5, L3, L8–L9).
