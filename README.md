# Microsoft Planner → Power BI Gantt — Tenant Setup Guide

> **Who this is for:** the plan member who owns the Power Automate environment
> and Power BI workspace. This guide walks through every step to go from zero to a
> live, scheduled Gantt report in your tenant.
>
> **No admin rights are needed for most steps.** Admin-required steps are marked
> `[ADMIN]` and grouped in §7 so you can request them up front.

---

## Overview

The pipeline has three components:

```
Microsoft Planner
    │  Power Automate cloud flow (every 6 h, delegated member auth)
    ▼
SharePoint Online lists (PlannerTasks / PlannerBuckets / PlannerPlans / PlannerRunLog)
    │  Power BI scheduled refresh (cloud-to-cloud OAuth2, no gateway)
    ▼
Power BI report (per-bucket Gantt + combined total, published in-org)
```

No on-premises data gateway, no Entra app registration, no client secret.
The only credentials are the member's own delegated sign-ins on three connections.

---

## §1 — Prerequisites

| Requirement | Details |
|---|---|
| Microsoft 365 / Power Platform license | Power BI Pro or PPU (or Premium capacity) |
| Plan membership | You are a member of the Planner plan's Entra group |
| SharePoint site | `https://ngowhock.sharepoint.com/sites/PlannerReporting` exists and you have **Contribute** access (or ask an admin — ADMIN-3) |
| Power BI Desktop | Latest version (for authoring `PlannerGantt.pbix`) |
| PnP.PowerShell | v2.x — only needed for the scripted provisioning path (optional; manual click-path in §3.b) |

---

## §2 — Tenant-admin steps (collect admin approvals first)

Request these from your Microsoft 365 / Power Platform admin **before** you start,
so you are not blocked mid-setup. Each is conditional — check whether it applies
to your tenant.

| # | Step | When required | What the admin does |
|---|---|---|---|
| ADMIN-1 | Grant `Group.Read.All` admin consent | Only for the **groupId source path** (listing all plans in a group). Not needed when `planIds` is set explicitly. | In Azure portal → Entra ID → App registrations → find the Power Platform connection's app → API permissions → Grant admin consent for `Group.Read.All`. |
| ADMIN-2 | Allow Planner, SharePoint, and HTTP-with-Entra (preauthorized) connectors in the Power Platform **DLP** policy | Only if your tenant's DLP policy restricts these connectors. | In Power Platform admin center → Data policies → add these three connectors to the Business data group. |
| ADMIN-2b | One-time Global-Admin PowerShell grant for the **non-preauthorized** "HTTP with Microsoft Entra ID" connector | Only if ADMIN-2 cannot allow the preauthorized connector (rare). This is the fallback path; try the preauthorized connector first. | Run the PowerShell command in `flow/flow-build-doc.md §Step-2 Fallback`. |
| ADMIN-3 | Provision the **SharePoint site** and grant member Contribute access | Only if site creation is locked in your tenant. | Create `https://ngowhock.sharepoint.com/sites/PlannerReporting` and add the member as Contributor. |
| ADMIN-4 | **Allow custom visuals** in the Power BI tenant settings | Required to use the OSS `microsoft/powerbi-visuals-gantt` custom visual. The user already accepted this requirement. | In Power BI admin portal → Tenant settings → Custom visuals → Allow visuals created using the Power BI SDK. If "Certified only" is enforced, the OSS Gantt may need to be added to the org visuals list. |

**No gateway, no Entra app registration, and no client secret** are required.

---

## §3 — Provision the SharePoint lists

The four lists must exist before the flow runs. Choose option (a) scripted or
(b) manual.

### §3a — Scripted (PnP.PowerShell v2.x)

```powershell
# Install PnP.PowerShell if not already installed (run once as admin):
Install-Module -Name PnP.PowerShell -RequiredVersion 2.* -Force -AllowClobber

# Run the provisioning script (interactive login, opens browser):
.\sharepoint\provision-PnP.ps1

# To use a different site URL:
.\sharepoint\provision-PnP.ps1 -SiteUrl "https://contoso.sharepoint.com/sites/MyReporting"
```

The script is **idempotent** — safe to re-run if interrupted. It creates each list
and column only if it does not already exist.

### §3b — Manual click-path (no PowerShell)

For each list below, go to the SharePoint site → **Settings (gear)** →
**Add an app** → **Custom list** → name the list → click **Create**.
Then open the list → **Add column** for each column below.

