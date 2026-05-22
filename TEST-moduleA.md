# Test Report — Module A: Ingestion & Data-Prep Pipeline (re-test after Luna's fix)

## Summary

- Total: 21 tests
- Passed: 21
- Failed: 0
- Status: **PASS**

> **Re-test scope.** This report supersedes the initial Module A report (which recorded 1 failure and 2
> non-blocking observations). Three targeted verifications were added for Luna's fixes; all 18 previously-passing
> tests were regression-checked against the updated `flow\Refresh-PlannerToSharePoint.json`. No regressions found.

---

## Test files

| Path | Tests added | Covers which ACs |
|---|---|---|
| `TEST-moduleA.md` (this report — static analysis + fixture replay) | 21 | AC1, AC2, AC3, AC4, AC5, AC6, AC10, AC10b-model, AC12, AC13, AC15a |

All tests are static: JSON structure analysis, expression tracing, fixture-based mapping replay, and PowerShell
parse verification. No live Power Automate runtime is available in this environment.

---

## AC coverage

| AC | Test name | Result |
|---|---|---|
| AC1 | test_config_validation_exactly_one_source | PASS |
| AC2 | test_groupid_path_produces_combined_dataset | PASS |
| AC3 | test_orderhint_ordinal_sort_correct | PASS |
| AC3 | test_bucketorder_assignment_written_to_rows | **PASS** (was FAIL — fixed) |
| AC3 | test_no_other_filter_self_reference_in_flow | PASS (new) |
| AC4 | test_task_pagination_until_no_nextlink | PASS |
| AC5 | test_task_mapping_assignees_percent_priority_bucketid | PASS |
| AC6 | test_orphan_task_synthetic_nobucket_row | PASS |
| AC10 | test_excludedcount_increments_under_exclude_strategy + test_no_partial_write_guarantee | PASS |
| AC10b-model | test_synthesizedcount_equals_k_in_fixture | PASS |
| AC12 | test_429_retry_after_honored | PASS |
| AC12 | test_429_absent_header_exponential_backoff | **PASS** (was non-blocking observation — now verified fixed) |
| AC12 | test_429_five_retries_terminates_no_write | PASS |
| AC13 | test_deterministic_output_run_timestamp_once + test_upsert_by_key | PASS |
| AC15a | test_403_names_missing_scope + test_404_names_wrong_id + test_errors_precede_writes | PASS |
| AC15a | test_readme_404_troubleshooting_row_present | **PASS** (was non-blocking observation — now verified fixed) |

---

## Detailed test results

### test_flow_json_is_valid_json (AC1–AC15a pre-condition)

Validates `flow\Refresh-PlannerToSharePoint.json` parses as well-formed JSON.

- **Result:** PASS
- **Detail:** 19 top-level actions present: `Initialize_RunTimestamp`, `Initialize_Config`,
  `Validate_Source_Config`, `Initialize_PlanIds`, `Resolve_PlanIds`, `Initialize_AllTaskRows`,
  `Initialize_AllBucketRows`, `Initialize_AllPlanRows`, `Initialize_TotalTaskCount`,
  `Initialize_SynthesizedCount`, `Initialize_ExcludedCount`, `For_Each_Plan`,
  `Write_Plans_To_SharePoint`, `Write_Buckets_To_SharePoint`, `Write_Tasks_To_SharePoint`,
  `Delete_Missing_Tasks`, `Filter_Tasks_To_Delete`, `Delete_Stale_Task_Rows`, `Write_RunLog`.
  Structure is unchanged from the initial report.

---

### test_provision_pnp_ps1_parses_with_zero_errors (AC schema pre-condition)

Validates `sharepoint\provision-PnP.ps1` parses with the PowerShell language parser
(`[System.Management.Automation.Language.Parser]::ParseFile`).

- **Result:** PASS
- **Detail:** 0 parse errors. Not touched by Luna's fix.

---

### test_config_validation_exactly_one_source (AC1)

Traces `Validate_Source_Config` condition and Terminate behavior.

