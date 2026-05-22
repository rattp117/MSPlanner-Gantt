# Tech Stack — Microsoft Planner → Power BI Gantt (per-bucket + grand total, refreshable, shareable)

> **Round-2 trade-off headline (for Archi → user):** The locked **exact-Planner-board-order** requirement (Q-ORD) does **NOT** force an Azure AD app registration or a client secret. It is satisfied by adding one **delegated** Microsoft Graph GET to the existing cloud flow via the in-box **"HTTP with Microsoft Entra ID (preauthorized)"** connector — which uses a Microsoft first-party preauthorized app, signs in as the same member, and requires **no app registration and no extra admin consent** (the `Tasks.Read`-class delegated access the flow already uses covers `GET /planner/plans/{planId}/buckets`; verified — least-privileged delegated permission is `Tasks.Read`). Setup burden rises by exactly **one connection + one HTTP action + one sort step**. There is a fallback (the non-preauthorized "HTTP with Microsoft Entra ID" connector) that needs a one-time Global-Admin PowerShell grant but still no app registration; use it only if the preauthorized connector is DLP-blocked. No tied-stack escalation needed.

## 1. Context
We are delivering a Power BI solution that shows Microsoft Planner tasks as a Gantt grouped by bucket, with a combined grand total, %-complete fill, and synthesized bars for undated tasks — refreshed on a schedule and shared in-org. **Greenfield**, but not a code app: the deliverable is three configuration/authoring artifacts (a Power Automate cloud flow, two+ SharePoint lists, and a `.pbix`) plus offline-testable M/DAX and JSON fixtures. There is **no live Power BI / Power Automate runtime in this environment**, so Luna authors artifacts and a manual setup guide; the user runs them in their own tenant. The platform (Power BI), ingestion path (Power Automate Planner connector → SharePoint → scheduled refresh), and the §4 SharePoint star-schema contract are **locked by the spec**; this doc pins every remaining concrete choice. Round 2 incorporates four locked Phase-4 user decisions (Q-ORD exact board order, Q-GANTT OSS visual locked, Q-TZ Asia/Bangkok default, and confirmed GUID-only assignees + upsert/delete-missing).

## 2. Stack decisions

| Layer | Choice | Version | Reason |
|---|---|---|---|
| Ingestion | Power Automate cloud flow, Planner Standard connector | current cloud | Spec-locked path; gateway-free, no app registration, delegated member auth |
| Connector actions | `ListGroupPlans`, `ListBuckets_V3`, `ListTasks_V3` | V3 (verified live) | Confirmed against connector reference; non-deprecated operation IDs |
| **Bucket order source** | **`HTTP with Microsoft Entra ID (preauthorized)` connector → delegated Graph `GET /planner/plans/{planId}/buckets`** | in-box connector, Graph **v1.0** | **NEW (Q-ORD).** `plannerBucket.orderHint` is on Graph **v1.0** (verified); the connector reuses the member's delegated `Tasks.Read`-class access — **no app registration, no new consent** |
| Store | SharePoint Online lists (`PlannerBuckets`, `PlannerTasks`, `PlannerPlans`, `PlannerRunLog`) | SPO current | Cloud-to-cloud OAuth2 refresh, no gateway; spec contract §4 |
| List provisioning | PnP PowerShell template (XML) + a manual fallback in README | PnP.PowerShell 2.x | Reproducible, scriptable; manual click-path as offline fallback |
| Data prep | Power Query (M) | Power BI Desktop, current | Date synthesis runs on every scheduled refresh; one place, testable, no DAX recompute caveats |
| Measures | DAX | — | `SynthesizedCount`, `TaskCount`, `Avg % Complete` per §4.4/§5 |
| Gantt visual | **`microsoft/powerbi-visuals-gantt` (MIT, open source) — LOCKED PRIMARY** | latest `.pbiviz` release | **Q-GANTT locked.** Free, native %-complete shading + Legend grouping/color; user accepted the "allow custom visuals" admin prereq. MAQ dropped |
| Gantt fallback (documented only) | Matrix / measure-driven (data-bar) Gantt | — | One-line documented fallback if custom visuals are ever disallowed; **not** a co-primary |
| Authoring tool | Power BI Desktop | current | Builds `.pbix`; only tool that authors the model + report |
| Publish/refresh/share | Power BI service, workspace + app | Pro or PPU/Premium | Org has Pro/Premium (locked decision); scheduled refresh + app sharing |
| Fixtures | Frozen JSON shaped to connector + Graph output | — | Drive offline [F] ACs; module-B input and module-A write target |

