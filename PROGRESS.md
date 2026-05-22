# PROGRESS — Planner → Power BI Gantt

- **Current version:** 0.2.2
- **Repo:** remote: https://github.com/rattp117/MSPlanner-Gantt (HTTPS origin via Git Credential Manager — host blocks port 22 + no authorized SSH key; switch back to SSH over ssh.github.com:443 once a key is set up).
- **Status:** Phase 7 complete — Patty delivered EN+TH Setup/Connection Guide + User Manual (4 DOCX). v0.2.1 released.
- **Last updated:** 2026-05-22 · **Last commit:** v0.2.1 (this release)

## Stack
Power Automate (Planner + SharePoint + HTTP-with-Entra-preauthorized connectors) → SharePoint Online lists → Power BI (Power Query M synthesis, DAX, microsoft/powerbi-visuals-gantt OSS visual, Pro). No app registration, no gateway, no new licensing.

## Deliverables
- [x] SPEC.md (`SPEC.md`)  - [ ] UX.md (n/a — PBI report)  - [ ] UI.md (n/a — `powerbi\theme.json` instead)  - [x] STACK.md (`STACK.md`)
- [x] IMPL.md (Module B `IMPL.md`; Module A `IMPL-moduleA.md`)  - [x] TEST.md (`TEST-moduleA.md`, `TEST-moduleB.md`, `TEST-integration.md`)
- Artifacts: `flow\`, `sharepoint\`, `powerbi\queries\{Tasks,Buckets,Plans}.m`, `powerbi\measures.dax`, `powerbi\report-layout.md`, `powerbi\theme.json`, `fixtures\`, `README.md`

## Changelog
| Version | Date | Summary | Files | Commit/Tag |
|---|---|---|---|---|
| 0.1.0 | 2026-05-22 | initial scaffold; preserved prior web-app spec | SPEC-webapp-superseded.md | afb59cc |
| 0.2.0 | 2026-05-22 | Planner→Power BI Gantt pipeline: ingestion flow + SharePoint store + PBI model/report; all 22 ACs PASS | flow\, sharepoint\, powerbi\, fixtures\, README.md, SPEC.md, STACK.md | v0.2.0 |
| 0.2.1 | 2026-05-22 | Bilingual docs (EN+TH): Setup/Connection Guide + User Manual for business users | docs\*.docx, docs\generate_docs.py | v0.2.1 |
| 0.2.2 | 2026-05-22 | System Documentation / technical spec (EN) for developers/IT admins | docs\system_documentation_EN.docx, docs\gen_system_doc.py | v0.2.2 |

Pivot: from custom interactive web app (Graph + frappe-gantt) to a **Power BI** solution.
Prior spec preserved as `SPEC-webapp-superseded.md`.

## Decisions locked (from user, do not re-ask)
1. Platform: Power BI (org has Pro/Premium; licensing not a blocker).
2. Visual: Gantt, one row per task, grouped by bucket + combined total view; show % complete on bars.
3. Refreshable: scheduled/automatic refresh of Planner data.
4. Shareable: publish to Power BI service, share in-org.
5. Ingestion: Sophia to recommend (Power Automate → store → PBI scheduled refresh, vs Graph via Power Query). Justify for delegated, member-run context. Flag tenant-admin setup.
6. Multiple plans: combine into one report with grand total; keep plans distinguishable.
7. No-date tasks: synthesize dates (createdDateTime + default duration) so every task gets a bar; flag + count synthesized bars. Implement in data-prep layer.

## Reusable research (from prior spec)
Graph endpoints, nullable start/dueDateTime, GUID-keyed assignments, @odata.nextLink pagination, throttling/429, date-synthesis rule R6, multi-plan merge R15, bucket ordering by orderHint.

## Phase log
- [x] Phase 0 — Intake, repo init, old spec preserved, PROGRESS.md created.
- [x] Phase 1 — Research (Sophia): SPEC.md written 2026-05-22. Pipeline = Power Automate → SharePoint list → PBI scheduled refresh (no gateway). Mode PARALLEL, 2 modules (A: ingestion/data-prep flow; B: PBI model & report). 22 ACs. Synthesis/flag/count live in flow data-prep. Gantt visual = MAQ certified AppSource, matrix fallback.
- [x] Phase 4a — Decisions confirmed by user 2026-05-22: Q-VISUAL-POLICY = certified MAQ Gantt ALLOWED (Irine still keeps matrix fallback swappable as risk hedge); Q-TZ = Asia/Bangkok (UTC+7), config-overridable; Q-STORE = SharePoint Online list.
- [x] Phase 3 (round 1) — Architect (Irine): STACK.md delivered 2026-05-22. Pinned flow/SharePoint/PowerQuery/DAX/refresh; recommended OSS Gantt over MAQ; flagged Q-ORD/Q-WRITEMODE/Q-ASSIGNEE/Q-GANTT/Q3 back.
- [x] Phase 4b — Decisions confirmed by user 2026-05-22:
    - Q-GANTT = **Microsoft OSS `powerbi-visuals-gantt`** (primary; drop MAQ). User accepts the "allow custom visuals" tenant-admin prerequisite.
    - Q-ORD = **EXACT Planner board order required** → needs bucket `orderHint` from Graph (connector doesn't expose it). Triggers a STACK revision (auth/consent/throttle impact).
    - Q-ASSIGNEE = GUIDs only (v1). Q-WRITEMODE = upsert + delete-missing. Confirmed.
    - Q-TZ/Q3 = Asia/Bangkok default (re-affirms locked Phase 4a decision; STACK round 1 wrongly defaulted UTC — correct in revision).
- [x] Phase 3 (round 2) — Architect (Irine): STACK round 2 delivered 2026-05-22. Exact board order via delegated Graph `GET /planner/plans/{id}/buckets` over "HTTP with Microsoft Entra ID (preauthorized)" connector (NO app registration, NO new consent — `Tasks.Read` covers it); ordinal `orderHint` sort → `BucketOrder`. OSS Gantt locked (MAQ dropped). `displayTimeZone` default corrected to Asia/Bangkok. GUIDs-only + upsert/delete-missing confirmed.
- [x] Phase 4 — Plan & approved. All load-bearing decisions locked by user. Build = local artifact authoring only (no live-tenant changes), so proceeding into Phase 5.
- [~] Phase 5 — Build (Luna) + verify (Vera). PARALLEL mode (Modules A + B around §4 store contract).
    - [x] Step 1: shared surface built 2026-05-22 — `sharepoint\list-schema.md` (frozen contract) + `fixtures\*.json` + `fixtures\expected-store-rows.json`. Convention introduced: synthetic orphan bucket id = `__nobucket__{PlanId}`; both modules must use verbatim.
    - **AC ownership REALIGNED to STACK architecture** (synthesis moved flow→Power Query): Module A = AC1,2,3,4,5,6,10(ExcludedCount),10b-model,12,13,15a. Module B = AC7,8,8b,9,10(Excluded+filter),10b-view,11,14,15b,16,17,18,19,20. (Differs from SPEC §11 which assumed synthesis-in-flow; STACK §4/§9 put date derivation in M.)
    - [x] Step 2: Module A + Module B built in parallel 2026-05-22.
    - [x] Step 3: Vera per module — Module A FAIL (AC3 BucketOrder write-back self-reference bug + 2 non-blocking) → Luna fix → PASS 21/21. Module B FAIL (AC10 no-bar filter undocumented) → Luna fix → PASS 27/27.
    - [x] Step 4 (integration): Vera FAIL (AC10b-view `(est.)` suffix claimed but not implemented) → Luna fix in Module B (`TaskLabel` derived in Tasks.m, bound to Gantt Task role; flow left raw per architecture) + delivered missing `Plans.m` → integration PASS 11/11.
- [x] Phase 6 — Verify. All 22 ACs PASS at artifact/contract level. No service to restart; no live PBI/Automate runtime here by design (Luna authored artifacts + setup guide for the user to run). Live rendering verifications = post-deploy checklist L1–L9 in `TEST-integration.md`.
- [x] Phase 6.5 — Release v0.2.0 (MINOR, pre-1.0 first feature). Local commit + tag `v0.2.0`; pushed to GitHub remote 2026-05-22.
- [x] Phase 7 — Document (Patty). EN+TH Setup/Connection Guide + User Manual, business-user audience. 4 DOCX + `docs\generate_docs.py` (re-runnable). Verified: valid DOCX, accurate content, genuine Thai translation (6308 / 4601 Thai chars). First Patty run crashed on the 32k output-token limit (echoing the generator inline) — re-dispatched with strict output-discipline rules. Released as v0.2.1 (PATCH — docs only). Company name placeholder "Planner Gantt Reporting"; edit `COMPANY` in generate_docs.py + re-run to brand.
- [x] Phase 8 — Report (verbal to user each session).

## Decisions
- 2026-05-22 — Synthesis logic placed in Power Query (M, Module B), not the flow (STACK §4 raw-passthrough). Required realigning AC ownership vs SPEC §11. The flow still computes the cheap null-logic `SynthesizedCount`/`ExcludedCount` for RunLog.
- 2026-05-22 — `(est.)` label implemented as a derived `TaskLabel` column in `Tasks.m` (not mutating the raw stored `Title` in the flow), bound to the Gantt Task role — keeps the flow raw-passthrough.

## Open questions / Next steps (for next session)
- **Remote decision (Phase 0 carry-over):** ask user whether to create + push to a remote (e.g. `gh repo create`) or stay local-only; record the answer here.
- **Non-blocking follow-ups (do not affect any AC):**
  1. Add an `expectedPlans` array to `fixtures\expected-store-rows.json` so `powerbi\queries\Plans.m` fixture mode is offline-testable (production/SharePoint mode already works; Plans.m mirrors the verified Buckets.m).
  2. STACK.md §3/§4/§9 still say the synthetic `(no bucket)` row is added in `Buckets.m`; actual implementation has the flow write it and Buckets.m read it passively. `sharepoint\list-schema.md` is the authoritative contract — correct STACK.md wording when convenient.
- **Live deployment:** user runs README setup in the tenant, then verifies post-deploy checklist L1–L9 (`TEST-integration.md`): gateway-free refresh, % fill rendering, GeneratedAt advance, in-org publish/share, ADMIN-4 custom-visuals enablement.
- **Optional Phase 7 (Patty docs, EN+TH)** not run — offer if the user wants formal end-user/admin documentation.

Note: Phase 2 (Maya/Iris) skipped — the "UI" is a Power BI report layout/theme captured in `powerbi\report-layout.md` + `powerbi\theme.json` (Modern & Clean defaults). Stated explicitly.
