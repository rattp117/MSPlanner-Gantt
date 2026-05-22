// Plans.m — Power Query M for the PlannerPlans dimension (Module B)
// Reads the flow-written PlannerPlans SharePoint list (or offline fixture).
//
// The flow already writes:
//   - PlanId, PlanTitle, PlanOrder (flow-side position in the planIds array or group listing, R15)
//
// Power Query's job here is load + type + expose PlanTitle and PlanOrder for:
//   - PlannerTasks[PlanId] → PlannerPlans[PlanId] relationship (report-layout.md §0)
//   - PlanTitle slicer on both pages (report-layout.md §3.3 / §4.3)
//   - Total page Legend = PlanTitle (report-layout.md §4.1)
// DO NOT re-derive anything — the flow owns all three columns (shared-surface contract,
// list-schema.md §3, STACK §4).
//
// Offline fixture mode: loads expectedPlans from expected-store-rows.json (or a
// dedicated fixture if present). Production mode: reads the live PlannerPlans SharePoint list.

let
    // ── Parameters ─────────────────────────────────────────────────────────────────────
    SharePointSiteUrl  = "https://ngowhock.sharepoint.com/sites/PlannerReporting",
    PlansListName      = "PlannerPlans",
    DataSource         = "sharepoint",  // "sharepoint" | "fixture"
    FixturePath        = "C:\Users\Demo\planner-gantt\fixtures\expected-store-rows.json",

    // ── Source ──────────────────────────────────────────────────────────────────────────
    RawSource =
        if DataSource = "fixture" then
            let
                FixtureJson  = Json.Document(File.Contents(FixturePath)),
                PlanRows     = FixtureJson[expectedPlans]
            in
                Table.FromList(PlanRows, Splitter.SplitByNothing(), null, null, ExtraValues.Ignore)
        else
            let
                SPList = SharePoint.Tables(SharePointSiteUrl, [ApiVersion = 15]),
                Table  = SPList{[Title = PlansListName]}[Items]
            in
                Table,

    // ── Normalize: expand record column when coming from fixture ──────────────────────
    Normalized =
        if DataSource = "fixture" then
            Table.ExpandRecordColumn(
                RawSource,
                "Column1",
                { "PlanId", "PlanTitle", "PlanOrder" }
            )
        else
            Table.SelectColumns(
                RawSource,
                { "PlanId", "PlanTitle", "PlanOrder" }
            ),

    // ── Type enforcement ────────────────────────────────────────────────────────────────
    // PlanOrder is an integer; used for row sort ordering on the Total page (report-layout.md §4.1).
    // PlanTitle is text; used as the Legend field and slicer field on both pages.
    TypedFinal = Table.TransformColumnTypes(
        Normalized,
        {
            { "PlanId",    type text },
            { "PlanTitle", type text },
            { "PlanOrder", Int64.Type }
        }
    )

in
    TypedFinal
