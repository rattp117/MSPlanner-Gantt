# generate_docs.py -- Planner Gantt Reporting bilingual documentation generator
# Produces four DOCX files in the same directory as this script:
#   setup_connection_guide_EN.docx / _TH.docx
#   user_manual_EN.docx / _TH.docx
# Run: C:/Users/Demo/python311/python.exe generate_docs.py

import os
from datetime import date
from docx import Document
from docx.shared import Pt, RGBColor, Cm, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import copy

# ── constants ────────────────────────────────────────────────────────────────
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
TODAY   = date(2026, 5, 22).strftime("%B %d, %Y")
COMPANY = "Planner Gantt Reporting"

C_BLUE      = RGBColor(0x1a, 0x56, 0xdb)
C_DARKGRAY  = RGBColor(0x1f, 0x29, 0x37)
C_WHITE     = RGBColor(0xFF, 0xFF, 0xFF)
C_ROWALT    = RGBColor(0xF0, 0xF4, 0xFF)
C_TIP_BG    = RGBColor(0xE8, 0xF0, 0xFE)
C_WARN_BG   = RGBColor(0xFF, 0xF3, 0xCD)

FONT_EN = "Calibri"
FONT_TH = "TH Sarabun New"

# ── low-level helpers ─────────────────────────────────────────────────────────

def rgb_to_hex(rgb: RGBColor) -> str:
    # RGBColor is a tuple subclass: (r, g, b)
    r, g, b = rgb[0], rgb[1], rgb[2]
    return f"{r:02X}{g:02X}{b:02X}"


def set_cell_bg(cell, rgb: RGBColor):
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd  = OxmlElement("w:shd")
    hex_color = rgb_to_hex(rgb)
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def set_cell_border(cell, side="left", color="1A56DB", sz=18):
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcBorders = OxmlElement("w:tcBorders")
    border = OxmlElement(f"w:{side}")
    border.set(qn("w:val"), "single")
    border.set(qn("w:sz"), str(sz))
    border.set(qn("w:space"), "0")
    border.set(qn("w:color"), color)
    tcBorders.append(border)
    tcPr.append(tcBorders)


def add_page_number(footer_para, doc_title: str, font_name: str):
    """Left: doc title  |  Right: page number"""
    footer_para.clear()
    footer_para.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run_left = footer_para.add_run(f"{doc_title}    ")
    run_left.font.size = Pt(9)
    run_left.font.name = font_name
    run_left.font.color.rgb = C_DARKGRAY

    # tab + page field
    tab = OxmlElement("w:tab")
    footer_para.runs[0]._r.append(tab)

    fldChar1 = OxmlElement("w:fldChar")
    fldChar1.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText")
    instrText.text = "PAGE"
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "end")

    run_pn = footer_para.add_run()
    run_pn.font.size = Pt(9)
    run_pn.font.name = font_name
    run_pn._r.append(fldChar1)
    run_pn._r.append(instrText)
    run_pn._r.append(fldChar2)


def new_doc(font_name: str, doc_title: str) -> Document:
    doc = Document()
    # margins
    for section in doc.sections:
        section.top_margin    = Cm(2)
        section.bottom_margin = Cm(2)
        section.left_margin   = Cm(2.5)
        section.right_margin  = Cm(2.5)
        # footer
        footer = section.footer
        if not footer.paragraphs:
            footer.add_paragraph()
        add_page_number(footer.paragraphs[0], doc_title, font_name)
    return doc


def title_page(doc: Document, title: str, subtitle: str, font_name: str):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(120)
    r = p.add_run(title)
    r.bold = True
    r.font.size = Pt(24)
    r.font.name = font_name
    r.font.color.rgb = C_BLUE

    p2 = doc.add_paragraph()
    p2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = p2.add_run(subtitle)
    r2.font.size = Pt(14)
    r2.font.name = font_name
    r2.font.color.rgb = C_DARKGRAY

    p3 = doc.add_paragraph()
    p3.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r3 = p3.add_run(TODAY)
    r3.font.size = Pt(11)
    r3.font.name = font_name
    r3.font.color.rgb = C_DARKGRAY

    p4 = doc.add_paragraph()
    p4.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r4 = p4.add_run(COMPANY)
    r4.font.size = Pt(11)
    r4.font.name = font_name
    r4.font.color.rgb = C_DARKGRAY

    doc.add_page_break()