SharePoint column type mapping used throughout:
- "Single line of text" → Single line of text
- "Multiple lines of text" → Multiple lines of text (plain text)
- "Number (integer)" → Number (set Decimal Places = 0)
- "Date and Time" → Date and Time (include time = yes, store UTC)

#### PlannerTasks

| Column name | SharePoint type | Notes |
|---|---|---|
| `TaskId` | Single line of text | Primary/upsert key |
| `PlanId` | Single line of text | FK → PlannerPlans |
| `BucketId` | Single line of text | FK → PlannerBuckets |
| `Title` | Single line of text | Task title |
| `StartDateTimeRaw` | Single line of text | Nullable ISO-8601 UTC string |
| `DueDateTimeRaw` | Single line of text | Nullable ISO-8601 UTC string |
| `CreatedDateTimeRaw` | Single line of text | Always present |
| `PercentComplete` | Number (integer) | 0–100 |
| `Priority` | Number (integer) | |
| `Assignees` | Multiple lines of text | Semicolon-joined GUIDs |
| `AssigneeCount` | Number (integer) | |

#### PlannerBuckets

| Column name | SharePoint type | Notes |
|---|---|---|
| `BucketId` | Single line of text | Primary/upsert key |
| `PlanId` | Single line of text | FK → PlannerPlans |
| `BucketName` | Single line of text | `(no bucket)` for synthetic row |
| `BucketOrder` | Number (integer) | 0-based; ordinal sort of orderHint |

#### PlannerPlans

| Column name | SharePoint type | Notes |
|---|---|---|
| `PlanId` | Single line of text | Primary/upsert key |
| `PlanTitle` | Single line of text | |
| `PlanOrder` | Number (integer) | 0-based position |

#### PlannerRunLog

| Column name | SharePoint type | Notes |
|---|---|---|
| `RunId` | Single line of text | Primary key (= GeneratedAt string) |
| `GeneratedAt` | Date and Time | UTC; used by report "last refreshed" card |
| `TaskCount` | Number (integer) | |
| `SynthesizedCount` | Number (integer) | Tasks with at least one null date |
| `ExcludedCount` | Number (integer) | Tasks excluded under `exclude` strategy |
| `PlanCount` | Number (integer) | |

---

## §4 — Set up the three Power Automate connections

All three connections are owned by the **same plan member** (delegated, no service
principal). Create them at `https://make.powerautomate.com` →
**Data** → **Connections** → **New connection**.

| # | Connection | Type | Setup |
|---|---|---|---|
| 1 | Planner | **Microsoft Planner** (standard) | Sign in as the plan member. Grants delegated `Tasks.Read`-class access. |
| 2 | SharePoint | **SharePoint** (standard) | Sign in as the plan member. Points to the `PlannerReporting` site. |
| 3 | HTTP-Entra | **HTTP with Microsoft Entra ID (preauthorized)** | Sign in as the plan member. Base resource URL: `https://graph.microsoft.com`. Azure AD resource URL: `https://graph.microsoft.com`. No app registration required. |

**Why connection 3?** The flow uses a delegated Graph GET
`GET /planner/plans/{planId}/buckets` to retrieve the `orderHint` strings for
exact Planner board order. The preauthorized connector reuses the member's
existing `Tasks.Read` delegated access — no additional consent or admin step.

**Fallback (ADMIN-2b):** If the preauthorized connector is blocked by DLP policy,
use the non-preauthorized "HTTP with Microsoft Entra ID" connector (see ADMIN-2b
in §2).

---

## §5 — Import and configure the Power Automate flow

### §5a — Import the flow

1. Go to `https://make.powerautomate.com` → **My flows** → **Import** →
   **Import Package (Legacy)**.
2. Upload `flow/Refresh-PlannerToSharePoint.json`.
3. At the import screen, bind each connection reference:
   - `planner` → connection 1 (Planner)
   - `sharepointonline` → connection 2 (SharePoint)
   - `http_entra` (HTTP actions) → connection 3 (HTTP-Entra)
4. Click **Import**.

### §5b — Configure the flow

After import, open the flow and find the **Initialize_Config** action (first
variable initialization after RunTimestamp). Update the object body:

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

**Source selector rules (R1):**
- To ingest specific plans: fill `planIds` as a JSON array, clear `groupId` to `""`.
- To ingest all plans in a group: fill `groupId`, clear `planIds` to `[]`.
- Both filled or both empty → the flow fails with a config error (no store write).