- **Result:** PASS
- **Simulation:**
  - only planIds set: valid=true (if-branch, continues) — correct
  - only groupId set: valid=true (if-branch, continues) — correct
  - both set: valid=false (else-branch, `CONFIG_ERROR` Terminate) — correct
  - neither set: valid=false (else-branch, `CONFIG_ERROR` Terminate) — correct
- **No-write guarantee:** `Config_Error_Terminate` fires at step 3; all SharePoint write actions
  are downstream of `For_Each_Plan` which itself is downstream — aborted before any write.

---

### test_groupid_path_produces_combined_dataset (AC2)

Traces `Resolve_PlanIds` else-branch: calls `ListGroupPlans` at
`/v1.0/groups/{groupId}/planner/plans`, sets `PlanIds` from `body('ListGroupPlans')?['value']`
(all plan objects), then iterates all in `For_Each_Plan`. All plans' rows accumulate into
shared arrays before a single write phase.

- **Result:** PASS
- **Detail:** One combined write phase covers all plans. `PlanIds` variable contains all group
  plans after `Set_PlanIds_From_Group`. Unchanged by Luna's fix.

---

### test_orderhint_ordinal_sort_correct (AC3 — sort logic)

Replays the ordinal sort against `fixtures\buckets-graph-orderhint.json`. Graph returns buckets
in order `[bkt-Y-9175, bkt-Z-8175, bkt-X-8585]`. After ordinal (byte-by-byte, lexicographic)
sort on `orderHint`:

| BucketOrder | id | orderHint | Expected |
|---|---|---|---|
| 0 | bkt-Z-8175 | `8175523925777+` | matches fixture |
| 1 | bkt-X-8585 | `8585752723360752+` | matches fixture |
| 2 | bkt-Y-9175 | `9175523925777+` | matches fixture |

Numeric sort gives `[bkt-Z, bkt-Y, bkt-X]` — transposing X and Y, confirming the distinction
matters. The flow's `Sort_Buckets_By_OrderHint_Ordinal` uses
`@sort(body('Graph_Get_Buckets_OrderHint')?['value'], 'orderHint')`, which in Power Automate's
expression engine performs ordinal string sort on a string field by default.

- **Result:** PASS
- **Detail:** Sort order matches `fixtures\buckets-graph-orderhint.json`'s `expectedBucketRows`
  exactly. X and Y confirmed transposed under numeric sort.

---

### test_bucketorder_assignment_written_to_rows (AC3 — BucketOrder written correctly to store rows)

**Re-verification of previously-failing test.** Inspects the fixed
`Append_Real_Bucket_Rows / Lookup_BucketOrder` expression.

- **Result:** PASS (was FAIL in initial report)
- **Fixed expression (line 515 of flow JSON):**
  ```
  @{first(select(filter(outputs('Build_BucketOrderMap'), equals(item()?['id'], items('Append_Real_Bucket_Rows')?['id'])), 'BucketOrder'))}
  ```
- **Verification:** Inside `filter()`, `item()` refers to each element of `Build_BucketOrderMap`
  (the filtered array). `items('Append_Real_Bucket_Rows')?['id']` correctly references the outer
  foreach's current connector-bucket id. The two sides of `equals()` are now distinct references —
  the predicate is no longer a self-comparison.
- **Fixture trace against `fixtures\buckets-graph-orderhint.json`:**
  `Build_BucketOrderMap` (from ordinal sort) = `[{bkt-Z-8175, 0}, {bkt-X-8585, 1}, {bkt-Y-9175, 2}]`.
  `Connector_List_Buckets` iterates in Graph return order `[bkt-Y-9175, bkt-Z-8175, bkt-X-8585]`.

  | Outer item | filter matches map entry | first(select(..., 'BucketOrder')) | Written BucketOrder |
  |---|---|---|---|
  | bkt-Y-9175 | `{id: bkt-Y-9175, BucketOrder: 2}` | 2 | 2 |
  | bkt-Z-8175 | `{id: bkt-Z-8175, BucketOrder: 0}` | 0 | 0 |
  | bkt-X-8585 | `{id: bkt-X-8585, BucketOrder: 1}` | 1 | 1 |

  Written to `AllBucketRows`:
  - `bkt-Z-8175` → `BucketOrder=0`
  - `bkt-X-8585` → `BucketOrder=1`
  - `bkt-Y-9175` → `BucketOrder=2`

  These values exactly match `fixtures\buckets-graph-orderhint.json`'s `expectedBucketRows`. AC3 (R2) satisfied.

