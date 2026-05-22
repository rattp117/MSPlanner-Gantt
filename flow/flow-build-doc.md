# Flow Build Doc — Refresh-PlannerToSharePoint

> **Purpose:** Step-by-step guide to build (or verify the imported skeleton in
> `Refresh-PlannerToSharePoint.json`) the Power Automate cloud flow that ingests
> Microsoft Planner data into four SharePoint lists on a recurrence schedule.
> Every action, expression, connection, and design decision is documented here
> so the user can build from scratch or audit the imported flow.
>
> **Audience:** the plan member who owns the Power Automate environment.
> No admin rights are needed for most steps; exceptions are flagged `[ADMIN]`.

---

## Prerequisites

Before opening Power Automate:

1. The SharePoint site `https://ngowhock.sharepoint.com/sites/PlannerReporting`
   exists and the member has **Contribute** access (or higher).
2. The four SharePoint lists are provisioned per `sharepoint/provision-PnP.ps1`
   (or the manual click-path in the README):
   - `PlannerTasks` (11 columns)
   - `PlannerBuckets` (4 columns)
   - `PlannerPlans` (3 columns)
   - `PlannerRunLog` (6 columns)
3. The member is a **member of the Planner plan's Entra group** (required for
   delegated `Tasks.Read` access; also covers the `orderHint` Graph GET).
4. For the **groupId source path only**: an admin has granted `Group.Read.All`
   consent (ADMIN-1). Not required for the `planIds` path.

---

## Step 1 — Create the flow

1. Go to `https://make.powerautomate.com` → **My flows** → **New flow** →
   **Scheduled cloud flow**.
2. Name: `Refresh-PlannerToSharePoint`.
3. Set recurrence: **Every 6 hours** (or match `config.flowScheduleCron`).
   - Frequency: Hour | Interval: 6 | Time zone: Asia/Bangkok.
4. Click **Create**.

Alternatively, import `Refresh-PlannerToSharePoint.json`:
- **My flows** → **Import** → **Import Package (Legacy)** → upload the JSON.
- At import time, bind the three connections (Planner, SharePoint, HTTP-Entra).
- After import, open the flow and update the `Initialize_Config` variable body
  with your actual `planIds`/`groupId`/`siteUrl` values.

---

## Step 2 — Add the three connections

You need exactly three connections, each signed in as the plan member:

| # | Connection name | Type | Why |
|---|---|---|---|
| 1 | Planner | Microsoft Planner (standard connector) | `ListGroupPlans`, `Get_Plan_Details`, `ListBuckets_V3`, `ListTasks_V3` |
| 2 | SharePoint | SharePoint Online (standard connector) | Read/create/update/delete list items in the four lists |
| 3 | HTTP-Entra | **HTTP with Microsoft Entra ID (preauthorized)** | Delegated Graph GET for bucket `orderHint` (Q-ORD) |

### How to create connection 3 (HTTP-Entra preauthorized)

1. In the flow editor, add an **HTTP with Microsoft Entra ID (preauthorized)**
   action (search "HTTP" in the action picker; it appears under the Microsoft
   Entra ID connector family).
2. When prompted, sign in as the plan member (same account used for Planner).
3. Base resource URL: `https://graph.microsoft.com`
4. Azure AD resource URL: `https://graph.microsoft.com`
5. Save the connection. It will reuse the member's existing `Tasks.Read`-class
   delegated access — **no new consent, no app registration**.

**Fallback (ADMIN-2b only):** If the preauthorized connector is blocked by your
tenant's DLP policy, use the non-preauthorized **"HTTP with Microsoft Entra ID"**
connector instead. This requires a one-time Global-Admin PowerShell grant:

```powershell
# Run as Global Admin — grants the non-preauthorized HTTP connector access
# to call Graph on behalf of users. Still no app registration.
Install-Module -Name Microsoft.PowerApps.Administration.PowerShell -Force
Add-ConnectorToBusinessDataGroup `
  -EnvironmentName "<your-environment-id>" `
  -ConnectorName "shared_webcontents" `
  -BusinessDataGroup "BusinessDataGroup"