def h1(doc: Document, text: str, font_name: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after  = Pt(6)
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(16)
    r.font.name = font_name
    r.font.color.rgb = C_BLUE


def h2(doc: Document, text: str, font_name: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after  = Pt(4)
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(13)
    r.font.name = font_name
    r.font.color.rgb = C_DARKGRAY


def h3(doc: Document, text: str, font_name: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    r = p.add_run(text)
    r.bold = True
    r.italic = True
    r.font.size = Pt(11)
    r.font.name = font_name
    r.font.color.rgb = C_DARKGRAY


def body(doc: Document, text: str, font_name: str):
    p = doc.add_paragraph(text)
    p.paragraph_format.line_spacing = Pt(13.8)  # ~1.15 × 12pt
    for run in p.runs:
        run.font.size = Pt(11)
        run.font.name = font_name
        run.font.color.rgb = C_DARKGRAY
    return p


def bullet(doc: Document, text: str, font_name: str, level: int = 0):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.left_indent = Cm(0.5 + level * 0.5)
    r = p.add_run(text)
    r.font.size = Pt(11)
    r.font.name = font_name
    r.font.color.rgb = C_DARKGRAY


def numbered(doc: Document, text: str, font_name: str):
    p = doc.add_paragraph(style="List Number")
    r = p.add_run(text)
    r.font.size = Pt(11)
    r.font.name = font_name
    r.font.color.rgb = C_DARKGRAY


def tip_box(doc: Document, text: str, font_name: str, is_warning: bool = False):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
    cell = tbl.cell(0, 0)
    bg = C_WARN_BG if is_warning else C_TIP_BG
    border_color = "F59E0B" if is_warning else "1A56DB"
    set_cell_bg(cell, bg)
    set_cell_border(cell, "left", border_color, 24)
    p = cell.paragraphs[0]
    r = p.add_run(text)
    r.italic = True
    r.font.size = Pt(10)
    r.font.name = font_name
    r.font.color.rgb = C_DARKGRAY
    doc.add_paragraph()   # spacer


def make_table(doc: Document, headers: list, rows: list, font_name: str):
    col_count = len(headers)
    tbl = doc.add_table(rows=1 + len(rows), cols=col_count)
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.LEFT

    # header row
    hdr_row = tbl.rows[0]
    for i, hdr in enumerate(headers):
        cell = hdr_row.cells[i]
        set_cell_bg(cell, C_BLUE)
        p = cell.paragraphs[0]
        r = p.add_run(hdr)
        r.bold = True
        r.font.size = Pt(10)
        r.font.name = font_name
        r.font.color.rgb = C_WHITE

    # data rows
    for ri, row_data in enumerate(rows):
        data_row = tbl.rows[ri + 1]
        bg = RGBColor(0xFF, 0xFF, 0xFF) if ri % 2 == 0 else C_ROWALT
        for ci, cell_text in enumerate(row_data):
            cell = data_row.cells[ci]
            set_cell_bg(cell, bg)
            p = cell.paragraphs[0]
            r = p.add_run(str(cell_text))
            r.font.size = Pt(10)
            r.font.name = font_name
            r.font.color.rgb = C_DARKGRAY

    doc.add_paragraph()   # spacer after table


def save(doc: Document, filename: str):
    path = os.path.join(OUT_DIR, filename)
    doc.save(path)
    size = os.path.getsize(path)
    print(f"  Saved: {filename}  ({size:,} bytes)")


# ═════════════════════════════════════════════════════════════════════════════
# SETUP & CONNECTION GUIDE — ENGLISH
# ═════════════════════════════════════════════════════════════════════════════
def build_setup_en():
    doc = new_doc(FONT_EN, "Setup & Connection Guide")
    title_page(doc,
               "Planner Gantt Reporting\nSetup & Connection Guide",
               "How to Connect Microsoft Planner to Power BI",
               FONT_EN)

    # ── Intro ──
    h1(doc, "Introduction", FONT_EN)
    body(doc,
         "This guide walks through every step required to connect Microsoft Planner to a "
         "Power BI Gantt report. By the end you will have a live, automatically refreshed "
         "chart showing your Planner tasks grouped by bucket, with progress fill and a "
         "grand-total view across all plans.",
         FONT_EN)
    tip_box(doc,
            "Tip: Most steps in this guide require no special IT permissions. Steps that "
            "need administrator approval are marked with a WARNING box labeled "
            "'Ask your IT administrator'. Collect those approvals before you start so "
            "you are not blocked mid-setup.",
            FONT_EN)

    # ── How data flows ──
    h1(doc, "How Data Flows — Overview", FONT_EN)
    body(doc,
         "The pipeline has four stages, each passing data to the next automatically on a "
         "schedule. No manual export or copy-paste is required after initial setup.",
         FONT_EN)
    make_table(doc,
               ["Stage", "Component", "What happens"],
               [
                   ["1", "Microsoft Planner", "Tasks, buckets, and plans are read using your own Microsoft 365 account. No special app or admin account is needed."],
                   ["2", "Power Automate flow\n(cloud flow, runs every 6 hours)", "A cloud automation flow signs in as you and copies Planner data into four SharePoint lists. It runs automatically on a schedule — you do not need to keep a computer on."],
                   ["3", "SharePoint Online lists\n(PlannerTasks / PlannerBuckets /\nPlannerPlans / PlannerRunLog)", "Four lists in a SharePoint site act as the data store. Power BI reads from here. Because this is a Microsoft 365 cloud service, no on-premises data gateway is needed."],
                   ["4", "Power BI report\n(published in your org)", "Power BI reads the SharePoint lists twice a day and displays the Gantt chart. The published report is shared with your colleagues inside your organisation."],
               ],
               FONT_EN)

    # ── Prerequisites ──
    h1(doc, "Prerequisites Checklist", FONT_EN)
    body(doc, "Confirm every item below before starting the setup steps.", FONT_EN)
    make_table(doc,
               ["#", "Requirement", "Details"],
               [
                   ["1", "Microsoft 365 licence", "Power BI Pro or Premium Per User (PPU). Colleagues who only view the report also need a Pro/PPU licence unless the workspace is in Premium capacity."],
                   ["2", "Plan membership", "You must be a member of the Microsoft Entra group that owns the Planner plan(s) you want to report on."],
                   ["3", "SharePoint site", "A SharePoint Online site where the four lists will live. You need Contribute (edit) access. If you cannot create sites, ask IT (see ADMIN-3 below)."],
                   ["4", "Power BI Desktop", "Download the latest version free from microsoft.com/en-us/power-bi/desktop."],
                   ["5", "Internet access", "All components are cloud services — no VPN or on-premises server is required."],
               ],
               FONT_EN)

    tip_box(doc,
            "Note: No Entra app registration, no client secret, and no on-premises data "
            "gateway are required for this solution. All authentication uses your own "
            "delegated Microsoft 365 sign-in.",
            FONT_EN)

    # ── Admin items ──
    h1(doc, "Tenant-Administrator Items — Request These First", FONT_EN)
    body(doc,
         "Some settings can only be changed by your Microsoft 365 or Power Platform "
         "administrator. Review the table below and request approvals up front.",
         FONT_EN)
    make_table(doc,
               ["Ref", "What the admin must do", "When is this needed?"],
               [
                   ["ADMIN-1", "In the Azure portal: grant Group.Read.All admin consent for the Power Platform Planner connector.", "Only if you want to pull ALL plans from a Microsoft 365 group automatically. Not needed if you list specific Plan IDs."],
                   ["ADMIN-2", "In the Power Platform admin centre: add Microsoft Planner, SharePoint, and 'HTTP with Microsoft Entra ID (preauthorized)' connectors to the Business data group in your DLP policy.", "Only if your organisation has a Data Loss Prevention (DLP) policy that blocks these connectors."],
                   ["ADMIN-3", "Create the SharePoint site (e.g. https://<tenant>.sharepoint.com/sites/PlannerReporting) and grant you Contribute access.", "Only if your organisation restricts who can create SharePoint sites."],
                   ["ADMIN-4", "In the Power BI admin portal: enable 'Allow visuals created using the Power BI SDK' under Tenant settings > Custom visuals.", "Required. The Gantt chart is an open-source custom visual that must be allowed by your Power BI administrator."],
               ],
               FONT_EN)
    tip_box(doc,
            "Ask your IT administrator: Share the table above with your IT team before "
            "starting Step 1. ADMIN-4 in particular must be done before you can load the "
            "Gantt chart into the report.",
            FONT_EN, is_warning=True)

    # ── Step 1 ──
    h1(doc, "Step 1 — Create the SharePoint Lists", FONT_EN)
    body(doc,
         "Four lists must exist in your SharePoint site before the flow can write data. "
         "Use either the scripted path (Option A, recommended) or the manual click-path "
         "(Option B).",
         FONT_EN)

    h2(doc, "Option A — Scripted (PnP PowerShell, recommended)", FONT_EN)
    tip_box(doc,
            "Ask your IT administrator: PnP PowerShell requires running a PowerShell "
            "command on a Windows machine with internet access. If your machine does not "
            "allow PowerShell scripts, ask IT to run this step for you.",
            FONT_EN, is_warning=True)
    body(doc,
         "Open PowerShell as administrator and run the following commands. The script is "
         "safe to re-run — it creates each list and column only if it does not already exist.",
         FONT_EN)
    numbered(doc, "Install PnP.PowerShell (run once): Install-Module -Name PnP.PowerShell -RequiredVersion 2.* -Force -AllowClobber", FONT_EN)
    numbered(doc, "Run the provisioning script from the project folder: .\\sharepoint\\provision-PnP.ps1", FONT_EN)
    numbered(doc, "To use a different site URL: .\\sharepoint\\provision-PnP.ps1 -SiteUrl \"https://<tenant>.sharepoint.com/sites/YourSite\"", FONT_EN)

    h2(doc, "Option B — Manual click-path (no PowerShell required)", FONT_EN)
    body(doc,
         "For each of the four lists below, go to your SharePoint site, click the gear "
         "icon (Settings), select 'Add an app', choose 'Custom list', enter the list name, "
         "and click Create. Then open the list and add each column using 'Add column'.",
         FONT_EN)
    make_table(doc,
               ["List name", "Columns to create (name : SharePoint type)"],
               [
                   ["PlannerTasks", "TaskId : Single line of text | PlanId : Single line | BucketId : Single line | Title : Single line | StartDateTimeRaw : Single line | DueDateTimeRaw : Single line | CreatedDateTimeRaw : Single line | PercentComplete : Number (integer) | Priority : Number (integer) | Assignees : Multiple lines of text | AssigneeCount : Number (integer)"],
                   ["PlannerBuckets", "BucketId : Single line of text | PlanId : Single line | BucketName : Single line | BucketOrder : Number (integer)"],
                   ["PlannerPlans", "PlanId : Single line of text | PlanTitle : Single line | PlanOrder : Number (integer)"],
                   ["PlannerRunLog", "RunId : Single line of text | GeneratedAt : Date and Time | TaskCount : Number (integer) | SynthesizedCount : Number (integer) | ExcludedCount : Number (integer) | PlanCount : Number (integer)"],
               ],
               FONT_EN)

    # ── Step 2 ──
    h1(doc, "Step 2 — Create the Three Power Automate Connections", FONT_EN)
    body(doc,
         "Go to https://make.powerautomate.com and sign in with your Microsoft 365 "
         "account. Navigate to Data > Connections > New connection. Create all three "
         "connections listed below, signing in as the same account for each one.",
         FONT_EN)
    make_table(doc,
               ["#", "Connection type", "Purpose", "Sign in as"],
               [
                   ["1", "Microsoft Planner\n(standard connector)", "Reads your Planner plans, buckets, and tasks.", "Your Microsoft 365 account (the plan member)."],
                   ["2", "SharePoint\n(standard connector)", "Writes task data into the four SharePoint lists.", "Same account as above."],
                   ["3", "HTTP with Microsoft Entra ID (preauthorized)\n(search 'HTTP' in the connector list)", "Calls the Microsoft Graph API to retrieve the exact bucket display order from Planner. Base resource URL: https://graph.microsoft.com", "Same account as above. No extra permissions or app registration needed."],
               ],
               FONT_EN)
    tip_box(doc,
            "Why three connections? Connection 1 reads task data. Connection 2 writes it "
            "to SharePoint. Connection 3 fetches the precise bucket sort order from "
            "Microsoft Graph so the Gantt chart shows buckets in the same order as your "
            "Planner board. All three use your existing account — no app registration.",
            FONT_EN)

    # ── Step 3 ──
    h1(doc, "Step 3 — Import and Configure the Power Automate Flow", FONT_EN)

    h2(doc, "3a — Import the flow package", FONT_EN)
    numbered(doc, "Go to https://make.powerautomate.com > My flows > Import > Import Package (Legacy).", FONT_EN)
    numbered(doc, "Upload the file flow/Refresh-PlannerToSharePoint.json from the project folder.", FONT_EN)
    numbered(doc, "On the import screen, bind each connection reference: 'planner' → Connection 1, 'sharepointonline' → Connection 2, 'http_entra' → Connection 3.", FONT_EN)
    numbered(doc, "Click Import.", FONT_EN)

    h2(doc, "3b — Configure your Plan IDs or Group ID", FONT_EN)
    body(doc,
         "After import, open the flow and find the action named Initialize_Config "
         "(the first variable initialization step after RunTimestamp). You will see a "
         "JSON object — edit the source section to point at your Planner data.",
         FONT_EN)
    make_table(doc,
               ["Source option", "When to use", "What to set"],
               [
                   ["Specific plan IDs\n(recommended for most users)", "You know the exact plans you want to report on.", "Fill planIds with an array of plan ID strings, e.g. [\"<your-plan-id>\"]. Set groupId to \"\"."],
                   ["Group ID\n(pulls all plans in a group)", "You want to include every plan belonging to a Microsoft 365 group. Requires ADMIN-1.", "Fill groupId with your group's object ID, e.g. \"<your-group-id>\". Set planIds to []."],
               ],
               FONT_EN)
    tip_box(doc,
            "Where to find your Plan ID: open the plan in Planner in a browser. The URL "
            "contains the plan ID after /plans/. Copy the text between /plans/ and the "
            "next slash. Example: plannerURL/plans/xqQg5FS2LkCp-example-ID/tasks — "
            "your Plan ID is xqQg5FS2LkCp-example-ID.",
            FONT_EN)
    body(doc,
         "Also confirm the store section shows your SharePoint site URL and list names "
         "(they default to the provisioned names from Step 1).",
         FONT_EN)

    h2(doc, "3c — Test the flow manually", FONT_EN)
    numbered(doc, "Click Test > Manually > Test in the flow editor.", FONT_EN)
    numbered(doc, "Watch the run history. Each step should show a green tick.", FONT_EN)
    numbered(doc, "Open the PlannerTasks list in SharePoint and confirm task rows appear.", FONT_EN)

    h2(doc, "3d — Set the recurrence schedule", FONT_EN)
    body(doc,
         "The flow runs every 6 hours by default (Asia/Bangkok time zone). To change the "
         "frequency, open the Recurrence trigger at the top of the flow and adjust the "
         "Interval and Frequency fields.",
         FONT_EN)

    # ── Step 4 ──
    h1(doc, "Step 4 — Build the Power BI Report", FONT_EN)

    h2(doc, "4a — Open the report file", FONT_EN)
    numbered(doc, "Open Power BI Desktop.", FONT_EN)
    numbered(doc, "Open the file powerbi/PlannerGantt.pbix from the project folder.", FONT_EN)
    numbered(doc, "Go to Transform data > Data source settings and update the SharePoint URL to your site.", FONT_EN)
    numbered(doc, "Sign in with your Microsoft 365 account when prompted.", FONT_EN)

    h2(doc, "4b — Load the Gantt custom visual", FONT_EN)
    tip_box(doc,
            "Ask your IT administrator: The Gantt chart is an open-source custom visual "
            "(microsoft/powerbi-visuals-gantt). Your Power BI administrator must enable "
            "custom visuals in the tenant settings (ADMIN-4) before you can load it. "
            "If custom visuals are blocked, contact IT.",
            FONT_EN, is_warning=True)
    numbered(doc, "Download the latest signed .pbiviz file from https://github.com/microsoft/powerbi-visuals-gantt/releases.", FONT_EN)
    numbered(doc, "In Power BI Desktop: Insert > More visuals > From a file > select the .pbiviz file.", FONT_EN)
    numbered(doc, "The Gantt visual appears in the Visualizations pane.", FONT_EN)

    h2(doc, "4c — Verify the Gantt field bindings", FONT_EN)
    body(doc,
         "The report already has the correct bindings in the .pbix file. If you need to "
         "recreate or verify them, use the table below.",
         FONT_EN)
    make_table(doc,
               ["Visual field well", "Bound column", "Notes"],
               [
                   ["Task (row label)", "TaskLabel", "Displays the task title. Synthesized (estimated) tasks show '(est.)' after the title."],
                   ["Start Date", "Start", "Must be a plain date column — right-click in the field well and uncheck 'Date hierarchy' if needed."],
                   ["Duration", "DurationDays", "Number of days. The visual computes the end date as Start + Duration."],
                   ["% Completion", "PercentCompleteDecimal", "IMPORTANT: this must be the 0–1 decimal column, not the 0–100 integer. Binding the wrong column causes bars to show no fill."],
                   ["Legend", "BucketName (By Bucket page) / PlanTitle (Total page)", "Drives bar color and grouping."],
                   ["Resource", "Assignees", "Optional. Displays assignee GUIDs."],
               ],
               FONT_EN)
    tip_box(doc,
            "Common mistake: if Gantt bars appear with no fill (no progress colour), "
            "check that % Completion is bound to PercentCompleteDecimal (0–1 scale), "
            "not PercentComplete (0–100 scale). In the field well, the column name must "
            "read PercentCompleteDecimal.",
            FONT_EN, is_warning=True)

    # ── Step 5 ──
    h1(doc, "Step 5 — Publish to Power BI Service and Schedule Refresh", FONT_EN)

    h2(doc, "5a — Publish the report", FONT_EN)
    numbered(doc, "In Power BI Desktop: Home > Publish > select your workspace.", FONT_EN)
    numbered(doc, "Sign in as your Microsoft 365 account if prompted.", FONT_EN)
    numbered(doc, "Go to https://app.powerbi.com and find your workspace.", FONT_EN)

    h2(doc, "5b — Set the SharePoint data source credential", FONT_EN)
    numbered(doc, "In the Power BI service, find the dataset (same name as the .pbix file).", FONT_EN)
    numbered(doc, "Click the three-dot menu > Settings > Data source credentials.", FONT_EN)
    numbered(doc, "Click Edit credentials next to the SharePoint source.", FONT_EN)
    numbered(doc, "Select OAuth2 and sign in with your Microsoft 365 account.", FONT_EN)
    tip_box(doc,
            "No on-premises data gateway is needed. Because the SharePoint site is in the "
            "same Microsoft 365 tenant as your Power BI service, the cloud-to-cloud "
            "refresh works without any gateway software.",
            FONT_EN)

    h2(doc, "5c — Schedule the dataset refresh", FONT_EN)
    numbered(doc, "In dataset settings > Scheduled refresh, toggle Scheduled refresh to On.", FONT_EN)
    numbered(doc, "Add two refresh times: 06:00 and 18:00 (Asia/Bangkok time zone).", FONT_EN)
    numbered(doc, "These times are set after the flow's 6-hour cycle so the report always reads fresh data.", FONT_EN)

    h2(doc, "5d — Share the report in your organisation", FONT_EN)
    numbered(doc, "In the workspace: Publish app (or share the individual report).", FONT_EN)
    numbered(doc, "Set the audience to your organisation, a specific Microsoft 365 group, or named users.", FONT_EN)
    tip_box(doc,
            "Licence note: with a Power BI Pro workspace, report viewers also need a Pro "
            "or PPU licence. If the workspace is in Premium capacity, viewers can access "
            "the report without a Pro licence.",
            FONT_EN)

    # ── Verification checklist ──
    h1(doc, "Verification Checklist — Did It Work?", FONT_EN)
    body(doc,
         "After completing all setup steps, use the checklist below to confirm the "
         "end-to-end pipeline is working. Items marked L (Live) require the flow to have "
         "run at least once.",
         FONT_EN)
    make_table(doc,
               ["#", "Check", "How to verify"],
               [
                   ["L1", "Scheduled dataset refresh succeeds without a gateway", "Power BI service > dataset settings > Data source credentials: set SharePoint OAuth2, run a manual refresh, confirm it completes with no gateway error."],
                   ["L2", "Gantt bars show proportional progress fill", "Open the report in a browser. Find a task with 50% complete — the bar should be approximately half filled."],
                   ["L3", "Scheduled refresh advances the 'last refreshed' card", "After the flow runs, wait for the 06:00 or 18:00 refresh. The 'last refreshed' card on the report should show the new timestamp."],
                   ["L4", "By-Bucket page shows correct bucket order", "Buckets appear in the same order as your Planner board. Plans are distinguishable by colour."],
                   ["L5", "Both pages render correctly", "'By Bucket' groups tasks into bucket sections. 'Total' shows one bar per task with no bucket grouping."],
                   ["L6", "Estimated tasks show '(est.)' label", "Tasks that have no real start or due date in Planner show the suffix '(est.)' in their row label on the Gantt."],
                   ["L7", "Estimated bars appear in muted blue-grey", "Bars for estimated tasks appear in a grey-blue colour (#B0BEC5). The 'N estimated bars' card shows the correct count."],
                   ["L8", "Report accessible to colleagues", "Publish and share the report. Confirm a colleague can open the report URL."],
                   ["L9", "Custom visual loads without error", "The Gantt chart renders. If blocked, confirm ADMIN-4 is done."],
               ],
               FONT_EN)

    # ── Troubleshooting ──
    h1(doc, "Troubleshooting", FONT_EN)
    make_table(doc,
               ["Symptom / error", "Likely cause", "Fix"],
               [
                   ["Flow fails with CONFIG_ERROR", "Both planIds and groupId are set, or neither is set.", "Edit Initialize_Config: set exactly one — either a planIds array OR a groupId string, not both."],
                   ["Flow fails with HTTP 403 on group listing", "ADMIN-1 (Group.Read.All consent) has not been granted.", "Ask your IT administrator to grant Group.Read.All consent (ADMIN-1)."],
                   ["Flow fails with HTTP 404 on plan or group", "The Plan ID or Group ID in Initialize_Config is wrong.", "Verify the IDs from the Planner URL or via Graph Explorer (GET /me/planner/plans). Update source.planIds or source.groupId."],
                   ["Flow fails with HTTP 403 on task step", "Your account is not a member of the plan's Entra group, or the Planner connection is signed in with the wrong account.", "Re-sign the Planner connection using the correct member account."],
                   ["Flow fails with 429 (THROTTLED) after 5 retries", "Planner API rate limit hit. The flow retries automatically.", "Wait for the throttle window to clear, then run the flow manually."],
                   ["Power BI refresh fails — credential error", "The OAuth2 token for SharePoint has expired.", "In dataset settings > Data source credentials, sign in again with your Microsoft 365 account."],
                   ["Power BI refresh fails — gateway required", "The SharePoint site is in a different tenant or is an on-premises SharePoint.", "Ensure the site URL is in the same Microsoft 365 tenant as your Power BI service."],
                   ["Gantt bars have no fill / no progress colour", "% Completion is bound to the 0–100 column instead of the 0–1 decimal column.", "In the Gantt visual field well, replace PercentComplete with PercentCompleteDecimal."],
                   ["Buckets are out of order on the chart", "BucketName is not sorted by BucketOrder.", "In Power BI Desktop > Data pane, select PlannerBuckets[BucketName] > Column tools > Sort by column > BucketOrder."],
                   ["Custom visual is blocked", "ADMIN-4 has not been done.", "Ask your Power BI administrator to enable custom visuals in the tenant settings."],
                   ["'N estimated bars' card shows wrong number", "The dataset has not been refreshed since the last flow run.", "Trigger a manual dataset refresh in Power BI service."],
               ],
               FONT_EN)

    save(doc, "setup_connection_guide_EN.docx")


# ═════════════════════════════════════════════════════════════════════════════
# SETUP & CONNECTION GUIDE — THAI
# ═════════════════════════════════════════════════════════════════════════════
def build_setup_th():
    doc = new_doc(FONT_TH, "คู่มือการตั้งค่าและเชื่อมต่อระบบ")
    title_page(doc,
               "Planner Gantt Reporting\nคู่มือการตั้งค่าและเชื่อมต่อระบบ",
               "วิธีเชื่อม Microsoft Planner เข้ากับ Power BI",
               FONT_TH)

    h1(doc, "บทนำ", FONT_TH)
    body(doc,
         "คู่มือนี้อธิบายขั้นตอนทั้งหมดในการเชื่อม Microsoft Planner เข้ากับรายงาน Gantt ใน Power BI "
         "เมื่อตั้งค่าเสร็จ ระบบจะดึงข้อมูลจาก Planner โดยอัตโนมัติตามกำหนดเวลา และแสดงผลเป็นแผนภูมิ Gantt "
         "ที่จัดกลุ่มตาม Bucket พร้อมแสดงความคืบหน้า และมุมมองรวมทุก Plan",
         FONT_TH)
    tip_box(doc,
            "คำแนะนำ: ขั้นตอนส่วนใหญ่ในคู่มือนี้ไม่ต้องใช้สิทธิ์ผู้ดูแลระบบ "
            "ขั้นตอนที่ต้องขอความช่วยเหลือจาก IT จะระบุด้วยกล่องคำเตือน 'แจ้ง IT ของคุณ' "
            "ควรรวบรวมการอนุมัติเหล่านี้ก่อนเริ่มตั้งค่า เพื่อไม่ให้ติดขัดระหว่างกระบวนการ",
            FONT_TH)

    h1(doc, "ภาพรวมการไหลของข้อมูล", FONT_TH)
    body(doc,
         "ระบบมี 4 ขั้นตอนหลัก ซึ่งส่งต่อข้อมูลให้กันโดยอัตโนมัติตามกำหนดเวลา "
         "ไม่ต้องนำออกหรือคัดลอกข้อมูลด้วยมือหลังจากตั้งค่าครั้งแรกแล้ว",
         FONT_TH)
    make_table(doc,
               ["ขั้นตอน", "ส่วนประกอบ", "สิ่งที่เกิดขึ้น"],
               [
                   ["1", "Microsoft Planner", "ระบบอ่านข้อมูล Tasks, Buckets และ Plans โดยใช้บัญชี Microsoft 365 ของคุณ ไม่ต้องใช้แอปหรือบัญชีผู้ดูแลระบบพิเศษ"],
                   ["2", "Power Automate Flow\n(รันทุก 6 ชั่วโมง)", "Flow อัตโนมัติล็อกอินในนามคุณ แล้วคัดลอกข้อมูล Planner ไปยัง SharePoint Lists ทำงานตามกำหนดเวลาโดยอัตโนมัติ ไม่ต้องเปิดคอมพิวเตอร์ทิ้งไว้"],
                   ["3", "SharePoint Online Lists\n(PlannerTasks / PlannerBuckets /\nPlannerPlans / PlannerRunLog)", "4 Lists ใน SharePoint ทำหน้าที่เป็นคลังข้อมูลกลาง Power BI ดึงข้อมูลจากที่นี่ ไม่ต้องติดตั้ง Data Gateway เพราะเป็นบริการคลาวด์ของ Microsoft 365"],
                   ["4", "Power BI Report\n(เผยแพร่ภายในองค์กร)", "Power BI ดึงข้อมูลจาก SharePoint Lists วันละ 2 ครั้ง และแสดงผลเป็นแผนภูมิ Gantt รายงานที่เผยแพร่แล้วสามารถแชร์ให้เพื่อนร่วมงานภายในองค์กรได้"],
               ],
               FONT_TH)

    h1(doc, "รายการสิ่งที่ต้องเตรียมก่อนเริ่มต้น", FONT_TH)
    body(doc, "ตรวจสอบรายการด้านล่างนี้ก่อนเริ่มขั้นตอนการตั้งค่า", FONT_TH)
    make_table(doc,
               ["#", "สิ่งที่ต้องการ", "รายละเอียด"],
               [
                   ["1", "ใบอนุญาต Microsoft 365", "Power BI Pro หรือ Premium Per User (PPU) สำหรับผู้ใช้ที่ต้องการดูรายงาน จำเป็นต้องมีใบอนุญาต Pro/PPU เช่นกัน เว้นแต่ workspace จะอยู่ใน Premium capacity"],
                   ["2", "สมาชิกกลุ่ม Planner", "คุณต้องเป็นสมาชิกของกลุ่ม Microsoft Entra ที่เป็นเจ้าของ Plan ที่ต้องการรายงาน"],
                   ["3", "SharePoint Site", "ต้องการ SharePoint Online site สำหรับสร้าง 4 Lists และต้องมีสิทธิ์ Contribute (แก้ไข) ถ้าสร้าง Site เองไม่ได้ ให้แจ้ง IT (ดู ADMIN-3)"],
                   ["4", "Power BI Desktop", "ดาวน์โหลดเวอร์ชันล่าสุดได้ฟรีจาก microsoft.com/en-us/power-bi/desktop"],
                   ["5", "การเชื่อมต่ออินเทอร์เน็ต", "ทุกส่วนประกอบเป็นบริการคลาวด์ ไม่ต้องใช้ VPN หรือเซิร์ฟเวอร์ภายในองค์กร"],
               ],
               FONT_TH)
    tip_box(doc,
            "หมายเหตุ: ไม่ต้องลงทะเบียนแอปใน Entra, ไม่ต้อง Client Secret และไม่ต้องติดตั้ง "
            "On-premises Data Gateway สำหรับระบบนี้ การยืนยันตัวตนทั้งหมดใช้บัญชี Microsoft 365 ของคุณ",
            FONT_TH)

    h1(doc, "รายการที่ต้องแจ้ง IT — ขอการอนุมัติล่วงหน้า", FONT_TH)
    body(doc,
         "การตั้งค่าบางอย่างต้องให้ผู้ดูแลระบบ Microsoft 365 หรือ Power Platform ดำเนินการ "
         "ตรวจสอบตารางด้านล่างและขอการอนุมัติล่วงหน้าก่อนเริ่มขั้นตอนการตั้งค่า",
         FONT_TH)
    make_table(doc,
               ["รหัส", "สิ่งที่ IT ต้องดำเนินการ", "เมื่อไหร่ที่จำเป็น"],
               [
                   ["ADMIN-1", "ใน Azure portal: ให้ consent Group.Read.All สำหรับ Power Platform Planner connector", "เฉพาะเมื่อต้องการดึง Plans ทั้งหมดจาก Microsoft 365 Group โดยอัตโนมัติ ไม่จำเป็นถ้าระบุ Plan IDs เฉพาะเจาะจง"],
                   ["ADMIN-2", "ใน Power Platform admin centre: เพิ่ม Microsoft Planner, SharePoint และ 'HTTP with Microsoft Entra ID (preauthorized)' ลงใน Business data group ใน DLP policy", "เฉพาะเมื่อองค์กรมี DLP policy ที่บล็อก connector เหล่านี้"],
                   ["ADMIN-3", "สร้าง SharePoint site และให้สิทธิ์ Contribute แก่คุณ", "เฉพาะเมื่อองค์กรจำกัดการสร้าง SharePoint site"],
                   ["ADMIN-4", "ใน Power BI admin portal: เปิดใช้ 'Allow visuals created using the Power BI SDK' ใน Tenant settings > Custom visuals", "จำเป็น เนื่องจากแผนภูมิ Gantt เป็น custom visual แบบ open-source"],
               ],
               FONT_TH)
    tip_box(doc,
            "แจ้ง IT ของคุณ: ส่งตารางด้านบนให้ทีม IT ก่อนเริ่มขั้นตอนที่ 1 โดยเฉพาะ ADMIN-4 "
            "ต้องดำเนินการก่อนจึงจะสามารถโหลด Gantt chart ลงในรายงานได้",
            FONT_TH, is_warning=True)

    h1(doc, "ขั้นตอนที่ 1 — สร้าง SharePoint Lists", FONT_TH)
    body(doc,
         "ต้องสร้าง 4 Lists ใน SharePoint site ก่อนที่ Flow จะเขียนข้อมูลได้ "
         "เลือกวิธีใดวิธีหนึ่งด้านล่าง",
         FONT_TH)

    h2(doc, "ตัวเลือก A — ใช้สคริปต์ PnP PowerShell (แนะนำ)", FONT_TH)
    tip_box(doc,
            "แจ้ง IT ของคุณ: PnP PowerShell ต้องรันคำสั่งบน Windows ที่เชื่อมต่ออินเทอร์เน็ต "
            "หากเครื่องของคุณไม่อนุญาตให้รัน PowerShell scripts ให้แจ้ง IT ดำเนินการแทน",
            FONT_TH, is_warning=True)
    numbered(doc, "เปิด PowerShell ในฐานะ Administrator แล้วติดตั้ง PnP.PowerShell: Install-Module -Name PnP.PowerShell -RequiredVersion 2.* -Force -AllowClobber", FONT_TH)
    numbered(doc, "รันสคริปต์จาก project folder: .\\sharepoint\\provision-PnP.ps1", FONT_TH)
    numbered(doc, "หากต้องการใช้ URL อื่น: .\\sharepoint\\provision-PnP.ps1 -SiteUrl \"https://<tenant>.sharepoint.com/sites/YourSite\"", FONT_TH)
    body(doc, "สคริปต์นี้ปลอดภัยที่จะรันซ้ำ จะสร้าง List และคอลัมน์เฉพาะที่ยังไม่มีเท่านั้น", FONT_TH)

    h2(doc, "ตัวเลือก B — สร้างด้วยตนเองผ่านหน้าเว็บ (ไม่ต้องใช้ PowerShell)", FONT_TH)
    body(doc,
         "สำหรับแต่ละ List ด้านล่าง ไปที่ SharePoint site ของคุณ > คลิกไอคอนเฟือง (Settings) > "
         "Add an app > Custom list > ตั้งชื่อ List > คลิก Create จากนั้นเปิด List และเพิ่มคอลัมน์ด้วย 'Add column'",
         FONT_TH)
    make_table(doc,
               ["ชื่อ List", "คอลัมน์ที่ต้องสร้าง (ชื่อ : ชนิด)"],
               [
                   ["PlannerTasks", "TaskId : Single line | PlanId : Single line | BucketId : Single line | Title : Single line | StartDateTimeRaw : Single line | DueDateTimeRaw : Single line | CreatedDateTimeRaw : Single line | PercentComplete : Number (integer) | Priority : Number (integer) | Assignees : Multiple lines | AssigneeCount : Number (integer)"],
                   ["PlannerBuckets", "BucketId : Single line | PlanId : Single line | BucketName : Single line | BucketOrder : Number (integer)"],
                   ["PlannerPlans", "PlanId : Single line | PlanTitle : Single line | PlanOrder : Number (integer)"],
                   ["PlannerRunLog", "RunId : Single line | GeneratedAt : Date and Time | TaskCount : Number (integer) | SynthesizedCount : Number (integer) | ExcludedCount : Number (integer) | PlanCount : Number (integer)"],
               ],
               FONT_TH)

    h1(doc, "ขั้นตอนที่ 2 — สร้าง Connection ทั้งสามใน Power Automate", FONT_TH)
    body(doc,
         "ไปที่ https://make.powerautomate.com แล้วล็อกอินด้วยบัญชี Microsoft 365 ของคุณ "
         "ไปที่ Data > Connections > New connection แล้วสร้าง Connection ทั้งสามรายการด้านล่าง "
         "โดยใช้บัญชีเดียวกันตลอด",
         FONT_TH)
    make_table(doc,
               ["#", "ประเภท Connection", "วัตถุประสงค์", "ล็อกอินด้วยบัญชีใด"],
               [
                   ["1", "Microsoft Planner\n(standard connector)", "อ่าน Plans, Buckets และ Tasks จาก Planner", "บัญชี Microsoft 365 ของคุณ (สมาชิก Plan)"],
                   ["2", "SharePoint\n(standard connector)", "เขียนข้อมูล Tasks ลงใน 4 Lists", "บัญชีเดียวกับข้อ 1"],
                   ["3", "HTTP with Microsoft Entra ID (preauthorized)\n(ค้นหา 'HTTP' ใน connector list)", "เรียก Microsoft Graph API เพื่อดึงลำดับการแสดง Bucket ที่ถูกต้อง Base resource URL: https://graph.microsoft.com", "บัญชีเดียวกับข้อ 1 ไม่ต้องลงทะเบียนแอปเพิ่มเติม"],
               ],
               FONT_TH)
    tip_box(doc,
            "ทำไมต้องมี 3 Connection? Connection 1 อ่านข้อมูล Task, Connection 2 เขียนข้อมูลลง SharePoint, "
            "Connection 3 ดึงลำดับ Bucket ที่ถูกต้องจาก Microsoft Graph เพื่อให้แผนภูมิแสดง Bucket ในลำดับเดียวกับ "
            "กระดาน Planner ของคุณ ทุก Connection ใช้บัญชีของคุณ ไม่ต้องลงทะเบียนแอป",
            FONT_TH)

    h1(doc, "ขั้นตอนที่ 3 — นำเข้าและกำหนดค่า Power Automate Flow", FONT_TH)

    h2(doc, "3ก — นำเข้า Flow package", FONT_TH)
    numbered(doc, "ไปที่ https://make.powerautomate.com > My flows > Import > Import Package (Legacy)", FONT_TH)
    numbered(doc, "อัปโหลดไฟล์ flow/Refresh-PlannerToSharePoint.json จาก project folder", FONT_TH)
    numbered(doc, "ในหน้า import ให้เชื่อม: 'planner' → Connection 1, 'sharepointonline' → Connection 2, 'http_entra' → Connection 3", FONT_TH)
    numbered(doc, "คลิก Import", FONT_TH)

    h2(doc, "3ข — กำหนด Plan IDs หรือ Group ID", FONT_TH)
    body(doc,
         "หลังจาก import แล้ว เปิด Flow แล้วหา action ชื่อ Initialize_Config "
         "(ขั้นตอนแรกหลัง RunTimestamp) แก้ไข JSON object ในส่วน source ให้ชี้ไปยังข้อมูล Planner ของคุณ",
         FONT_TH)
    make_table(doc,
               ["ตัวเลือกแหล่งข้อมูล", "เมื่อไหร่ใช้", "วิธีตั้งค่า"],
               [
                   ["Plan IDs เฉพาะเจาะจง\n(แนะนำสำหรับผู้ใช้ทั่วไป)", "คุณทราบ Plan ที่ต้องการรายงานอยู่แล้ว", "ใส่ planIds เป็น array ของ ID string เช่น [\"<your-plan-id>\"] แล้วตั้ง groupId เป็น \"\""],
                   ["Group ID\n(ดึง Plans ทั้งหมดใน Group)", "ต้องการรวม Plans ทุกอันใน Microsoft 365 Group ต้องมี ADMIN-1", "ใส่ groupId ด้วย object ID ของ Group เช่น \"<your-group-id>\" แล้วตั้ง planIds เป็น []"],
               ],
               FONT_TH)
    tip_box(doc,
            "หา Plan ID ได้อย่างไร: เปิด Plan ใน Planner บน Browser URL จะมี Plan ID อยู่หลัง /plans/ "
            "เช่น URL: plannerURL/plans/xqQg5FS2LkCp-example-ID/tasks — Plan ID คือ xqQg5FS2LkCp-example-ID",
            FONT_TH)

    h2(doc, "3ค — ทดสอบ Flow ด้วยตนเอง", FONT_TH)
    numbered(doc, "คลิก Test > Manually > Test ใน Flow editor", FONT_TH)
    numbered(doc, "ตรวจสอบ Run history แต่ละขั้นตอนควรแสดงเครื่องหมายถูกสีเขียว", FONT_TH)
    numbered(doc, "เปิด List PlannerTasks ใน SharePoint และยืนยันว่าแถว Task ปรากฏขึ้น", FONT_TH)

    h2(doc, "3ง — กำหนดตารางเวลาการทำงาน", FONT_TH)
    body(doc,
         "ค่าเริ่มต้น Flow รันทุก 6 ชั่วโมง (เขตเวลา Asia/Bangkok) หากต้องการเปลี่ยน "
         "ให้เปิด Recurrence trigger ที่ด้านบนของ Flow แล้วปรับค่า Interval และ Frequency",
         FONT_TH)

    h1(doc, "ขั้นตอนที่ 4 — สร้างรายงาน Power BI", FONT_TH)

    h2(doc, "4ก — เปิดไฟล์รายงาน", FONT_TH)
    numbered(doc, "เปิด Power BI Desktop", FONT_TH)
    numbered(doc, "เปิดไฟล์ powerbi/PlannerGantt.pbix จาก project folder", FONT_TH)
    numbered(doc, "ไปที่ Transform data > Data source settings แล้วอัปเดต SharePoint URL ให้ตรงกับ site ของคุณ", FONT_TH)
    numbered(doc, "ล็อกอินด้วยบัญชี Microsoft 365 เมื่อระบบขอ", FONT_TH)

    h2(doc, "4ข — โหลด Gantt custom visual", FONT_TH)
    tip_box(doc,
            "แจ้ง IT ของคุณ: แผนภูมิ Gantt เป็น custom visual แบบ open-source (microsoft/powerbi-visuals-gantt) "
            "ผู้ดูแลระบบ Power BI ต้องเปิดใช้งาน custom visuals ใน tenant settings (ADMIN-4) ก่อน "
            "หากยังไม่ได้ดำเนินการ ให้ติดต่อ IT",
            FONT_TH, is_warning=True)
    numbered(doc, "ดาวน์โหลดไฟล์ .pbiviz ล่าสุดจาก https://github.com/microsoft/powerbi-visuals-gantt/releases", FONT_TH)
    numbered(doc, "ใน Power BI Desktop: Insert > More visuals > From a file > เลือกไฟล์ .pbiviz", FONT_TH)
    numbered(doc, "Gantt visual จะปรากฏใน Visualizations pane", FONT_TH)

    h2(doc, "4ค — ตรวจสอบการผูกข้อมูลกับ Gantt visual", FONT_TH)
    make_table(doc,
               ["ช่องข้อมูล (Field well)", "คอลัมน์ที่ผูก", "หมายเหตุ"],
               [
                   ["Task (ป้ายชื่อแถว)", "TaskLabel", "แสดงชื่อ Task Tasks ที่ประมาณการ (สังเคราะห์) จะมี '(est.)' ต่อท้าย"],
                   ["Start Date", "Start", "ต้องเป็นคอลัมน์วันที่ธรรมดา — คลิกขวาใน field well แล้วยกเลิก 'Date hierarchy'"],
                   ["Duration", "DurationDays", "จำนวนวัน Visual คำนวณวันสิ้นสุด = Start + Duration เอง"],
                   ["% Completion", "PercentCompleteDecimal", "สำคัญ: ต้องใช้คอลัมน์ทศนิยม 0–1 ไม่ใช่ 0–100 ถ้าผูกผิดคอลัมน์ แถบความคืบหน้าจะไม่แสดง"],
                   ["Legend", "BucketName (หน้า By Bucket) / PlanTitle (หน้า Total)", "กำหนดสีและการจัดกลุ่ม"],
                   ["Resource", "Assignees", "ไม่บังคับ แสดง GUID ของผู้รับผิดชอบ"],
               ],
               FONT_TH)
    tip_box(doc,
            "ข้อผิดพลาดที่พบบ่อย: ถ้าแถบ Gantt ไม่มีสีแสดงความคืบหน้า ให้ตรวจสอบว่า % Completion ผูกกับ "
            "PercentCompleteDecimal (สเกล 0–1) ไม่ใช่ PercentComplete (สเกล 0–100)",
            FONT_TH, is_warning=True)

    h1(doc, "ขั้นตอนที่ 5 — เผยแพร่รายงานและกำหนดการรีเฟรช", FONT_TH)

    h2(doc, "5ก — เผยแพร่รายงาน", FONT_TH)
    numbered(doc, "ใน Power BI Desktop: Home > Publish > เลือก workspace ของคุณ", FONT_TH)
    numbered(doc, "ล็อกอินด้วยบัญชี Microsoft 365 หากระบบขอ", FONT_TH)
    numbered(doc, "ไปที่ https://app.powerbi.com แล้วค้นหา workspace ของคุณ", FONT_TH)

    h2(doc, "5ข — ตั้งค่า credential ของ SharePoint", FONT_TH)
    numbered(doc, "ใน Power BI service ค้นหา dataset (ชื่อเดียวกับไฟล์ .pbix)", FONT_TH)
    numbered(doc, "คลิก 3 จุด > Settings > Data source credentials", FONT_TH)
    numbered(doc, "คลิก Edit credentials ข้าง SharePoint source", FONT_TH)
    numbered(doc, "เลือก OAuth2 แล้วล็อกอินด้วยบัญชี Microsoft 365", FONT_TH)
    tip_box(doc,
            "ไม่ต้องติดตั้ง On-premises Data Gateway เนื่องจาก SharePoint site อยู่ใน "
            "Microsoft 365 tenant เดียวกับ Power BI service การรีเฟรชแบบ cloud-to-cloud จึงทำงานได้โดยไม่ต้องใช้ Gateway",
            FONT_TH)

    h2(doc, "5ค — กำหนดตารางเวลาการรีเฟรช dataset", FONT_TH)
    numbered(doc, "ใน dataset settings > Scheduled refresh เปิดใช้งาน Scheduled refresh", FONT_TH)
    numbered(doc, "เพิ่มเวลารีเฟรช 2 รอบ: 06:00 และ 18:00 (เขตเวลา Asia/Bangkok)", FONT_TH)
    numbered(doc, "เวลาเหล่านี้กำหนดให้ทำงานหลังจากที่ Flow รันเสร็จ เพื่อให้รายงานได้รับข้อมูลล่าสุดเสมอ", FONT_TH)

    h2(doc, "5ง — แชร์รายงานภายในองค์กร", FONT_TH)
    numbered(doc, "ใน workspace: คลิก Publish app (หรือแชร์รายงานเดี่ยว)", FONT_TH)
    numbered(doc, "กำหนดผู้รับเป็นองค์กรทั้งหมด กลุ่ม Microsoft 365 เฉพาะ หรือผู้ใช้รายบุคคล", FONT_TH)
    tip_box(doc,
            "หมายเหตุด้านใบอนุญาต: ใน Power BI Pro workspace ผู้ดูรายงานต้องมีใบอนุญาต Pro หรือ PPU ด้วย "
            "หาก workspace อยู่ใน Premium capacity ผู้ดูสามารถเข้าถึงโดยไม่ต้องมีใบอนุญาต Pro",
            FONT_TH)

    h1(doc, "รายการตรวจสอบ — ใช้งานได้แล้วหรือยัง?", FONT_TH)
    make_table(doc,
               ["#", "สิ่งที่ตรวจสอบ", "วิธีตรวจสอบ"],
               [
                   ["L1", "การรีเฟรช dataset สำเร็จโดยไม่ต้องใช้ Gateway", "Power BI service > dataset settings > Data source credentials: ตั้ง SharePoint OAuth2 แล้วรัน manual refresh ยืนยันว่าสำเร็จโดยไม่มี gateway error"],
                   ["L2", "แถบ Gantt แสดงความคืบหน้าถูกต้อง", "เปิดรายงานในเบราว์เซอร์ หา Task ที่ทำเสร็จ 50% แถบควรเต็มครึ่งหนึ่ง"],
                   ["L3", "การรีเฟรชตามกำหนดอัปเดตการ์ด 'รีเฟรชล่าสุด'", "หลัง Flow รัน รอถึงเวลา 06:00 หรือ 18:00 การ์ด 'รีเฟรชล่าสุด' ควรแสดงเวลาใหม่"],
                   ["L4", "หน้า By-Bucket แสดงลำดับ Bucket ถูกต้อง", "Bucket ปรากฏในลำดับเดียวกับกระดาน Planner และแต่ละ Plan มีสีต่างกัน"],
                   ["L5", "ทั้งสองหน้าแสดงผลถูกต้อง", "หน้า 'By Bucket' จัดกลุ่ม Tasks ตาม Bucket หน้า 'Total' แสดงแถบ 1 อันต่อ Task โดยไม่จัดกลุ่ม"],
                   ["L6", "Tasks ที่ประมาณการแสดง '(est.)'", "Tasks ที่ไม่มีวันเริ่มหรือวันสิ้นสุดจริงใน Planner จะมี '(est.)' ต่อท้ายชื่อในแผนภูมิ"],
                   ["L7", "แถบที่ประมาณการแสดงสีฟ้าเทา", "แถบของ Tasks ที่ประมาณการแสดงสี #B0BEC5 และการ์ด 'N estimated bars' แสดงจำนวนถูกต้อง"],
                   ["L8", "รายงานเข้าถึงได้สำหรับเพื่อนร่วมงาน", "เผยแพร่และแชร์รายงาน ยืนยันว่าเพื่อนร่วมงานสามารถเปิด URL รายงานได้"],
                   ["L9", "Custom visual โหลดได้โดยไม่มีข้อผิดพลาด", "แผนภูมิ Gantt แสดงผล ถ้ายังโหลดไม่ได้ให้ยืนยันว่า ADMIN-4 เสร็จสมบูรณ์"],
               ],
               FONT_TH)

    h1(doc, "การแก้ไขปัญหา", FONT_TH)
    make_table(doc,
               ["อาการ / ข้อผิดพลาด", "สาเหตุที่น่าจะเป็น", "วิธีแก้ไข"],
               [
                   ["Flow ล้มเหลวด้วย CONFIG_ERROR", "ตั้ง planIds และ groupId พร้อมกัน หรือไม่ได้ตั้งอะไรเลย", "แก้ไข Initialize_Config: ตั้งค่าหนึ่งอย่างเท่านั้น — planIds array หรือ groupId string ห้ามตั้งทั้งคู่พร้อมกัน"],
                   ["Flow ล้มเหลวด้วย HTTP 403 ตอนดึงรายชื่อ Group", "ยังไม่ได้ขอ ADMIN-1 (consent Group.Read.All)", "แจ้ง IT ให้ grant consent Group.Read.All (ADMIN-1)"],
                   ["Flow ล้มเหลวด้วย HTTP 404", "Plan ID หรือ Group ID ใน Initialize_Config ผิด", "ตรวจสอบ ID จาก URL ของ Planner หรือ Graph Explorer แล้วอัปเดต source.planIds หรือ source.groupId"],
                   ["Flow ล้มเหลวด้วย HTTP 403 ตอนดึง Task", "บัญชีของคุณไม่ได้เป็นสมาชิก Group หรือ Planner connection ล็อกอินด้วยบัญชีผิด", "ล็อกอิน Planner connection ใหม่ด้วยบัญชีสมาชิก Plan ที่ถูกต้อง"],
                   ["Flow ล้มเหลวด้วย 429 (THROTTLED) หลังลองซ้ำ 5 ครั้ง", "โดน rate limit ของ Planner API (Flow ลองซ้ำอัตโนมัติแล้ว)", "รอให้ throttle window ผ่านไป แล้วรัน Flow ด้วยตนเองอีกครั้ง"],
                   ["Power BI refresh ล้มเหลว — ข้อผิดพลาด credential", "OAuth2 token ของ SharePoint หมดอายุ", "ใน dataset settings > Data source credentials ล็อกอินใหม่ด้วยบัญชี Microsoft 365"],
                   ["Power BI refresh ล้มเหลว — ต้องใช้ gateway", "SharePoint site อยู่คนละ tenant หรือเป็น On-premises SharePoint", "ตรวจสอบให้แน่ใจว่า URL ของ site อยู่ใน Microsoft 365 tenant เดียวกับ Power BI service"],
                   ["แถบ Gantt ไม่มีสีแสดงความคืบหน้า", "% Completion ผูกกับคอลัมน์ 0–100 แทนที่จะเป็น 0–1", "ใน field well ของ Gantt visual แทนที่ PercentComplete ด้วย PercentCompleteDecimal"],
                   ["Bucket เรียงลำดับผิดในแผนภูมิ", "BucketName ไม่ได้ Sort by BucketOrder", "ใน Power BI Desktop > Data pane เลือก PlannerBuckets[BucketName] > Column tools > Sort by column > BucketOrder"],
                   ["Custom visual ถูกบล็อก", "ยังไม่ได้ดำเนินการ ADMIN-4", "แจ้ง IT ให้เปิดใช้งาน custom visuals ใน Power BI tenant settings"],
                   ["การ์ด 'N estimated bars' แสดงตัวเลขผิด", "Dataset ยังไม่ได้รีเฟรชหลัง Flow รันล่าสุด", "รัน manual refresh ใน Power BI service"],
               ],
               FONT_TH)

    save(doc, "setup_connection_guide_TH.docx")


# ═════════════════════════════════════════════════════════════════════════════
# USER MANUAL — ENGLISH
# ═════════════════════════════════════════════════════════════════════════════
def build_manual_en():
    doc = new_doc(FONT_EN, "User Manual")
    title_page(doc,
               "Planner Gantt Reporting\nUser Manual",
               "How to Read and Use the Gantt Report",
               FONT_EN)

    h1(doc, "Introduction", FONT_EN)
    body(doc,
         "The Planner Gantt report gives you a visual timeline of every task across your "
         "Microsoft Planner plans. Each task appears as a horizontal bar showing when it "
         "starts, when it ends, and how much is done. The report refreshes automatically "
         "twice a day so you always see up-to-date information without any manual action.",
         FONT_EN)
    tip_box(doc,
            "No Planner knowledge required to read the report — just open the link "
            "your colleague shared and start exploring. The report is read-only; "
            "nothing you click will change your Planner tasks.",
            FONT_EN)

    h1(doc, "Opening the Report", FONT_EN)
    body(doc,
         "The report is published to the Power BI service (Microsoft's online reporting "
         "platform, part of Microsoft 365). You do not need to install any software "
         "to view it.",
         FONT_EN)
    numbered(doc, "Open a web browser (Edge, Chrome, or Firefox work best).", FONT_EN)
    numbered(doc, "Go to https://app.powerbi.com and sign in with your Microsoft 365 account.", FONT_EN)
    numbered(doc, "In the left navigation, click Apps (or Workspaces, depending on how the report was shared).", FONT_EN)
    numbered(doc, "Find 'Planner Gantt Reporting' and click to open it.", FONT_EN)
    tip_box(doc,
            "If you see a 'You need a Pro licence' message, ask your administrator to "
            "assign you a Power BI Pro or Premium Per User (PPU) licence, or ask the "
            "report owner whether the workspace is in Premium capacity (which removes "
            "the licence requirement for viewers).",
            FONT_EN, is_warning=True)

    h1(doc, "The Two Report Pages", FONT_EN)
    body(doc,
         "The report has two pages accessible from the tabs at the bottom of the screen.",
         FONT_EN)
    make_table(doc,
               ["Page", "What it shows", "Best used for"],
               [
                   ["By Bucket", "All tasks grouped by plan, then by bucket (the columns on your Planner board). Each bar shows one task, coloured by bucket.", "Seeing the timeline for a specific area of work. Use the Plan slicer on the left to focus on one plan at a time."],
                   ["Total", "Every task displayed once, with no bucket grouping, coloured by plan. This is the grand total view across all plans.", "Getting an overview of everything in flight across all plans at once."],
               ],
               FONT_EN)

    h1(doc, "Reading a Gantt Bar", FONT_EN)
    body(doc,
         "Each horizontal bar on the chart represents one Planner task.",
         FONT_EN)
    make_table(doc,
               ["What you see", "What it means"],
               [
                   ["Bar left edge", "The task's start date (in Asia/Bangkok time zone)."],
                   ["Bar right edge", "The task's due date. The bar width = number of days from start to due."],
                   ["Filled (darker) portion of the bar", "The portion of the bar that is filled in shows % complete. A half-filled bar means 50% done."],
                   ["Bar colour", "On the By Bucket page: colour identifies the bucket. On the Total page: colour identifies the plan."],
                   ["Row label (task name)", "The task title from Planner. Estimated tasks have '(est.)' at the end — see below."],
               ],
               FONT_EN)

    h1(doc, "Estimated Bars — Tasks Without Real Dates", FONT_EN)
    body(doc,
         "Not every Planner task has a start date or due date set. The report still "
         "shows these tasks so nothing is hidden from the timeline. When a task has no "
         "real date in Planner, the system estimates a date using when the task was "
         "created, plus a default duration of 7 days.",
         FONT_EN)
    tip_box(doc,
            "Important: Estimated dates are NOT real Planner dates. They are placeholders "
            "so the task appears on the timeline. If you see a task with '(est.)' and "
            "the bar looks wrong, it means someone has not set a start or due date in "
            "Planner for that task.",
            FONT_EN, is_warning=True)
    make_table(doc,
               ["Visual clue", "Meaning"],
               [
                   ["'(est.)' at the end of the task name", "At least one date (start or due) is missing from Planner. The date shown is an estimate, not real."],
                   ["Bar appears in muted blue-grey (#B0BEC5)", "Same meaning — the bar colour indicates the date is synthesized."],
                   ["'N estimated bars' card at the top of the page", "Tells you how many tasks in total have at least one estimated date in the current data."],
               ],
               FONT_EN)

    h1(doc, "The Header Cards", FONT_EN)
    body(doc,
         "At the top of each page you will see two information cards.",
         FONT_EN)
    make_table(doc,
               ["Card", "What it shows"],
               [
                   ["N estimated bars", "The number of tasks whose start or due date was estimated (not real). Comes from the most recent flow run."],
                   ["Last refreshed", "The date and time when the Power Automate flow last copied data from Planner into the report. The report is NOT live to the second — it updates on a schedule (typically 06:00 and 18:00, Asia/Bangkok time). If you added a task to Planner just now, it may not appear until the next scheduled refresh."],
               ],
               FONT_EN)

    h1(doc, "Using the Slicers (Filters)", FONT_EN)
    body(doc,
         "Two slicers on the left side of each page let you focus on a subset of tasks.",
         FONT_EN)
    make_table(doc,
               ["Slicer", "What it does", "Example"],
               [
                   ["PlanTitle\n(Plan filter)", "Shows only tasks from the selected plan. Click a plan name to focus on it; click again to deselect. Ctrl-click to select multiple plans.", "Click 'Q2 Launch' to see only Q2 Launch tasks."],
                   ["DateStatus\n(Date status filter)", "Filters tasks by whether their dates are real or estimated.\n- complete = both start and due dates are real\n- start-only = only start date is real\n- due-only = only due date is real\n- synthesized = both dates are estimated", "Click 'synthesized' to see only tasks with no real dates — useful to remind your team to add dates."],
               ],
               FONT_EN)
    tip_box(doc,
            "To reset all slicers to show everything, click the eraser icon that appears "
            "when you hover over each slicer, or use the Reset to default button in the "
            "report toolbar.",
            FONT_EN)

    h1(doc, "Example Scenarios", FONT_EN)

    h2(doc, "Scenario 1 — Find tasks in a specific bucket that look overdue", FONT_EN)
    body(doc,
         "You want to check whether any tasks in the 'In Progress' bucket have a due date "
         "that has already passed.",
         FONT_EN)
    numbered(doc, "Go to the 'By Bucket' page.", FONT_EN)
    numbered(doc, "Look at the Gantt for the 'In Progress' bucket section.", FONT_EN)
    numbered(doc, "Any bar whose right edge is to the left of today's vertical line (if shown) or shorter than expected may be overdue.", FONT_EN)
    numbered(doc, "Use the PlanTitle slicer to narrow to one plan if you have many.", FONT_EN)
    tip_box(doc,
            "The report does not draw a 'today' marker automatically. To add one, "
            "ask the report owner to add a reference line in Power BI Desktop.",
            FONT_EN)

    h2(doc, "Scenario 2 — View all tasks for one plan only", FONT_EN)
    numbered(doc, "On either page, click the name of your plan in the PlanTitle slicer.", FONT_EN)
    numbered(doc, "The chart immediately filters to show only that plan's tasks.", FONT_EN)
    numbered(doc, "Switch to the 'Total' page to see all those tasks in one flat list without bucket grouping.", FONT_EN)

    h2(doc, "Scenario 3 — Count tasks with no real dates", FONT_EN)
    numbered(doc, "Look at the 'N estimated bars' card at the top of the page.", FONT_EN)
    numbered(doc, "To see which tasks they are, click 'synthesized' in the DateStatus slicer.", FONT_EN)
    numbered(doc, "The chart now shows only tasks with estimated dates. Share the list with your team and ask them to add real dates in Planner.", FONT_EN)
    tip_box(doc,
            "Thai example — Finding tasks with no real dates / ตัวอย่างภาษาไทย:\n"
            "คุณเห็นว่า 'N estimated bars' = 5 คลิก 'synthesized' ใน DateStatus slicer "
            "เพื่อดูว่ามี Task ใดบ้างที่ยังไม่มีวันที่จริง แล้วส่งรายชื่อให้ทีมเพื่อเพิ่มวันที่ใน Planner",
            FONT_EN)

    h2(doc, "Scenario 4 — Check overall progress across all plans", FONT_EN)
    numbered(doc, "Go to the 'Total' page.", FONT_EN)
    numbered(doc, "Every task from all plans appears once. The fill in each bar shows how much is done.", FONT_EN)
    numbered(doc, "Tasks are coloured by plan, so you can see at a glance which plan is ahead or behind.", FONT_EN)

    h1(doc, "Frequently Asked Questions", FONT_EN)
    make_table(doc,
               ["Question", "Answer"],
               [
                   ["Why is a task bar grey / blue-grey?", "The bar colour #B0BEC5 (a muted grey-blue) means the task has no real start or due date in Planner. The system estimated the dates. Ask the task owner to add real dates in Planner — they will update at the next refresh."],
                   ["Why did my new Planner task not appear yet?", "The report refreshes on a schedule (06:00 and 18:00 Asia/Bangkok time). Tasks added between refresh cycles will not appear until the next scheduled refresh runs. The 'last refreshed' card tells you when the data is from."],
                   ["Why does a task have a bar if it had no due date?", "The system automatically estimates a bar using the task's creation date plus a 7-day default duration. This ensures every task is visible on the timeline. The bar is marked with '(est.)' and shown in grey."],
                   ["The bar fills look wrong — a task I know is 100% done still shows as empty.", "Check that the task was saved in Planner with percentComplete = 100. Changes in Planner only appear in the report after the next flow run and dataset refresh. Also confirm the report's % Completion field is bound to PercentCompleteDecimal (0–1), not PercentComplete (0–100) — this is a setup issue, not a user issue."],
                   ["I cannot see a plan I know exists in Planner.", "The report only shows plans that were configured in the Power Automate flow. If your plan is missing, ask the report owner to add its Plan ID to the flow configuration."],
                   ["Why are buckets in a different order than my Planner board?", "In some rare cases the Sort-by-column setting may have been missed during setup. Ask the report owner to check that BucketName is sorted by BucketOrder in Power BI Desktop."],
               ],
               FONT_EN)

    save(doc, "user_manual_EN.docx")


# ═════════════════════════════════════════════════════════════════════════════
# USER MANUAL — THAI
# ═════════════════════════════════════════════════════════════════════════════
def build_manual_th():
    doc = new_doc(FONT_TH, "คู่มือผู้ใช้งาน")
    title_page(doc,
               "Planner Gantt Reporting\nคู่มือผู้ใช้งาน",
               "วิธีอ่านและใช้งานรายงาน Gantt",
               FONT_TH)

    h1(doc, "บทนำ", FONT_TH)
    body(doc,
         "รายงาน Planner Gantt แสดงไทม์ไลน์ของทุก Task ใน Microsoft Planner ของคุณ "
         "Task แต่ละรายการแสดงเป็นแถบแนวนอน ที่บอกวันเริ่มต้น วันสิ้นสุด และความคืบหน้า "
         "รายงานรีเฟรชโดยอัตโนมัติวันละ 2 ครั้ง คุณจึงเห็นข้อมูลล่าสุดเสมอโดยไม่ต้องทำอะไรเพิ่มเติม",
         FONT_TH)
    tip_box(doc,
            "ไม่จำเป็นต้องมีความรู้เรื่อง Planner เพื่ออ่านรายงาน เพียงแค่เปิดลิงก์ที่เพื่อนร่วมงานส่งมา "
            "รายงานเป็นแบบอ่านอย่างเดียว การคลิกสิ่งใดในรายงานจะไม่มีผลต่อ Task ใน Planner ของคุณ",
            FONT_TH)

    h1(doc, "วิธีเปิดรายงาน", FONT_TH)
    body(doc,
         "รายงานเผยแพร่ไว้บน Power BI service (แพลตฟอร์มรายงานออนไลน์ของ Microsoft "
         "ซึ่งเป็นส่วนหนึ่งของ Microsoft 365) ไม่จำเป็นต้องติดตั้งซอฟต์แวร์ใดๆ เพื่อดูรายงาน",
         FONT_TH)
    numbered(doc, "เปิดเว็บเบราว์เซอร์ (Edge, Chrome หรือ Firefox ใช้งานได้ดี)", FONT_TH)
    numbered(doc, "ไปที่ https://app.powerbi.com แล้วล็อกอินด้วยบัญชี Microsoft 365 ของคุณ", FONT_TH)
    numbered(doc, "ในแถบนำทางด้านซ้าย คลิก Apps (หรือ Workspaces ขึ้นอยู่กับวิธีที่แชร์รายงาน)", FONT_TH)
    numbered(doc, "ค้นหา 'Planner Gantt Reporting' แล้วคลิกเพื่อเปิด", FONT_TH)
    tip_box(doc,
            "ถ้าเห็นข้อความ 'You need a Pro licence' ให้แจ้ง IT เพื่อขอรับใบอนุญาต Power BI Pro "
            "หรือ Premium Per User (PPU) หรือถามเจ้าของรายงานว่า workspace อยู่ใน Premium capacity "
            "หรือไม่ (ถ้าใช่ ผู้ดูไม่ต้องมีใบอนุญาต)",
            FONT_TH, is_warning=True)

    h1(doc, "สองหน้าของรายงาน", FONT_TH)
    body(doc, "รายงานมี 2 หน้า เข้าถึงได้จากแท็บที่ด้านล่างของหน้าจอ", FONT_TH)
    make_table(doc,
               ["หน้ารายงาน", "แสดงอะไร", "เหมาะกับการใช้งานใด"],
               [
                   ["By Bucket", "Tasks ทั้งหมดจัดกลุ่มตาม Plan แล้วตาม Bucket (คอลัมน์บนกระดาน Planner) แต่ละแถบแสดง Task หนึ่งรายการ มีสีตาม Bucket", "ดูไทม์ไลน์ของงานในพื้นที่เฉพาะ ใช้ตัวกรอง Plan ด้านซ้ายเพื่อโฟกัสทีละ Plan"],
                   ["Total", "ทุก Task แสดงครั้งเดียว ไม่จัดกลุ่มตาม Bucket มีสีตาม Plan นี่คือมุมมองรวมทั้งหมดทุก Plan", "ดูภาพรวมของงานทั้งหมดทุก Plan พร้อมกัน"],
               ],
               FONT_TH)

    h1(doc, "วิธีอ่านแถบ Gantt", FONT_TH)
    body(doc, "แถบแนวนอนแต่ละอันในแผนภูมิแทน Planner Task หนึ่งรายการ", FONT_TH)
    make_table(doc,
               ["สิ่งที่เห็น", "ความหมาย"],
               [
                   ["ขอบซ้ายของแถบ", "วันเริ่มต้นของ Task (เขตเวลา Asia/Bangkok)"],
                   ["ขอบขวาของแถบ", "วันครบกำหนด ความกว้างของแถบ = จำนวนวันจากวันเริ่มถึงวันครบกำหนด"],
                   ["ส่วนที่เติมสี (เข้มขึ้น)", "แสดงความคืบหน้า (% complete) แถบที่เต็มครึ่งหมายความว่าทำเสร็จ 50%"],
                   ["สีของแถบ", "หน้า By Bucket: สีระบุ Bucket | หน้า Total: สีระบุ Plan"],
                   ["ชื่อ Task (ป้ายชื่อแถว)", "ชื่อ Task จาก Planner Task ที่ประมาณการจะมี '(est.)' ต่อท้าย ดูรายละเอียดด้านล่าง"],
               ],
               FONT_TH)

    h1(doc, "แถบที่ประมาณการ — Task ที่ไม่มีวันที่จริง", FONT_TH)
    body(doc,
         "ไม่ใช่ทุก Task ใน Planner ที่มีการตั้งวันเริ่มต้นหรือวันครบกำหนด "
         "รายงานยังคงแสดง Task เหล่านี้เพื่อไม่ให้ข้อมูลหายไปจากไทม์ไลน์ "
         "เมื่อ Task ไม่มีวันที่จริงใน Planner ระบบจะประมาณการโดยใช้วันที่สร้าง Task บวกระยะเวลาเริ่มต้น 7 วัน",
         FONT_TH)
    tip_box(doc,
            "สำคัญ: วันที่ประมาณการไม่ใช่วันที่จริงจาก Planner เป็นเพียงตัวแทนเพื่อให้ Task ปรากฏบนไทม์ไลน์ "
            "ถ้าเห็น Task ที่มี '(est.)' และตำแหน่งแถบดูไม่ถูกต้อง หมายความว่ายังไม่มีการตั้งวันที่ใน Planner "
            "สำหรับ Task นั้น",
            FONT_TH, is_warning=True)
    make_table(doc,
               ["สัญญาณที่เห็น", "ความหมาย"],
               [
                   ["'(est.)' ต่อท้ายชื่อ Task", "วันที่อย่างน้อยหนึ่งรายการ (วันเริ่มหรือวันครบกำหนด) ไม่มีใน Planner วันที่ที่แสดงเป็นการประมาณการ"],
                   ["สีแถบเป็นฟ้าเทา (#B0BEC5)", "ความหมายเดียวกัน สีของแถบบ่งชี้ว่าวันที่ถูกสังเคราะห์ขึ้น"],
                   ["การ์ด 'N estimated bars' ที่ด้านบนหน้า", "บอกจำนวน Task ทั้งหมดที่มีวันที่ประมาณการอย่างน้อยหนึ่งรายการในข้อมูลปัจจุบัน"],
               ],
               FONT_TH)

    h1(doc, "การ์ดข้อมูลส่วนหัว", FONT_TH)
    body(doc, "ที่ด้านบนของแต่ละหน้าจะมีการ์ดข้อมูล 2 ใบ", FONT_TH)
    make_table(doc,
               ["การ์ด", "แสดงอะไร"],
               [
                   ["N estimated bars", "จำนวน Task ที่วันเริ่มต้นหรือวันครบกำหนดถูกประมาณการ (ไม่ใช่วันที่จริง) ข้อมูลมาจาก Flow รันล่าสุด"],
                   ["Last refreshed (รีเฟรชล่าสุด)", "วันและเวลาที่ Power Automate flow คัดลอกข้อมูลจาก Planner มาไว้ในรายงานครั้งล่าสุด รายงานไม่ได้อัปเดตแบบ real-time แต่อัปเดตตามกำหนดเวลา (06:00 และ 18:00 เขตเวลา Asia/Bangkok) Task ที่เพิ่งเพิ่มใน Planner จะยังไม่ปรากฏจนกว่าจะถึงรอบรีเฟรชถัดไป"],
               ],
               FONT_TH)

    h1(doc, "การใช้ตัวกรอง (Slicers)", FONT_TH)
    body(doc, "ตัวกรอง 2 ตัวที่ด้านซ้ายของแต่ละหน้าช่วยให้คุณโฟกัสกับ Task กลุ่มย่อยได้", FONT_TH)
    make_table(doc,
               ["ตัวกรอง", "ทำอะไร", "ตัวอย่าง"],
               [
                   ["PlanTitle\n(ตัวกรอง Plan)", "แสดงเฉพาะ Task จาก Plan ที่เลือก คลิกชื่อ Plan เพื่อโฟกัส คลิกซ้ำเพื่อยกเลิก กด Ctrl+คลิกเพื่อเลือกหลาย Plan", "คลิก 'Q2 Launch' เพื่อดูเฉพาะ Task ของ Q2 Launch"],
                   ["DateStatus\n(ตัวกรองสถานะวันที่)", "กรอง Task ตามว่าวันที่เป็นของจริงหรือประมาณการ\n- complete = มีทั้งวันเริ่มและวันครบกำหนดจริง\n- start-only = มีเฉพาะวันเริ่มจริง\n- due-only = มีเฉพาะวันครบกำหนดจริง\n- synthesized = ทั้งสองวันเป็นการประมาณการ", "คลิก 'synthesized' เพื่อดูเฉพาะ Task ที่ยังไม่มีวันที่จริง — ใช้เพื่อแจ้งให้ทีมเพิ่มวันที่ใน Planner"],
               ],
               FONT_TH)
    tip_box(doc,
            "หากต้องการรีเซ็ตตัวกรองทั้งหมดให้แสดงข้อมูลครบ ให้คลิกไอคอนยางลบที่ปรากฏเมื่อเลื่อนเมาส์ "
            "ไปเหนือตัวกรองแต่ละตัว หรือใช้ปุ่ม Reset to default ในแถบเครื่องมือของรายงาน",
            FONT_TH)

    h1(doc, "ตัวอย่างการใช้งาน", FONT_TH)

    h2(doc, "ตัวอย่างที่ 1 — หา Task ใน Bucket ที่อาจล่าช้า", FONT_TH)
    body(doc,
         "คุณต้องการตรวจสอบว่า Task ใน Bucket 'In Progress' มีรายการใดที่วันครบกำหนดผ่านมาแล้วหรือไม่",
         FONT_TH)
    numbered(doc, "ไปที่หน้า 'By Bucket'", FONT_TH)
    numbered(doc, "ดูแผนภูมิในส่วน Bucket 'In Progress'", FONT_TH)
    numbered(doc, "แถบที่มีความกว้างน้อยหรือตำแหน่งขวาสุดอยู่ก่อนวันนี้ อาจเป็น Task ที่ล่าช้า", FONT_TH)
    numbered(doc, "ใช้ตัวกรอง PlanTitle เพื่อโฟกัสทีละ Plan หากมีหลาย Plan", FONT_TH)

    h2(doc, "ตัวอย่างที่ 2 — ดู Task ทั้งหมดของ Plan เดียว", FONT_TH)
    numbered(doc, "บนหน้าใดก็ได้ คลิกชื่อ Plan ของคุณในตัวกรอง PlanTitle", FONT_TH)
    numbered(doc, "แผนภูมิจะกรองทันทีเพื่อแสดงเฉพาะ Task ของ Plan นั้น", FONT_TH)
    numbered(doc, "สลับไปหน้า 'Total' เพื่อดู Task ทั้งหมดในรูปแบบรายการเดียวโดยไม่จัดกลุ่มตาม Bucket", FONT_TH)

    h2(doc, "ตัวอย่างที่ 3 — นับ Task ที่ไม่มีวันที่จริง", FONT_TH)
    numbered(doc, "ดูการ์ด 'N estimated bars' ที่ด้านบนของหน้า", FONT_TH)
    numbered(doc, "เพื่อดูว่า Task ใดบ้าง ให้คลิก 'synthesized' ในตัวกรอง DateStatus", FONT_TH)
    numbered(doc, "แผนภูมิจะแสดงเฉพาะ Task ที่มีวันที่ประมาณการ ส่งรายชื่อให้ทีมเพื่อเพิ่มวันที่จริงใน Planner", FONT_TH)
    tip_box(doc,
            "English example — Using the DateStatus slicer:\n"
            "Click 'synthesized' in the DateStatus slicer to display only tasks with "
            "estimated dates. Share the list with your team and ask them to add real "
            "start and due dates in Planner.",
            FONT_TH)

    h2(doc, "ตัวอย่างที่ 4 — ตรวจสอบความคืบหน้าโดยรวมทุก Plan", FONT_TH)
    numbered(doc, "ไปที่หน้า 'Total'", FONT_TH)
    numbered(doc, "ทุก Task จากทุก Plan ปรากฏครั้งเดียว ส่วนที่เติมสีในแต่ละแถบแสดงว่าทำเสร็จแล้วเท่าไหร่", FONT_TH)
    numbered(doc, "Task มีสีตาม Plan ทำให้เห็นได้ทันทีว่า Plan ใดล้ำหน้าหรือล้าหลัง", FONT_TH)

    h1(doc, "คำถามที่พบบ่อย (FAQ)", FONT_TH)
    make_table(doc,
               ["คำถาม", "คำตอบ"],
               [
                   ["ทำไมแถบ Task ถึงเป็นสีเทา/ฟ้าเทา?", "สี #B0BEC5 (เทาฟ้าอ่อน) หมายความว่า Task นั้นไม่มีวันเริ่มต้นหรือวันครบกำหนดจริงใน Planner ระบบประมาณการวันที่แทน ให้ขอให้เจ้าของ Task เพิ่มวันที่จริงใน Planner ข้อมูลจะอัปเดตในรอบรีเฟรชถัดไป"],
                   ["ทำไม Task ใหม่ที่เพิ่งเพิ่มใน Planner ยังไม่ปรากฏในรายงาน?", "รายงานรีเฟรชตามกำหนดเวลา (06:00 และ 18:00 เขตเวลา Asia/Bangkok) Task ที่เพิ่มระหว่างรอบรีเฟรชจะยังไม่ปรากฏจนกว่าจะถึงรอบถัดไป การ์ด 'รีเฟรชล่าสุด' บอกว่าข้อมูลมาจากเมื่อใด"],
                   ["ทำไม Task ที่ไม่มีวันครบกำหนดถึงยังมีแถบแสดง?", "ระบบประมาณการแถบโดยอัตโนมัติโดยใช้วันที่สร้าง Task บวกระยะเวลาเริ่มต้น 7 วัน เพื่อให้ทุก Task ปรากฏบนไทม์ไลน์ แถบถูกทำเครื่องหมายด้วย '(est.)' และแสดงเป็นสีเทา"],
                   ["แถบความคืบหน้าดูผิดปกติ — Task ที่ทำเสร็จ 100% แล้วยังแสดงว่าว่างเปล่า", "ตรวจสอบว่า Task ถูกบันทึกใน Planner ด้วย percentComplete = 100 การเปลี่ยนแปลงใน Planner จะปรากฏในรายงานหลังจาก Flow รันและ Dataset รีเฟรชเสร็จแล้ว"],
                   ["ไม่เห็น Plan ที่ฉันรู้ว่ามีอยู่ใน Planner", "รายงานแสดงเฉพาะ Plan ที่ถูกกำหนดค่าใน Power Automate Flow ถ้า Plan หายไป ให้ขอให้เจ้าของรายงานเพิ่ม Plan ID นั้นในการตั้งค่า Flow"],
                   ["ทำไม Bucket เรียงลำดับต่างจากกระดาน Planner ของฉัน?", "ในบางกรณีที่พบได้น้อย อาจมีการตั้งค่า Sort-by-column ขาดหายในระหว่างการตั้งค่า ให้ขอให้เจ้าของรายงานตรวจสอบว่า BucketName ถูกเรียงตาม BucketOrder ใน Power BI Desktop"],
               ],
               FONT_TH)

    save(doc, "user_manual_TH.docx")


# ═════════════════════════════════════════════════════════════════════════════
# MAIN
# ═════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("Generating Planner Gantt documentation...")
    build_setup_en()
    build_setup_th()
    build_manual_en()
    build_manual_th()
    print("Done.")