## 3. Project structure
Greenfield additions under `C:\Users\Demo\planner-gantt`. Files match the spec's §11 file ownership so the two Luna+Vera module pairs share one contract.

```
planner-gantt\
  flow\
    Refresh-PlannerToSharePoint.json     ← exported Logic Apps flow definition (Module A)
    flow-build-doc.md                    ← step-by-step build incl. the Graph-orderHint HTTP action (Module A)
  sharepoint\
    list-schema.md                       ← Buckets / Tasks / Plans / RunLog columns, types, keys (Module A)
    provision-PnP.ps1                    ← PnP PowerShell list provisioning template
  powerbi\
    queries\
      Buckets.m                          ← Buckets query + (no bucket) row, R4/R2 (Module B)
      Tasks.m                            ← Tasks query + date synthesis + TZ, R5/R6/R8 (Module B)
    measures.dax                         ← SynthesizedCount, TaskCount, Avg % Complete (Module B)
    report-layout.md                     ← Gantt field bindings, grouping, grand total, styling, slicers (Module B)
    theme.json                           ← report theme incl. synthesized-bar data color (Module B)
  fixtures\
    *.json                               ← frozen connector + Graph-bucket fixtures, shared surface (built first)
  README.md                              ← tenant setup walkthrough: connection owners, import, provision, publish, refresh, share
  STACK.md                               ← this file
```

`theme.json` is the only addition beyond the spec's file list — it carries the synthesized-bar color so the styling is version-controlled, not click-only. The bucket-order fixtures now include the raw Graph `/buckets` response (with `orderHint`) so the R2 sort is offline-testable.

## 4. Key design patterns

- **Raw passthrough in the flow; all derivation downstream** — the flow stores `StartDateTimeRaw`/`DueDateTimeRaw` nullable, never synthesizes dates. Keeps the synthesis rule in one place (Power Query) and offline-testable. Spec §4.1 note, R6. Example: flow writes `DueDateTimeRaw = null` when the task has no due date — no defaulting.
- **Synthesis in Power Query (M), not DAX** — derivation (`Start`, `End`, `DateStatus`, `Synthesized`, `SynthesisBasis`, `DurationDays`, `PercentCompleteDecimal`) runs once per refresh as computed columns, materialized in the model. M is chosen over DAX because: (a) it runs deterministically on scheduled refresh, (b) date/time-zone truncation is cleaner in M (`DateTimeZone` functions), (c) it is testable against fixtures without the DAX engine. Example: a no-date task gets `Start = Date.From(DateTimeZone.SwitchZone(createdDateTime, +7, 0))`, `End = Start + DurationDays`.
- **Star-ish model: `Buckets` 1—* `Tasks` on `BucketId`** — single fact + dimensions (`Buckets`, `Plans`), `RunLog` standalone; no snowflake. Synthetic `(no bucket)` row added in `Buckets.m` so orphan-bucket tasks still join, ordered **last** within its plan (R4).
- **Exact bucket order via Graph `orderHint`, sorted by order-hint string comparison (R2) — REVISED for Q-ORD.** The flow makes a **delegated Graph GET** per plan (`GET /planner/plans/{planId}/buckets`) through the in-box **"HTTP with Microsoft Entra ID (preauthorized)"** connector, signed in as the member. It then sorts the returned buckets by the `orderHint` **string** using Planner's order-hint comparison (lexicographic on the documented order-hint format — *not* numeric), and writes `BucketOrder` = 0-based sequential index after that sort, **within each plan** (then globally sequenced by `PlanOrder` then in-plan order for the cross-plan total, R15). The report sorts `BucketName` *by* `BucketOrder` (Sort-by-column). This **replaces** the round-1 "trust connector return order" approach, which gave no guaranteed board order. Example: buckets returned `["b","a","c"]` with `orderHint ["8585...","8175...","9223..."]` sort to `a(0), b(1), c(2)`.
- **Order-hint string comparison — concrete rule for Luna/Vera (R2).** Planner order hints are ASCII strings compared **byte-by-byte (ordinal)**, ascending; this is plain ordinal string sort in M (`Order.Ascending` on the text, using `Comparer.Ordinal`), **not** `Value.Compare` culture-aware and **not** numeric parse. The trailing `+`/`!`/space characters are part of the string and sort naturally under ordinal comparison. Fixture must include hints whose ordinal order differs from numeric order to prove the distinction (AC3).
- **Legend-driven grouping + data color on the Gantt** — `BucketName` on Legend gives one-bar-per-task grouping and per-bucket color in a single field well; a second Gantt with Legend removed gives the grand total. R10.
- **Time zone defaults to `Asia/Bangkok` (UTC+7), config-overridable — REVISED for Q-TZ.** The `displayTimeZone` Power Query parameter defaults to **`Asia/Bangkok`** (matches SPEC §2.1 and the previously locked decision). M does `DateTimeZone.SwitchZone(ts, 7, 0)` then `Date.From(...)` to truncate to a calendar date (R8/AC11). The conversion mechanism is unchanged from round 1 — only the default value changed from the incorrect `UTC`.
- **Parameterized queries** — `defaultDurationDays` (7), `displayTimeZone` (**`Asia/Bangkok`**), `SharePointSiteUrl` as Power Query parameters so build-time config is not hard-coded. Spec §2.1.