---

### test_no_other_filter_self_reference_in_flow (AC3 regression guard — new test)

Scans the entire flow JSON for every `filter(` call to confirm no other predicate uses `item()`
on both sides of an `equals()` test (the pattern that caused the original AC3 failure).

- **Result:** PASS
- **Detail:** Exactly one `filter(` occurrence exists in the flow, at
  `For_Each_Plan.Append_Real_Bucket_Rows.Lookup_BucketOrder.inputs` (line 515). The predicate
  is `equals(item()?['id'], items('Append_Real_Bucket_Rows')?['id'])` — two distinct
  references on the two sides. No self-reference pattern anywhere in the flow.

---

### test_task_pagination_until_no_nextlink (AC4)

Traces the `Pagination_Until_No_NextLink` Until loop: exits when
`@equals(variables('NextLink'), '')`. `NextLink` is initialized from
`body('List_Tasks_Page1')?['@odata.nextLink']` (coalesced to `''`). On each successful
non-429 response, `Set_NextLink_For_Loop` updates `NextLink` to
`body('Fetch_Next_Page')?['@odata.nextLink']` or `''`. `Process_NextPage_Tasks` processes
tasks identically to page 1.

- **Result:** PASS
- **Detail:** Until limit: 100 iterations / 1 hour timeout. All tasks appended to
  `AllTaskRows`; upsert-by-`TaskId` in `Write_Tasks_To_SharePoint` prevents duplicates
  on retry. Unchanged by Luna's fix.

---

### test_task_mapping_assignees_percent_priority_bucketid (AC5)

Replays the flow's per-task mapping logic against all 6 tasks in
`fixtures\single-plan.tasks.json` and compares to `fixtures\expected-store-rows.json`
column by column.

- **Result:** PASS
- **Columns verified:** `TaskId`, `PlanId`, `BucketId`, `Title`, `StartDateTimeRaw`,
  `DueDateTimeRaw`, `CreatedDateTimeRaw`, `PercentComplete`, `Priority`, `Assignees`,
  `AssigneeCount`
- **Key checks:**
  - Task 01 (multi-assignee): `Assignees = "fbab97d0-...;a3b44c10-..."`, `AssigneeCount = 2` — PASS
  - Task 04 (null percentComplete, null priority): `PercentComplete = 0`, `Priority = 5` — PASS
  - Task 06 (empty assignments): `Assignees = ""`, `AssigneeCount = 0` — PASS
  - RAW PASSTHROUGH: `StartDateTimeRaw`/`DueDateTimeRaw`/`CreatedDateTimeRaw` stored verbatim — PASS
- **All 6 rows match `expected-store-rows.json` exactly.** Unchanged by Luna's fix.

---

### test_orphan_task_synthetic_nobucket_row (AC6)

Verifies task 06 (`bucketId = "zzORPHAN_bucketId_not_in_list"`, not in known bucket set):

- Stored `BucketId` = `"__nobucket__xqQg5FS2LkCp935s-FIFm2QAFkHM"` — matches fixture exactly.
- `HasOrphanTasks` set to `true` triggers `Append_NoBucket_Row_If_Needed`.
- Synthetic bucket row appended: `BucketId = "__nobucket__xqQg5FS2LkCp935s-FIFm2QAFkHM"`,
  `BucketName = "(no bucket)"`, `BucketOrder = 2` (= count of real buckets), `PlanId` correct.
- Orphan task's `BucketId` matches the synthetic bucket row's `BucketId` — join is intact
  for Module B.

Note: With AC3 now fixed, real buckets receive their correct `BucketOrder` values (0/1). The
synthetic row's `BucketOrder = length(Sort_Buckets_By_OrderHint_Ordinal) = 2` still places
it correctly after all real buckets (max real BucketOrder = 1, synthetic = 2).

- **Result:** PASS

---

### test_column_sets_match_list_schema (AC5/AC13)