```

After the admin grant, use the same connection setup as above.

---

## Step 3 — Initialize variables

Add **Initialize variable** actions in this order (each must complete before the
next starts; chain them sequentially):

| Variable | Type | Initial value | Purpose |
|---|---|---|---|
| `RunTimestamp` | String | `@{utcNow()}` | Stable run ID / GeneratedAt; captured once for R13 determinism |
| `Config` | Object | (see below) | All pipeline parameters — edit once, never hard-coded elsewhere |
| `SourceMode` | String | `""` | Set by validation step: `"planIds"` or `"groupId"` |
| `PlanIds` | Array | `[]` | Resolved list of plan objects/IDs |
| `AllTaskRows` | Array | `[]` | Accumulates all task store-rows across plans |
| `AllBucketRows` | Array | `[]` | Accumulates all bucket store-rows across plans |
| `AllPlanRows` | Array | `[]` | Accumulates all plan store-rows |
| `TotalTaskCount` | Integer | `0` | Running count across all plans |
| `SynthesizedCount` | Integer | `0` | Count of tasks with at least one null date (AC10b-model) |
| `ExcludedCount` | Integer | `0` | Count of tasks excluded under `noDateStrategy=exclude` |

### Config object value (edit to match your tenant)

```json
{
  "tenantId": "ngowhock.onmicrosoft.com",
  "source": {
    "planIds": ["xqQg5FS2LkCp935s-FIFm2QAFkHM"],
    "groupId": ""
  },
  "dataPrep": {
    "displayTimeZone": "Asia/Bangkok",
    "defaultDurationDays": 7,
    "noDateStrategy": "synthesize"
  },
  "store": {
    "kind": "sharepoint-list",
    "siteUrl": "https://ngowhock.sharepoint.com/sites/PlannerReporting",
    "listName": "PlannerTasks",
    "bucketsListName": "PlannerBuckets",
    "plansListName": "PlannerPlans",
    "runLogListName": "PlannerRunLog"
  }
}
```

Rules:
- Set exactly one of `source.planIds` (non-empty array) OR `source.groupId`
  (non-empty string). Both or neither triggers a config error (R1/AC1).
- To use `groupId`, clear `planIds` to `[]` and fill `groupId`.
- `noDateStrategy`: `"synthesize"` (default) or `"exclude"` (R7/AC10).

---

## Step 4 — Validate source config (R1/AC1)

Add a **Condition** action named `Validate_Source_Config`:

**Condition expression** (Power Automate expression language):

```
@or(
  and(
    greater(length(variables('Config')?['source']?['planIds']), 0),
    empty(variables('Config')?['source']?['groupId'])
  ),
  and(
    equals(length(variables('Config')?['source']?['planIds']), 0),
    greater(length(variables('Config')?['source']?['groupId']), 0)
  )
)
```

- **True branch:** Set variable `SourceMode` to:
  ```
  @{if(greater(length(variables('Config')?['source']?['planIds']), 0), 'planIds', 'groupId')}
  ```
- **False branch:** Add a **Terminate** action:
  - Run status: **Failed**
  - Code: `CONFIG_ERROR`
  - Message: `Exactly one of source.planIds or source.groupId must be set. Both or neither is invalid. No store rows written (R1/AC1).`

**Why:** R1 requires a config error with no partial write when both/neither are set.
The Terminate fires before any SharePoint write.

---

## Step 5 — Resolve plan IDs (R1/AC1/AC2/R12/AC15a)

Add a **Condition** action named `Resolve_PlanIds`:

**Condition:** `@equals(variables('SourceMode'), 'planIds')`

**True branch (planIds path):**

Set variable `PlanIds` to `@variables('Config')?['source']?['planIds']`.

**False branch (groupId path):**

1. Add action **List plans for a group** (Planner connector, operation
   `ListGroupPlans`), Group Id = `@variables('Config')?['source']?['groupId']`.

2. Add **Condition** to check for errors:
   - Check: `@or(equals(outputs('List_plans_for_a_group')['statusCode'], 403), equals(outputs('List_plans_for_a_group')['statusCode'], 404))`
   - True (error): **Terminate** with:
     - Code: `PERMISSION_OR_NOTFOUND_ERROR`
     - Message (dynamic):
       ```
       @{if(
         equals(outputs('List_plans_for_a_group')['statusCode'], 403),
         'HTTP 403: Missing Group.Read.All consent (ADMIN-1). No store rows written (R12/AC15a).',
         'HTTP 404: Wrong groupId. No store rows written (R12/AC15a).'
       )}
       ```
   - False (success): Set variable `PlanIds` to the full plan objects array:
     `@body('List_plans_for_a_group')?['value']`

     **Note:** For the groupId path, `PlanIds` contains plan objects. In the
     For_Each_Plan loop below, use
     `@{item()?['id']}` for PlanId and
     `@{indexOf(variables('PlanIds'), item())}` for PlanOrder (0-based listing index).

---

## Step 6 — For each plan loop

Add an **Apply to each** named `For_Each_Plan`, iterating over `@variables('PlanIds')`.

Set **Concurrency** → **Degree of parallelism** = 1 (sequential, so variable
accumulation is safe and 429-backoff is plan-level).

Inside the loop, add actions in this order:

### 6a — Extract PlanId and PlanOrder

**Compose** `Extract_PlanId`:
```
@{if(equals(variables('SourceMode'), 'planIds'), item(), item()?['id'])}
```

**Compose** `Extract_PlanOrder`:
```
@{if(equals(variables('SourceMode'), 'planIds'),
  indexOf(variables('Config')?['source']?['planIds'], item()),
  indexOf(variables('PlanIds'), item())
)}
```

### 6b — Get plan details (R12/AC15a)

Add **Get a plan** (Planner connector), Plan Id = `@outputs('Extract_PlanId')`.

Add error-check Condition:
- Check: `@or(equals(outputs('Get_a_plan')['statusCode'], 403), equals(outputs('Get_a_plan')['statusCode'], 404))`
- True: Terminate with message naming `Tasks.Read` as the missing scope (403) or
  wrong planId (404). No store rows written.

### 6c — Append plan row

**Append to array variable** `AllPlanRows`:
```json
{
  "PlanId": "@{outputs('Extract_PlanId')}",
  "PlanTitle": "@{body('Get_a_plan')?['title']}",
  "PlanOrder": "@{outputs('Extract_PlanOrder')}"
}
```

---

## Step 7 — Graph orderHint GET and ordinal sort (Q-ORD / R2 / AC3)

This is the key bucket-order step. After getting plan details:

### 7a — HTTP GET buckets via preauthorized connector

Add action **HTTP with Microsoft Entra ID (preauthorized)** (or the non-preauthorized
fallback per Step 2):

- Method: `GET`
- URL: `https://graph.microsoft.com/v1.0/planner/plans/@{outputs('Extract_PlanId')}/buckets`
- Connection: the HTTP-Entra connection created in Step 2.