## 5. Dependencies to add

| Package / artifact | Version | Purpose | Size / risk note |
|---|---|---|---|
| Planner connector | Standard, in-box | Read plans/buckets/tasks (synthesis source) | No install; ~100 calls/60s class throttle (R11). Basic plans only — Premium/PfW out of scope |
| **HTTP with Microsoft Entra ID (preauthorized) connector** | Standard, in-box | **Delegated Graph GET for bucket `orderHint` (Q-ORD)** | **No install, no app registration, no client secret.** Uses MS first-party preauthorized app + member delegated auth; +1 connection + 1 HTTP GET per plan against the same throttle budget |
| SharePoint connector (Power Automate) | Standard, in-box | Write list items | No install; "not shareable" connection (per-user) |
| SharePoint Online list connector (Power BI) | in-box | Read lists into model | No install; OAuth2, no gateway |
| `microsoft/powerbi-visuals-gantt` | latest release `.pbiviz` | Gantt visual (LOCKED primary) | MIT, free; import from AppSource or load the signed `.pbiviz`. Requires "allow custom visuals" tenant setting (user accepted) — §6/§8 |
| PnP.PowerShell | 2.x | List provisioning script | Optional; manual click-path is the fallback. Run once per tenant by an admin |

No application package manager, no runtime dependencies, no licensed visual, **no Entra app registration**. **Net new licensing cost: none.** **Net new setup vs round 1:** one preauthorized HTTP connection + one HTTP action per plan in the flow.

## 6. Integration points
What touches the tenant and must be wired up:

- **Power Automate connections (now three connection types):** one Planner connection + one SharePoint connection + **one "HTTP with Microsoft Entra ID (preauthorized)" connection**, all **owned by a member of the Entra group** `02bd9fd6-…`. The HTTP-Entra connection signs in as that same member; a 403 on either the Planner action or the Graph GET means the owner is not a group member (R12/AC15a). All three are member-delegated — no service principal.
- **Bucket-order Graph call (Q-ORD).** For each plan, after `ListBuckets_V3` (or in place of relying on its order), call `GET https://graph.microsoft.com/v1.0/planner/plans/{planId}/buckets` via the preauthorized HTTP connector, parse `value[].orderHint` + `value[].id`, sort ordinal-ascending, and emit `BucketOrder`. **Consent:** none new — `GET /planner/.../buckets` is satisfied by the member's least-privileged **`Tasks.Read`** delegated permission (verified), which is below the `Group.Read.All` the group-source path (ADMIN-1) already consents to. Throttle: +1 Graph request per plan, trivially within R11; counts against Graph (not the Planner connector) limits, so it does not compete with the task-fetch budget.
- **Build-time parameters baked into the flow:** `groupId`, optional `planIds` allow-list, `refreshFrequency` (daily). These are not runtime inputs (spec §2.1).
- **SharePoint site + four lists** (`PlannerTasks`, `PlannerBuckets`, `PlannerPlans`, `PlannerRunLog`) — provisioned via `provision-PnP.ps1` or manually; `BucketId`/`TaskId`/`PlanId` are the upsert keys.
- **Power BI data source credential** — the published dataset's SharePoint source authenticated as the **same member** via OAuth2; re-auth in dataset settings if the token expires (AC15b failure surface).
- **Scheduled refresh** — dataset refresh set daily/twice-daily (`06:00,18:00 Asia/Bangkok` per spec), **offset after** the flow's run window (R16). Pro allows up to 8/day, PPU/Premium up to 48/day — within either.
- **Tenant-admin prerequisites:** see §8 table. The Q-ORD change adds **no new admin step** under the preauthorized connector; it only adds a conditional one if that connector is DLP-blocked and the non-preauthorized variant must be used.
- **No migrations, no servers, no env vars, no app registration** — all config lives in the flow, the lists, and the `.pbix` parameters.

## 7. Alternatives considered
- **Round-1 "trust connector return order" for buckets** — rejected this round: it gave no guaranteed Planner board order (Q-ORD now requires exact order). Replaced by the delegated Graph `orderHint` GET.
- **App registration + client-credentials Graph for `orderHint`** — rejected: unnecessary. The endpoint works with the member's existing delegated `Tasks.Read`; an app registration would add secret management + admin consent for zero benefit.
- **Non-preauthorized "HTTP with Microsoft Entra ID" connector** — kept as a documented fallback only: it needs a one-time Global-Admin PowerShell authorization (still no app registration). Use only if the preauthorized connector is blocked by DLP.
- **Reading `orderHint` from the standard Planner connector's `ListBuckets_V3`** — rejected: the connector response does not reliably surface a sortable `orderHint`; the Graph v1.0 entity does (verified). One small HTTP action is cheaper than fighting the connector shape.
- **MAQ Software Gantt** — dropped (Q-GANTT locked OSS). MAQ free tier caps grouping at 4 categories and gates progress styling behind a paid tier; OSS visual has neither limit at zero cost.
- **Ingestion via Graph in Power Query (`Web.Contents` + bearer)** — rejected (spec §3.3): dynamic OAuth2 in M blocks service-side scheduled refresh without a gateway. (Note: this is *ingestion*; the Q-ORD Graph call lives in the **flow**, not in M, so it is unaffected by this constraint.)
- **Synthesis in DAX calculated columns** — rejected: weaker date/time-zone handling, not unit-testable against fixtures offline.
- **Full clear+rewrite of SharePoint each run** — see §8 call-out; chose upsert + delete-missing instead (user-confirmed).

## 8. Easy-to-implement bias — call-outs
- **Exact bucket order costs one HTTP action, not an app registration (Q-ORD).** Chose the **preauthorized** HTTP-Entra connector specifically because it is the lowest-setup path that still yields the exact, Graph-authoritative `orderHint`: no app registration, no secret, no new consent, member-delegated like every other connection. *If Luna finds the preauthorized connector is DLP-blocked in the tenant, fall back to the non-preauthorized "HTTP with Microsoft Entra ID" connector (one-time Global-Admin PowerShell grant, still no app registration) and log it in §10.*
- **Time zone defaults to `Asia/Bangkok` (UTC+7), config-overridable (Q-TZ corrected).** Set via the `displayTimeZone` parameter; no auto-detect. M does `DateTimeZone.SwitchZone(ts, 7, 0)` then `Date.From` to truncate to a calendar date (R8/AC11). Round 1's UTC default was wrong and is fixed everywhere in this doc.
- **Write mode = upsert-by-key + delete-missing (user-confirmed).** For each plan, upsert items keyed on `TaskId`/`BucketId` (Get item by key → update, else create), then delete list items whose key was not seen in this run. Gentler on throttling than clear+rewrite and leaves the list consistent on partial failure. *If Luna finds the per-item delete-missing loop pushes the flow over the throttle budget on a large plan, fall back to clear+rewrite of just `PlannerTasks` and log it in §10.*
- **Synchronous flow, no batching service.** One `List buckets` + one Graph `orderHint` GET + one `List tasks` per plan, Apply-to-each over the returned `value`, with a `Delay` action only if plan count is high (R11). No Azure Function, no Service Bus.
- **Assignees stored as GUIDs only (user-confirmed for v1).** No `Office 365 Users` per-user lookup — it multiplies connector calls against the throttle for cosmetic value. Report shows GUIDs or an assignee count. Display names are a v2 line item.
- **OSS visual, not paid (Q-GANTT locked).** Zero licensing, fewer approval hoops; the only prerequisite is the "allow custom visuals" tenant setting, which the user accepted.

