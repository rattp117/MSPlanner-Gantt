// Tasks.m — Power Query M for the PlannerTasks table (Module B)
// Reads flow-written RAW columns from the SharePoint PlannerTasks list (or the offline
// fixture for testing), then derives the 8 downstream columns per SPEC §4.1 / STACK §4.
//
// Parameterized source: set DataSource = "fixture" to load the local JSON fixture;
// set DataSource = "sharepoint" to read the live SharePoint list.
// All date derivation lives here — the flow writes only raw nullable strings (R5/R6/R8).

let
    // ── Parameters ─────────────────────────────────────────────────────────────────────
    // These correspond to Power Query parameters defined in the .pbix.
    // Default values below are the locked spec defaults (STACK §4 / SPEC §2.1).
    SharePointSiteUrl    = "https://ngowhock.sharepoint.com/sites/PlannerReporting",
    ListName             = "PlannerTasks",
    DefaultDurationDays  = 7,            // SPEC §2.1 defaultDurationDays default
    DisplayTimeZone      = "Asia/Bangkok", // STACK §4 Q-TZ: UTC+7 fixed offset
    TZOffsetHours        = 7,            // UTC+7 for Asia/Bangkok; change if TZ changes
    TZOffsetMinutes      = 0,
    NoDateStrategy       = "synthesize", // "synthesize" | "exclude" (SPEC §2.1 / R7)
    DataSource           = "sharepoint", // "sharepoint" | "fixture" (swap for offline test)
    FixturePath          = "C:\Users\Demo\planner-gantt\fixtures\expected-store-rows.json",

    // ── Source ──────────────────────────────────────────────────────────────────────────
    // Production: SharePoint Online list (cloud-to-cloud, no gateway, OAuth2, R16/AC15b).
    // Offline:    local fixture JSON shaped as flow-written SharePoint rows.
    RawSource =
        if DataSource = "fixture" then
            let
                FixtureJson  = Json.Document(File.Contents(FixturePath)),
                FixtureRows  = FixtureJson[rows]
            in
                Table.FromList(FixtureRows, Splitter.SplitByNothing(), null, null, ExtraValues.Ignore)
        else
            let
                SPList = SharePoint.Tables(SharePointSiteUrl, [ApiVersion = 15]),
                Table  = SPList{[Title = ListName]}[Items]
            in
                Table,

    // ── Normalize column types (SharePoint returns everything as text/any) ─────────────
    // When loading from SharePoint, promote headers and cast. Fixture rows already have
    // correct types from JSON; wrap uniformly so downstream steps are source-agnostic.
    Normalized =
        if DataSource = "fixture" then
            // Fixture rows are already records; expand the single-column "Column1" table.
            let
                Expanded = Table.ExpandRecordColumn(
                    RawSource,
                    "Column1",
                    { "TaskId", "PlanId", "BucketId", "Title",
                      "StartDateTimeRaw", "DueDateTimeRaw", "CreatedDateTimeRaw",
                      "PercentComplete", "Priority", "Assignees", "AssigneeCount" }
                )
            in
                Expanded
        else
            // SharePoint list: keep only the flow-written columns.
            Table.SelectColumns(
                RawSource,
                { "TaskId", "PlanId", "BucketId", "Title",
                  "StartDateTimeRaw", "DueDateTimeRaw", "CreatedDateTimeRaw",
                  "PercentComplete", "Priority", "Assignees", "AssigneeCount" }
            ),

    // ── Helper: parse a nullable raw UTC ISO-8601 string → DateTimeZone ─────────────────
    // Returns null when the raw string is null or empty (blank SharePoint text field).
    ParseRawToDateTimeZone = (raw as nullable text) as nullable datetimezone =>
        if raw = null or Text.Trim(raw) = "" then
            null
        else
            DateTimeZone.FromText(raw),

    // ── Helper: convert a DateTimeZone to a local calendar date in displayTimeZone ───────
    // R8 / STACK §4: DateTimeZone.SwitchZone(ts, TZOffsetHours, TZOffsetMinutes) then Date.From.
    ToLocalDate = (ts as datetimezone) as date =>
        Date.From(DateTimeZone.SwitchZone(ts, TZOffsetHours, TZOffsetMinutes)),

    // ── Step 1: parse raw strings → DateTimeZone values ────────────────────────────────
    WithParsed = Table.AddColumn(
        Normalized,
        "_startDTZ",
        each ParseRawToDateTimeZone([StartDateTimeRaw]),
        type nullable datetimezone
    ),
    WithParsed2 = Table.AddColumn(
        WithParsed,
        "_dueDTZ",
        each ParseRawToDateTimeZone([DueDateTimeRaw]),
        type nullable datetimezone
    ),
    WithParsed3 = Table.AddColumn(
        WithParsed2,
        "_createdDTZ",
        // CreatedDateTimeRaw is always present per Graph contract (R6 synthesis anchor).
        each DateTimeZone.FromText([CreatedDateTimeRaw]),
        type datetimezone
    ),

    // ── Step 2: convert parsed UTC timestamps to local calendar dates ───────────────────
    WithLocalDates = Table.AddColumn(
        WithParsed3,
        "_startDate",
        each if [_startDTZ] = null then null else ToLocalDate([_startDTZ]),
        type nullable date
    ),
    WithLocalDates2 = Table.AddColumn(
        WithLocalDates,
        "_dueDate",
        each if [_dueDTZ] = null then null else ToLocalDate([_dueDTZ]),
        type nullable date
    ),
    WithLocalDates3 = Table.AddColumn(
        WithLocalDates2,
        "_createdDate",
        each ToLocalDate([_createdDTZ]),
        type date
    ),

    // ── Step 3: DateStatus classification (R5 / AC7) ────────────────────────────────────
    // complete     → both _startDate and _dueDate present
    // start-only   → _startDate present, _dueDate null
    // end-only     → _dueDate present, _startDate null
    // synthesized  → both null (internal "none" → exposed as "synthesized" per R6)
    WithDateStatus = Table.AddColumn(
        WithLocalDates3,
        "DateStatus",
        each
            if [_startDate] <> null and [_dueDate] <> null then "complete"
            else if [_startDate] <> null and [_dueDate] = null then "start-only"
            else if [_startDate] = null and [_dueDate] <> null then "end-only"
            else "synthesized",  // both null — R5 "none" expressed as "synthesized" output
        type text
    ),

    // ── Step 4: derive Start, End, Synthesized, SynthesisBasis per R6 ───────────────────
    //
    // complete:    Start=_startDate,  End=_dueDate,               Synthesized=false, Basis=null
    // start-only:  Start=_startDate,  End=_startDate+dur,         Synthesized=true,  Basis="start-plus-duration"
    // end-only:    Start=_dueDate-dur,End=_dueDate,               Synthesized=true,  Basis="due-minus-duration"
    // synthesized: Start=_createdDate,End=_createdDate+dur,       Synthesized=true,  Basis="created"

    WithStart = Table.AddColumn(
        WithDateStatus,
        "Start",
        each
            if [DateStatus] = "complete" then [_startDate]
            else if [DateStatus] = "start-only" then [_startDate]
            else if [DateStatus] = "end-only" then Date.AddDays([_dueDate], -DefaultDurationDays)
            else [_createdDate],  // "synthesized" (no-date)
        type date
    ),

    WithEnd = Table.AddColumn(
        WithStart,
        "End",
        each
            if [DateStatus] = "complete" then [_dueDate]
            else if [DateStatus] = "start-only" then Date.AddDays([Start], DefaultDurationDays)
            else if [DateStatus] = "end-only" then [_dueDate]
            else Date.AddDays([Start], DefaultDurationDays),  // "synthesized"
        type date
    ),

    WithSynthesized = Table.AddColumn(
        WithEnd,
        "Synthesized",
        each [DateStatus] <> "complete",
        type logical
    ),

    WithSynthesisBasis = Table.AddColumn(
        WithSynthesized,
        "SynthesisBasis",
        each
            if [DateStatus] = "complete" then null
            else if [DateStatus] = "start-only" then "start-plus-duration"
            else if [DateStatus] = "end-only" then "due-minus-duration"
            else "created",  // "synthesized" (no-date)
        type nullable text
    ),

    // ── Step 4b: TaskLabel — display column for the Gantt Task field role (AC10b-view / SPEC §5.1 / R6)
    // Synthesized rows get an "(est.)" suffix so the Gantt label distinguishes estimated bars.
    // The flow writes Title as a plain passthrough (raw contract, STACK §4); derivation lives here.
    // Raw Title is kept intact; TaskLabel is the derived column bound to the Gantt Task role.
    WithTaskLabel = Table.AddColumn(
        WithSynthesisBasis,
        "TaskLabel",
        each if [Synthesized] then [Title] & " (est.)" else [Title],
        type text
    ),

    // ── Step 5: DurationDays = End − Start as integer days (STACK §9 / Gantt Duration field)
    WithDurationDays = Table.AddColumn(
        WithTaskLabel,
        "DurationDays",
        each Duration.Days([End] - [Start]),
        type number
    ),

    // ── Step 6: PercentCompleteDecimal = PercentComplete / 100 (STACK §9 / Gantt %Completion field)
    // Gantt visual expects decimal 0–1; binding PercentComplete (0–100) directly shows no fill.
    WithPctDecimal = Table.AddColumn(
        WithDurationDays,
        "PercentCompleteDecimal",
        each [PercentComplete] / 100,
        type number
    ),

    // ── Step 7: Excluded flag (R7 / AC10) ────────────────────────────────────────────────
    // Excluded = true ONLY when noDateStrategy="exclude" AND DateStatus="synthesized" (no-date tasks).
    // start-only and end-only are ALWAYS synthesized (they have a real anchor) even under "exclude".
    // Under default "synthesize", Excluded is always false.
    WithExcluded = Table.AddColumn(
        WithPctDecimal,
        "Excluded",
        each NoDateStrategy = "exclude" and [DateStatus] = "synthesized",
        type logical
    ),

    // ── Step 8: drop internal helper columns ────────────────────────────────────────────
    Cleaned = Table.RemoveColumns(
        WithExcluded,
        { "_startDTZ", "_dueDTZ", "_createdDTZ", "_startDate", "_dueDate", "_createdDate" }
    ),

    // ── Step 9: ensure Start is a date column (not a date hierarchy) ─────────────────────
    // STACK §9: "Start must be a date column, not a date hierarchy (visual requirement)."
    // Setting the column type explicitly suppresses auto-hierarchy in the model.
    TypedFinal = Table.TransformColumnTypes(
        Cleaned,
        {
            { "TaskId",                type text },
            { "PlanId",                type text },
            { "BucketId",              type text },
            { "Title",                 type text },
            { "StartDateTimeRaw",      type nullable text },
            { "DueDateTimeRaw",        type nullable text },
            { "CreatedDateTimeRaw",    type text },
            { "PercentComplete",       Int64.Type },
            { "Priority",              Int64.Type },
            { "Assignees",             type text },
            { "AssigneeCount",         Int64.Type },
            { "DateStatus",            type text },
            { "Start",                 type date },
            { "End",                   type date },
            { "Synthesized",           type logical },
            { "SynthesisBasis",        type nullable text },
            { "TaskLabel",             type text },
            { "DurationDays",          type number },
            { "PercentCompleteDecimal", type number },
            { "Excluded",              type logical }
        }
    )

in
    TypedFinal