Add error-check Condition:
- Check: `@or(equals(outputs('HTTP')?['statusCode'], 403), equals(outputs('HTTP')?['statusCode'], 404))`
- True: Terminate naming `Tasks.Read` (403) or plan not found (404). No store write.

### 7b — Sort by orderHint (ordinal / R2 / AC3)

**Compose** `Sort_Buckets_By_OrderHint_Ordinal`:
```
@sort(body('HTTP')?['value'], 'orderHint')
```

**Why this is ordinal:** Power Automate's `sort()` function on a string property
performs **byte-by-byte (ordinal) ASCII comparison** by default — it does NOT parse
the string as a number and it is NOT culture-aware. This is exactly what Planner's
order-hint comparison requires.

**AC3 proof:** With the `buckets-graph-orderhint.json` fixture (buckets returned
in order Y, Z, X by Graph), ordinal sort gives Z(0), X(1), Y(2). Numeric parse
would give Z(0), Y(1), X(2) — X and Y are transposed. `sort()` gives the correct
ordinal result.

### 7c — Assign BucketOrder

**Select** `Build_BucketOrderMap`:
- From: `@outputs('Sort_Buckets_By_OrderHint_Ordinal')`
- Map each item to:
  ```json
  {
    "id": "@item()?['id']",
    "BucketOrder": "@indexOf(outputs('Sort_Buckets_By_OrderHint_Ordinal'), item())"
  }
  ```