### Tenant-admin / setup steps (each flagged separately)
| # | Step | When required | Q-ORD impact |
|---|---|---|---|
| ADMIN-1 | Grant **`Group.Read.All`** admin consent | Only for the **group** source path (R1/R12) | None new — already covers the bucket `orderHint` GET (which needs only `Tasks.Read`) |
| ADMIN-2 | Allow **Planner + SharePoint + HTTP-with-Entra (preauthorized)** connectors in the Power Platform **DLP** policy | Only if DLP restricts them | The HTTP-Entra connector is the only addition to the DLP allow-list this round |
| ADMIN-2b | **Conditional fallback only:** if the preauthorized HTTP-Entra connector is DLP-blocked, an admin runs a **one-time Global-Admin PowerShell grant** for the non-preauthorized "HTTP with Microsoft Entra ID" connector | Only if ADMIN-2 cannot allow the preauthorized connector | This is the entire extra burden in the fallback case — still **no app registration** |
| ADMIN-3 | Provision the **SharePoint site/lists** + grant member contribute | Only if site creation is locked down | None |
| ADMIN-4 | **Allow custom visuals** in the Power BI tenant-visuals setting (for the OSS Gantt `.pbiviz`) | Required (Q-GANTT locked, user accepted) | None |

**No gateway, no Premium capacity, and no Entra app registration / client secret** are required for the chosen pipeline — including the Q-ORD bucket-order mechanism.

## 9. Hand-off to Luna

