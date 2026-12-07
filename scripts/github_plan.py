#!/usr/bin/env python3
"""Geplante Issues: Teilaufgaben anlegen und der Reihe nach abarbeiten (Job "chain" im zentralen Workflow).

Nur Standardbibliothek. Ablauf:
  plan  Nach einem Planungslauf (ai:plan oder "@<agent> /plan"): aus $PLAN_FILE (JSON vom Agenten) Sub-Issues
        anlegen, an das Haupt-Issue haengen, den gemeinsamen Branch ai/issue-<nr> anlegen und den Plan als
        Checkliste ans Haupt-Issue schreiben. Gestartet wird noch nichts.
  run   Label ai:run am Haupt-Issue: naechste offene Teilaufgabe starten.
  sub   Nach dem Lauf einer Teilaufgabe: abhaken, schliessen und (nur wenn die Kette sie gestartet hat)
        die naechste starten. Sind alle erledigt: Pull Request ai/issue-<nr> -> Standard-Branch.

Teilaufgaben mit dem Label ai:manual erledigen Menschen; die Kette wartet, bis sie geschlossen sind.

Umgebung: GH_TOKEN, GITHUB_REPOSITORY, GITHUB_API_URL, ISSUE_NR, CHAIN_MODE (plan|run|sub),
  STATUS (Ergebnis des Laufs), VARIANT, CONTINUE (true = Kette fortsetzen), PLAN_FILE, PARENT (bei sub),
  DEFAULT_BRANCH, CALLER_WORKFLOW_REF (github.workflow_ref der Aufrufdatei), AGENT_NAME
"""

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

PLAN_START = "<!-- ai-agent-plan:start"
PLAN_END = "<!-- ai-agent-plan:end -->"
PARENT_MARK = "<!-- ai-agent: parent={} -->"
MANUAL_LABEL = "ai:manual"
CHECK_RE = re.compile(r"^(\s*- \[)([ xX])(\] #)(\d+)\b", re.M)


class ApiError(Exception):
    def __init__(self, code, text):
        super().__init__(f"HTTP {code}: {text[:300]}")
        self.code = code


