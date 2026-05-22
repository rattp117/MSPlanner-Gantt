#Requires -Modules PnP.PowerShell
<#
.SYNOPSIS
    Provisions the four SharePoint Online lists required by the Planner to Power BI
    Gantt pipeline. Run once per tenant as the site owner / member with Contribute rights.

.DESCRIPTION
    Creates PlannerTasks, PlannerBuckets, PlannerPlans, and PlannerRunLog with
    the exact columns and types from sharepoint/list-schema.md (the frozen shared
    surface contract). All column names are case-sensitive and match list-schema.md
    exactly -- do not rename them; the Power Automate flow and Power Query depend on
    these names verbatim.

.PARAMETER SiteUrl
    The SharePoint site URL. Default: https://ngowhock.sharepoint.com/sites/PlannerReporting

.PARAMETER Credential
    Optional PSCredential. If omitted, PnP.PowerShell will prompt for interactive login.

.EXAMPLE
    # Interactive login (opens a browser window):
    .\provision-PnP.ps1

    # Specify a different site:
    .\provision-PnP.ps1 -SiteUrl "https://contoso.sharepoint.com/sites/MyReporting"

.NOTES
    PnP.PowerShell v2.x required:
        Install-Module -Name PnP.PowerShell -RequiredVersion 2.* -Force
    Connect first if running non-interactively:
        Connect-PnPOnline -Url $SiteUrl -Interactive
    The script is idempotent: if a list or column already exists, it is skipped.

    MANUAL CLICK-PATH FALLBACK (if PnP.PowerShell is unavailable):
    For each list, go to the SharePoint site > Settings (gear) > Add an app >
    Custom list. Name the list, then add columns via the "Add column" button.
    SharePoint column type mapping:
        "Single line of text"    = Single line of text
        "Number (integer)"       = Number (set Decimal Places = 0)
        "Date and Time"          = Date and Time (include time = yes)
        "Multiple lines of text" = Multiple lines of text (plain text)
    See each list section below for the exact column names and types.

    ADMIN PREREQUISITES (see README.md Section 2):
    ADMIN-3: If site creation is locked, an admin must provision
    https://ngowhock.sharepoint.com/sites/PlannerReporting and grant the member
    Contribute access before running this script.
    No other admin steps are required for list provisioning.
#>

