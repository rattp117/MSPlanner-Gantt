# Test Report — Module B: Power BI Model & Report

> Spec reference: SPEC.md §4, §5, §6, §12 (ACs in scope listed below).
> Artifacts tested: `powerbi\queries\Tasks.m`, `powerbi\queries\Buckets.m`,
> `powerbi\measures.dax`, `powerbi\report-layout.md`, `powerbi\theme.json`.
> Input fixture: `fixtures\expected-store-rows.json` + `fixtures\buckets-graph-orderhint.json`.
> Verification method: independent arithmetic trace (PowerShell) against fixture data;
> static analysis of M/DAX/JSON artifacts; structural review of report-layout.md.
> No live Power BI Desktop runtime available; derivation logic verified offline.
> Re-run scope: full re-test after Luna's AC10 fix to `powerbi\report-layout.md`.

---

## Summary

- **Total tests:** 27
- **Passed:** 27
- **Failed:** 0
- **Status: PASS**

---

## Test files

| Path | Tests added | Covers ACs |
|---|---|---|
| `powerbi\queries\Tasks.m` | 16 (derivation trace + formula checks) | AC7, AC8, AC8b, AC9, AC10 (flag), AC11, AC19 |
| `powerbi\queries\Buckets.m` | 2 | AC17 (Sort-by-column support) |
| `powerbi\measures.dax` | 2 | AC10b-view (SynthesizedCount reads RunLog) |
| `powerbi\report-layout.md` | 6 | AC10 (no-bar filter), AC10b-view, AC14, AC15b, AC16, AC17, AC18, AC20 |
| `powerbi\theme.json` | 1 | AC10b-view (synthesized color) |

---

## AC coverage

### AC7 (R5 — DateStatus classification)
**Test:** `test_datestatus_complete_both_dates`, `test_datestatus_startonly`, `test_datestatus_endonly`, `test_datestatus_synthesized_nodates`

Independent trace against all 6 fixture rows using fixture `expected-store-rows.json`.

| Task | Raw inputs | Expected DateStatus | Derived | Result |
|---|---|---|---|---|
| 01 (both-dates) | StartRaw=2026-05-04, DueRaw=2026-05-15 | `complete` | `complete` | PASS |
| 02 (start-only) | StartRaw=2026-05-10, DueRaw=null | `start-only` | `start-only` | PASS |
| 03 (due-only) | StartRaw=null, DueRaw=2026-05-20 | `end-only` | `end-only` | PASS |
| 04 (no-dates) | StartRaw=null, DueRaw=null | `synthesized` | `synthesized` | PASS |
| 05 (AC11 TZ) | StartRaw=2026-05-10, DueRaw=2026-05-15T01:00:00Z | `complete` | `complete` | PASS |
| 06 (orphan) | StartRaw=2026-05-01, DueRaw=2026-05-08 | `complete` | `complete` | PASS |

SPEC R5 internal `none` is exposed as `"synthesized"` — confirmed in Tasks.m step 3 comment and formula.

**AC7 → PASS**

---

### AC8 (R6 — start-only and end-only synthesis, defaultDurationDays=7)
**Test:** `test_startonly_end_equals_start_plus_7`, `test_endonly_start_equals_end_minus_7`, `test_startonly_synthesisbasis`, `test_endonly_synthesisbasis`

Independent arithmetic (DefaultDurationDays=7, UTC+7):

| Task | DateStatus | Start | End | DurationDays | SynthesisBasis | Synthesized |
|---|---|---|---|---|---|---|
| 02 (start-only) | start-only | 2026-05-10 | 2026-05-17 | 7 | start-plus-duration | true |
| 03 (end-only) | end-only | 2026-05-13 | 2026-05-20 | 7 | due-minus-duration | true |

Arithmetic check:
- Task 02: `DueRaw=null` → `End = 2026-05-10 + 7 = 2026-05-17`. Correct.
- Task 03: `StartRaw=null`, `DueRaw=2026-05-20` → `Start = 2026-05-20 − 7 = 2026-05-13`. Correct.

Tasks.m code (WithStart/WithEnd steps) implements exactly these formulas. `Date.AddDays([_dueDate], -DefaultDurationDays)` for end-only and `Date.AddDays([Start], DefaultDurationDays)` for start-only.

**AC8 → PASS**

---

### AC8b (R6 — default duration is 7 days when parameter unset)
**Test:** `test_default_duration_days_is_7`

Tasks.m declares `DefaultDurationDays = 7` as a hardcoded parameter default at the top of the let block. This is the value used in all synthesis branches. Verified directly in `powerbi\queries\Tasks.m` line 15.

**AC8b → PASS**

---

