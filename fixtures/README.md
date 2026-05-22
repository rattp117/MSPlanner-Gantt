# Fixtures — Index

These JSON fixtures are the **frozen shared surface** between Module A (ingestion flow)
and Module B (Power BI model/report). They serve two roles simultaneously:

- **Module A:** expected output — what the flow must write to the SharePoint lists.
- **Module B:** only input during offline development — Power Query loads these instead
  of live SharePoint lists.

All fixtures reflect the SPEC §2.2 Graph / connector response shapes. Planner task
fields follow the spec exactly: `percentComplete` 0..100 nullable, `priority` nullable,
`assignments` as a GUID-keyed object (not an array), `startDateTime`/`dueDateTime`
nullable with `Z` suffix, `createdDateTime` always present with fractional seconds.

---

## File inventory

| File | Contents | ACs exercised |
|---|---|---|
| `single-plan.tasks.json` | 6 tasks for one plan — one of each date class (both / start-only / due-only / no-dates) + one TZ-edge task + one orphan task (unknown bucketId) | AC1, AC5, AC6, AC7, AC8, AC8b, AC9, AC11 |
| `single-plan.buckets.json` | Connector `ListBuckets_V3` response for the single plan (2 real buckets; does NOT include the orphan `bucketId`) | AC6 (orphan detection) |
| `group-2plan.tasks.json` | Two plans (Plan-1: 2 tasks; Plan-2: 3 tasks split across two connector pages) inside one group | AC2, AC4, AC15, AC16, AC17, AC18 |
| `group-2plan.buckets.json` | Buckets for both plans; each row carries `planId` | AC2, AC17, R15 |
| `buckets-graph-orderhint.json` | Raw Graph `GET /planner/plans/{planId}/buckets` response with 3 buckets returned in insertion order. Contains a `_proof` block showing that **ordinal sort ≠ numeric sort** for these hints — X and Y are transposed — so any numeric-parse implementation fails AC3. Also contains `expectedBucketRows` showing the correct `BucketOrder` values. | AC3, R2 |
| `empty-plan.json` | Plan with zero tasks, one bucket. Includes `expectedStoreRows` showing the Plans row still written, Tasks empty, RunLog with TaskCount=0. | AC14, R14 |
| `expected-store-rows.json` | Expected **PlannerTasks SharePoint list rows** (flow-written columns only) for all 6 tasks from `single-plan.tasks.json`, plus expected `PlannerBuckets` rows (including the synthetic `(no bucket)` row) and expected `RunLog` counts. Annotated with the date class and the applicable AC for each row. | AC5, AC6, AC7, AC8, AC8b, AC9, AC10b-model, AC11 (store boundary) |

---

## The orderHint proof (AC3 / R2) — concrete

`buckets-graph-orderhint.json` uses these three hint strings:

| Bucket | orderHint | Ordinal rank | Numeric value | Numeric rank |
|---|---|---|---|---|
| `bkt-Z-8175` | `"8175523925777+"` | 0 (smallest) | 8,175,523,925,777 | 0 (smallest) |
| `bkt-X-8585` | `"8585752723360752+"` | 1 | 8,585,752,723,360,752 | 2 (LARGEST) |
| `bkt-Y-9175` | `"9175523925777+"` | 2 (largest) | 9,175,523,925,777 | 1 |

Ordinal: Z(0), X(1), Y(2).
Numeric: Z(0), Y(1), X(2).

X and Y are transposed. An implementation that parses the hints as integers assigns X `BucketOrder=2` and Y `BucketOrder=1` — the reverse of the correct values. Vera's AC3 test should assert `BucketOrder` for all three bucket IDs against `expectedBucketRows` in the fixture.

---

## How Module B loads fixtures offline

Replace the live SharePoint connector call with `Json.Document(File.Contents("path\to\fixture.json"))` in
the relevant M query. The `expected-store-rows.json` rows are already shaped as SharePoint list items
(flow-written columns only); swap the source in `Tasks.m` and `Buckets.m` to point at these files
during offline testing. The derived columns (`Start`, `End`, `DateStatus`, etc.) are computed by M
from the raw fields — they are never in the fixture.

---

## Coverage map (ACs → fixtures)

| AC | Fixture(s) |
|---|---|
| AC1 (planIds source) | `single-plan.tasks.json` |
| AC2 (groupId → combined) | `group-2plan.tasks.json`, `group-2plan.buckets.json` |
| AC3 (bucket orderHint sort) | `buckets-graph-orderhint.json` |
| AC4 (pagination) | `group-2plan.tasks.json` (page1 + page2 for Plan-2) |
| AC5 (Assignees/AssigneeCount/BucketId mapping) | `single-plan.tasks.json`, `expected-store-rows.json` |
| AC6 (orphan → (no bucket)) | `single-plan.tasks.json`, `expected-store-rows.json` |
| AC7 (DateStatus classification) | `single-plan.tasks.json`, `expected-store-rows.json` |
| AC8 (start-only / end-only synthesis) | `single-plan.tasks.json`, `expected-store-rows.json` |
| AC8b (default 7d duration) | `single-plan.tasks.json` (no explicit `defaultDurationDays` set → 7d applies) |
| AC9 (no-date → synthesize) | `single-plan.tasks.json`, `expected-store-rows.json` |
| AC10 (no-date → exclude) | Not a separate fixture — test by changing strategy parameter against the no-date task in `single-plan.tasks.json` |
| AC10b-model (SynthesizedCount) | `expected-store-rows.json` (RunLog section: SynthesizedCount=3) |
| AC11 (TZ truncation) | `single-plan.tasks.json` (task `05kdWp...`, `DueDateTimeRaw="2026-05-15T01:00:00Z"`) |
| AC13 (deterministic) | Any fixture — two runs on same fixture must produce identical store rows except RunLog |
| AC14 (empty plan) | `empty-plan.json` |
| AC16 (combined total) | `group-2plan.tasks.json` |
| AC17 (By Bucket: Plan→Bucket grouping) | `group-2plan.tasks.json`, `group-2plan.buckets.json` |
| AC18 (N buckets / one bar per task on Total) | `group-2plan.tasks.json`, `group-2plan.buckets.json` |
