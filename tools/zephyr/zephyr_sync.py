#!/usr/bin/env python3
"""Create Zephyr test cases, a test cycle and test executions from a sprint's case file.

Dry run by default: prints what it would create and touches nothing.

    python3 tools/zephyr/zephyr_sync.py tools/zephyr/sprint1_cases.json            # dry run
    ZEPHYR_API_TOKEN=... python3 tools/zephyr/zephyr_sync.py tools/zephyr/sprint1_cases.json --apply

Safe to re-run: folders, test cases and the cycle are matched by name and reused, and
a test case that already has an execution in the cycle is not executed again.
Only tests found in the results files get an execution, with the status they actually had.

Uses only the Python standard library. Zephyr Cloud REST API v2:
https://support.smartbear.com/zephyr-scale-cloud/api-docs/
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROJECT_KEY = "TS"
ROOT = Path(__file__).resolve().parents[2]
ISSUE_IDS = json.loads((Path(__file__).with_name("jira_issue_ids.json")).read_text())
BASE_URLS = [
    "https://api.zephyrscale.smartbear.com/v2",
    "https://eu.api.zephyrscale.smartbear.com/v2",
    "https://au.api.zephyrscale.smartbear.com/v2",
    "https://de.api.zephyrscale.smartbear.com/v2",
]
ANSI = re.compile(r"\x1b\[[0-9;]*m")


class Zephyr:
    def __init__(self, token):
        self.token = token
        self.base = None
        tried = []
        # The right region depends on where your Jira site's data lives, so try each until one accepts the token.
        for base in BASE_URLS:
            region = base.split("//")[1].split(".")[0] if base.split("//")[1].startswith(("eu.", "au.", "de.")) else "us"
            try:
                self._call("GET", f"{base}/projects/{PROJECT_KEY}")
                self.base = base
                break
            except urllib.error.HTTPError as err:
                tried.append(f"{region}: HTTP {err.code}")
            except urllib.error.URLError as err:
                tried.append(f"{region}: couldn't connect ({err.reason})")
        if not self.base:
            sys.exit("Couldn't use project %s on any Zephyr region (%s).\n"
                     "401 on every region means the token was rejected: copy it again with no spaces, "
                     "or create a new one while signed in to the same Jira site." % (PROJECT_KEY, "; ".join(tried)))
        print(f"Zephyr API: {self.base}")

    def _call(self, method, url, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        })
        with urllib.request.urlopen(req, timeout=30) as res:
            raw = res.read()
            return json.loads(raw) if raw else {}

    def get(self, path, **params):
        return self._call("GET", f"{self.base}{path}?{urllib.parse.urlencode(params)}")

    def post(self, path, body):
        try:
            return self._call("POST", f"{self.base}{path}", body)
        except urllib.error.HTTPError as err:
            sys.exit(f"POST {path} failed ({err.code}): {err.read().decode()[:500]}")

    def set_labels(self, key, labels):
        """Change only the labels of an existing test case. A failure is reported but doesn't stop the run."""
        try:
            tc = self.get(f"/testcases/{key}")
            if sorted(tc.get("labels") or []) == sorted(labels):
                return
            keep = ("id", "key", "name", "project", "priority", "status", "folder", "objective",
                    "precondition", "estimatedTime", "component", "owner", "customFields")
            body = {k: tc[k] for k in keep if tc.get(k) is not None}
            for ref in ("project", "priority", "status", "folder", "component", "owner"):
                if isinstance(body.get(ref), dict):
                    body[ref] = {k: v for k, v in body[ref].items() if k == "id"}
            body["labels"] = labels
            self._call("PUT", f"{self.base}/testcases/{key}", body)
            print(f"Labelled {key}: {', '.join(labels)}")
        except urllib.error.HTTPError as err:
            print(f"Could not label {key} ({err.code}): {err.read().decode()[:200]}")

    def all(self, path, **params):
        start, out = 0, []
        while True:
            page = self.get(path, startAt=start, maxResults=100, **params)
            out += page.get("values", [])
            if page.get("isLast", True) or not page.get("values"):
                return out
            start += len(page["values"])