### AC9 (R6/R7 — no-date task: Start=createdDateTime date, End=Start+7, DateStatus=synthesized, Excluded=false)
**Test:** `test_nodate_start_equals_created_date`, `test_nodate_end_equals_start_plus_7`, `test_nodate_datestatus_synthesized`, `test_nodate_excluded_false_under_synthesize`

Task 04 (no dates), fixture `CreatedDateTimeRaw = "2026-04-28T14:22:11.00Z"`, UTC+7:
- Local datetime: 2026-04-28T21:22:11+07:00 → date = **2026-04-28**
- `Start = 2026-04-28` (createdDateTime date after TZ conversion)
- `End = 2026-04-28 + 7 = 2026-05-05`
- `DateStatus = "synthesized"`, `Synthesized = true`, `SynthesisBasis = "created"`, `Excluded = false`

All values match IMPL.md smoke-test trace. Tasks.m "synthesized" branch: `Start=[_createdDate]`, `End=Date.AddDays([Start], DefaultDurationDays)`, `SynthesisBasis="created"`.

**AC9 → PASS**

---

### AC10 (R7 — noDateStrategy="exclude": Excluded=true for no-date tasks, no bar)

#### Sub-test A: `test_excluded_true_only_for_nodates_under_exclude_strategy`

Tasks.m `WithExcluded` formula (line 206): `NoDateStrategy = "exclude" and [DateStatus] = "synthesized"`.

Verified for all four date-status classes under both strategies:

| DateStatus | Under synthesize | Under exclude | Expected under exclude |
|---|---|---|---|
| complete | false | false | false — PASS |
| start-only | false | false | false — PASS (SPEC R7: start-only still synthesized, has real anchor) |
| end-only | false | false | false — PASS |
| synthesized (no-date) | false | true | true — PASS |

Tasks.m was NOT changed from the previously passing state. The `WithExcluded` step and `TypedFinal` type cast are identical to the prior run.

#### Sub-test B: `test_excluded_nobar_filter_documented_in_report_layout`

**PASS (was FAIL — fix confirmed).**

Luna added explicit page-level filter instructions and an AC10 row to the section 6 mapping table. Verification detail:

1. **Section 3.2 — "By Bucket" page filter (lines 100–111):**
   A new `### 3.2 Filters (required — AC10)` subsection instructs the user to open the Filters pane, drag `PlannerTasks[Excluded]` to "Filters on this page," set to Basic filtering / tick False only, and lock the card as non-interactive. References R7 / AC10. Explicitly states: "tasks written with `Excluded=true` ... carry no bar on the Gantt." Confirmed present.

2. **Section 4.2 — "Total" page filter (lines 169–179):**
   A new `### 4.2 Filters (required — AC10)` subsection applies the identical four-step instruction to the Total page Gantt. States: "excluded no-date tasks carry no bar on the Total Gantt either (R7 / AC10)." Confirmed present.

3. **Section 6 AC mapping table — AC10 row (line 206):**
   The AC10 row now reads: "`Tasks.m` WithExcluded step sets `Excluded=true` when `NoDateStrategy="exclude"` and `DateStatus="synthesized"`. Both Gantt pages ("By Bucket" and "Total") require a **page-level filter** `PlannerTasks[Excluded] = false` in the Filters pane (sections 3.2 and 4.2). This filter omits excluded no-date tasks from the Gantt visuals while they remain in the model (R7). Under the default `synthesize` strategy every row has `Excluded=false` and the filter is a no-op."
   The row covers the full end-to-end chain: Tasks.m sets Excluded → report filters it out → no bar. Confirmed present.

4. **Tasks.m unchanged:** The `WithExcluded` step (Tasks.m line 199–208) and surrounding steps are unchanged from the prior passing run. No formula was altered. Confirmed by direct read.

5. **Subsection numbering cross-references — no broken references:**
   All internal section cross-references verified:
   - Section 3.5 line 138: "section 3.4" → Header cards — correct (was 3.3 before the new 3.2 Filters subsection was inserted, but it is now renumbered to 3.4 consistently throughout).
   - Section 3.5 line 139: "section 3.3" → Slicers — correct.
   - Section 4.2 line 171: "Apply the same page-level filter as section 3.2" → By Bucket Filters subsection — correct.
   - Section 4.3 line 183: "sections 3.3 and 3.4" → Slicers and Header cards — correct.
   - Section 4.4 line 188: "section 3.5" → Synthesized-bar distinction — correct.
   - Section 6 AC10 line 206: "sections 3.2 and 4.2" → both Filters subsections — correct.

**AC10 → PASS**

---

### AC10b-view (R7/§5.1 — synthesized bars styled distinctly + card shows SynthesizedCount=K)
**Test:** `test_synthesized_bar_conditional_color_documented`, `test_est_label_suffix_documented`, `test_synthesized_count_card_documented`, `test_synthesized_count_dax_reads_runlog`

