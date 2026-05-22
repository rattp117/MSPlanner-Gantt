// Buckets.m — Power Query M for the PlannerBuckets dimension (Module B)
// Reads the flow-written PlannerBuckets SharePoint list (or offline fixture).
//
// The flow already writes:
//   - BucketId, PlanId, BucketName, BucketOrder (flow-side ordinal sort of orderHint, R2)
//   - The synthetic "(no bucket)" row with BucketId="__nobucket__{PlanId}", BucketOrder=max+1 (R4)
//
// Power Query's job here is load + type + expose BucketName for Sort-by-column = BucketOrder (STACK §9).
// DO NOT re-synthesize BucketOrder — the flow owns it (shared-surface contract).
//
// Offline fixture mode: loads expectedBuckets from expected-store-rows.json.
// Production mode: reads the live PlannerBuckets SharePoint list.

let
    // ── Parameters ─────────────────────────────────────────────────────────────────────
    SharePointSiteUrl  = "https://ngowhock.sharepoint.com/sites/PlannerReporting",
    BucketsListName    = "PlannerBuckets",
    DataSource         = "sharepoint",  // "sharepoint" | "fixture"
    FixturePath        = "C:\Users\Demo\planner-gantt\fixtures\expected-store-rows.json",

    // ── Source ──────────────────────────────────────────────────────────────────────────
    RawSource =
        if DataSource = "fixture" then
            let
                FixtureJson     = Json.Document(File.Contents(FixturePath)),
                BucketRows      = FixtureJson[expectedBuckets]
            in
                Table.FromList(BucketRows, Splitter.SplitByNothing(), null, null, ExtraValues.Ignore)
        else
            let
                SPList = SharePoint.Tables(SharePointSiteUrl, [ApiVersion = 15]),
                Table  = SPList{[Title = BucketsListName]}[Items]
            in
                Table,

    // ── Normalize: expand record column when coming from fixture ──────────────────────
    Normalized =
        if DataSource = "fixture" then
            Table.ExpandRecordColumn(
                RawSource,
                "Column1",
                { "BucketId", "PlanId", "BucketName", "BucketOrder" }
            )
        else
            Table.SelectColumns(
                RawSource,
                { "BucketId", "PlanId", "BucketName", "BucketOrder" }
            ),

    // ── Type enforcement ────────────────────────────────────────────────────────────────
    // BucketOrder is an integer; the Gantt Sort-by-column mechanism requires a numeric type.
    // BucketName is text; it will be sorted-by BucketOrder in the report (STACK §9).
    TypedFinal = Table.TransformColumnTypes(
        Normalized,
        {
            { "BucketId",    type text },
            { "PlanId",      type text },
            { "BucketName",  type text },
            { "BucketOrder", Int64.Type }
        }
    )

in
    TypedFinal