`indexOf` returns the 0-based position of each bucket in the sorted array.

---

## Step 8 — List real buckets via connector and build bucket rows

### 8a — Connector List Buckets

Add **List buckets in a plan** (Planner connector), Plan Id =
`@outputs('Extract_PlanId')`.

This gives bucket names. BucketOrder comes from Step 7 (Graph sort), not from
this response's return order.

### 8b — Initialize per-plan variables

Initialize:
- `KnownBucketIds`: Array = `@body('List_buckets_in_a_plan')?['value']`
  (the full bucket objects array, for orphan detection)
- `MaxBucketOrder`: Compose = `@length(outputs('Sort_Buckets_By_OrderHint_Ordinal'))`
  (number of real buckets; synthetic row gets this as BucketOrder)
- `HasOrphanTasks`: Boolean = `false`

### 8c — Append real bucket rows

**Apply to each** over `@body('List_buckets_in_a_plan')?['value']`:

For each bucket, find its BucketOrder from `Build_BucketOrderMap` using Filter:
```
@first(select(
  filter(outputs('Build_BucketOrderMap'), equals(item()?['id'], items('Append_Real_Bucket_Rows')?['id'])),
  'BucketOrder'
))
```

**Why `items('Append_Real_Bucket_Rows')` on the right-hand side:** Inside `filter()`,
`item()` refers to each element of the array being filtered (`Build_BucketOrderMap`
entries). The outer loop's current bucket is accessed via
`items('<outer-loop-action-name>')`. Using `item()` on both sides of `equals` makes
every predicate true — every map entry would match and all buckets would receive
`BucketOrder=0`. Always reference the outer loop item explicitly on one side.

Then **Append to array variable** `AllBucketRows`:
```json
{
  "BucketId": "@{item()?['id']}",
  "PlanId": "@{outputs('Extract_PlanId')}",
  "BucketName": "@{item()?['name']}",
  "BucketOrder": "@{outputs('Lookup_BucketOrder')}"
}
```

---

## Step 9 — List tasks with pagination and 429 handling (R3/R11/AC4/AC12)

### 9a — First page

Add **List tasks in a plan** (Planner connector), Plan Id =
`@outputs('Extract_PlanId')`.

Add error-check Condition for 403/404 (same pattern as Step 6b).

Initialize:
- `CurrentPageTasks`: Array = `@body('List_tasks_in_a_plan')?['value']`
- `NextLink`: String = `@{coalesce(body('List_tasks_in_a_plan')?['@odata.nextLink'], '')}`
- `RetryCount`: Integer = `0`

### 9b — Process first-page tasks

**Apply to each** over `@variables('CurrentPageTasks')` — see Step 10 for the
per-task mapping logic.

### 9c — Pagination Until loop (R3/AC4)

Add **Until** loop:
- Exit condition: `@equals(variables('NextLink'), '')`
- Limit: Count = 100, Timeout = PT1H

Inside the loop:

1. **HTTP GET** `@variables('NextLink')` using the HTTP-Entra connection.