**Build the shared surface first (sequential, before the two modules split):** finalize `sharepoint\list-schema.md` (the §4 column contract, incl. `Buckets.BucketOrder` int and `Tasks.PercentCompleteDecimal`) and the `fixtures\*.json` set. Fixtures must now include: a single plan; a 2-plan group; one task of each date class (both / start-only / due-only / none); an unknown-`bucketId` task; an empty plan; **and the raw Graph `/planner/plans/{planId}/buckets` response with `orderHint` strings whose ordinal sort differs from their numeric reading** (so AC3's order-hint string comparison is provable offline). Everything keys off these shapes.

**Then Module B (model & report, mostly offline-testable) is the best starting point** because it owns the bulk of the ACs and needs only fixtures:
1. `powerbi\queries\Tasks.m` — load from fixtures, classify `DateStatus` (R5), synthesize `Start`/`End`/`Synthesized`/`SynthesisBasis`/`DurationDays` (R6), TZ-truncate with `displayTimeZone` default **`Asia/Bangkok`** (R8/AC11), and add `PercentCompleteDecimal = PercentComplete / 100`. AC7–AC13 + AC11 live here.
2. `powerbi\queries\Buckets.m` — `(no bucket)` row + `BucketOrder` derived by **ordinal** sort on the `orderHint` strings from the Graph fixture (R4/R2/AC3).
3. `powerbi\measures.dax` — `SynthesizedCount`, `TaskCount`, `Avg % Complete`.
4. `powerbi\report-layout.md` + `theme.json` — bind the **locked OSS Gantt per the binding spec below**.

**Module A (flow, store, refresh, share)** builds in parallel against the same `list-schema.md`: author `Refresh-PlannerToSharePoint.json` (or `flow-build-doc.md`) **including the preauthorized HTTP-Entra Graph GET for `orderHint` and the ordinal sort step (Q-ORD)**, `provision-PnP.ps1`, and the README setup sections (now covering the third connection type).

**Wire up last (integration, in the user's tenant):** point the `.pbix` at the real lists (swap out fixtures), run the live flow, configure scheduled refresh offset after it, then verify the [L] manual ACs and publish + share via app.

### Gantt visual bindings — re-confirmed against the LOCKED `microsoft/powerbi-visuals-gantt`
The locked OSS visual's data roles are **Task, Start Date, Duration, % Completion, Legend, Resource** (it does not take Start + End + Duration simultaneously). The round-1 corrections stand and are consistent with the locked visual:
- Bind **Start Date = `Start`**, **Duration = `DurationDays`** (Start + Duration; do **not** also bind End).
- Bind **% Completion = `PercentCompleteDecimal`** — the visual expects a **decimal 0–1** (0.85 = 85%); `PercentComplete` is stored 0–100, so bind the `PercentCompleteDecimal = PercentComplete / 100` column added in `Tasks.m`. (Binding 0–100 shows no fill / a count — known gotcha.)
- Bind **Task = `Title`**, **Legend = `BucketName`** (grouping + per-bucket color), **Resource = `AssigneeIds`** (optional; GUIDs).
- Synthesized-bar distinction: no first-class "estimated" flag — drive **bar data color by `Synthesized`/`DateStatus`** via Legend or conditional formatting in `theme.json`, plus the `SynthesizedCount` card and a `DateStatus` slicer.
- `Start` must be a **date column, not a date hierarchy** (visual requirement).
- Bucket sort: set `BucketName` **Sort-by-column = `BucketOrder`** so the Legend/axis follows exact board order (R2).
- Grand total = a second Gantt instance with **Legend removed** (or its own page).

## 10. Revision log

**Round 2 (2026-05-22) — locked Phase-4 user decisions applied:**
- **Q-ORD (exact Planner board order — REQUIRED).** Replaced round-1's "trust connector return order / no `orderHint` available" approach. Pinned a concrete mechanism: a **delegated Graph `GET /planner/plans/{planId}/buckets`** via the in-box **"HTTP with Microsoft Entra ID (preauthorized)"** connector, signed in as the member, then sort by the `orderHint` **string** using **ordinal** comparison (R2) → `BucketOrder` 0-based sequential within plan. **Verified:** `plannerBucket.orderHint` is on Graph v1.0, and the endpoint's least-privileged delegated permission is `Tasks.Read` (≤ the `Group.Read.All` the group path already consents to) — so **no app registration, no client secret, no new admin consent**. Updated §2 (new row + visual lock), §3 (fixtures incl. raw Graph response), §4 (R2 derivation + ordinal-comparison rule), §5 (new dependency), §6 (Graph call + consent + throttle), §8 (call-out + ADMIN-2/2b), §9 (Module A + B steps). Fallback: non-preauthorized HTTP-Entra connector (one-time Global-Admin PowerShell grant, still no app registration) if the preauthorized connector is DLP-blocked.
- **Q-GANTT (lock OSS visual).** Locked `microsoft/powerbi-visuals-gantt` as sole primary; **dropped MAQ**; demoted the matrix/measure-driven Gantt to a one-line documented fallback. User accepted the "allow custom visuals" admin prereq (ADMIN-4). Re-confirmed the §9 binding correction (Start + Duration, `% Completion = PercentCompleteDecimal` 0–1, Legend = `BucketName`) is consistent with the locked visual's data roles. Updated §2, §5, §7, §8, §9.
- **Q-TZ / Q3 (time-zone default).** Corrected `displayTimeZone` default from the wrong `UTC` to **`Asia/Bangkok`** (UTC+7), config-overridable — matches SPEC §2.1 and the prior locked decision. M conversion (`DateTimeZone.SwitchZone(+7,0)` then `Date.From`) unchanged; only the default value changed. Updated §4 (two bullets), §8 call-out, the parameter list, §9.
- **Confirmed as-is (no change):** assignees stored as **GUIDs only** (v1), and write mode = **upsert-by-key + delete-missing**. Both moved from "open question" to "user-confirmed" wording; the round-1 "Back to the user" section is removed since all five questions are now resolved.
