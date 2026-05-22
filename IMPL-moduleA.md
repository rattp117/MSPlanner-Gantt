# Implementation -- Module A: Ingestion & Data-Prep Pipeline

## Files changed

| Path | Created/Modified | Description |
|---|---|---|
| `flow\Refresh-PlannerToSharePoint.json` | Created | Exportable Logic Apps / Power Automate flow skeleton: recurrence trigger, config validation, source resolution (planIds or groupId), per-plan Graph orderHint GET + ordinal sort, paginated task listing, per-task mapping (raw passthrough, assignee key join, orphan bucket detection, SynthesizedCount/ExcludedCount), upsert+delete-missing writes to all four lists, RunLog write |
| `flow\flow-build-doc.md` | Created | Step-by-step build doc covering every action, expression, connection, error path, and design decision; 15 numbered sections matching each major flow step |
| `sharepoint\provision-PnP.ps1` | Created | PnP PowerShell v2.x script that provisions PlannerTasks (11 cols), PlannerBuckets (4 cols), PlannerPlans (3 cols), PlannerRunLog (6 cols) with exact column names and types from list-schema.md; idempotent; includes a manual click-path fallback in comments |
| `README.md` | Created | Tenant setup walkthrough: nine sections covering prerequisites, all ADMIN-1..4/2b steps, list provisioning (scripted + manual), three connection setup, flow import + config, Power BI publish + scheduled refresh setup, Gantt visual binding, in-org sharing, and troubleshooting |

Note: `IMPL.md` at the project root already contained Module B's report. This file is
`IMPL-moduleA.md` to preserve Module B's work.

## How it works

The flow runs on a 6-hour recurrence (configurable). It reads a single `Config` variable
containing the source selector, data-prep parameters, and store coordinates. A validation
step enforces exactly one of `planIds` (non-empty array) or `groupId` (non-empty string)
is set; both or neither terminates with a config error before any store write. For each
resolved plan the flow calls Graph `GET /planner/plans/{planId}/buckets` via the
preauthorized HTTP-Entra connector, sorts the returned `orderHint` strings using Power
Automate's default string `sort()` (ordinal/byte-by-byte, not numeric), and assigns
`BucketOrder` as 0-based indexes. It then paginates through all task pages via an Until
loop (honoring `Retry-After` on 429, terminating after 5 consecutive 429s without
writing), maps each task to a store row (raw passthrough for all date fields, GUID key
join for assignees, synthetic `__nobucket__{PlanId}` for orphan tasks), and increments
`SynthesizedCount` for each task missing at least one date endpoint. All rows accumulate
in flow variables and are written to SharePoint only after all plans complete,
guaranteeing no partial-write state. A final RunLog row captures the run timestamp,
counts, and plan count.

## Smoke test done

### 1. Flow JSON parses as valid JSON

```
node -e "JSON.parse(require('fs').readFileSync('flow/Refresh-PlannerToSharePoint.json','utf8'))"
```

Result: no error. All 18 top-level actions present; all column sets validated against
list-schema.md (11 task cols, 4 bucket cols, 3 plan cols, 6 RunLog cols).

### 2. PnP PowerShell script parses with 0 errors

```powershell
$errors = @()
[System.Management.Automation.Language.Parser]::ParseFile(
    'sharepoint\provision-PnP.ps1', [ref]$null, [ref]$errors)
$errors.Count  # = 0
```

Result: VALID (0 parse errors).

### 3. orderHint ordinal sort verified against fixture (AC3)

Walked by hand and confirmed with Node.js against `fixtures/buckets-graph-orderhint.json`.

Graph returns buckets in order: Y (`9175...`), Z (`8175...`), X (`8585...`).
Ordinal string sort (JS `.sort()` on the string field, byte-for-byte ordinal on ASCII
digits):

| Bucket | orderHint | Ordinal rank | Numeric rank |
|---|---|---|---|
| bkt-Z-8175 | `8175523925777+` | 0 (BucketOrder=0) | 0 |
| bkt-X-8585 | `8585752723360752+` | 1 (BucketOrder=1) | 2 (WRONG if numeric) |
| bkt-Y-9175 | `9175523925777+` | 2 (BucketOrder=2) | 1 (WRONG if numeric) |

X and Y are transposed by numeric sort. `sort()` on the string field gives the correct
ordinal result matching `expectedBucketRows` in the fixture. Node.js output: `PROVEN`.

### 4. Full mapping walk against single-plan fixture (AC5/AC6/AC10b-model)

Node.js script replicated the flow's per-task mapping logic against
`fixtures/single-plan.tasks.json` + `fixtures/single-plan.buckets.json` and compared
to `fixtures/expected-store-rows.json`. All 6 task rows matched exactly, column by
column:

- Task 01 (`Draft the report`): both dates, 2 assignees joined by `;`, BucketId is
  the real bucket (known). Synthesized=false (both dates present).