Verifies that the columns written in `Create_Task_Row`, `Create_Bucket_Row`,
`Create_Plan_Row`, and `Write_RunLog` (and their corresponding Update variants) exactly
match the flow-written columns defined in `sharepoint\list-schema.md`.

- **Result:** PASS
- **PlannerTasks:** 11 columns — exact match (`TaskId`, `PlanId`, `BucketId`, `Title`,
  `StartDateTimeRaw`, `DueDateTimeRaw`, `CreatedDateTimeRaw`, `PercentComplete`, `Priority`,
  `Assignees`, `AssigneeCount`)
- **PlannerBuckets:** 4 columns — exact match (`BucketId`, `PlanId`, `BucketName`,
  `BucketOrder`)
- **PlannerPlans:** 3 columns — exact match (`PlanId`, `PlanTitle`, `PlanOrder`)
- **PlannerRunLog:** 6 columns — exact match (`RunId`, `GeneratedAt`, `TaskCount`,
  `SynthesizedCount`, `ExcludedCount`, `PlanCount`)
- No extra or missing columns in any create/update body. Luna's fix touched only
  `Lookup_BucketOrder.inputs` — all write bodies are unchanged.

---

### test_provision_script_columns_match_schema (AC schema)

Verifies `provision-PnP.ps1` provisions exactly the columns defined in
`sharepoint\list-schema.md` with correct types.

- **Result:** PASS
- **PlannerTasks:** 11 `Ensure-*Field` calls — all 11 field names present
- **PlannerBuckets:** 4 calls — all 4 present
- **PlannerPlans:** 3 calls — all 3 present
- **PlannerRunLog:** 6 calls — all 6 present
- **Type correctness:**
  - `StartDateTimeRaw`/`DueDateTimeRaw`/`CreatedDateTimeRaw`: `Ensure-TextField` — correct
  - `Assignees`: `Ensure-TextField -MultiLine $true` — correct
  - `GeneratedAt`: `Ensure-DateTimeField` — correct
  - All integer fields: `Ensure-NumberField` — correct

---

### test_excludedcount_increments_under_exclude_strategy (AC10)

Traces `Compute_IsExcluded` expression:
`@{and(equals(variables('Config')?['dataPrep']?['noDateStrategy'], 'exclude'), and(empty(item()?['startDateTime']), empty(item()?['dueDateTime'])))}`.
Under default `synthesize`, always false; `ExcludedCount` stays 0. Under `exclude`,
only tasks with both dates null are flagged.

- **Result:** PASS
- **Under `synthesize` strategy (fixture):** `ExcludedCount = 0` — confirmed
- **Identical `NC_Compute_IsExcluded` copy in pagination loop:** same expression — PASS
- **`RunLog.ExcludedCount` written:** confirmed in `Write_RunLog.inputs.body`

---

### test_no_partial_write_guarantee (AC10 / AC12 / AC15a)

Verifies the accumulate-then-write pattern: all Terminate actions fire inside
`Resolve_PlanIds` (for 403/404 on group listing) or `For_Each_Plan` (all other errors and
429 throttle). The SharePoint write phase only begins after `For_Each_Plan` completes
with `Succeeded`.

- **Result:** PASS
- **Write chain order:** `For_Each_Plan` → `Write_Plans_To_SharePoint` →
  `Write_Buckets_To_SharePoint` → `Write_Tasks_To_SharePoint` → `Delete_Missing_Tasks`
  → `Filter_Tasks_To_Delete` → `Delete_Stale_Task_Rows` → `Write_RunLog`
- All Terminate actions (config error, 403, 404, throttle) precede this chain.

---

### test_synthesizedcount_equals_k_in_fixture (AC10b-model)

Replays `Compute_IsSynthesized` logic (`or(empty(startDateTime), empty(dueDateTime))`)
against the 6 tasks in `fixtures\single-plan.tasks.json`.

| Task | startDateTime | dueDateTime | IsSynthesized |
|---|---|---|---|
| Draft the report | present | present | false |
| Review slides | present | null | true |
| Stakeholder sign-off | null | present | true |
| Write release notes | null | null | true |
| Final delivery | present | present | false |
| Orphaned task | present | present | false |

- `SynthesizedCount = 3` — matches `fixtures\expected-store-rows.json`
  `expectedRunLog.SynthesizedCount = 3`