1. **Conditional data color:** `report-layout.md` §3.5 documents the mechanism: "Format pane → Data colors → fx → Field value → PlannerTasks[Synthesized]. Set TRUE → #B0BEC5, FALSE → auto". `theme.json` carries the reference color `#B0BEC5` under `_synthesizedDataColor.trueSynthesized`. PASS.

2. **`(est.)` label suffix:** `report-layout.md` §3.5 item 2 states "the flow appends '(est.)' to Title for synthesized tasks (SPEC section 5.1 / R6). Shown automatically in the Task field." PASS.

3. **SynthesizedCount card:** `report-layout.md` §3.4 documents "Synthesized count | SynthesizedCount | 'N estimated bars' | Integer". PASS.

4. **DAX reads RunLog, not Tasks re-count:** `measures.dax` `SynthesizedCount` uses `MAX(PlannerRunLog[SynthesizedCount])` filtered to the latest run via `MAXX(PlannerRunLog, PlannerRunLog[GeneratedAt])`. Does NOT re-count `Tasks[Synthesized]`. Matches SPEC §4.4 / R7. PASS.

5. **SynthesizedCount = K=3 for fixture:** Fixture `expectedRunLog.SynthesizedCount = 3`. Tasks 02 (start-only), 03 (end-only), 04 (no-dates) are the three synthesized rows. Derivation trace confirms Synthesized=true for exactly those three. PASS.

**AC10b-view → PASS**

---

### AC11 (R8 — TZ truncation: 2026-05-15T01:00:00Z → 2026-05-14 under UTC-08:00)
**Test:** `test_tz_truncation_utc_plus7_yields_may15`, `test_tz_truncation_utc_minus8_yields_may14`, `test_tz_formula_is_parametric_not_hardcoded`

Independent arithmetic:

| TZ | UTC timestamp | Local time | Calendar date | Expected | Result |
|---|---|---|---|---|---|
| UTC+7 (Asia/Bangkok, default) | 2026-05-15T01:00:00Z | 2026-05-15T08:00+07:00 | 2026-05-15 | 2026-05-15 | PASS |
| UTC-8 (SPEC AC11 example) | 2026-05-15T01:00:00Z | 2026-05-14T17:00-08:00 | 2026-05-14 | 2026-05-14 | PASS |

M formula parametric check: `ToLocalDate` helper uses `DateTimeZone.SwitchZone(ts, TZOffsetHours, TZOffsetMinutes)`. `TZOffsetHours` is a named parameter (default 7), not a hardcoded literal. To test AC11's UTC-8 case, set `TZOffsetHours = -8`. Formula is genuinely TZ-parametric.

**AC11 → PASS**

---

### AC14 (R14 — empty plan: empty Gantt, no error, plan in PlannerPlans)
**Test:** `test_empty_plan_documented`

`report-layout.md` §5: "When a plan has zero tasks, the Gantt shows an empty chart — no rows, no bars — without error. The plan still appears in PlannerPlans (written by the flow), so the PlanTitle slicer lists it and selecting it yields an empty Gantt. This satisfies AC14 / R14." AC14 row present in §6 AC mapping. Star model join means zero tasks = zero bars naturally; no special handling needed. PASS.

**AC14 → PASS**

---

### AC15b (§8/R16 — no on-prem gateway required for scheduled refresh)
**Test:** `test_no_gateway_documented`

`report-layout.md` §6: "SharePoint Online is a cloud source; PBI service refreshes via OAuth2 in the same tenant. Verify in dataset settings → Data source credentials → SharePoint OAuth2. No gateway required." Consistent with SPEC §3.1 and §8. PASS.

**AC15b → PASS**

---

### AC16 (R10 — total view: every task exactly once, ordered plan→bucket→orderHint)
**Test:** `test_total_page_legend_plantitle`, `test_total_page_no_bucket_grouping`

`report-layout.md` §4: Total page Gantt has `Legend = PlannerPlans[PlanTitle]` (not BucketName). The header explicitly states "every task exactly once, no bucket grouping". AC16 row in §6 states: "all Tasks rows = grand total (SPEC section 4.6 / R10). Row order: PlanOrder → BucketOrder → in-bucket orderHint." PASS.

**AC16 → PASS**

---

### AC17 (R2/R15/§5.2.1 — By Bucket page: buckets follow BucketOrder, plans color-distinguishable)
**Test:** `test_bybucket_legend_bucketname`, `test_bybucket_bucketname_sortby_bucketorder`, `test_bybucket_plantitle_slicer`

