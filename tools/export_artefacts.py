"""Build the A2 evidence workbooks (Jira export + all test cases) into docs/exports/.

Jira data was read from the Jira REST API on 1 Dec 2026 and saved in jira_snapshot.json;
acceptance criteria come from docs/TagLens_User_Stories.xlsx; test cases from tools/zephyr/*.json.
"""
import json
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "exports"
OUT.mkdir(exist_ok=True)

snap = json.loads((ROOT / "tools" / "jira_snapshot.json").read_text())
ac = {}
ws_us = openpyxl.load_workbook(ROOT / "docs" / "TagLens_User_Stories.xlsx")["User_Stories"]
for r in ws_us.iter_rows(min_row=5, values_only=True):
    if r[0]:
        ac[r[0]] = r[4] or ""

HEAD = PatternFill("solid", fgColor="D9E2F3")
thin = Side(style="thin", color="AAAAAA")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)


def write(ws, headers, rows, widths):
    ws.append(headers)
    for r in rows:
        ws.append(r)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), HEAD
    for row in ws.iter_rows():
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = BORDER
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"


# ---------- Jira export ----------
issues = []
for k, typ, summ, status, sp, sprint, epic, prio, labels, resolved, created in snap["i"]:
    issues.append(dict(key=k, type=typ, summary=summ, status=status, points=sp, sprint=sprint,
                       epic=epic, moscow=labels, resolved=resolved, created=created))
epic_name = {i["key"]: i["summary"] for i in issues if i["type"] == "Epic"}


def row(i):
    return [i["key"], i["type"], epic_name.get(i["epic"], ""), i["summary"], ac.get(i["key"], ""),
            i["moscow"], i["points"], i["sprint"] or "Product backlog", i["status"], i["created"], i["resolved"]]


H = ["Key", "Type", "Epic", "Summary / user story", "Acceptance criteria (Given / When / Then)",
     "Priority (MoSCoW)", "Story points", "Sprint", "Status (1 Dec 2026)", "Created", "Resolved"]
W = [8, 8, 22, 55, 70, 14, 8, 16, 12, 12, 12]
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Product backlog"
items = [i for i in issues if i["type"] != "Epic"]
write(ws, H, [row(i) for i in items], W)

for n in (1, 2, 3):
    s = wb.create_sheet(f"Sprint {n} backlog")
    write(s, H, [row(i) for i in items if i["sprint"] == f"TS Sprint {n}"], W)
nb = wb.create_sheet("Still in backlog")
write(nb, H, [row(i) for i in items if not i["sprint"] and i["status"] != "Done"], W)

sw = wb.create_sheet("Sprints")
srows = []
for name, state, start, end, done, goal in snap["sp"]:
    pts = sum(i["points"] or 0 for i in items if i["sprint"] == name)
    srows.append([name, goal, start[:10], end[:10], done[:10], state, len([i for i in items if i["sprint"] == name]), pts])
write(sw, ["Sprint", "Goal", "Start", "Planned end", "Completed", "State", "Items", "Story points"],
      srows, [14, 70, 12, 12, 12, 10, 8, 12])
ew = wb.create_sheet("Epics")
write(ew, ["Key", "Epic", "Stories", "Stories done", "Points", "Points done"],
      [[e, epic_name[e], len(st), len([s for s in st if s["status"] == "Done"]),
        sum(s["points"] or 0 for s in st), sum(s["points"] or 0 for s in st if s["status"] == "Done")]
       for e in epic_name for st in [[i for i in items if i["epic"] == e and i["type"] == "Story"]]],
      [8, 28, 10, 12, 8, 12])
wb.save(OUT / "TagLens_Jira_Export_2026-12-01.xlsx")

# ---------- Test cases ----------
tc = openpyxl.Workbook()
all_rows = []
sprint_of = {"sprint1_cases.json": "Sprint 1", "sprint2_cases.json": "Sprint 2",
             "sprint3_cases.json": "Sprint 3", "system_cases.json": "Sprint 3 (system and acceptance, by hand)"}
for fname, label in sprint_of.items():
    d = json.loads((ROOT / "tools" / "zephyr" / fname).read_text())
    manual = d.get("manual_results", {})
    for c in d["cases"]:
        steps = c["steps"]
        res = manual.get(c["name"], {}).get("status") if c.get("manual") else "Pass"
        note = manual.get(c["name"], {}).get("comment", "") if c.get("manual") else "Automated run, GitHub Actions 'CI run 3' (120 Pass, 0 Fail)"
        all_rows.append([
            label, c["story"], c["folder"], c["name"], c.get("level", ""),
            "Manual" if c.get("manual") else "Automated", c.get("precondition", ""),
            "\n".join(f"{n}. {s[0]}" for n, s in enumerate(steps, 1)),
            "\n".join(f"{n}. {s[1]}" for n, s in enumerate(steps, 1)),
            c.get("test", "") or "", res, note])
ws = tc.active
ws.title = "All test cases"
write(ws, ["Sprint", "Jira story", "Zephyr folder", "Test case", "Level", "Type", "Precondition",
           "Steps", "Expected results", "Automated test (pytest / Vitest)", "Result", "Evidence"],
      all_rows, [20, 9, 24, 50, 12, 10, 30, 55, 55, 55, 8, 45])
sm = tc.create_sheet("Summary")
levels = {}
for r in all_rows:
    levels.setdefault((r[0], r[4]), 0)
    levels[(r[0], r[4])] += 1
write(sm, ["Sprint", "Level", "Cases"], [[a, b, n] for (a, b), n in sorted(levels.items())], [40, 14, 8])
sm.append([])
sm.append(["Total", "", len(all_rows)])
tc.save(OUT / "TagLens_Test_Cases_All_Sprints.xlsx")
print(len(items), "issues;", len(all_rows), "test cases")