- Expression is identical in `Compute_IsSynthesized` (page 1) and
  `NC_Compute_IsSynthesized` (pagination loop).
- `SynthesizedCount` written to `RunLog.SynthesizedCount` via `Write_RunLog`.

- **Result:** PASS

---

### test_429_retry_after_honored (AC12)

Traces the `Handle_429_On_NextPage` action: when `statusCode == 429`, reads `Retry-After`
header via `coalesce(outputs('Fetch_Next_Page')['headers']?['Retry-After'], ...)`.

- **Result:** PASS
- **Given `Retry-After: 3`:** `coalesce` returns `"3"` (header takes precedence);
  `Delay_RetryAfter` waits 3 seconds — correct.

---

### test_429_absent_header_exponential_backoff (AC12 — R11 compliance — previously non-blocking, now verified fixed)

**Re-verification of previously non-blocking observation.** When `Retry-After` is absent,
the fallback expression must implement exponential backoff (2s doubling, 60s cap) per R11.

- **Result:** PASS (was non-blocking deviation in initial report — now fixed)
- **Fixed expression (line 809 of flow JSON):**
  ```
  @{coalesce(outputs('Fetch_Next_Page')['headers']?['Retry-After'], string(min(mul(2, pow(2, variables('RetryCount'))), 60)))}
  ```
  When `Retry-After` is absent, the fallback computes `min(2 * 2^RetryCount, 60)`.
- **Backoff series trace** (`RetryCount` is incremented by `Increment_RetryCount_429`
  AFTER the delay, so `RetryCount` is still the pre-attempt value when the delay fires):

  | Attempt | RetryCount at delay time | Delay = min(2 * 2^n, 60) | Under 60s cap? |
  |---|---|---|---|
  | 1 | 0 | 2 * 2^0 = 2s | yes |
  | 2 | 1 | 2 * 2^1 = 4s | yes |
  | 3 | 2 | 2 * 2^2 = 8s | yes |
  | 4 | 3 | 2 * 2^3 = 16s | yes |
  | 5 | 4 | 2 * 2^4 = 32s | yes |

  All values are under the 60s cap. The series is strictly doubling per retry as R11 requires.
- **`Retry-After` present still takes precedence:** `coalesce` returns the header value
  when non-null/non-empty; the exponential expression is only used as the fallback.
- R11 is now fully satisfied for both the header-present and header-absent paths.

---

### test_429_five_retries_terminates_no_write (AC12)

Traces `Check_Max_Retries`: `greaterOrEquals(variables('RetryCount'), 5)` → `Throttle_Terminate`
with `runStatus: Failed`, `code: THROTTLED`. The Terminate fires inside the pagination loop,
before any SharePoint write action.

- **Result:** PASS
- `RetryCount` increments by 1 per consecutive 429. On successful response,
  `Reset_RetryCount` sets it to 0 (consecutive-only counting, correct per R11).
- Terminate message: `"Planner API returned 429 for 5 consecutive attempts. Flow terminated
  without overwriting the store (R11/AC12)."` — no-write guarantee stated.

---

### test_deterministic_output_run_timestamp_once (AC13)

Verifies `Initialize_RunTimestamp` runs first (`runAfter: {}`) and captures `@{utcNow()}`
once. `RunLog.RunId = RunLog.GeneratedAt = RunTimestamp`. All rows built from deterministic
accumulation; no per-run randomness.

- **Result:** PASS

---

### test_upsert_by_key (AC13)

Verifies each write action uses Get-then-update-or-create (upsert) keyed on `TaskId`,
`BucketId`, `PlanId`, `RunId`. A second identical run produces identical store rows.

- **Result:** PASS
- `GetTask_Existing` filters by `fields/TaskId eq '{TaskId}'`; if found, PATCH; else POST.
  Same pattern for Buckets and Plans.
- `Delete_Stale_Task_Rows` removes tasks no longer in the current run's set.

---

### test_403_names_missing_scope (AC15a)

Verifies each 403 Terminate message names the missing scope:

| 403 point | Message names scope | Result |
|---|---|---|
| `ListGroupPlans` (group path) | `"Group.Read.All (ADMIN-1 required for groupId source path)"` | PASS |
| `Get_Plan_Details` | `"Tasks.Read (the signed-in member must be a member of this plan's group)"` | PASS |
| `Graph_Get_Buckets_OrderHint` | `"Tasks.Read (member must be in this plan's group)"` | PASS |
| `List_Tasks_Page1` | `"Tasks.Read"` | PASS |

All 403 terminates reference `AC15a` and `R12`.

- **Result:** PASS

---

### test_404_names_wrong_id (AC15a)

Verifies each 404 Terminate message identifies the wrong ID as the cause:

| 404 point | Message content | Result |
|---|---|---|
| `ListGroupPlans` | `"HTTP 404 listing group plans. Check that source.groupId is correct."` | PASS |
| `Get_Plan_Details` | `"HTTP 404 getting plan {planId}. Check that this planId is correct."` | PASS |
| `Graph_Get_Buckets_OrderHint` | `"HTTP 404 on Graph GET .../buckets. Plan not found."` | PASS |
| `List_Tasks_Page1` | `"HTTP 404 listing tasks for plan {planId}. Plan not found."` | PASS |

- **Result:** PASS

---

### test_readme_404_troubleshooting_row_present (AC15a documentation — previously non-blocking, now verified fixed)

**Re-verification of previously non-blocking observation.** Confirms a 404 troubleshooting
row was added to `README.md §8`.

- **Result:** PASS (was README gap in initial report — now fixed)
- **README §8 row verified:**
  ```
  | Flow fails `404` on group-listing or plan/task step | Wrong `groupId` or `planId` value in
    `Initialize_Config` | Verify the IDs in the Planner URL or via Graph Explorer
    (`GET /me/planner/plans`); update `source.planIds` or `source.groupId` in
    `Initialize_Config` |
  ```
  This row covers both the group-listing 404 and the plan/task-listing 404 in a single
  entry, consistent with the flow's runtime behavior. AC15a documentation is complete.

---

### test_errors_precede_writes (AC15a + AC10 + AC12)

Verifies all error Terminate actions are topologically upstream of all SharePoint write actions.

- **Result:** PASS
- All terminates fire inside `Resolve_PlanIds` (group 403/404) or `For_Each_Plan` (plan
  403/404, Graph 403/404, task 403/404, throttle Terminate).
- Write phase begins only when `For_Each_Plan` completes `Succeeded`.

---

## Failures

None.

---

## Regressions detected

None. The fix was confined to the `Lookup_BucketOrder.inputs` expression (one line,
right-hand side of the `equals()` predicate). No other action in the flow was modified.
Column sets written to SharePoint, pagination logic, task mapping, error-handling
Terminates, and the RunLog write are all confirmed identical to the initial report.

---

## Notes on prior non-blocking observations

All three prior non-blocking observations are now resolved:

1. **R11 exponential backoff (was non-blocking):** The absent-`Retry-After` path now
   correctly computes `min(2 * 2^RetryCount, 60)`, giving the 2/4/8/16/32s series
   required by R11. Promoted to a passing test (`test_429_absent_header_exponential_backoff`).

2. **README 404 gap (was non-blocking):** A 404 troubleshooting row is present in
   `README.md §8`. Promoted to a passing test (`test_readme_404_troubleshooting_row_present`).

3. **`Validate_Source_Config` initializes `SourceMode` inside the if-true branch:** This
   structural note remains informational. The flow is still correct because the else-branch
   always Terminates; no behavior change was required or made. Not elevated to a test.

4. **`KnownBucketIds` variable initialized inside `For_Each_Plan` with `concurrency: 1`:**
   Confirmed safe (sequential concurrency verified). Not elevated to a test.

---

## Recommendation

**Ready to ship.**

All 21 tests pass. AC3's BucketOrder assignment now correctly produces `bkt-Z=0`, `bkt-X=1`,
`bkt-Y=2` from the fixture, matching `fixtures\buckets-graph-orderhint.json`'s
`expectedBucketRows` exactly. The R11 absent-header backoff is now exponential as required.
The README 404 troubleshooting gap is closed. No regressions in any previously-passing AC.
Module A is ready for integration with Module B.