2. **Condition** — is it a 429?
   - Check: `@equals(outputs('HTTP_NextPage')['statusCode'], 429)`
   - **True (429 — honor Retry-After, R11/AC12):**
     1. **Compose** `Get_RetryAfter_Header`:
        ```
        @{coalesce(outputs('Fetch_Next_Page')['headers']?['Retry-After'], string(min(mul(2, pow(2, variables('RetryCount'))), 60)))}
        ```
        When `Retry-After` is present, use it. When absent, compute exponential
        backoff: `min(2 * 2^RetryCount, 60)` seconds. Since `RetryCount` has not
        yet been incremented at this point, the delay series across attempts is:
        attempt 1 → 2s, attempt 2 → 4s, attempt 3 → 8s, attempt 4 → 16s,
        attempt 5 → 32s. All stay under the 60s cap.
     2. **Delay** for `@int(outputs('Get_RetryAfter_Header'))` seconds.
     3. **Increment variable** `RetryCount` by 1.
     4. **Condition** `@greaterOrEquals(variables('RetryCount'), 5)`:
        - True: **Terminate** (Failed, code `THROTTLED`):
          `"Five consecutive 429s. Store NOT overwritten (R11/AC12). Retry after throttle clears."`
        - This fires before any SharePoint write because writes happen after the
          For_Each_Plan loop completes — so the prior store state is intact.
   - **False (success):**
     1. Reset `RetryCount` to 0.
     2. Set `CurrentPageTasks` = `@body('HTTP_NextPage')?['value']`
     3. **Apply to each** over `@variables('CurrentPageTasks')` — same mapping
        logic as Step 10.
     4. Set `NextLink` = `@{coalesce(body('HTTP_NextPage')?['@odata.nextLink'], '')}`

---

## Step 10 — Per-task mapping logic (R4/AC5/AC6/AC10b-model/R7)

Inside each **Apply to each** over a page of tasks, add these actions in order:

### 10a — Assignees (R4/AC5)

**Compose** `Compute_Assignees`:
```
@{join(keys(coalesce(item()?['assignments'], json('{}'))), ';')}
```
Extracts the GUID keys of the `assignments` object and joins with `;`.
Result is an empty string when `assignments` is null or `{}`.

**Compose** `Compute_AssigneeCount`:
```
@{length(keys(coalesce(item()?['assignments'], json('{}')) ))}
```

### 10b — PercentComplete and Priority nulls (R4/AC5)

**Compose** `Compute_PercentComplete`: `@{coalesce(item()?['percentComplete'], 0)}`

**Compose** `Compute_Priority`: `@{coalesce(item()?['priority'], 5)}`

### 10c — Orphan bucket detection (R4/AC6)

**Compose** `Is_BucketId_Known`:
```
@{contains(join(select(variables('KnownBucketIds'), 'id'), '|'), item()?['bucketId'])}
```
Returns `true` if the task's `bucketId` is in the list of real bucket IDs for this plan.

**Compose** `Compute_StoredBucketId`:
```
@{if(outputs('Is_BucketId_Known'), item()?['bucketId'], concat('__nobucket__', outputs('Extract_PlanId')))}
```
**Critical:** For orphan tasks, the stored BucketId is the synthetic
`__nobucket__{PlanId}` string (not the raw unknown bucketId). This is what gets
written to `PlannerTasks.BucketId` so Module B's join resolves to the synthetic
bucket row.

**Condition** `Mark_HasOrphan_If_Needed`:
- If `@equals(outputs('Is_BucketId_Known'), false)`: Set `HasOrphanTasks` = true.

### 10d — SynthesizedCount (AC10b-model / R7)

**Compose** `Compute_IsSynthesized`:
```
@{or(empty(item()?['startDateTime']), empty(item()?['dueDateTime']))}
```
A task is counted as "will be synthesized" if EITHER startDateTime OR dueDateTime
is null/absent. The flow does NOT perform date synthesis (that is Power Query /
Module B). It only determines whether synthesis will occur when Module B processes
the raw columns.

**Condition** `Increment_SynthesizedCount_If_Needed`:
- If `@equals(outputs('Compute_IsSynthesized'), true)`: Increment `SynthesizedCount` by 1.

### 10e — ExcludedCount (AC10 / R7)