def api(method, path, body=None):
    base = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
    url = path if path.startswith("http") else f"{base}/repos/{os.environ['GITHUB_REPOSITORY']}{path}"
    req = urllib.request.Request(url, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                                          "Accept": "application/vnd.github+json",
                                          "X-GitHub-Api-Version": "2022-11-28",
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            raw = res.read()
    except urllib.error.HTTPError as exc:
        raise ApiError(exc.code, exc.read().decode(errors="replace")) from None
    return json.loads(raw) if raw else None


def warn(text):
    print(f"::warning::{text}", flush=True)


def comment(nr, text):
    try:
        api("POST", f"/issues/{nr}/comments", {"body": text})
    except ApiError as exc:
        warn(f"Kommentar an #{nr}: {exc}")


def remove_label(nr, name):
    try:
        api("DELETE", f"/issues/{nr}/labels/{urllib.parse.quote(name, safe='')}")
    except ApiError:
        pass


def branch_of(nr):
    return f"ai/issue-{nr}"


def plan_meta(body):
    """variant und branch aus dem Plan-Abschnitt des Haupt-Issues, None ohne Plan."""
    m = re.search(re.escape(PLAN_START) + r"([^>]*)-->", body or "")
    if not m:
        return None
    return dict(re.findall(r"(\w+)=(\S+)", m.group(1)))


# --- plan --------------------------------------------------------------------------------------

def create_plan():
    nr = int(os.environ["ISSUE_NR"])
    with open(os.environ["PLAN_FILE"], encoding="utf-8") as f:
        tasks = json.load(f)["tasks"]
    parent = api("GET", f"/issues/{nr}")
    if plan_meta(parent.get("body")):
        comment(nr, "Dieses Issue hat schon einen Plan. Fuer einen neuen den Abschnitt „Umsetzungsplan“ "
                    "aus der Beschreibung entfernen und erneut planen lassen.")
        return 1
    default = os.environ["DEFAULT_BRANCH"]
    branch = branch_of(nr)
    variant = os.environ.get("VARIANT") or "claude"

    created = []
    for t in tasks:
        body = (f"{t['body']}\n\n---\nTeilaufgabe von #{nr}. "
                + ("Erledigt ein Mensch; danach dieses Issue schliessen und am Haupt-Issue `ai:run` setzen."
                   if not t["agent"] else
                   f"Setzt der AI-Agent auf dem Branch `{branch}` um, wenn die Kette (`ai:run` an #{nr}) hier ankommt.")
                + "\n" + PARENT_MARK.format(nr))
        issue = api("POST", "/issues", {"title": t["title"], "body": body,
                                         "labels": [] if t["agent"] else [MANUAL_LABEL]})
        created.append((issue, t["agent"]))
        try:  # echtes Sub-Issue (GitHub); die Checkliste unten funktioniert auch ohne
            api("POST", f"/issues/{nr}/sub_issues", {"sub_issue_id": issue["id"]})
        except ApiError as exc:
            warn(f"#{issue['number']} nicht als Sub-Issue verknuepft: {exc}")

    try:
        sha = api("GET", f"/git/ref/heads/{urllib.parse.quote(default)}")["object"]["sha"]
        api("POST", "/git/refs", {"ref": f"refs/heads/{branch}", "sha": sha})
    except ApiError as exc:
        if exc.code != 422:  # 422 = Branch gibt es schon
            raise

    lines = [f"{PLAN_START} variant={variant} branch={branch} -->",
             "## Umsetzungsplan (AI-Agent)", "",
             f"Branch `{branch}`. Die Teilaufgaben laufen der Reihe nach, wenn das Label `ai:run` gesetzt wird; "
             f"Teilaufgaben mit `{MANUAL_LABEL}` erledigt ein Mensch.", ""]
    lines += [f"- [ ] #{i['number']}" + ("" if agent else f" ({MANUAL_LABEL})") for i, agent in created]
    lines.append(PLAN_END)
    api("PATCH", f"/issues/{nr}", {"body": (parent.get("body") or "").rstrip() + "\n\n" + "\n".join(lines) + "\n"})

    auto = sum(1 for _, a in created if a)
    comment(nr, f"**Plan angelegt:** {len(created)} Teilaufgaben ({auto} fuer den Agenten, "
                f"{len(created) - auto} manuell), Branch `{branch}`.\n\n"
                + "\n".join(f"- #{i['number']} {i['title']}" + ("" if a else " – manuell") for i, a in created)
                + "\n\nTeilaufgaben pruefen und bei Bedarf anpassen, dann das Label **`ai:run`** setzen. "
                  "Der Agent arbeitet sie nacheinander ab und legt am Ende einen Pull Request an.")
    return 0


# --- Kette -------------------------------------------------------------------------------------

def set_checked(parent_nr, body, done):
    """Hakt die Teilaufgaben in done ab; liefert den neuen Text."""
    new = CHECK_RE.sub(lambda m: m.group(1) + ("x" if int(m.group(4)) in done else m.group(2)) + m.group(3)
                       + m.group(4), body)
    if new != body:
        api("PATCH", f"/issues/{parent_nr}", {"body": new})
    return new


def dispatch(nr, variant):
    ref = os.environ.get("CALLER_WORKFLOW_REF", "")
    m = re.search(r"\.github/workflows/([^@]+)@", ref)
    workflow = m.group(1) if m else "ai-agent.yml"
    api("POST", f"/actions/workflows/{urllib.parse.quote(workflow)}/dispatches",
        {"ref": os.environ["DEFAULT_BRANCH"], "inputs": {"issue": str(nr), "variant": variant}})


def ensure_pr(parent, branch):
    owner = os.environ["GITHUB_REPOSITORY"].split("/")[0]
    q = urllib.parse.urlencode({"head": f"{owner}:{branch}", "state": "open"})
    found = api("GET", f"/pulls?{q}") or []
    if found:
        return found[0]["html_url"]
    body = parent.get("body") or ""
    i = body.find(PLAN_START)
    checklist = "\n".join(l for l in body[i:].splitlines() if l.lstrip().startswith("- [")) if i >= 0 else ""
    pr = api("POST", "/pulls", {
        "base": os.environ["DEFAULT_BRANCH"], "head": branch,
        "title": f"Agent: {parent['title']}",
        "body": f"Automatisch erstellt vom AI Coding Agent: alle Teilaufgaben von #{parent['number']} sind "
                f"erledigt.\n\n{checklist}\n\nCloses #{parent['number']}\n"})
    return pr["html_url"]


def advance(parent_nr):
    """Naechste offene Teilaufgabe starten, an einer manuellen warten oder am Ende den PR anlegen."""
    parent = api("GET", f"/issues/{parent_nr}")
    body = parent.get("body") or ""
    meta = plan_meta(body)
    if not meta:
        comment(parent_nr, "Dieses Issue hat keinen Plan. Zuerst mit `ai:plan` oder `@claude /plan` planen lassen.")
        return 1
    order = [int(m.group(4)) for m in CHECK_RE.finditer(body[body.find(PLAN_START):])]
    closed, nxt = set(), None
    for nr in order:
        sub = api("GET", f"/issues/{nr}")
        if sub["state"] == "closed":
            closed.add(nr)
            continue
        nxt = sub
        break
    set_checked(parent_nr, body, closed)
    if nxt is None:
        try:
            url = ensure_pr(parent, meta.get("branch", branch_of(parent_nr)))
        except ApiError as exc:
            if exc.code != 422:
                raise
            comment(parent_nr, "**Alle Teilaufgaben erledigt**, aber der Branch enthaelt keine Aenderungen "
                               "gegenueber dem Standard-Branch; kein Pull Request.")
            return 0
        comment(parent_nr, f"**Alle Teilaufgaben erledigt.** Pull Request: {url}")
        return 0
    if any(l["name"] == MANUAL_LABEL for l in nxt.get("labels", [])):
        comment(parent_nr, f"Die Kette wartet auf #{nxt['number']} ({nxt['title']}), die ein Mensch erledigt. "
                           "Danach das Issue schliessen und hier erneut `ai:run` setzen.")
        return 0
    try:
        dispatch(nxt["number"], meta.get("variant", "claude"))
    except ApiError as exc:
        hint = (" Die Aufrufdatei `.github/workflows/ai-agent.yml` braucht dafuer `actions: write` unter "
                "`permissions:` (siehe Vorlage in protronic/ai-agent)." if exc.code in (403, 404) else "")
        comment(parent_nr, f"#{nxt['number']} konnte nicht gestartet werden: `{exc}`.{hint}")
        return 1
    print(f"Gestartet: #{nxt['number']} ({nxt['title']})")
    return 0


def start_chain():
    nr = int(os.environ["ISSUE_NR"])
    remove_label(nr, "ai:run")
    return advance(nr)


def sub_done():
    # Nur Laeufe, die die Kette gestartet hat. Ein Kommentar im Sub-Issue (Nachbesserung, Rueckfrage)
    # schliesst nichts; der Mensch schliesst das Sub-Issue selbst, ai:run hakt es dann ab.
    if os.environ.get("CONTINUE") != "true":
        print("Nicht von der Kette gestartet: nichts zu tun")
        return 0
    nr, parent_nr = int(os.environ["ISSUE_NR"]), int(os.environ["PARENT"])
    status = os.environ.get("STATUS", "error")
    if status != "success":
        comment(parent_nr, f"**Kette angehalten** bei #{nr} (Ergebnis: {status}). Teilaufgabe pruefen; zum "
                           f"Weitermachen hier erneut `ai:run` setzen, zum Ueberspringen #{nr} vorher schliessen.")
        return 0
    api("PATCH", f"/issues/{nr}", {"state": "closed", "state_reason": "completed"})
    return advance(parent_nr)


if __name__ == "__main__":
    mode = os.environ.get("CHAIN_MODE", "")
    commands = {"plan": create_plan, "run": start_chain, "sub": sub_done}
    if mode not in commands:
        sys.exit(f"CHAIN_MODE muss plan, run oder sub sein, nicht '{mode}'")
    try:
        sys.exit(commands[mode]())
    except ApiError as exc:
        print(f"::error::{exc}")
        sys.exit(1)