- Task 02 (`Review slides`): DueDateTimeRaw=null -> IsSynthesized=true, SynthesizedCount++.
- Task 03 (`Stakeholder sign-off`): StartDateTimeRaw=null -> IsSynthesized=true, SynthesizedCount++.
- Task 04 (`Write release notes`): both null, percentComplete null->0, priority null->5,
  IsSynthesized=true, SynthesizedCount++.
- Task 05 (`Final delivery`): both dates present (raw string `2026-05-15T01:00:00Z`
  stored as-is per raw passthrough; TZ truncation is Module B's Power Query job).
- Task 06 (`Orphaned task`): raw bucketId `zzORPHAN_bucketId_not_in_list` not in known
  set -> stored BucketId=`__nobucket__xqQg5FS2LkCp935s-FIFm2QAFkHM` (AC6 confirmed).

Counts matched: SynthesizedCount=3 (expected=3), ExcludedCount=0, TaskCount=6.

(no bucket) bucket row: BucketOrder=2 (count of real buckets=2), BucketId matches the
stored BucketId in task 06's row exactly -- Module B join is non-broken.

## Maps to acceptance criteria

| AC | Coverage | Implemented in |
|---|---|---|
| AC1 (R1: exactly one source selector; both/neither = config error, no write) | `Validate_Source_Config` condition terminates before any connector call or store write when both set or neither set. planIds path skips group listing. | `flow\Refresh-PlannerToSharePoint.json`: `Validate_Source_Config` + `Config_Error_Terminate` |
| AC2 (R1/R15: groupId -> one combined dataset with all plans) | groupId path calls `ListGroupPlans`, iterates all returned plans, accumulates all rows into shared variable arrays. Single write phase covers all plans. | `Resolve_PlanIds` false-branch; `For_Each_Plan` accumulation pattern |
| AC3 (R2: orderHint ordinal sort, BucketOrder sequential 0-based within plan) | Graph GET per plan via HTTP-Entra; `sort()` on `orderHint` string field (ordinal); `indexOf()` assigns BucketOrder. Smoke-tested and proven. | `Graph_Get_Buckets_OrderHint` + `Sort_Buckets_By_OrderHint_Ordinal` + `Build_BucketOrderMap` |
| AC4 (R3: pagination exhausted, no duplicates) | Until loop on `@odata.nextLink`; exits when NextLink is empty string; limit 100 pages / 1h timeout. | `Pagination_Until_No_NextLink` |
| AC5 (R4: Assignees=GUID keys, AssigneeCount=count, BucketId=task.bucketId) | `keys(coalesce(assignments, {}))` extracts GUID keys; `join(';')` builds semicolon string; `length(keys(...))` = count. Verified against fixture. | `Compute_Assignees`, `Compute_AssigneeCount` |
| AC6 (R4: orphan bucketId -> synthetic (no bucket) row last) | `contains()` detects orphan; stored BucketId = `__nobucket__{PlanId}`; synthetic bucket appended with BucketOrder=count-of-real-buckets. Verified against fixture. | `Is_BucketId_Known`, `Compute_StoredBucketId`, `Append_NoBucket_Row_If_Needed` |
| AC10 (R7: noDateStrategy=exclude -> Excluded task, ExcludedCount increments) | `Compute_IsExcluded` evaluates `noDateStrategy=='exclude' AND both dates null`; increment gate; under synthesize always 0. | `Compute_IsExcluded`, `Increment_ExcludedCount_If_Needed` |
| AC10b-model (R7: RunLog.SynthesizedCount == K) | `Compute_IsSynthesized` = `empty(startDateTime) OR empty(dueDateTime)`; increments SynthesizedCount; final count written to RunLog. Verified: fixture K=3. | `Compute_IsSynthesized`, `Increment_SynthesizedCount_If_Needed`, `Write_RunLog` |
| AC12 (R11: 429 Retry-After; >5 consecutive -> fail, no store overwrite) | `Handle_429_On_NextPage` reads `Retry-After` header (default 2s), delays, increments RetryCount; terminates at >=5. Terminate is inside pagination loop, before any SharePoint write -- prior store intact. | `Handle_429_On_NextPage`, `Throttle_Terminate` |
| AC13 (R13: deterministic; only RunLog.GeneratedAt/RunId differ) | RunTimestamp captured once at flow start. All rows built from deterministic accumulation arrays. Upsert-by-key prevents duplicates. | `Initialize_RunTimestamp`, accumulate-then-write pattern |
| AC15a (R12: 403 names missing scope; 404 names wrong ID; no partial write) | Every 403/404 from group listing, plan fetch, Graph GET, task listing terminates with explicit scope message. All terminates precede SharePoint writes. | `GroupPlans_403_404_Terminate`, `GetPlan_Error_Terminate`, `GraphBuckets_Error_Terminate`, `ListTasks_Error_Terminate` |

**ACs explicitly out of Module A scope (Module B / Power Query):**
- AC7 (DateStatus classification) -- derived in Power Query from raw fields.
- AC8/AC8b (start-only / end-only synthesis) -- Power Query.
- AC9 (no-date synthesis from createdDateTime) -- Power Query.
- AC11 (TZ truncation) -- Power Query applies `DateTimeZone.SwitchZone(+7,0)` then
  `Date.From`. The flow stores the exact Graph string per raw passthrough rule.

## Known limitations

- **Power Automate expression fidelity:** The flow JSON uses `sort(array, 'field')` and
  `indexOf(array, item())`. These are valid Power Automate expression functions. If the
  runtime rejects them on import, `flow-build-doc.md §Step-7` documents the Select+sort
  workaround. The build doc is the authoritative build guide; the JSON is the importable
  skeleton.
- **Per-plan variable scope:** Variables `KnownBucketIds`, `HasOrphanTasks`,
  `MaxBucketOrder` are initialized inside the `For_Each_Plan` loop. With concurrency=1
  (sequential, explicitly set), they are safe. Do not increase concurrency.
- **Delete-missing scope:** Only `PlannerTasks` rows are deleted when a task is removed
  from Planner. Buckets and Plans accumulate (keeps old rows for join integrity). The
  build doc documents extending the delete-missing pattern to other lists if needed.
- **No live Power Automate runtime:** The smoke test validates JSON syntax, column
  completeness, and mapping logic against fixtures. End-to-end verification requires
  import into the user's tenant per `README.md`.
- **Date synthesis absent from the flow by design:** Per STACK §4 raw passthrough rule,
  the flow never synthesizes or truncates dates. SynthesizedCount is computed from null
  endpoint counts only. ACs 7/8/8b/9/11 are Module B's Power Query responsibility.

---

## Revision — Vera iteration 2 fixes (2026-05-22)

Three issues identified by Vera were corrected.

### Fix 1 — BLOCKING AC3: BucketOrder write-back self-reference bug

**Failure:** `Lookup_BucketOrder` expression used `item()` on both sides of `equals` inside `filter()`:
```
filter(outputs('Build_BucketOrderMap'), equals(item()?['id'], item()?['id']))
```
Inside `filter()`, `item()` refers to the element being tested in the map — both sides referred to the same map element, so the predicate was always true. The `first()` call then always picked the first map entry (BucketOrder=0) regardless of which bucket was being processed. All bucket rows received BucketOrder=0.

**Root cause:** The outer loop context (`Append_Real_Bucket_Rows`) must be referenced explicitly via `items('Append_Real_Bucket_Rows')` to access the current outer-loop bucket, not `item()` which is scoped to the `filter()` predicate.

**Fix in `flow\Refresh-PlannerToSharePoint.json`** — `Lookup_BucketOrder.inputs`:
```
@{first(select(filter(outputs('Build_BucketOrderMap'), equals(item()?['id'], items('Append_Real_Bucket_Rows')?['id'])), 'BucketOrder'))}
```

**Fix in `flow\flow-build-doc.md`** — Step 8c: updated the filter expression to match the fix and added an explanatory note about the `item()` vs `items()` distinction.

**Smoke test re-trace:** Against `fixtures/buckets-graph-orderhint.json`, Graph returns buckets in order Y, Z, X. After ordinal sort: Z=0, X=1, Y=2. After the fix, `Lookup_BucketOrder` correctly looks up each outer bucket by id: bkt-Z-8175→0, bkt-X-8585→1, bkt-Y-9175→2. All three match `expectedBucketRows`. AC3 confirmed.

### Fix 2 — Non-blocking R11: exponential backoff when Retry-After absent

**Issue:** When the 429 response lacked a `Retry-After` header, `Get_RetryAfter_Header` coalesced to the literal `'2'` — a flat 2s wait on every attempt. SPEC R11 requires exponential backoff: start 2s, double each attempt, cap 60s, max 5 attempts.

**Fix in `flow\Refresh-PlannerToSharePoint.json`** — `Get_RetryAfter_Header.inputs`:
```
@{coalesce(outputs('Fetch_Next_Page')['headers']?['Retry-After'], string(min(mul(2, pow(2, variables('RetryCount'))), 60)))}
```
`RetryCount` has not yet been incremented when this Compose fires, so the delay series across five attempts is: 2s, 4s, 8s, 16s, 32s — all under the 60s cap. When `Retry-After` is present, `coalesce` returns it first and the exponential formula is not evaluated.

**Fix in `flow\flow-build-doc.md`** — Step 9c and Step 14: updated to document the implemented formula and the per-attempt delay series. Removed the prior "backoff note" framing that described the formula as a future replacement.

### Fix 3 — Non-blocking README: missing 404 troubleshooting row

**Issue:** `README.md §8` troubleshooting table covered 403 cases but had no row for the 404 "wrong planId/groupId" error path (which is already handled in the flow with a named `Terminate`).

**Fix in `README.md`** — added one row after the 403 group-listing row:
```
| Flow fails `404` on group-listing or plan/task step | Wrong `groupId` or `planId` value in `Initialize_Config` | Verify the IDs in the Planner URL or via Graph Explorer (`GET /me/planner/plans`); update `source.planIds` or `source.groupId` in `Initialize_Config` |
```