**noDateStrategy:**
- `"synthesize"` (default): all tasks get a bar; no-date tasks use
  `createdDateTime` + `defaultDurationDays` as estimated dates.
- `"exclude"`: no-date tasks are written with `Excluded=true` and no bar.

### §5c — Test the flow manually

1. Click **Test** → **Manually** → **Test**.
2. Check the run history. Each plan's run should show green checkmarks through to
   the RunLog write.
3. Verify the SharePoint lists have rows: open `PlannerTasks` and confirm task
   rows appear with `StartDateTimeRaw`/`DueDateTimeRaw` as ISO-8601 strings (or
   empty for null).

### §5d — Enable the recurrence

The flow trigger is set to every 6 hours by default. To change:
- Open the **Recurrence** trigger → adjust **Interval** and **Frequency**.
- The trigger time zone is Asia/Bangkok; the first run time is
  `2026-01-01T00:00:00Z` (adjust as needed).

---

## §6 — Publish the Power BI report and configure scheduled refresh

### §6a — Open the .pbix in Power BI Desktop

1. Open `powerbi/PlannerGantt.pbix` in Power BI Desktop.
2. Go to **Transform data** → **Data source settings**.
3. Update the SharePoint source URL to your `siteUrl`:
   `https://ngowhock.sharepoint.com/sites/PlannerReporting`.
4. Sign in with the plan member's account when prompted.

### §6b — Load the OSS Gantt custom visual

The report uses the open-source `microsoft/powerbi-visuals-gantt` visual (MIT,
free). If it is not already in the report:

1. Download the latest signed `.pbiviz` from
   `https://github.com/microsoft/powerbi-visuals-gantt/releases`.
2. In Power BI Desktop: **Insert** → **More visuals** → **From a file** →
   select the `.pbiviz`.
3. The visual appears in the Visualizations pane.

**Admin prerequisite (ADMIN-4):** The tenant setting **Allow custom visuals** (or
"allow visuals created using the Power BI SDK") must be enabled in the Power BI
admin portal. If "certified only" is enforced, add the Gantt to the org visuals
list or ask the admin to allow it. This requirement was accepted at project setup.

**Fallback:** If custom visuals remain blocked, use the **matrix / measure-driven
Gantt** approach documented in `powerbi/report-layout.md` (Module B). The same
data columns (`Start`, `End`, `DurationDays`, `PercentCompleteDecimal`,
`Synthesized`) support both approaches.

### §6c — Verify the Gantt visual bindings

Per `STACK.md §9` and `powerbi/report-layout.md`:

| Visual field well | Bound column |
|---|---|
| Task | `Title` |
| Start Date | `Start` (date, not a date hierarchy — right-click the field in the well and un-expand hierarchy if needed) |
| Duration | `DurationDays` (integer days; the visual computes End = Start + Duration) |
| % Completion | `PercentCompleteDecimal` (decimal 0.0–1.0; binding 0–100 causes no fill — known gotcha) |
| Legend | `BucketName` (provides per-bucket color and grouping; set Sort-by-column = `BucketOrder`) |
| Resource | `Assignees` (optional) |

### §6d — Publish to the Power BI service

1. In Power BI Desktop: **Home** → **Publish** → select your workspace.
2. If prompted, sign in as the plan member.
3. Go to `https://app.powerbi.com` → your workspace → find the dataset.

### §6e — Configure the data source credential in the service

1. Open the dataset → **Settings** → **Data source credentials**.
2. For the SharePoint source: click **Edit credentials** → **OAuth2** → sign in
   as the plan member.
3. The SharePoint Online source is in the same tenant as the Power BI service →
   **no on-premises data gateway is needed** (AC15b / R16 / SPEC §3.2).

### §6f — Set the scheduled refresh

1. In the dataset settings → **Scheduled refresh** → toggle on.
2. Add refresh times: `06:00` and `18:00` (Asia/Bangkok time zone).
3. These are offset after the flow's 6-hour recurrence so the dataset reads
   fresh store rows (R16).
4. Power BI Pro allows up to 8 scheduled refreshes per day; PPU/Premium allows
   up to 48. Two refreshes per day fits comfortably within Pro limits.

### §6g — Share the report in-org

1. Go to the workspace → **Publish app** (or share the individual report).
2. Set the audience: your organization, a specific Microsoft 365 group, or
   individual users.