**Compose** `Compute_IsExcluded`:
```
@{and(
  equals(variables('Config')?['dataPrep']?['noDateStrategy'], 'exclude'),
  and(
    empty(item()?['startDateTime']),
    empty(item()?['dueDateTime'])
  )
)}
```
Only true when `noDateStrategy=exclude` AND both dates are null.
Under default `synthesize`, always false → ExcludedCount stays 0.

**Condition** `Increment_ExcludedCount_If_Needed`:
- If true: Increment `ExcludedCount` by 1.

### 10f — Append task row (RAW PASSTHROUGH — STACK §4)

**Append to array variable** `AllTaskRows`:
```json
{
  "TaskId":              "@{item()?['id']}",
  "PlanId":              "@{item()?['planId']}",
  "BucketId":            "@{outputs('Compute_StoredBucketId')}",
  "Title":               "@{item()?['title']}",
  "StartDateTimeRaw":    "@{item()?['startDateTime']}",
  "DueDateTimeRaw":      "@{item()?['dueDateTime']}",
  "CreatedDateTimeRaw":  "@{item()?['createdDateTime']}",
  "PercentComplete":     "@{outputs('Compute_PercentComplete')}",
  "Priority":            "@{outputs('Compute_Priority')}",
  "Assignees":           "@{outputs('Compute_Assignees')}",
  "AssigneeCount":       "@{outputs('Compute_AssigneeCount')}"
}
```

**IMPORTANT — No date synthesis here.** `StartDateTimeRaw`, `DueDateTimeRaw`,
and `CreatedDateTimeRaw` are stored as the exact strings Graph returned (or null).
The flow never synthesizes, defaults, or truncates date values. All synthesis
and TZ-truncation is Module B's job in Power Query (STACK §4 raw-passthrough rule).

**Increment** `TotalTaskCount` by 1.

---

## Step 11 — Synthetic (no bucket) row (R4/AC6)

After the `Pagination_Until_No_NextLink` loop ends:

**Condition** `Append_NoBucket_Row_If_Needed`:
- Check: `@equals(variables('HasOrphanTasks'), true)`
- True: **Append to array variable** `AllBucketRows`:
  ```json
  {
    "BucketId":    "@{concat('__nobucket__', outputs('Extract_PlanId'))}",
    "PlanId":      "@{outputs('Extract_PlanId')}",
    "BucketName":  "(no bucket)",
    "BucketOrder": "@{outputs('Initialize_MaxBucketOrder')}"
  }
  ```
  - `BucketOrder` = count of real buckets (0-based last real = count-1;
    synthetic gets count, making it last).
  - `BucketId` = `__nobucket__{PlanId}` — this exact format must match what
    `Compute_StoredBucketId` writes to task rows so Module B's join is non-broken.
  - `BucketName` = `(no bucket)` — literal, including parentheses (list-schema.md §2).
- False: nothing added (no orphan tasks in this plan → no synthetic row needed).

---

## Step 12 — Write to SharePoint (upsert-by-key, R13/AC13/STACK §8)

All writes happen AFTER all plans are fully ingested (ForEach loop completes).
This is the no-partial-write guarantee: a 429 Terminate in Step 9 fires before
this point, leaving the prior store state intact (R11/AC12/R13).

### 12a — Upsert PlannerPlans

**Apply to each** over `@variables('AllPlanRows')` (concurrency = 1):

1. **Get items** from `PlannerPlans` filtered: `fields/PlanId eq '@{item()?['PlanId']}'`
2. **Condition** `@greater(length(body('Get_items')?['value']), 0)`:
   - True: **Update item** (PATCH) with the SP list item ID from step 1.
   - False: **Create item** (POST).
   - Body for both: `{ "PlanId", "PlanTitle", "PlanOrder" }` from the row.

### 12b — Upsert PlannerBuckets

Same pattern, keyed on `BucketId`. Body: `{ "BucketId", "PlanId", "BucketName", "BucketOrder" }`.

### 12c — Upsert PlannerTasks

Same pattern, keyed on `TaskId`. Body: all 11 flow-written columns from list-schema.md §1.

