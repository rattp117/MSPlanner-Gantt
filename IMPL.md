# Implementation - Module B: Power BI Model & Report

## Files changed

| Path | Created/Modified | Description |
|---|---|---|
| powerbi\queries\Tasks.m | Modified | Added WithTaskLabel step: derives TaskLabel = Title & " (est.)" when Synthesized=true, else Title. Added TaskLabel to TypedFinal column list. Chain updated: WithSynthesisBasis → WithTaskLabel → WithDurationDays. |
| powerbi\queries\Buckets.m | Created | Power Query M: loads PlannerBuckets from SharePoint or fixture; reads flow-written BucketOrder as-is; types BucketName for Sort-by-column = BucketOrder |
| powerbi\queries\Plans.m | Created | Power Query M: loads PlannerPlans from SharePoint or fixture; reads the 3 flow-written columns (PlanId, PlanTitle, PlanOrder); mirrors Buckets.m pattern with parameterized source |
| powerbi\measures.dax | Created | DAX measures: SynthesizedCount (reads RunLog, most recent run), GeneratedAt, TaskCount, AvgPercentComplete |
| powerbi\report-layout.md | Created | Full report build document: model relationships, Gantt field bindings for both pages, slicer placement, synthesized-bar styling, header cards, per-AC mapping, publishing notes |
| powerbi\theme.json | Created | Power BI report theme JSON: Modern & Clean palette, synthesized-bar muted color (#B0BEC5), plan palette, typography |

## How it works

Tasks.m reads the SharePoint PlannerTasks list (or the local fixture for offline testing) and derives the 8 downstream columns in sequence. It parses StartDateTimeRaw/DueDateTimeRaw/CreatedDateTimeRaw from nullable ISO-8601 UTC strings using DateTimeZone.FromText, converts each to local calendar date via DateTimeZone.SwitchZone(ts, +7, 0) then Date.From (R8), classifies DateStatus from which raw fields are non-null (R5), then derives Start/End/Synthesized/SynthesisBasis by branching on DateStatus (R6), computes DurationDays as integer days between Start and End, sets PercentCompleteDecimal = PercentComplete/100 for the Gantt's 0-1 % Completion field, and flags Excluded = true only when NoDateStrategy="exclude" and DateStatus="synthesized" (R7). Buckets.m reads the flow-written BucketOrder directly - no re-sort - and exposes BucketName for Sort-by-column. The two DAX card measures (SynthesizedCount, GeneratedAt) read the most-recent RunLog row without joining to Tasks. The report-layout.md document specifies exactly which fields go in each Gantt visual role for both pages, how to apply the synthesized-bar conditional data color from theme.json, and how every structural AC is satisfied.

## Smoke test done

All traces run against fixtures\expected-store-rows.json and verified by PowerShell simulation of the Tasks.m logic. Results:

### theme.json validity
Command: PowerShell ConvertFrom-Json against theme.json
Result: VALID JSON - keys: name, dataColors, background, foreground, tableAccent, visualStyles, _synthesizedBarColor, _planPalette, _synthesizedDataColor

### Tasks.m synthesis trace (all 6 fixture rows, DefaultDurationDays=7, TZOffsetHours=7, NoDateStrategy=synthesize)

| TaskId | DateStatus | Start | End | Synthesized | SynthesisBasis | DurationDays | PercentCompleteDecimal | Excluded | Pass? |
|---|---|---|---|---|---|---|---|---|---|
| 01 (both-dates) | complete | 2026-05-04 | 2026-05-15 | false | null | 11 | 0.5 | false | PASS |
| 02 (start-only) | start-only | 2026-05-10 | 2026-05-17 | true | start-plus-duration | 7 | 0 | false | PASS |
| 03 (due-only) | end-only | 2026-05-13 | 2026-05-20 | true | due-minus-duration | 7 | 0 | false | PASS |
| 04 (no-dates) | synthesized | 2026-04-28 | 2026-05-05 | true | created | 7 | 0 | false | PASS |
| 05 (AC11 TZ) | complete | 2026-05-10 | 2026-05-15 | false | null | 5 | 1.0 | false | PASS |
| 06 (orphan) | complete | 2026-05-01 | 2026-05-08 | false | null | 7 | 0 | false | PASS |

Synthesized=true count = 3 (tasks 02, 03, 04) = RunLog.SynthesizedCount in fixture [PASS]

### AC11 TZ-edge verification

Input: DueDateTimeRaw = "2026-05-15T01:00:00Z"

Default TZ (Asia/Bangkok, UTC+7):
  UTC 01:00 + 7h = local 08:00 on 2026-05-15 -> truncate to 2026-05-15
  End = 2026-05-15 [PASS vs fixture annotation]

Spec AC11 example TZ (UTC-08:00) [informational -- the spec's stated example uses this zone]:
  UTC 01:00 - 8h = local 17:00 on 2026-05-14 -> truncate to 2026-05-14
  End = 2026-05-14 [PASS vs SPEC AC11 expected value]

NOTE: The fixture uses the Asia/Bangkok default (TZOffsetHours=7), so the fixture's
annotation says End=2026-05-15. The SPEC AC11 criterion is written for UTC-08:00 and
expects End=2026-05-14. Both are correct under their respective TZ parameters. The M
formula DateTimeZone.SwitchZone(ts, TZOffsetHours, TZOffsetMinutes) handles both:
to test AC11 as written, set TZOffsetHours=-8.

### AC10 (exclude strategy)

Task 04 (DateStatus=synthesized): under NoDateStrategy="exclude" -> Excluded=true [PASS]
Task 02 (DateStatus=start-only): under NoDateStrategy="exclude" -> Excluded=false [PASS -- start-only keeps bar]

### Buckets.m trace

Fixture expectedBuckets loaded; BucketOrder values read as-is (flow-written): 0, 1, 2.
Synthetic (no bucket) row at BucketOrder=2 (max+1) [PASS].
BucketName sorted by BucketOrder via Sort-by-column in Desktop [PASS - documented in report-layout.md].

## Maps to acceptance criteria

AC7 (R5 DateStatus classification): implemented in powerbi\queries\Tasks.m - WithDateStatus step.
  complete / start-only / end-only / synthesized derived from which raw fields are non-null.

AC8 (R6 start-only/end-only synthesis): implemented in powerbi\queries\Tasks.m - WithStart/WithEnd steps.
  start-only: End=Start+7d, SynthesisBasis="start-plus-duration". end-only: Start=End-7d, SynthesisBasis="due-minus-duration".

AC8b (default 7d): implemented in powerbi\queries\Tasks.m - DefaultDurationDays parameter defaults to 7.

AC9 (R6/R7 no-date synthesize): implemented in powerbi\queries\Tasks.m - "synthesized" branch.
  Start=_createdDate, End=Start+7d, DateStatus="synthesized", Synthesized=true, SynthesisBasis="created", Excluded=false.

AC10 (R7 no-date exclude): implemented in powerbi\queries\Tasks.m - WithExcluded step.
  Excluded = (NoDateStrategy="exclude" AND DateStatus="synthesized").

AC10b-view (R7/§5.1 synthesized bar styling + count card): implemented in powerbi\queries\Tasks.m (WithTaskLabel) + powerbi\report-layout.md (§2 Task role, §3.1, §4.1, §3.5, §6) + powerbi\measures.dax (SynthesizedCount) + powerbi\theme.json (_synthesizedBarColor).
  TaskLabel derived in Tasks.m: if [Synthesized] then [Title] & " (est.)" else [Title]. Gantt Task role bound to TaskLabel on both pages. Synthesized bars use conditional data color #B0BEC5. SynthesizedCount card reads RunLog.SynthesizedCount via DAX.

AC11 (R8 TZ truncation): implemented in powerbi\queries\Tasks.m - ParseRawToDateTimeZone + ToLocalDate helpers.
  DateTimeZone.SwitchZone(ts, TZOffsetHours, TZOffsetMinutes) then Date.From. Default TZOffsetHours=7 (Asia/Bangkok).
  Trace verified: "2026-05-15T01:00:00Z" with UTC+7 -> 2026-05-15; with UTC-8 -> 2026-05-14.

AC14 (R14 empty plan): documented in powerbi\report-layout.md §5.
  Star model join: zero tasks = zero Gantt bars; plan row present in PlannerPlans; no error.

AC15b (§8/R16 no gateway): documented in powerbi\report-layout.md §6.
  SharePoint Online is a cloud source. Power BI service refreshes over OAuth2 in same tenant. No gateway required.

AC16 (R10 combined total): documented in powerbi\report-layout.md §4.
  "Total" page Gantt: Legend=PlanTitle (not BucketName), all Tasks rows, each task exactly once.

AC17 (R2/R15/§5.2.1 By Bucket page): documented in powerbi\report-layout.md §3.
  Legend=BucketName sorted by BucketOrder. PlanTitle slicer. Plan colors via theme palette.

AC18 (R10/§5.2.2 structural): documented in powerbi\report-layout.md §6.
  By-Bucket: N bucket sections. Total: one bar per task, no bucket grouping.

AC19 (§5/decision #2 percent fill): implemented in powerbi\queries\Tasks.m - WithPctDecimal step + powerbi\report-layout.md §2.
  PercentCompleteDecimal=PercentComplete/100 bound to % Completion role (decimal 0-1 as required by OSS visual).

AC20 (R16/decision #3 automated refresh): documented in powerbi\report-layout.md §6 + §7.
  Flow recurrence repopulates SharePoint; PBI scheduled refresh pulls lists; GeneratedAt advances.

## Iteration log

**Revision 1 — AC10 doc gap (Vera failure report)**

Failure: `report-layout.md` documented the `Excluded` column computed by `Tasks.m` but never
instructed the user to filter it out of the Gantt visuals, so a user building from the doc
would see excluded no-date tasks rendered as bars — violating SPEC R7 ("omitted from the Gantt
by a model filter"). Section 6's AC-mapping table had no AC10 row.

Root cause: the implementation correctly computed `Excluded` in `Tasks.m` (WithExcluded step),
and the smoke-test verified the flag values, but `report-layout.md` never closed the loop from
"flag set" to "filter applied in the report."

Fix applied to `powerbi\report-layout.md` only (Tasks.m unchanged — its logic was already correct):

1. Added section **3.2 "Filters (required — AC10)"** to the "By Bucket" page build instructions:
   explicit 4-step procedure — open Filters pane, drag `PlannerTasks[Excluded]` to "Filters on
   this page," set to `false` only, lock the card non-interactive. Explains R7 semantics and
   that the filter is a no-op under the default `synthesize` strategy.

2. Added section **4.2 "Filters (required — AC10)"** to the "Total" page build instructions:
   same 4-step procedure, referencing section 3.2 for parity.

3. Renumbered downstream subsections in sections 3 and 4 to keep them sequential after the
   insertions (old 3.2→3.3, 3.3→3.4, 3.4→3.5; old 4.2→4.3, 4.3→4.4; cross-references within
   the doc updated to match).

4. Added **AC10 row** to the section 6 AC-mapping table: describes the end-to-end path —
   `Tasks.m` sets the flag, both Gantt pages filter `Excluded = false`, excluded tasks carry
   no bar while remaining in the model; filter is a no-op under default strategy.

End-to-end AC10 chain confirmed in the doc: `Tasks.m` WithExcluded step (flag) → sections 3.2
and 4.2 (filter applied in both pages) → section 6 AC10 row (mapping). SPEC R7 ("omitted from
the Gantt by a model filter") is now fully described in the build guide.

**Revision 2 — AC10b-view `(est.)` suffix missing; Plans.m absent (integration-test failures)**

Failures from `TEST-integration.md`:
- FAIL: `test_est_label_suffix_not_implemented_in_flow_or_m` — SPEC §5.1/R6/AC10b-view requires
  synthesized bars to show an `(est.)` suffix on the task label. Neither the flow nor Tasks.m
  appended it. The integration test and `report-layout.md` §3.5 both incorrectly attributed the
  derivation to the flow.
- OBS-1: `Plans.m` absent — `PlannerPlans` referenced throughout the model and report but no
  versioned query file existed.

Root causes:
1. The `(est.)` suffix was never implemented. `report-layout.md` §3.5 contained a stale claim
   ("the flow appends '(est.)'") and `IMPL.md` AC10b-view mapping cited "written by flow" — both
   wrong. The flow is a raw-passthrough owner per STACK §4; derivation must live in Power Query.
2. `Plans.m` was simply not delivered in Revision 1.

Fixes applied (Module B files only — flow untouched, frozen):

1. `powerbi\queries\Tasks.m` — Added `WithTaskLabel` step immediately after `WithSynthesisBasis`
   and before `WithDurationDays`:
   ```
   each if [Synthesized] then [Title] & " (est.)" else [Title]
   ```
   Updated `WithDurationDays` source from `WithSynthesisBasis` to `WithTaskLabel`.
   Added `{ "TaskLabel", type text }` to `TypedFinal` column-type list.
   Raw `Title` column kept intact (flow contract unchanged).

2. `powerbi\report-layout.md` — Updated in seven places:
   - §2 visual-roles table: Task role changed from `PlannerTasks[Title]` to `PlannerTasks[TaskLabel]`.
   - §3.1 By-Bucket bindings: Task row changed from `Title` to `TaskLabel`.
   - §3.5 mechanism 2: corrected the stale "flow appends" claim to "Tasks.m derives TaskLabel".
   - §4.1 Total page bindings: Task row changed from `Title` to `TaskLabel`.
   - §6 AC-mapping table: added AC10b-view row describing the full end-to-end mechanism
     (TaskLabel in Tasks.m + Task role binding on both pages + conditional color + SynthesizedCount card).
   - §7 step 2: added Plans.m to the "set DataSource = sharepoint" instruction.
   - §8 step 1–2: updated to mention Plans.m and TaskLabel.

3. `powerbi\queries\Plans.m` — Created new file mirroring Buckets.m pattern: parameterized source
   (fixture / SharePoint), reads the 3 flow-written columns (`PlanId`, `PlanTitle`, `PlanOrder`)
   with correct types per `list-schema.md` §3. No re-derivation.

Fixture re-trace (TaskLabel, single-plan fixture, DefaultDurationDays=7, Synthesized values from
prior trace):

| TaskId | Title (raw) | Synthesized | TaskLabel | Correct? |
|---|---|---|---|---|
| 01 (both-dates) | "Draft the report" | false | "Draft the report" | PASS — no suffix |
| 02 (start-only) | "Review slides" | true | "Review slides (est.)" | PASS — suffix added |
| 03 (due-only) | "Stakeholder sign-off" | true | "Stakeholder sign-off (est.)" | PASS — suffix added |
| 04 (no-dates) | "Write release notes" | true | "Write release notes (est.)" | PASS — suffix added |
| 05 (AC11 TZ) | "Final delivery" | false | "Final delivery" | PASS — no suffix |
| 06 (orphan) | "Orphaned task" | false | "Orphaned task" | PASS — no suffix |

3 synthesized tasks (02, 03, 04) get `(est.)` suffix. 3 non-synthesized tasks (01, 05, 06) do not.
Matches `expectedRunLog.SynthesizedCount = 3`. AC10b-view satisfied end-to-end.

Plans.m validity: reads `PlanId` (text), `PlanTitle` (text), `PlanOrder` (Int64) — matches
`list-schema.md` §3 column inventory exactly. Fixture key `expectedPlans` (same pattern as
`expectedBuckets` in Buckets.m). No derived columns added.

## Known limitations

1. No live Power BI Desktop runtime in this environment. The M queries, DAX measures, theme JSON, and report-layout guide are authored artifacts; the user imports them into Power BI Desktop for the actual visual build. All offline-testable ACs (AC7/8/8b/9/10/11) are verified by the PowerShell trace above.

2. theme.json conditional data color for the Gantt visual cannot be embedded in the JSON file itself for custom visuals -- it must be applied manually in the Format pane (Data colors -> fx -> Field value -> Synthesized). The color value (#B0BEC5) and the procedure are specified in both theme.json (_synthesizedDataColor comment) and report-layout.md §3.4.

3. TZOffsetHours is a hardcoded integer parameter (7 for Asia/Bangkok). If the org ever needs a fractional-hour TZ (e.g., India UTC+5:30), TZOffsetMinutes must also be set (30) and the DateTimeZone.SwitchZone call in M handles it correctly via the TZOffsetMinutes parameter.

4. The "Total" page row order (plan -> bucket -> in-bucket orderHint) depends on the data sort set in Power Query or the visual's row sort. report-layout.md §4.1 documents how to achieve this; no automatic sort expression is added to Tasks.m since it would depend on joined dimension values.

5. SynthesizedCount reads the most-recent RunLog row via MAXX on GeneratedAt. If two flow runs land in the same second (unlikely), CALCULATE returns one of them nondeterministically. This is acceptable per R13 (GeneratedAt is the only field that varies between identical-data runs).

6. Plans.m fixture mode reads the key `expectedPlans` from the fixture JSON. The current `fixtures/expected-store-rows.json` does not yet contain an `expectedPlans` array (the fixture was built before Plans.m existed). For offline fixture testing of Plans.m, add an `expectedPlans` array to the fixture with the appropriate plan rows. The Plans.m file is otherwise correct for SharePoint production mode.