- `report-layout.md` §3.1: `Legend = PlannerBuckets[BucketName]`, sorted by BucketOrder via Sort-by-column.
- §0 documents the Sort-by-column step: "select PlannerBuckets[BucketName] → Column tools ribbon → Sort by column → BucketOrder."
- §3.3: PlanTitle slicer documented.
- `Buckets.m`: reads `BucketOrder` as-is (flow-written, ordinal-sorted), types it as `Int64.Type` for Sort-by-column. Contains no re-sort code — only comments reference sorting (all mentions of "sort" and "BucketOrder" in Buckets.m are in comment lines, not M code). PASS.

**AC17 → PASS**

---

### AC18 (R10/§5.2.2 — By-Bucket has N bucket sections; Total has one bar per task, no bucket grouping)
**Test:** `test_bybucket_groups_by_bucketname`, `test_total_one_row_per_task_no_bucket_grouping`

- By-Bucket: `Legend = BucketName` → one color/group per bucket. AC18 mapping row: "By-Bucket groups by BucketName (N bucket sections)." PASS.
- Total: `Legend = PlanTitle` (no BucketName). AC18 mapping row: "Total has Legend=PlanTitle — no bucket grouping — one row per task." PASS.

**AC18 → PASS**

---

### AC19 (§5/decision #2 — 50% PercentComplete shows ~50% bar fill)
**Test:** `test_percentcomplete_decimal_binding`

- Tasks.m `WithPctDecimal` step: `PercentCompleteDecimal = PercentComplete / 100`.
- `report-layout.md` §2: "% Completion | PlannerTasks[PercentCompleteDecimal] | Decimal 0 to 1; binding 0-100 shows no fill."
- Gantt visual's `% Completion` role is bound to `PercentCompleteDecimal`, not `PercentComplete`.
- Fixture Task 01: `PercentComplete=50` → `PercentCompleteDecimal=0.5`. Correct.
- Fixture Task 05: `PercentComplete=100` → `PercentCompleteDecimal=1.0`. Correct.

**AC19 → PASS**

---

### AC20 (R16/decision #3 — automated refresh: flow recurrence + PBI scheduled refresh)
**Test:** `test_automated_refresh_documented`

`report-layout.md` §7 documents the full setup: "Set scheduled refresh: dataset → Settings → Scheduled refresh → 06:00 and 18:00 (Asia/Bangkok)." AC20 mapping: "Flow recurrence (every 6h) repopulates SharePoint. PBI scheduled refresh (06:00+18:00 Asia/Bangkok) pulls lists; GeneratedAt card advances. No manual steps required." Consistent with SPEC R16. PASS.

**AC20 → PASS**

---

## Failures

None.

---

## Regressions detected

None. All 26 tests that passed in the prior run continue to pass. The one previously failing test
(`test_excluded_nobar_filter_documented_in_report_layout`) now passes. No other artifacts were
modified; no regression surface was introduced.

### Regression sanity checks (spot-check on artifacts touched by Luna's fix)

1. **Gantt binding spec in `report-layout.md` — still intact and correct per STACK §9:**
   - Start Date = `PlannerTasks[Start]` (plain date column, not a hierarchy) — §2 and §3.1 line 90. PASS.
   - Duration = `PlannerTasks[DurationDays]` — §2 and §3.1 line 91. PASS.
   - % Completion = `PlannerTasks[PercentCompleteDecimal]` (decimal 0–1; note "binding 0-100 shows no fill") — §2 line 72, §3.1 line 92. PASS.
   - Task = `PlannerTasks[Title]` — §2 line 69, §3.1 line 88. PASS.
   - Legend = `PlannerBuckets[BucketName]` on By Bucket page, `PlannerPlans[PlanTitle]` on Total page — §3.1 line 93, §4.1 line 160. PASS.
   - "Do NOT bind End" instruction intact — §2. PASS.

2. **`theme.json` still parses as valid JSON:** Verified with `node -e "JSON.parse(...)"` — exit code 0, output "theme.json: valid JSON". PASS.

3. **Tasks.m not changed:** `WithExcluded` formula at Tasks.m lines 199–208 is identical to the prior passing state. No date synthesis formula was altered. PASS.

---

## Recommendation

**Ready to ship.**

All 27 tests pass. Luna's fix correctly addresses the single prior failure:

- `report-layout.md` now has an explicit `### 3.2 Filters (required — AC10)` subsection under the "By Bucket" page with step-by-step instructions to add a page-level filter `PlannerTasks[Excluded] = false`.
- `report-layout.md` now has an identical `### 4.2 Filters (required — AC10)` subsection under the "Total" page.
- Section 6's AC mapping table now has an AC10 row that describes the full end-to-end chain: Tasks.m sets Excluded → both report pages filter it out → no bar.
- All internal cross-references in report-layout.md that shifted due to the new subsections are consistent and unbroken.
- Tasks.m was not modified; the Excluded flag logic remains correct and unchanged.
- theme.json parses as valid JSON and its content is unmodified.