param(
    [string]$SiteUrl = "https://ngowhock.sharepoint.com/sites/PlannerReporting"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Write-Step { param([string]$Msg) Write-Host "[+] $Msg" -ForegroundColor Cyan }
function Write-Skip  { param([string]$Msg) Write-Host "[~] $Msg (already exists -- skipped)" -ForegroundColor Yellow }
function Write-Done  { param([string]$Msg) Write-Host "[OK] $Msg" -ForegroundColor Green }

# Connect
Write-Step "Connecting to $SiteUrl"
Connect-PnPOnline -Url $SiteUrl -Interactive
Write-Done "Connected"

# Helper: ensure list exists
function Ensure-List {
    param([string]$ListName, [string]$Description)
    $existing = Get-PnPList -Identity $ListName -ErrorAction SilentlyContinue
    if ($null -eq $existing) {
        Write-Step "Creating list: $ListName"
        New-PnPList -Title $ListName -Template GenericList -OnQuickLaunch -ErrorAction Stop | Out-Null
        Set-PnPList -Identity $ListName -Description $Description
        Write-Done "List created: $ListName"
    } else {
        Write-Skip "List: $ListName"
    }
}

# Helper: ensure single-line or multi-line text field
function Ensure-TextField {
    param(
        [string]$ListName,
        [string]$FieldName,
        [bool]$Required = $false,
        [bool]$MultiLine = $false
    )
    $existing = Get-PnPField -List $ListName -Identity $FieldName -ErrorAction SilentlyContinue
    if ($null -eq $existing) {
        Write-Step "  Adding field: $FieldName (text, MultiLine=$MultiLine)"
        if ($MultiLine) {
            Add-PnPField -List $ListName -DisplayName $FieldName -InternalName $FieldName `
                -Type Note -AddToDefaultView | Out-Null
        } else {
            Add-PnPField -List $ListName -DisplayName $FieldName -InternalName $FieldName `
                -Type Text -Required:$Required -AddToDefaultView | Out-Null
        }
        Write-Done "  Field added: $FieldName"
    } else {
        Write-Skip "  Field: $FieldName"
    }
}

# Helper: ensure number field (integer, 0 decimal places)
function Ensure-NumberField {
    param(
        [string]$ListName,
        [string]$FieldName,
        [bool]$Required = $false
    )
    $existing = Get-PnPField -List $ListName -Identity $FieldName -ErrorAction SilentlyContinue
    if ($null -eq $existing) {
        Write-Step "  Adding field: $FieldName (number/integer)"
        Add-PnPField -List $ListName -DisplayName $FieldName -InternalName $FieldName `
            -Type Number -AddToDefaultView | Out-Null
        # Set decimal places = 0 for integer semantics
        $field = Get-PnPField -List $ListName -Identity $FieldName
        $field.SchemaXml = $field.SchemaXml -replace 'Decimals="\d+"', 'Decimals="0"'
        $field.Update()
        Invoke-PnPQuery
        Write-Done "  Field added: $FieldName"
    } else {
        Write-Skip "  Field: $FieldName"
    }
}

# Helper: ensure Date and Time field
function Ensure-DateTimeField {
    param(
        [string]$ListName,
        [string]$FieldName
    )
    $existing = Get-PnPField -List $ListName -Identity $FieldName -ErrorAction SilentlyContinue
    if ($null -eq $existing) {
        Write-Step "  Adding field: $FieldName (DateTime)"
        Add-PnPField -List $ListName -DisplayName $FieldName -InternalName $FieldName `
            -Type DateTime -AddToDefaultView | Out-Null
        Write-Done "  Field added: $FieldName"
    } else {
        Write-Skip "  Field: $FieldName"
    }
}

# =============================================================================
# LIST 1 -- PlannerTasks (fact table)
# Upsert key: TaskId
# 11 flow-written columns. 8 derived columns live in Power Query only, not here.
# Ref: sharepoint/list-schema.md Section 1
# =============================================================================
Ensure-List -ListName "PlannerTasks" `
    -Description "Planner Gantt fact table. One row per task. Upsert key: TaskId. Managed by Refresh-PlannerToSharePoint flow."

Write-Step "Provisioning PlannerTasks columns..."

# PK
Ensure-TextField   -ListName "PlannerTasks" -FieldName "TaskId"           -Required $true
# FK columns
Ensure-TextField   -ListName "PlannerTasks" -FieldName "PlanId"
Ensure-TextField   -ListName "PlannerTasks" -FieldName "BucketId"
# Task fields
Ensure-TextField   -ListName "PlannerTasks" -FieldName "Title"
# Raw date passthrough -- stored as text (NOT Date/Time) because Graph returns
# nullable strings and null must round-trip cleanly through the flow.
Ensure-TextField   -ListName "PlannerTasks" -FieldName "StartDateTimeRaw"
Ensure-TextField   -ListName "PlannerTasks" -FieldName "DueDateTimeRaw"
Ensure-TextField   -ListName "PlannerTasks" -FieldName "CreatedDateTimeRaw"
# Numeric fields
Ensure-NumberField -ListName "PlannerTasks" -FieldName "PercentComplete"
Ensure-NumberField -ListName "PlannerTasks" -FieldName "Priority"
# Semicolon-joined GUIDs -- use Multiple lines to avoid the 255-char single-line limit
Ensure-TextField   -ListName "PlannerTasks" -FieldName "Assignees"        -MultiLine $true
Ensure-NumberField -ListName "PlannerTasks" -FieldName "AssigneeCount"

Write-Done "PlannerTasks provisioned (11 columns)"

# =============================================================================
# LIST 2 -- PlannerBuckets (dimension)
# Upsert key: BucketId
# 4 flow-written columns (includes synthetic no-bucket row per plan).
# Ref: sharepoint/list-schema.md Section 2
# =============================================================================
Ensure-List -ListName "PlannerBuckets" `
    -Description "Planner Gantt bucket dimension. One row per bucket plus synthetic (no bucket) rows. Upsert key: BucketId."

Write-Step "Provisioning PlannerBuckets columns..."

Ensure-TextField   -ListName "PlannerBuckets" -FieldName "BucketId"      -Required $true
Ensure-TextField   -ListName "PlannerBuckets" -FieldName "PlanId"
Ensure-TextField   -ListName "PlannerBuckets" -FieldName "BucketName"
# 0-based integer; ordinal-sorted by orderHint within plan; synthetic row = max+1
Ensure-NumberField -ListName "PlannerBuckets" -FieldName "BucketOrder"

Write-Done "PlannerBuckets provisioned (4 columns)"

# =============================================================================
# LIST 3 -- PlannerPlans (dimension)
# Upsert key: PlanId
# 3 flow-written columns.
# Ref: sharepoint/list-schema.md Section 3
# =============================================================================
Ensure-List -ListName "PlannerPlans" `
    -Description "Planner Gantt plan dimension. One row per plan. Upsert key: PlanId."

Write-Step "Provisioning PlannerPlans columns..."

Ensure-TextField   -ListName "PlannerPlans" -FieldName "PlanId"          -Required $true
Ensure-TextField   -ListName "PlannerPlans" -FieldName "PlanTitle"
Ensure-NumberField -ListName "PlannerPlans" -FieldName "PlanOrder"

Write-Done "PlannerPlans provisioned (3 columns)"

# =============================================================================
# LIST 4 -- PlannerRunLog (refresh metadata -- standalone, no relationship)
# Upsert key: RunId
# 6 flow-written columns.
# Ref: sharepoint/list-schema.md Section 4
# =============================================================================
Ensure-List -ListName "PlannerRunLog" `
    -Description "Planner Gantt run log. One row per flow run. Contains SynthesizedCount and GeneratedAt for the Power BI report cards."

Write-Step "Provisioning PlannerRunLog columns..."

Ensure-TextField     -ListName "PlannerRunLog" -FieldName "RunId"            -Required $true
Ensure-DateTimeField -ListName "PlannerRunLog" -FieldName "GeneratedAt"
Ensure-NumberField   -ListName "PlannerRunLog" -FieldName "TaskCount"
Ensure-NumberField   -ListName "PlannerRunLog" -FieldName "SynthesizedCount"
Ensure-NumberField   -ListName "PlannerRunLog" -FieldName "ExcludedCount"
Ensure-NumberField   -ListName "PlannerRunLog" -FieldName "PlanCount"

Write-Done "PlannerRunLog provisioned (6 columns)"

# Done
Write-Host ""
Write-Host "=== All four lists provisioned successfully ===" -ForegroundColor Green
Write-Host "PlannerTasks:    11 columns (upsert key: TaskId)"
Write-Host "PlannerBuckets:   4 columns (upsert key: BucketId)"
Write-Host "PlannerPlans:     3 columns (upsert key: PlanId)"
Write-Host "PlannerRunLog:    6 columns (upsert key: RunId)"
Write-Host ""
Write-Host "Next steps:"
Write-Host "  1. Import flow\Refresh-PlannerToSharePoint.json in Power Automate"
Write-Host "  2. Bind the three connections (Planner, SharePoint, HTTP-Entra)"
Write-Host "  3. Update Initialize_Config with your planIds/groupId/siteUrl"
Write-Host "  4. Run the flow manually once to verify ingestion"
Write-Host "  5. Publish PlannerGantt.pbix and configure scheduled refresh"
Write-Host "  See README.md for the full tenant setup walkthrough."