def read_results(paths):
    """Return {test id: ('Pass'|'Fail', finished-at)} from pytest -v and vitest verbose output."""
    results = {}
    for rel in paths:
        path = ROOT / rel
        finished = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for line in path.read_text().splitlines():
            line = ANSI.sub("", line)  # CI output has colour codes
            m = re.match(r"^(\S+::\S+) (PASSED|FAILED|ERROR)", line)  # pytest -v
            if m:
                results[m.group(1)] = ("Pass" if m.group(2) == "PASSED" else "Fail", finished)
                continue
            m = re.match(r"^\s*([✓×✗])\s+(.+?)(?:\s+\d+ms)?$", line)  # vitest --reporter=verbose
            if m:
                results[m.group(2)] = ("Pass" if m.group(1) == "✓" else "Fail", finished)
    return results


def labels_for(case):
    return ["manual" if case.get("manual") else "automated"] + ([case["level"]] if case.get("level") else [])


def objective(case):
    if case.get("manual"):
        return (f"Covers {case['story']}.<br>"
                f"Manual {case.get('level', 'system')} test run by hand in the running app. Steps are written Given / When / Then.")
    return (f"Covers {case['story']}.<br>"
            f"Automated {case.get('level', '')} test: <code>{case['test']}</code>")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", nargs="+", help="sprint case file(s), e.g. tools/zephyr/sprint1_cases.json")
    ap.add_argument("--apply", action="store_true", help="create things in Zephyr (default is a dry run)")
    ap.add_argument("--cycle-name", help="record the run in a new cycle with this name (used by the CI run)")
    ap.add_argument("--update-labels", action="store_true", help="also set the unit/integration/system label on test cases that already exist")
    ap.add_argument("--results", action="append", help="test output file(s) to read instead of the ones named in the case file")
    args = ap.parse_args()

    specs = [json.loads(Path(c).read_text()) for c in args.cases]
    cases = [c for sp in specs for c in sp["cases"]]
    cycle_spec = dict(specs[0]["cycle"])
    if args.cycle_name:
        cycle_spec.update(
            name=args.cycle_name,
            description=f"Automated run by GitHub Actions: {args.cycle_name}. Same test cases as the sprint cycles.",
            links=[],
            plannedStartDate=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            plannedEndDate=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
    elif len(specs) > 1:
        sys.exit("Several case files need --cycle-name, so the run has one cycle of its own.")
    results = read_results(args.results or [r for sp in specs for r in sp.get("results", [])])
    comments = {}
    for sp in specs:  # tests run by hand: the result and a note about what was seen are in the case file
        for c in sp["cases"]:
            if c.get("manual"):
                c["test"] = c["name"]
                r = sp["manual_results"].get(c["name"])
                if r:
                    results[c["name"]] = (r["status"], r["finished"])
                    comments[c["name"]] = r["comment"]

    missing = [c["test"] for c in cases if c["test"] not in results]
    unknown_story = [c["story"] for c in cases if c["story"] not in ISSUE_IDS]
    if unknown_story:
        sys.exit(f"No Jira issue id for: {unknown_story}")

    if not args.apply:
        print(f"DRY RUN for project {PROJECT_KEY}: nothing will be created.\n")
        for folder in sorted({c["folder"] for c in cases}):
            group = [c for c in cases if c["folder"] == folder]
            print(f"Folder '{folder}': {len(group)} test cases")
            for c in group:
                status = results.get(c["test"], ("NOT RUN - no execution",))[0]
                print(f"  [{c['story']:>5}] ({c.get('level', '-')}) {c['name']}  ->  {status}")
        print(f"\nTest cycle '{cycle_spec['name']}', linked to {', '.join(cycle_spec['links'])}")
        print(f"{len(cases)} test cases, {len(cases) - len(missing)} executions "
              f"({sum(1 for c in cases if results.get(c['test'], [''])[0] == 'Pass')} Pass, "
              f"{sum(1 for c in cases if results.get(c['test'], [''])[0] == 'Fail')} Fail)")
        if missing:
            print("No result found for:", *missing, sep="\n  ")
        print("\nRun again with --apply and ZEPHYR_API_TOKEN set to create them.")
        return

    token = (os.environ.get("ZEPHYR_API_TOKEN") or "").strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    if not token:
        sys.exit("Set ZEPHYR_API_TOKEN first.")
    # Only the shape is checked here, and the token itself is never printed.
    if token.count(".") != 2 or len(token) < 100:
        print(f"Warning: the token you pasted is {len(token)} characters long with {token.count('.')} dots. "
              "A Zephyr token is one long piece of text (hundreds of characters) with two dots, "
              "so it may have been cut short when copying.")
    z = Zephyr(token)

    # Use the project's own status names; give up before creating anything if Pass/Fail are missing.
    def status_names(kind):
        return {s["name"] for s in z.all("/statuses", projectKey=PROJECT_KEY, statusType=kind) if not s.get("archived")}
    exec_statuses = status_names("TEST_EXECUTION")
    needed = {r[0] for r in results.values()}
    if not needed <= exec_statuses:
        sys.exit(f"Execution statuses {sorted(needed - exec_statuses)} don't exist in Zephyr (have {sorted(exec_statuses)}).")
    case_status = "Approved" if "Approved" in status_names("TEST_CASE") else None

    # Folders, one per epic
    folders = {f["name"]: f["id"] for f in z.all("/folders", projectKey=PROJECT_KEY, folderType="TEST_CASE")}
    for name in sorted({c["folder"] for c in cases}):
        if name not in folders:
            folders[name] = z.post("/folders", {"projectKey": PROJECT_KEY, "name": name, "folderType": "TEST_CASE"})["id"]
            print(f"Created folder '{name}'")

    # Test cases
    existing = {tc["name"]: tc["key"] for tc in z.all("/testcases", projectKey=PROJECT_KEY)}
    keys = {}
    for c in cases:
        if c["name"] in existing:
            keys[c["test"]] = existing[c["name"]]
            print(f"Exists  {existing[c['name']]}  {c['name']}")
            if args.update_labels and c.get("level"):
                z.set_labels(existing[c["name"]], labels_for(c))
            continue
        tc = z.post("/testcases", {
            "projectKey": PROJECT_KEY,
            "name": c["name"],
            "objective": objective(c),
            "precondition": c.get("precondition") or None,
            "folderId": folders[c["folder"]],
            "statusName": case_status,
            "labels": labels_for(c),
        })
        key = tc["key"]
        z.post(f"/testcases/{key}/teststeps", {
            "mode": "OVERWRITE",
            "items": [{"inline": {"description": d, "expectedResult": e}} for d, e in c["steps"]],
        })
        z.post(f"/testcases/{key}/links/issues", {"issueId": ISSUE_IDS[c["story"]]})
        keys[c["test"]] = key
        print(f"Created {key}  {c['name']}  (linked to {c['story']})")

    # Test cycle
    cycles = {cy["name"]: cy["key"] for cy in z.all("/testcycles", projectKey=PROJECT_KEY)}
    cycle_key = cycles.get(cycle_spec["name"])
    if cycle_key:
        print(f"Exists  {cycle_key}  {cycle_spec['name']}")
    else:
        cycle_key = z.post("/testcycles", {
            "projectKey": PROJECT_KEY,
            "name": cycle_spec["name"],
            "description": cycle_spec["description"],
            "plannedStartDate": cycle_spec["plannedStartDate"],
            "plannedEndDate": cycle_spec["plannedEndDate"],
        })["key"]
        for issue in cycle_spec["links"]:
            z.post(f"/testcycles/{cycle_key}/links/issues", {"issueId": ISSUE_IDS[issue]})
        print(f"Created {cycle_key}  {cycle_spec['name']}  (linked to {', '.join(cycle_spec['links'])})")

    # Test executions, only for tests that actually ran
    done = {e["testCase"]["id"] for e in z.all("/testexecutions", projectKey=PROJECT_KEY, testCycle=cycle_key)}
    counts = {"Pass": 0, "Fail": 0, "skipped": 0}
    for c in cases:
        key = keys[c["test"]]
        if c["test"] not in results:
            print(f"No result for {key}, no execution created")
            continue
        if z.get(f"/testcases/{key}")["id"] in done:
            counts["skipped"] += 1
            continue
        status, finished = results[c["test"]]
        z.post("/testexecutions", {
            "projectKey": PROJECT_KEY,
            "testCaseKey": key,
            "testCycleKey": cycle_key,
            "statusName": status,
            "actualEndDate": finished,
            "automated": not c.get("manual"),
            "comment": comments.get(c["test"]) or f"Automated run: {c['test']}",
        })
        counts[status] += 1
    print(f"Executions in {cycle_key}: {counts['Pass']} Pass, {counts['Fail']} Fail created, "
          f"{counts['skipped']} already recorded")


if __name__ == "__main__":
    main()
