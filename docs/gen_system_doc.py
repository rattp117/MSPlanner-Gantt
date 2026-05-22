# gen_system_doc.py -- System Documentation (EN) generator
# Produces: system_documentation_EN.docx
# Run: C:/Users/Demo/python311/python.exe gen_system_doc.py
# Imports style helpers from generate_docs.py (same directory).

import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from generate_docs import (
    new_doc, title_page, h1, h2, h3, body, bullet, tip_box,
    make_table, save, FONT_EN, COMPANY
)

def build_system_doc_en():
    DOC_TITLE = "System Documentation"
    doc = new_doc(FONT_EN, DOC_TITLE)
    title_page(
        doc,
        "Planner Gantt Reporting\nSystem Documentation",
        "Technical Specification — Developers & IT Administrators",
        FONT_EN,
    )

    # ------------------------------------------------------------------
    # SECTION 1 — OVERVIEW & PURPOSE
    # ------------------------------------------------------------------
    h1(doc, "1. Overview and Purpose", FONT_EN)
    body(doc,
         "Microsoft Planner does not include a built-in Gantt chart view. Project teams "
         "that track work in Planner cannot see task timelines, bucket groupings, or "
         "cross-plan grand totals without manually exporting data. The Planner Gantt "
         "Reporting solution closes this gap by delivering a Power BI report that "
         "visualises Planner tasks as a Gantt chart — one bar per task, grouped by bucket, "
         "with a combined grand-total view across all plans in a Microsoft 365 group. Every "
         "bar shows percentage completion as a proportional fill. Tasks that lack real "
         "start or due dates receive synthesised date bars so that no task is ever missing "
         "from the timeline. The solution is published to the Power BI service, shared "
         "within the organisation, and refreshed on a schedule so it tracks Planner "
         "continuously without manual rework.",
         FONT_EN)

    h2(doc, "1.1 Business Problem", FONT_EN)
    body(doc,
         "Planner is the standard task-management tool for many Microsoft 365 organisations. "
         "Its board view is effective for sprint-style tracking but offers no timeline or "
         "Gantt perspective. Programme managers and stakeholders need to see how tasks span "
         "time, which buckets contain the most work, and how far along each item is — "
         "information that is locked inside Planner but not surfaced by the product itself.",
         FONT_EN)

    h2(doc, "1.2 Key Capabilities", FONT_EN)
    for cap in [
        "Per-bucket Gantt chart (Page: By Bucket) — tasks grouped by Planner bucket in "
        "exact board order, bars shaded by percentage completion.",
        "Grand-total Gantt chart (Page: Total) — all tasks from all plans shown once each, "
        "colour-coded by plan.",
        "Synthesised bars — tasks with no start or due date receive estimated bars derived "
        "from createdDateTime plus a configurable default duration (default 7 days). "
        "Synthesised bars are visually distinguished with a muted colour and an '(est.)' "
        "label suffix.",
        "SynthesizedCount surface — a card on both pages shows how many estimated bars are "
        "in the current dataset, sourced from the flow-authoritative RunLog table.",
        "Scheduled, gateway-free refresh — the Power Automate cloud flow repopulates four "
        "SharePoint Online lists on a recurrence; the Power BI dataset pulls those lists "
        "cloud-to-cloud over OAuth2 with no on-premises data gateway.",
        "Delegated member authentication — all connections run as the signed-in plan member. "
        "No Entra app registration, no client secret, no service principal.",
        "Multi-plan support — a groupId source selector ingests all plans in a Microsoft 365 "
        "group into one combined report. An explicit planIds selector targets specific plans.",
        "Configurable parameters — time zone (default Asia/Bangkok, UTC+7), default duration "
        "days, and no-date strategy (synthesise or exclude) are all configurable.",
    ]:
        bullet(doc, cap, FONT_EN)

    tip_box(doc,
            "Tip: The solution requires no Azure App Registration, no on-premises data gateway, "
            "and no Premium Power BI capacity. A Pro licence is sufficient.",
            FONT_EN)

    # ------------------------------------------------------------------
    # SECTION 2 — ARCHITECTURE
    # ------------------------------------------------------------------
    h1(doc, "2. Architecture", FONT_EN)
    body(doc,
         "The solution is composed of five layers that communicate through well-defined "
         "interfaces. No custom code is deployed to any server; all logic runs inside "
         "Microsoft cloud services.",
         FONT_EN)

    h2(doc, "2.1 Component and Data-Flow Overview", FONT_EN)
    make_table(doc,
        ["Layer", "Component", "Role", "Auth model"],
        [
            ["Source", "Microsoft Planner (via Graph v1.0)",
             "Stores plans, buckets, and tasks",
             "Delegated member (Tasks.Read)"],
            ["Ingestion", "Power Automate cloud flow\n(Refresh-PlannerToSharePoint)",
             "Fetches plans, buckets (orderHint via Graph GET), and tasks; "
             "counts synthesised/excluded rows; writes four SharePoint lists on recurrence",
             "Delegated member — three connections: Planner connector, "
             "HTTP with Entra ID (preauthorised), SharePoint connector"],
            ["Store", "SharePoint Online lists\n(PlannerTasks / PlannerBuckets / PlannerPlans / PlannerRunLog)",
             "Durable cloud store; cloud source the Power BI service can refresh without a gateway",
             "OAuth2 (member delegated via SharePoint connector and Power BI dataset credential)"],
            ["Dataset", "Power BI dataset (PlannerGantt.pbix — Power Query + DAX)",
             "Pulls four lists into a star schema; derives date-synthesis columns, "
             "TaskLabel, DurationDays, PercentCompleteDecimal; exposes DAX measures",
             "SharePoint OAuth2 — same tenant; no gateway"],
            ["Report", "Power BI report (By Bucket + Total pages)",
             "Renders Gantt visuals using the OSS microsoft/powerbi-visuals-gantt visual; "
             "shared in-org via workspace or app",
             "Power BI service (viewer licence or Pro)"],
        ],
        FONT_EN)

    h2(doc, "2.2 Delegated Member-Run Auth Model", FONT_EN)
    body(doc,
         "All three Power Automate connections are owned and signed-in by a single plan member "
         "who is a member of the Planner plan's Entra group. The Planner connector obtains "
         "delegated Tasks.Read-class access. The HTTP with Microsoft Entra ID (preauthorised) "
         "connector uses a Microsoft first-party preauthorised application to make delegated "
         "Graph calls for bucket orderHint retrieval; this requires no additional admin consent "
         "beyond the member's existing group membership. The SharePoint connector writes list "
         "items with the member's Contribute-level delegated access. The Power BI dataset "
         "credential is set to the same member's OAuth2 token for the SharePoint source.",
         FONT_EN)

    h2(doc, "2.3 Same-Tenant Requirement", FONT_EN)
    body(doc,
         "The SharePoint site that hosts the four lists must be in the same Microsoft 365 / "
         "Entra ID tenant as the Power BI service workspace. Cross-tenant OAuth2 scheduled "
         "refresh is not supported by Power BI for SharePoint Online sources.",
         FONT_EN)

    h2(doc, "2.4 Two-Cadence Refresh", FONT_EN)
    body(doc,
         "Data freshness depends on two independent schedules that must be ordered correctly.",
         FONT_EN)
    make_table(doc,
        ["Cadence", "Mechanism", "Default schedule", "Effect"],
        [
            ["Flow recurrence", "Power Automate Recurrence trigger",
             "Every 6 hours (configurable via flowScheduleCron)",
             "Re-ingests Planner; replaces SharePoint list rows (upsert + delete-missing)"],
            ["Dataset refresh", "Power BI scheduled refresh in the service",
             "06:00 and 18:00 Asia/Bangkok (two per day; Pro allows up to 8/day)",
             "Pulls the updated SharePoint lists into the Power BI model; advances GeneratedAt card"],
        ],
        FONT_EN)
    tip_box(doc,
            "Important: Schedule the dataset refresh to run after the flow's typical completion "
            "window. A failed flow run does not corrupt the store (R11/R13), so the dataset "
            "always reads a consistent prior-or-new snapshot.",
            FONT_EN, is_warning=True)

    # ------------------------------------------------------------------
    # SECTION 3 — ARTIFACT / FILE STRUCTURE
    # ------------------------------------------------------------------
    h1(doc, "3. Artifact and File Structure", FONT_EN)
    body(doc,
         "All artifacts live under the project root C:\\Users\\Demo\\planner-gantt. "
         "The table below lists every file, its owning module, and its purpose.",
         FONT_EN)
    make_table(doc,
        ["Path", "Module", "Purpose"],
        [
            ["flow\\Refresh-PlannerToSharePoint.json", "A",
             "Exported Logic Apps flow definition; import into Power Automate to create the ingestion flow"],
            ["flow\\flow-build-doc.md", "A",
             "Step-by-step guide to build or audit the flow from scratch; documents every action, "
             "expression, connection, and design decision"],
            ["sharepoint\\list-schema.md", "Shared surface",
             "Frozen column contract for all four SharePoint lists; neither module may alter it "
             "without a joint revision"],
            ["sharepoint\\provision-PnP.ps1", "A",
             "PnP PowerShell script that creates the four lists and all columns idempotently; "
             "manual click-path is the fallback documented in README.md"],
            ["powerbi\\queries\\Tasks.m", "B",
             "Power Query M for the PlannerTasks table; derives eight downstream columns "
             "(DateStatus, Start, End, Synthesized, SynthesisBasis, TaskLabel, DurationDays, "
             "PercentCompleteDecimal, Excluded) from the flow-written raw columns"],
            ["powerbi\\queries\\Buckets.m", "B",
             "Power Query M for the PlannerBuckets dimension; reads flow-written BucketOrder "
             "as-is; types BucketName for Sort-by-column"],
            ["powerbi\\queries\\Plans.m", "B",
             "Power Query M for the PlannerPlans dimension; reads the three flow-written columns "
             "(PlanId, PlanTitle, PlanOrder) with correct types; no re-derivation"],
            ["powerbi\\measures.dax", "B",
             "DAX measures: SynthesizedCount, GeneratedAt, TaskCount, AvgPercentComplete"],
            ["powerbi\\report-layout.md", "B",
             "Authoritative build guide for the Power BI report; documents every page, visual, "
             "field binding, slicer, filter, and styling decision"],
            ["powerbi\\theme.json", "B",
             "Power BI report theme JSON including the synthesised-bar muted colour (#B0BEC5) "
             "and plan palette; version-controlled so styling is reproducible"],
            ["fixtures\\*.json", "Shared surface",
             "Frozen offline test fixtures: single-plan tasks, buckets with orderHint, group "
             "2-plan scenario, and expected store rows; enable offline AC testing without "
             "a live Planner or SharePoint connection"],
            ["README.md", "A",
             "Tenant setup walkthrough for the plan member; covers SharePoint provisioning, "
             "Power Automate import and configuration, Power BI publishing, and scheduled-refresh setup"],
            ["SPEC.md", "Reference",
             "Full behavioural specification; source of truth for all R rules and ACs"],
            ["STACK.md", "Reference",
             "Technology stack decisions; documents the delegated Graph orderHint mechanism, "
             "OSS Gantt visual lock, time-zone default, and upsert/delete-missing write mode"],
        ],
        FONT_EN)

    # ------------------------------------------------------------------
    # SECTION 4 — INGESTION FLOW (MODULE A)
    # ------------------------------------------------------------------
    h1(doc, "4. Ingestion Flow (Module A)", FONT_EN)
    body(doc,
         "The Power Automate cloud flow Refresh-PlannerToSharePoint is the data-ingestion "
         "pipeline. It runs on a recurrence trigger, fetches Planner data through three "
         "delegated connections, accumulates all rows in memory, and writes them to four "
         "SharePoint Online lists only after all data has been successfully collected.",
         FONT_EN)

    h2(doc, "4.1 Source Resolution (R1)", FONT_EN)
    body(doc,
         "The flow reads the Config variable to determine the source mode. Exactly one of "
         "planIds (non-empty array) or groupId (non-empty string) must be set; both present "
         "or both absent triggers a CONFIG_ERROR Terminate action before any connector call "
         "or SharePoint write. Under the planIds path the flow ingests precisely those plan "
         "IDs. Under the groupId path it calls ListGroupPlans "
         "(GET /v1.0/groups/{groupId}/planner/plans) and ingests every plan the group "
         "contains; this path requires Group.Read.All admin consent (ADMIN-1).",
         FONT_EN)

    h2(doc, "4.2 Bucket Order via Graph orderHint (R2, Q-ORD)", FONT_EN)
    body(doc,
         "For each plan the flow calls GET https://graph.microsoft.com/v1.0/planner/plans/"
         "{planId}/buckets through the HTTP with Microsoft Entra ID (preauthorised) connector. "
         "This returns each bucket's orderHint string as defined by Graph v1.0. The flow "
         "then sorts the bucket array by orderHint using an ordinal (byte-by-byte, ASCII) "
         "string comparison — the Power Automate sort() function on a string field performs "
         "ordinal sort by default, which matches Planner's own order-hint comparison. Numeric "
         "parse would give a different order for certain hint values. BucketOrder is assigned "
         "as the 0-based sequential index after the ordinal sort, within each plan. "
         "The synthetic (no bucket) row receives BucketOrder = count of real buckets, placing "
         "it last within its plan.",
         FONT_EN)
    tip_box(doc,
            "Note: The preauthorised HTTP-Entra connector reuses the member's existing "
            "Tasks.Read delegated access. No app registration and no additional admin consent "
            "are needed for the orderHint GET call. If this connector is blocked by the "
            "tenant DLP policy, the non-preauthorised 'HTTP with Microsoft Entra ID' connector "
            "is the documented fallback (requires a one-time Global-Admin PowerShell grant).",
            FONT_EN)

    h2(doc, "4.3 Task Pagination (R3)", FONT_EN)
    body(doc,
         "The flow calls ListTasks_V3 for the first page of tasks in each plan. If the "
         "response contains an @odata.nextLink, the flow enters an Until loop that fetches "
         "each successive page through the HTTP-Entra connection until the nextLink is absent "
         "or empty. The loop limit is 100 iterations or 1 hour, whichever is reached first. "
         "All pages are accumulated into AllTaskRows before any SharePoint write, ensuring "
         "no partial writes from truncated pagination.",
         FONT_EN)

    h2(doc, "4.4 Task-to-Row Mapping (R4)", FONT_EN)
    body(doc,
         "Each Planner task is mapped to a single SharePoint row with the following rules:",
         FONT_EN)
    for item in [
        "PercentComplete: null is replaced with 0.",
        "Priority: null is replaced with 5.",
        "Assignees: the GUID keys of the task.assignments object are joined with semicolons. "
        "Empty when assignments is null or empty.",
        "AssigneeCount: the count of assignment GUID keys.",
        "BucketId: the raw task.bucketId. If this ID does not match any bucket in the current "
        "plan, the task is assigned the synthetic BucketId '__nobucket__{PlanId}' and a "
        "corresponding bucket row is appended to AllBucketRows (BucketName='(no bucket)', "
        "BucketOrder=count of real buckets).",
        "Date fields (StartDateTimeRaw, DueDateTimeRaw, CreatedDateTimeRaw): stored verbatim "
        "as Graph returned them (ISO-8601 UTC strings or null). The flow never synthesises, "
        "defaults, or truncates date values — all derivation is Module B's responsibility "
        "in Power Query (raw-passthrough rule, STACK §4).",
    ]:
        bullet(doc, item, FONT_EN)

    h2(doc, "4.5 429 Throttle Handling (R11)", FONT_EN)
    body(doc,
         "When the Planner connector or Graph returns HTTP 429 during pagination, the flow "
         "honours the Retry-After header (in seconds) if present. If absent, the flow computes "
         "exponential backoff: min(2 * 2^RetryCount, 60) seconds, giving the series 2s, 4s, "
         "8s, 16s, 32s across five attempts, all under the 60-second cap. After five consecutive "
         "429 responses the flow terminates with status THROTTLED and does not overwrite the "
         "SharePoint store, leaving the prior consistent snapshot in place.",
         FONT_EN)

    h2(doc, "4.6 Permission and Not-Found Error Handling (R12)", FONT_EN)
    body(doc,
         "HTTP 403 from any Planner or Graph call triggers a Terminate action that names the "
         "likely missing delegated scope: Tasks.Read for plan or task calls; Group.Read.All "
         "for the group-listing call. HTTP 404 triggers a Terminate naming the wrong ID "
         "(planId or groupId). All Terminate actions fire before the SharePoint write phase, "
         "so no partial store write is possible.",
         FONT_EN)

    h2(doc, "4.7 Write Mode: Upsert + Delete-Missing (R13)", FONT_EN)
    body(doc,
         "After all plans are ingested the flow writes the accumulated arrays to SharePoint "
         "in four sequential upsert phases (PlannerPlans, PlannerBuckets, PlannerTasks, "
         "PlannerRunLog). Each upsert is a Get-then-update-or-create keyed on the primary "
         "key column. After upserting tasks, the flow queries all existing TaskId values in "
         "the list and deletes any rows whose TaskId was not in the current run's set, "
         "removing tasks that were deleted from Planner since the last run. Given identical "
         "Planner data and config, two flow runs produce identical PlannerTasks, "
         "PlannerBuckets, and PlannerPlans rows; only PlannerRunLog.GeneratedAt and RunId "
         "differ (R13).",
         FONT_EN)

    h2(doc, "4.8 RunLog Counts (R7)", FONT_EN)
    body(doc,
         "The flow counts synthesised tasks during the per-task mapping phase. A task is "
         "counted as will-be-synthesised if either startDateTime or dueDateTime is null. "
         "Under noDateStrategy='exclude', a task with both dates null is additionally counted "
         "as excluded. These counts are written to PlannerRunLog along with TaskCount, "
         "PlanCount, RunId, and GeneratedAt. Under the default 'synthesize' strategy "
         "ExcludedCount is always 0.",
         FONT_EN)

    # ------------------------------------------------------------------
    # SECTION 5 — DATA STORE
    # ------------------------------------------------------------------
    h1(doc, "5. Data Store (SharePoint Lists)", FONT_EN)
    body(doc,
         "The four SharePoint Online lists form the interface between Module A (flow) and "
         "Module B (Power BI). The schema is frozen; neither module may add or remove columns "
         "without a joint revision. All lists are in the site "
         "https://<tenant>.sharepoint.com/sites/PlannerReporting.",
         FONT_EN)

    h2(doc, "5.1 PlannerTasks (Fact Table)", FONT_EN)
    body(doc, "Upsert key: TaskId. One row per Planner task.", FONT_EN)
    make_table(doc,
        ["Column", "SP Type", "Key", "Written by", "Source / Rule"],
        [
            ["TaskId", "Single line", "PK", "Flow", "task.id"],
            ["PlanId", "Single line", "FK PlannerPlans", "Flow", "task.planId"],
            ["BucketId", "Single line", "FK PlannerBuckets", "Flow",
             "task.bucketId; orphan tasks get __nobucket__{PlanId} (R4)"],
            ["Title", "Single line", "", "Flow", "task.title"],
            ["StartDateTimeRaw", "Single line (nullable)", "", "Flow",
             "task.startDateTime verbatim (ISO-8601 UTC) or null (R5/R8)"],
            ["DueDateTimeRaw", "Single line (nullable)", "", "Flow",
             "task.dueDateTime verbatim (ISO-8601 UTC) or null (R5/R8)"],
            ["CreatedDateTimeRaw", "Single line", "", "Flow",
             "task.createdDateTime — always present; synthesis anchor (R6)"],
            ["PercentComplete", "Number (int 0-100)", "", "Flow",
             "task.percentComplete, null -> 0 (R4)"],
            ["Priority", "Number (int)", "", "Flow",
             "task.priority, null -> 5 (R4)"],
            ["Assignees", "Multiple lines", "", "Flow",
             "Semicolon-joined GUID keys of task.assignments (R4/R9)"],
            ["AssigneeCount", "Number (int)", "", "Flow",
             "Count of task.assignments keys (R4)"],
        ],
        FONT_EN)

    h3(doc, "Derived Downstream Columns (Power Query only — not in SharePoint)", FONT_EN)
    make_table(doc,
        ["Derived Column", "M Step", "Rule"],
        [
            ["Start", "WithStart", "TZ-converted startDate or synthesised anchor (R5/R6/R8)"],
            ["End", "WithEnd", "TZ-converted dueDate or Start + defaultDurationDays (R5/R6/R8)"],
            ["DateStatus", "WithDateStatus",
             "complete | start-only | end-only | synthesized (R5)"],
            ["Synthesized", "WithSynthesized", "true when DateStatus != complete (R6)"],
            ["SynthesisBasis", "WithSynthesisBasis",
             "null | created | start-plus-duration | due-minus-duration (R6)"],
            ["TaskLabel", "WithTaskLabel",
             "Title + ' (est.)' for synthesised rows; plain Title otherwise (SPEC §5.1)"],
            ["DurationDays", "WithDurationDays",
             "End - Start as integer days (Gantt Duration field well)"],
            ["PercentCompleteDecimal", "WithPctDecimal",
             "PercentComplete / 100 (Gantt expects decimal 0-1)"],
            ["Excluded", "WithExcluded",
             "true only when noDateStrategy=exclude and DateStatus=synthesized (R7)"],
        ],
        FONT_EN)

    h2(doc, "5.2 PlannerBuckets (Dimension)", FONT_EN)
    body(doc, "Upsert key: BucketId. One row per bucket plus one synthetic row per plan with orphan tasks.", FONT_EN)
    make_table(doc,
        ["Column", "SP Type", "Key", "Written by", "Source / Rule"],
        [
            ["BucketId", "Single line", "PK", "Flow",
             "bucket.id; synthetic row uses __nobucket__{PlanId} (R4/R15)"],
            ["PlanId", "Single line", "FK PlannerPlans", "Flow", "bucket.planId (R4/R15)"],
            ["BucketName", "Single line", "", "Flow",
             "bucket.name; synthetic row uses '(no bucket)' (R4)"],
            ["BucketOrder", "Number (int, 0-based)", "", "Flow",
             "0-based index after ordinal sort of orderHint within plan; "
             "synthetic row gets max+1 (R2)"],
        ],
        FONT_EN)

    h2(doc, "5.3 PlannerPlans (Dimension)", FONT_EN)
    body(doc, "Upsert key: PlanId. One row per plan.", FONT_EN)
    make_table(doc,
        ["Column", "SP Type", "Key", "Written by", "Source / Rule"],
        [
            ["PlanId", "Single line", "PK", "Flow", "plan.id (R1)"],
            ["PlanTitle", "Single line", "", "Flow", "plan.title (R15)"],
            ["PlanOrder", "Number (int, 0-based)", "", "Flow",
             "Position of plan in source: index in planIds array or ListGroupPlans order (R15)"],
        ],
        FONT_EN)

    h2(doc, "5.4 PlannerRunLog (Refresh Metadata)", FONT_EN)
    body(doc, "Upsert key: RunId. One row per flow run. Standalone — no relationship to other lists.", FONT_EN)
    make_table(doc,
        ["Column", "SP Type", "Key", "Written by", "Source / Rule"],
        [
            ["RunId", "Single line", "PK", "Flow",
             "Flow run timestamp as ISO-8601 UTC string; equals GeneratedAt (R13)"],
            ["GeneratedAt", "Date and Time", "", "Flow",
             "Flow run start time (UTC); the only field that differs between identical-data runs (R13)"],
            ["TaskCount", "Number (int)", "", "Flow",
             "Total task rows written across all plans in this run"],
            ["SynthesizedCount", "Number (int)", "", "Flow",
             "Count of tasks where startDateTime or dueDateTime was null (AC10b-model, R7)"],
            ["ExcludedCount", "Number (int)", "", "Flow",
             "Count of no-date tasks excluded under noDateStrategy=exclude; 0 under default synthesize (R7)"],
            ["PlanCount", "Number (int)", "", "Flow",
             "Number of plans processed in this run (R1/R15)"],
        ],
        FONT_EN)

    h2(doc, "5.5 Relationships (Star Schema)", FONT_EN)
    make_table(doc,
        ["From (many)", "To (one)", "Join column", "Filter direction"],
        [
            ["PlannerTasks[PlanId]", "PlannerPlans[PlanId]", "PlanId",
             "Single (Plans to Tasks)"],
            ["PlannerTasks[BucketId]", "PlannerBuckets[BucketId]", "BucketId",
             "Single (Buckets to Tasks)"],
            ["PlannerBuckets[PlanId]", "PlannerPlans[PlanId]", "PlanId",
             "Single (Plans to Buckets)"],
            ["PlannerRunLog", "(standalone)", "No relationship",
             "Read only by DAX measures SynthesizedCount and GeneratedAt"],
        ],
        FONT_EN)
    tip_box(doc,
            "Design note: The synthetic (no bucket) row in PlannerBuckets ensures every task "
            "row has a matching BucketId. The join PlannerTasks[BucketId] -> "
            "PlannerBuckets[BucketId] is never broken, even for orphan tasks.",
            FONT_EN)

    # ------------------------------------------------------------------
    # SECTION 6 — DATA MODEL & TRANSFORMATIONS
    # ------------------------------------------------------------------
    h1(doc, "6. Data Model and Transformations (Module B)", FONT_EN)
    body(doc,
         "Power Query (M) in the Power BI dataset transforms the four flow-written lists into "
         "a star schema and derives the columns needed by the Gantt visual. All synthesis, "
         "time-zone conversion, and percentage scaling happen here during scheduled refresh.",
         FONT_EN)

    h2(doc, "6.1 Power Query Parameters", FONT_EN)
    make_table(doc,
        ["Parameter", "Type", "Default", "Purpose"],
        [
            ["SharePointSiteUrl", "Text",
             "https://<tenant>.sharepoint.com/sites/PlannerReporting",
             "SharePoint site root for all four list connections"],
            ["DefaultDurationDays", "Number", "7",
             "Synthesis duration in days (R6); used when one or both dates are absent"],
            ["DisplayTimeZone", "Text", "Asia/Bangkok",
             "IANA time-zone label (informational); actual conversion uses TZOffsetHours"],
            ["TZOffsetHours", "Number", "7",
             "UTC+N hours for date truncation (R8/AC11); 7 = Asia/Bangkok (UTC+7)"],
            ["TZOffsetMinutes", "Number", "0",
             "Sub-hour offset; 0 for Asia/Bangkok; set to 30 for India (UTC+5:30)"],
            ["NoDateStrategy", "Text", "synthesize",
             "'synthesize' (default) or 'exclude' (R7/AC10)"],
            ["DataSource", "Text", "sharepoint",
             "'sharepoint' for production; 'fixture' for offline testing against fixture JSON"],
        ],
        FONT_EN)

    h2(doc, "6.2 Date Classification and Synthesis Rules (R5 / R6)", FONT_EN)
    body(doc,
         "Tasks.m classifies each task's DateStatus from which raw date fields are non-null, "
         "then derives Start, End, Synthesized, and SynthesisBasis by branching on that status.",
         FONT_EN)
    make_table(doc,
        ["DateStatus", "Condition", "Start", "End", "Synthesized", "SynthesisBasis"],
        [
            ["complete", "Both StartDateTimeRaw and DueDateTimeRaw non-null",
             "TZ-truncated startDate", "TZ-truncated dueDate", "false", "null"],
            ["start-only", "StartDateTimeRaw non-null, DueDateTimeRaw null",
             "TZ-truncated startDate", "Start + DefaultDurationDays", "true",
             "start-plus-duration"],
            ["end-only", "DueDateTimeRaw non-null, StartDateTimeRaw null",
             "TZ-truncated dueDate minus DefaultDurationDays",
             "TZ-truncated dueDate", "true", "due-minus-duration"],
            ["synthesized", "Both null",
             "TZ-truncated createdDateTime", "Start + DefaultDurationDays",
             "true", "created"],
        ],
        FONT_EN)
    tip_box(doc,
            "The default 7-day duration was chosen because a one-week span reads as a "
            "plausible task on a timeline without collapsing to a single-day sliver. "
            "createdDateTime anchors the estimate where the work originated.",
            FONT_EN)

    h2(doc, "6.3 Time-Zone Handling (R8)", FONT_EN)
    body(doc,
         "All Planner timestamps are UTC. Tasks.m converts each raw timestamp to the "
         "configured local time zone before truncating to a calendar date, so a task due at "
         "2026-05-15T01:00:00Z in a UTC-8 zone correctly lands on 2026-05-14 (AC11). The M "
         "helper ToLocalDate calls DateTimeZone.SwitchZone(ts, TZOffsetHours, TZOffsetMinutes) "
         "then Date.From. The default offset is +7 hours (Asia/Bangkok). Auto-detection of "
         "the user's local time zone is not implemented; displayTimeZone is a configuration "
         "string.",
         FONT_EN)

    h2(doc, "6.4 Exclude Strategy (R7)", FONT_EN)
    body(doc,
         "Under the default noDateStrategy='synthesize', every task receives a bar and "
         "Excluded is always false. Under noDateStrategy='exclude', tasks with DateStatus="
         "'synthesized' (no start and no due date) receive Excluded=true. Tasks with only "
         "one date (start-only or end-only) are always synthesised even under exclude because "
         "they have a real date anchor. Both Gantt pages apply a locked page-level filter "
         "Excluded=false that removes excluded tasks from the visuals while leaving them "
         "in the model.",
         FONT_EN)

    h2(doc, "6.5 DAX Measures", FONT_EN)
    make_table(doc,
        ["Measure", "Table", "Logic", "Use"],
        [
            ["SynthesizedCount", "PlannerRunLog",
             "MAXX on GeneratedAt to find the latest run; "
             "CALCULATE(MAX(SynthesizedCount)) for that row; returns 0 if blank",
             "Card on both pages: 'N estimated bars'"],
            ["GeneratedAt", "PlannerRunLog",
             "MAXX(PlannerRunLog, PlannerRunLog[GeneratedAt])",
             "Card on both pages: 'last refreshed' timestamp"],
            ["TaskCount", "PlannerTasks",
             "COUNTROWS(PlannerTasks); respects slicer filter context",
             "Optional KPI card showing visible task count"],
            ["AvgPercentComplete", "PlannerTasks",
             "AVERAGEX(PlannerTasks, PlannerTasks[PercentCompleteDecimal])",
             "Optional KPI: average completion as decimal 0-1 (format as %)"],
        ],
        FONT_EN)
    tip_box(doc,
            "SynthesizedCount reads RunLog[SynthesizedCount] (the flow-authoritative count) "
            "rather than re-counting Tasks[Synthesized]=true. This ensures the card always "
            "matches the count the flow computed for the run that produced the current store state.",
            FONT_EN)

    # ------------------------------------------------------------------
    # SECTION 7 — REPORT
    # ------------------------------------------------------------------
    h1(doc, "7. Report", FONT_EN)
    body(doc,
         "The Power BI report (PlannerGantt.pbix) contains two pages and uses the "
         "microsoft/powerbi-visuals-gantt open-source custom visual (MIT licence, "
         "GitHub: microsoft/powerbi-visuals-gantt). The visual must be imported from "
         "AppSource or as a signed .pbiviz before publishing.",
         FONT_EN)

    h2(doc, "7.1 Gantt Visual Data Roles and Exact Field Bindings", FONT_EN)
    body(doc,
         "The OSS Gantt visual exposes the following data roles. The binding below must be "
         "followed exactly; deviations cause incorrect rendering (for example binding "
         "PercentComplete 0-100 instead of PercentCompleteDecimal 0-1 shows no progress fill).",
         FONT_EN)
    make_table(doc,
        ["Visual Role", "Bound Column", "Notes"],
        [
            ["Task", "PlannerTasks[TaskLabel]",
             "Derived column: Title + ' (est.)' for synthesised rows; plain Title otherwise. "
             "Do NOT bind the raw Title column — the (est.) suffix would be missing."],
            ["Start Date", "PlannerTasks[Start]",
             "Must be a plain date column, NOT a date hierarchy. "
             "Disable auto date/time in Power BI Desktop options."],
            ["Duration", "PlannerTasks[DurationDays]",
             "Integer days. The visual computes End internally from Start + Duration. "
             "Do NOT also bind an End column."],
            ["% Completion", "PlannerTasks[PercentCompleteDecimal]",
             "Decimal 0.0-1.0. Binding PercentComplete (0-100) causes no progress fill — "
             "known visual requirement."],
            ["Legend", "(page-specific — see 7.2 and 7.3)", ""],
            ["Resource", "PlannerTasks[Assignees]",
             "Optional; displays semicolon-joined GUIDs (display names are out of scope)"],
        ],
        FONT_EN)
    tip_box(doc,
            "Critical: Set Sort-by-column on PlannerBuckets[BucketName] = BucketOrder in the "
            "Data pane (Column tools ribbon) before placing the By Bucket Gantt. This ensures "
            "the Legend axis and bucket grouping follow the exact Planner board order (R2/AC17).",
            FONT_EN, is_warning=True)

    h2(doc, "7.2 Page: By Bucket", FONT_EN)
    body(doc,
         "Purpose: AC17, AC18 — tasks grouped by bucket in Planner board order; plans "
         "distinguishable by colour; supports multi-plan group source.",
         FONT_EN)
    make_table(doc,
        ["Visual Role", "Binding"],
        [
            ["Task", "PlannerTasks[TaskLabel]"],
            ["Start Date", "PlannerTasks[Start] (plain date column)"],
            ["Duration", "PlannerTasks[DurationDays]"],
            ["% Completion", "PlannerTasks[PercentCompleteDecimal]"],
            ["Legend", "PlannerBuckets[BucketName] (sorted by BucketOrder)"],
            ["Resource", "PlannerTasks[Assignees] (optional)"],
        ],
        FONT_EN)
    body(doc,
         "Page-level filter (required — AC10): Filters pane, drag PlannerTasks[Excluded] "
         "to 'Filters on this page', set to false only, lock the filter card non-interactive. "
         "Slicers: PlannerPlans[PlanTitle] (plan filter) and PlannerTasks[DateStatus] "
         "(show or hide synthesised bars). Header cards: SynthesizedCount and GeneratedAt.",
         FONT_EN)

    h2(doc, "7.3 Page: Total", FONT_EN)
    body(doc,
         "Purpose: AC16, AC18 — grand total across all plans; every task exactly once; "
         "no bucket grouping; plan distinguishable by colour.",
         FONT_EN)
    make_table(doc,
        ["Visual Role", "Binding"],
        [
            ["Task", "PlannerTasks[TaskLabel]"],
            ["Start Date", "PlannerTasks[Start]"],
            ["Duration", "PlannerTasks[DurationDays]"],
            ["% Completion", "PlannerTasks[PercentCompleteDecimal]"],
            ["Legend", "PlannerPlans[PlanTitle] (per-plan colour; no bucket grouping)"],
            ["Resource", "PlannerTasks[Assignees] (optional)"],
        ],
        FONT_EN)
    body(doc,
         "Apply the same Excluded=false page-level filter as the By Bucket page. Sync the "
         "PlanTitle slicer across both pages using View > Sync slicers.",
         FONT_EN)

    h2(doc, "7.4 Synthesised-Bar Styling (AC10b-view)", FONT_EN)
    body(doc, "Three complementary mechanisms make synthesised bars visually distinct:", FONT_EN)
    for mech in [
        "TaskLabel suffix — Tasks.m derives TaskLabel = Title + ' (est.)' for synthesised "
        "rows. The Gantt Task role is bound to TaskLabel on both pages so the suffix appears "
        "in the row label automatically.",
        "Conditional data colour — Format pane > Data colors > fx > Field value > "
        "PlannerTasks[Synthesized]; set TRUE = #B0BEC5 (muted blue-grey, from theme.json), "
        "FALSE = auto. Apply on both pages.",
        "SynthesizedCount card — reads the flow-authoritative RunLog count and displays "
        "'N estimated bars' in the shared header on both pages.",
    ]:
        bullet(doc, mech, FONT_EN)

    h2(doc, "7.5 Theme", FONT_EN)
    body(doc,
         "The report uses the theme defined in powerbi\\theme.json. Apply it via "
         "View > Themes > Browse for themes. The theme carries the synthesised-bar data "
         "colour (#B0BEC5) as the key _synthesizedDataColor value, the plan palette as "
         "dataColors, and standard Modern & Clean typography. The conditional data colour "
         "for the Gantt visual must be set manually in the Format pane because custom visual "
         "data colours cannot be embedded in the theme JSON file.",
         FONT_EN)

    # ------------------------------------------------------------------
    # SECTION 8 — REFRESH & OPERATIONS
    # ------------------------------------------------------------------
    h1(doc, "8. Refresh and Operations", FONT_EN)
    body(doc,
         "Both the flow recurrence and the dataset scheduled refresh must be configured "
         "and ordered correctly for the report to show current data.",
         FONT_EN)

    h2(doc, "8.1 Flow Recurrence", FONT_EN)
    body(doc,
         "The Power Automate Recurrence trigger fires every 6 hours by default (configurable "
         "via the flowScheduleCron parameter). Each run performs a full re-ingestion of all "
         "configured plans; there is no incremental sync (Planner has no documented delta "
         "query). The trigger time zone is Asia/Bangkok.",
         FONT_EN)

    h2(doc, "8.2 Dataset Scheduled Refresh", FONT_EN)
    body(doc,
         "In the Power BI service, configure the dataset's scheduled refresh to run at 06:00 "
         "and 18:00 (Asia/Bangkok). These times are offset after the flow's typical completion "
         "window. Power BI Pro allows up to 8 scheduled refreshes per day; two refreshes per "
         "day fits comfortably within this limit. The SharePoint Online source is refreshed "
         "cloud-to-cloud over OAuth2 within the same tenant; no on-premises data gateway "
         "is needed (R16/AC15b).",
         FONT_EN)

    h2(doc, "8.3 Publishing and In-Org Sharing", FONT_EN)
    for step in [
        "Import the OSS Gantt .pbiviz (Insert > More visuals > From a file) before publishing.",
        "Set DataSource = 'sharepoint' in Tasks.m, Buckets.m, and Plans.m (not 'fixture').",
        "Apply theme.json (View > Themes > Browse).",
        "Publish from Power BI Desktop (Home > Publish > select workspace).",
        "Set the dataset's SharePoint credential to OAuth2 signed in as the plan member "
        "(dataset Settings > Data source credentials).",
        "Configure scheduled refresh (06:00 and 18:00 Asia/Bangkok).",
        "Share via workspace access or a published app for in-org access.",
    ]:
        bullet(doc, step, FONT_EN)

    tip_box(doc,
            "Viewers need a Power BI Pro licence unless the workspace is in Premium capacity. "
            "Consider using a shared service account as the dataset credential owner for "
            "resilience if the current plan member leaves the organisation.",
            FONT_EN)

    # ------------------------------------------------------------------
    # SECTION 9 — SECURITY & PERMISSIONS
    # ------------------------------------------------------------------
    h1(doc, "9. Security and Permissions", FONT_EN)
    body(doc,
         "The solution uses exclusively delegated member authentication. No application-mode "
         "consent, no Entra app registration, and no client secret are required.",
         FONT_EN)

    h2(doc, "9.1 Delegated Scopes", FONT_EN)
    make_table(doc,
        ["Scope", "Used by", "Required for"],
        [
            ["Tasks.Read (delegated)", "Planner connector + HTTP-Entra connector",
             "All plan, bucket, and task calls; covers the Graph orderHint GET "
             "for bucket ordering"],
            ["Group.Read.All (delegated)", "Planner connector",
             "groupId source path only (ListGroupPlans call); requires ADMIN-1 admin consent"],
            ["SharePoint Contribute (delegated)", "SharePoint connector",
             "Read/create/update/delete items in the four lists"],
        ],
        FONT_EN)

    h2(doc, "9.2 Tenant-Admin Steps", FONT_EN)
    make_table(doc,
        ["ID", "Step", "When required"],
        [
            ["ADMIN-1", "Grant Group.Read.All admin consent in Entra ID for the Power Platform "
             "Planner connection",
             "Only for the groupId source path (R1/R12)"],
            ["ADMIN-2", "Allow Planner, SharePoint, and HTTP with Entra ID (preauthorised) "
             "connectors in Power Platform DLP policy",
             "Only if the tenant DLP policy restricts these connectors"],
            ["ADMIN-2b", "One-time Global-Admin PowerShell grant for the non-preauthorised "
             "HTTP with Entra ID connector",
             "Only if ADMIN-2 cannot allow the preauthorised connector (rare fallback)"],
            ["ADMIN-3", "Provision the SharePoint site and grant the member Contribute access",
             "Only if site creation is locked down in the tenant"],
            ["ADMIN-4", "Allow custom visuals in the Power BI tenant settings (Power BI admin portal)",
             "Required to use the OSS Gantt .pbiviz custom visual"],
        ],
        FONT_EN)

    # ------------------------------------------------------------------
    # SECTION 10 — CONFIGURATION PARAMETERS
    # ------------------------------------------------------------------
    h1(doc, "10. Configuration Parameters", FONT_EN)
    body(doc,
         "Configuration lives in two places: the flow's Initialize_Config variable "
         "(Power Automate) and the Power Query parameters (Power BI Desktop). The table "
         "below covers all parameters. Replace placeholder values with your actual tenant "
         "and plan identifiers.",
         FONT_EN)
    make_table(doc,
        ["Parameter", "Location", "Default / Example", "Description"],
        [
            ["planIds", "Flow / Config.source",
             '["<your-plan-id>"]',
             "Explicit list of plan IDs to ingest; set to [] when using groupId"],
            ["groupId", "Flow / Config.source", "<your-group-id>",
             "Microsoft 365 group ID; ingests all plans in the group; "
             "set to '' when using planIds"],
            ["tenantId", "Flow / Config", "ngowhock.onmicrosoft.com",
             "Entra ID tenant domain or GUID; informational (connections handle auth)"],
            ["displayTimeZone", "Flow / Config.dataPrep", "Asia/Bangkok",
             "IANA time-zone label for date truncation; informational only "
             "(actual conversion uses TZOffsetHours in Power Query)"],
            ["defaultDurationDays", "Flow / Config.dataPrep + PQ parameter", "7",
             "Synthesis duration in days for tasks missing one or both dates (R6)"],
            ["noDateStrategy", "Flow / Config.dataPrep + PQ parameter", "synthesize",
             "'synthesize': all tasks get a bar. 'exclude': no-date tasks get Excluded=true "
             "and no bar (R7)"],
            ["siteUrl", "Flow / Config.store + PQ SharePointSiteUrl",
             "https://<tenant>.sharepoint.com/sites/PlannerReporting",
             "SharePoint site that hosts the four lists"],
            ["listName / bucketsListName / plansListName / runLogListName",
             "Flow / Config.store", "PlannerTasks / PlannerBuckets / PlannerPlans / PlannerRunLog",
             "List names; must match the provisioned lists exactly"],
            ["TZOffsetHours", "PQ parameter", "7",
             "UTC+N for date truncation in Tasks.m; 7 = Asia/Bangkok; change for other zones"],
            ["TZOffsetMinutes", "PQ parameter", "0",
             "Sub-hour offset; set to 30 for India (UTC+5:30)"],
            ["DataSource", "PQ parameter", "sharepoint",
             "'sharepoint' for production; 'fixture' for offline testing"],
            ["flowScheduleCron", "Flow Recurrence trigger", "Every 6 hours",
             "How often the flow re-ingests Planner; adjust in the Recurrence trigger settings"],
            ["datasetRefreshSchedule", "Power BI service", "06:00, 18:00 Asia/Bangkok",
             "When the dataset pulls the SharePoint lists; schedule after the flow window (R16)"],
        ],
        FONT_EN)

    # ------------------------------------------------------------------
    # SECTION 11 — KNOWN CONSTRAINTS & LIMITATIONS
    # ------------------------------------------------------------------
    h1(doc, "11. Known Constraints and Limitations", FONT_EN)
    make_table(doc,
        ["Constraint", "Detail", "Workaround / note"],
        [
            ["Basic Planner only (no Premium / Project for the Web)",
             "The Power Automate Planner connector targets the standard Planner service; "
             "Planner Premium and Project for the Web use different APIs.",
             "No workaround; separate scope if Premium support is needed"],
            ["Assignees stored as GUIDs only",
             "The assignments object key is the user's Entra GUID. Display names require "
             "additional calls to the Office 365 Users connector, which multiplies API calls "
             "and is out of scope for v1.",
             "Users can look up GUIDs via the Azure portal; display names are a v2 item"],
            ["Recurring tasks rendered as a single row",
             "Planner does not surface recurrence series in the Graph API; each recurring "
             "task appears as one row with its next-occurrence dates.",
             "No workaround at Graph API level"],
            ["No write-back or dependency model",
             "The solution is read-only. Planner has no native dependency model; "
             "critical-path analysis is out of scope.",
             "Out of scope by design"],
            ["Full refresh per flow run (no delta sync)",
             "Planner has no documented delta query; each run re-fetches all tasks.",
             "Acceptable for the expected plan sizes and 6-hour cadence; "
             "revisit if plans grow very large (see flow action-count limits)"],
            ["Plans.m fixture mode missing expectedPlans key",
             "fixtures/expected-store-rows.json does not contain an expectedPlans key; "
             "Plans.m in fixture mode raises a record-not-found error. Production mode "
             "(SharePoint) is unaffected.",
             "Add expectedPlans array to the fixture file for offline Plans.m testing "
             "(Known Limitation 6 in IMPL.md); non-blocking"],
            ["STACK.md (no bucket) description is stale",
             "STACK.md §3/§4/§9 describe the synthetic (no bucket) row as being added in "
             "Buckets.m; the actual implementation has the flow writing it and Buckets.m "
             "reading it passively.",
             "Informational; runtime behaviour is correct; documentation drift only"],
            ["theme.json conditional data colour for custom visuals",
             "The synthesised-bar colour (#B0BEC5) cannot be embedded in theme.json for "
             "custom visual data colours; it must be applied manually in the Format pane.",
             "Documented in report-layout.md §3.5 and theme.json comments"],
            ["Live-only verifications (L1-L9)",
             "Nine ACs cannot be verified offline and require a live tenant with the flow "
             "running and the report published in a browser.",
             "See post-deploy checklist in Section 12"],
        ],
        FONT_EN)

    # ------------------------------------------------------------------
    # SECTION 12 — ACCEPTANCE CRITERIA & VERIFICATION STATUS
    # ------------------------------------------------------------------
    h1(doc, "12. Acceptance Criteria and Verification Status", FONT_EN)
    body(doc,
         "The solution was verified across three test reports: TEST-moduleA.md "
         "(21 tests, all PASS), TEST-moduleB.md (27 tests, all PASS), and "
         "TEST-integration.md (11 seam checks, all PASS). All 22 acceptance criteria "
         "are satisfied at the artifact and contract level. Nine verifications require "
         "a live tenant and must be performed post-deployment.",
         FONT_EN)

    h2(doc, "12.1 Acceptance Criteria Summary", FONT_EN)
    make_table(doc,
        ["AC", "Rule(s)", "Description", "Module", "Status"],
        [
            ["AC1", "R1", "Exactly one of planIds or groupId; config error if both or neither",
             "A", "PASS"],
            ["AC2", "R1, R15",
             "groupId path produces one combined dataset with all group plans",
             "A", "PASS"],
            ["AC3", "R2",
             "Buckets sorted by orderHint ordinal comparison; BucketOrder sequential from 0",
             "A", "PASS"],
            ["AC4", "R3",
             "All task pages exhausted; no duplicates or truncation",
             "A", "PASS"],
            ["AC5", "R4",
             "Assignees = GUID keys; AssigneeCount correct; BucketId = task.bucketId",
             "A", "PASS"],
            ["AC6", "R4",
             "Orphan task assigned synthetic (no bucket) bucket ordered last",
             "A", "PASS"],
            ["AC7", "R5",
             "DateStatus classification: complete / start-only / end-only / synthesized",
             "B", "PASS"],
            ["AC8", "R6",
             "start-only: End=Start+7d; end-only: Start=End-7d; correct SynthesisBasis values",
             "B", "PASS"],
            ["AC8b", "R6",
             "Default duration 7 days when defaultDurationDays not set",
             "B", "PASS"],
            ["AC9", "R6, R7",
             "No-date task under synthesize: Start=createdDate, End=Start+7d, Excluded=false",
             "B", "PASS"],
            ["AC10", "R7",
             "No-date task under exclude: Excluded=true, no bar, ExcludedCount increments",
             "B", "PASS"],
            ["AC10b-model", "R7",
             "RunLog.SynthesizedCount equals count of synthesised task rows",
             "A", "PASS"],
            ["AC10b-view", "R7, §5.1",
             "Synthesised bars styled with (est.) suffix + #B0BEC5 colour; SynthesizedCount card",
             "B", "PASS"],
            ["AC11", "R8",
             "TZ truncation: 2026-05-15T01:00:00Z at UTC-8 -> End=2026-05-14",
             "B", "PASS"],
            ["AC12", "R11",
             "429 with Retry-After honoured; exponential backoff if absent; 5 retries -> THROTTLED, no store write",
             "A", "PASS"],
            ["AC13", "R13",
             "Identical Planner data -> identical store rows except RunLog.GeneratedAt/RunId",
             "A", "PASS"],
            ["AC14", "R14",
             "Empty plan -> empty Gantt (no error); plan in PlannerPlans",
             "B", "PASS"],
            ["AC15a", "R12",
             "403 names missing scope; 404 names wrong ID; no partial store write",
             "A", "PASS"],
            ["AC15b", "R16, §8",
             "Scheduled refresh succeeds without an on-premises gateway",
             "B", "PASS (live verify: L1)"],
            ["AC16", "R10",
             "Total page: every task exactly once; ordered plan -> bucket -> orderHint",
             "B", "PASS"],
            ["AC17", "R2, R15, §5.2.1",
             "By Bucket page: Legend=BucketName in BucketOrder; plans colour-distinguishable",
             "B", "PASS (live verify: L4)"],
            ["AC18", "R10, §5.2.2",
             "By Bucket groups into N buckets; Total shows one bar per task",
             "B", "PASS (live verify: L5)"],
            ["AC19", "§5",
             "PercentComplete=50 shows ~50% fill on the bar",
             "B", "PASS (live verify: L2)"],
            ["AC20", "R16",
             "Scheduled refresh advances GeneratedAt card without manual steps",
             "B", "PASS (live verify: L3)"],
        ],
        FONT_EN)

    h2(doc, "12.2 Post-Deploy Live Verification Checklist", FONT_EN)
    body(doc,
         "The following verifications require a live tenant with the flow running, "
         "the dataset published, and the report open in a browser.",
         FONT_EN)
    make_table(doc,
        ["#", "AC", "What to verify", "How"],
        [
            ["L1", "AC15b",
             "Scheduled dataset refresh completes without an on-premises gateway",
             "Power BI service > dataset Settings > Data source credentials > "
             "set SharePoint OAuth2; run a manual refresh; confirm success without gateway error"],
            ["L2", "AC19",
             "Task with PercentComplete=50 shows ~50% fill on bar",
             "Open By Bucket or Total page; find a 50% task; visually confirm half-filled bar"],
            ["L3", "AC20",
             "GeneratedAt card advances after flow + dataset refresh",
             "After the next flow run and dataset refresh, verify the 'last refreshed' card "
             "shows the new timestamp"],
            ["L4", "AC17",
             "By Bucket renders correct bucket order; plans colour-distinguishable",
             "Confirm buckets match Planner board order; confirm PlanTitle slicer works; "
             "confirm BucketName Sort-by-column is applied"],
            ["L5", "AC18",
             "Both pages render correctly",
             "By Bucket shows N bucket sections; Total shows one bar per task with no bucket grouping"],
            ["L6", "AC10b-view",
             "Synthesised bars show (est.) suffix in the row label",
             "Confirm synthesised tasks display '<title> (est.)' in the Gantt row label; "
             "confirm Task role is bound to TaskLabel not Title"],
            ["L7", "AC10b-view",
             "Synthesised bars appear in muted blue-grey (#B0BEC5)",
             "Verify conditional data colour is applied; SynthesizedCount card shows correct count"],
            ["L8", "Publish",
             "Report is accessible in-org",
             "Confirm a colleague can open the report URL without an error"],
            ["L9", "ADMIN-4",
             "Custom visual is unblocked",
             "If blocked, confirm ADMIN-4 is done or use the matrix/measure-driven Gantt fallback "
             "documented in report-layout.md"],
        ],
        FONT_EN)

    tip_box(doc,
            "If the Gantt custom visual remains blocked by tenant policy after ADMIN-4, "
            "the matrix / measure-driven Gantt is the documented fallback. All data columns "
            "(Start, End, DurationDays, PercentCompleteDecimal, Synthesized) support both "
            "approaches without any change to the data model.",
            FONT_EN)

    save(doc, "system_documentation_EN.docx")


if __name__ == "__main__":
    print("Generating system_documentation_EN.docx ...")
    build_system_doc_en()
    print("Done.")