### 12d — Delete missing tasks (upsert+delete-missing, STACK §8)

1. **Get items** from `PlannerTasks` with `$select=ID,TaskId` (all existing rows).
2. **Filter array** to find existing rows whose `TaskId` is NOT in `AllTaskRows`:
   ```
   @not(contains(join(select(variables('AllTaskRows'), 'TaskId'), '|'), item()?['fields']?['TaskId']))
   ```
3. **Apply to each** over the filtered set: **Delete item** by SharePoint item ID.

This pattern removes tasks that were deleted from Planner since the last run.
It does not apply to buckets or plans (those accumulate; old buckets are kept for
historical join integrity — if you want bucket cleanup, add the same pattern for
`PlannerBuckets` keyed on `BucketId`).

---

## Step 13 — Write RunLog (R7/AC10b-model/R13)

After all upserts and deletes complete, add a **Create item** action on
`PlannerRunLog`:

```json
{
  "RunId":           "@{variables('RunTimestamp')}",
  "GeneratedAt":     "@{variables('RunTimestamp')}",
  "TaskCount":       "@{variables('TotalTaskCount')}",
  "SynthesizedCount":"@{variables('SynthesizedCount')}",
  "ExcludedCount":   "@{variables('ExcludedCount')}",
  "PlanCount":       "@{length(variables('AllPlanRows'))}"
}
```

- `RunId` = `GeneratedAt` = `RunTimestamp` (the only value that differs between
  two identical-data runs, satisfying R13).
- `SynthesizedCount` = count of tasks where `startDateTime` OR `dueDateTime` was
  null (AC10b-model).
- `ExcludedCount` = count of no-date tasks excluded under `noDateStrategy=exclude`
  (AC10; 0 under default `synthesize`).
- `PlanCount` = number of plans processed (1 for planIds single plan; N for groupId).

RunLog rows accumulate (one per run). If you want to keep only the latest N rows,
add a **Get items** + **Delete item** cleanup step here on `PlannerRunLog`.

---

## Step 14 — Error surface summary (R12/AC15a)

Every 403/404 from Planner or Graph surfaces an explicit Terminate with:
- HTTP 403: names the missing delegated scope (`Tasks.Read` always;
  `Group.Read.All` on the group-listing call).
- HTTP 404: identifies the wrong ID (planId or groupId).
- No partial write: every Terminate fires before the SharePoint write phase.

429 handling (R11/AC12):
- Honor `Retry-After` header (seconds) when present.
- If absent: exponential backoff `min(2 * 2^RetryCount, 60)` seconds — gives
  2s, 4s, 8s, 16s, 32s across five attempts (all under 60s cap).
- After 5 consecutive 429s: Terminate (Failed, `THROTTLED`) before any store write.

Config error (R1/AC1):
- Both/neither source set: Terminate before any connector call.

---

## Step 15 — Determinism check (R13/AC13)

The flow is deterministic because:
- All source data is fetched before any write.
- Writes are upsert-by-key + delete-missing (idempotent given same input).
- `RunTimestamp` is the ONLY value that varies between runs on identical data.
- `AllTaskRows` / `AllBucketRows` / `AllPlanRows` are built in deterministic order:
  plan order (PlanOrder) × bucket ordinal sort × task page order (connector-stable).

Two runs on identical Planner data produce identical `PlannerTasks`,
`PlannerBuckets`, and `PlannerPlans` rows. Only `PlannerRunLog.GeneratedAt`
and `RunId` differ (R13/AC13).

---

## Connection wiring summary

| Action | Connection |
|---|---|
| `ListGroupPlans`, `Get_Plan_Details`, `Connector_List_Buckets`, `List_Tasks_Page1` | Planner (connection 1) |
| `Graph_Get_Buckets_OrderHint`, `Fetch_Next_Page` (pagination) | HTTP-Entra preauthorized (connection 3) |
| All SharePoint Get/Create/Update/Delete items | SharePoint (connection 2) |

All three connections are owned and signed in by the same plan member.