3. Members of the audience can view the report at the app URL without a Pro
   license only if the workspace is in Premium capacity. With Pro-only, viewers
   also need a Pro license.

---

## §7 — Tenant-admin reference table

Summary of all admin steps (same as §2 above, consolidated for the admin):

| # | Step | When required |
|---|---|---|
| ADMIN-1 | Grant `Group.Read.All` admin consent in Entra → App registrations → Power Platform Planner connection | Only for `groupId` source path |
| ADMIN-2 | Allow Planner + SharePoint + HTTP-Entra (preauthorized) connectors in Power Platform DLP policy | Only if DLP restricts them |
| ADMIN-2b | One-time Global-Admin PowerShell grant for non-preauthorized HTTP-Entra connector | Only if preauthorized connector is DLP-blocked (fallback) |
| ADMIN-3 | Create SharePoint site `https://ngowhock.sharepoint.com/sites/PlannerReporting` and grant member Contribute | Only if site creation is locked |
| ADMIN-4 | Enable **Allow custom visuals** in Power BI admin portal tenant settings | Required for the OSS Gantt `.pbiviz` visual |

**No gateway, no Entra app registration, no client secret.**
Premium capacity is not required (Pro is sufficient for the chosen pipeline).

---

## §8 — Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Flow fails with `CONFIG_ERROR` | Both or neither of `planIds`/`groupId` set | Edit `Initialize_Config`: set exactly one source selector |
| Flow fails `403` on group-listing step | ADMIN-1 not done | Ask admin to grant `Group.Read.All` |
| Flow fails `404` on group-listing or plan/task step | Wrong `groupId` or `planId` value in `Initialize_Config` | Verify the IDs in the Planner URL or via Graph Explorer (`GET /me/planner/plans`); update `source.planIds` or `source.groupId` in `Initialize_Config` |
| Flow fails `403` on plan/task step | Member not in the plan's Entra group, or Planner connection signed in with wrong account | Re-sign the Planner connection as the correct member |
| Flow fails `403` on Graph GET (bucket orderHint) | HTTP-Entra connection not set up, or preauthorized connector is DLP-blocked | Re-create connection 3; or use the ADMIN-2b fallback |
| Flow fails `THROTTLED` after 5 retries | Planner API throttle (no published limit) | Wait for the throttle window to clear, then re-run manually |
| SharePoint write fails | Column name mismatch, wrong list name, or member lacks Contribute | Verify column names match list-schema.md exactly; check site permissions |
| Power BI refresh fails with "credentials" error | OAuth2 token expired on the SharePoint credential | In dataset settings → Data source credentials → re-sign-in |
| Power BI refresh fails "gateway required" | SharePoint site is on-prem or cross-tenant | Ensure the site URL is in the same tenant as the Power BI service |
| Gantt visual shows no bars / incorrect % fill | `PercentCompleteDecimal` bound as 0–100 instead of 0–1 | Check the field binding; `PercentCompleteDecimal` in the model is already 0.0–1.0 |
| Buckets out of order in the report | `BucketName` not sorted by `BucketOrder` in the visual | Set Sort-by-column on `BucketName` to `BucketOrder` in Power BI Desktop |
| Custom visual blocked | ADMIN-4 not done | Ask Power BI admin to enable custom visuals; use matrix fallback if blocked |
| `SynthesizedCount` card shows wrong number | Power Query refresh not run after flow | Refresh the dataset in the service; check RunLog has the latest row |

---

## §9 — File map

```
planner-gantt\
  flow\
    Refresh-PlannerToSharePoint.json   ← Import into Power Automate (Module A)
    flow-build-doc.md                  ← Step-by-step build / audit guide (Module A)
  sharepoint\
    list-schema.md                     ← Frozen column contract (shared surface)
    provision-PnP.ps1                  ← PnP PowerShell provisioning script (Module A)
  powerbi\
    queries\Tasks.m                    ← Date synthesis + TZ (Module B)
    queries\Buckets.m                  ← (no bucket) row + BucketOrder (Module B)
    measures.dax                       ← SynthesizedCount, TaskCount (Module B)
    report-layout.md                   ← Visual bindings, pages, slicers (Module B)
    theme.json                         ← Report theme incl. synthesized-bar color (Module B)
  fixtures\
    *.json                             ← Frozen shared surface: expected input/output
  README.md                            ← This file
  SPEC.md                              ← Full behavioral specification
  STACK.md                             ← Tech stack decisions
```
