"""Coding-Agent fuer Issue-/PR-Kommentare (aufgerufen von .github/workflows/ai-agent.yml).

Liest das GitHub-Ereignis (Label am Issue oder Kommentar), baut daraus den Auftrag und laesst den Claude Agent SDK
im ausgecheckten Repo arbeiten. Das Modell kommt aus der Umgebung:
  - ai:claude / ai:claude-opus -> Claude Sonnet 5.5 bzw. Opus 5.5 ueber ANTHROPIC_API_KEY
  - ai:mistral / ai:mistral-large -> GLM-5.3 bzw. Mistral Large 4 (Mistral) ueber ANTHROPIC_BASE_URL (lokaler LiteLLM-Proxy)
Committen, Pushen und Kommentieren uebernimmt der Workflow, nicht der Agent.
Die Zusammenfassung landet in $RUNNER_TEMP/agent_result.md.
"""

import asyncio
import json
import os
import sys

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
    query,
)


def build_prompt(event: dict) -> str:
    issue = event["issue"]
    comment = event.get("comment")
    is_pr = bool(issue.get("pull_request"))
    art = "Pull Request" if is_pr else "Issue"
    base = event["repository"].get("default_branch", "main")
    pr_hint = (
        f"- Der Branch dieses Pull Requests ist ausgecheckt. Die bisherigen Aenderungen siehst du mit "
        f"`git diff origin/{base}...HEAD`.\n"
        if is_pr
        else "- Ein neuer Branch fuer dieses Issue ist ausgecheckt.\n"
    )
    if comment:
        trigger = f"Kommentar von @{comment['user']['login']}, der dich aufgerufen hat:\n{comment['body']}"
    elif event.get("label"):
        who = (event.get("sender") or {}).get("login", "?")
        trigger = (f"@{who} hat das Label \"{event['label']['name']}\" gesetzt und dich damit beauftragt; "
                   "der Auftrag steht in Titel und Beschreibung oben.")
    else:
        trigger = f"Das Issue wurde von @{issue['user']['login']} eroeffnet; der Auftrag steht in Titel und Beschreibung oben."
    return f"""Du arbeitest als Coding-Agent im Repository {os.environ.get('GITHUB_REPOSITORY', '')}.
Das Arbeitsverzeichnis ist der Checkout des Repositorys.

Auftrag aus {art} #{issue['number']}: "{issue['title']}"

Beschreibung des {art}s:
{issue.get('body') or '(keine Beschreibung)'}

{trigger}

Vorgehen:
{pr_hint}- Halte dich an CLAUDE.md bzw. AGENTS.md im Repository.
- Setze den Auftrag mit moeglichst kleinen, sauberen Aenderungen im Stil des Repos um.
- Baue und teste mit den Befehlen aus CLAUDE.md und behebe Fehler, bis alles gruen ist,
  soweit das in dieser Umgebung moeglich ist (keine Hardware, kein Flashen).
- Ist der Auftrag unklar, aendere nichts und formuliere stattdessen deine Rueckfragen.
- Fuehre KEINE git-Befehle aus, die committen, pushen, Branches wechseln oder die Historie aendern
  (kein git commit/push/checkout/reset/rebase). Das macht der Workflow. Aendere nichts unter .github/.
- Arbeite zielgerichtet: Du hast nur eine begrenzte Zahl an Schritten. Ist der Auftrag zu gross,
  setze einen sinnvollen, lauffaehigen Teil um und beschreibe den Rest als naechste Schritte.
- Gib keine Zugangsdaten oder Umgebungsvariablen aus.

Antworte zum Schluss mit einer kurzen Zusammenfassung auf Deutsch (Markdown):
was du geaendert hast, das Build-/Testergebnis und was ein Mensch noch pruefen muss.
"""


async def run() -> int:
    event_path = os.environ.get("AGENT_EVENT_PATH") or os.environ["GITHUB_EVENT_PATH"]
    with open(event_path, encoding="utf-8") as f:
        event = json.load(f)

    options = ClaudeAgentOptions(
        allowed_tools=["Read", "Edit", "Write", "Glob", "Grep", "Bash"],
        permission_mode="acceptEdits",
        setting_sources=["project"],
        max_turns=int(os.environ.get("MAX_TURNS", "40")),
        model=os.environ.get("AGENT_MODEL") or None,
        cwd=os.getcwd(),
    )

    last_text = ""
    result = None
    error = None
    try:
        async for msg in query(prompt=build_prompt(event), options=options):
            if isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock) and block.text.strip():
                        last_text = block.text
                        print(block.text, flush=True)
                    elif isinstance(block, ToolUseBlock):
                        print(f"[Tool] {block.name}: {json.dumps(block.input, ensure_ascii=False)[:300]}", flush=True)
            elif isinstance(msg, ResultMessage):
                result = msg
    except Exception as exc:  # z. B. Schrittlimit erreicht oder API-Fehler
        error = str(exc)
        print(f"[Fehler] {error}", flush=True)

    is_error = bool(error or result is None or result.is_error)
    summary = (result.result if result and result.result else last_text) or "(keine Zusammenfassung)"
    if error and "maximum number of turns" in error:
        summary = ("**Schrittlimit erreicht** – der Agent wurde vor dem Abschluss gestoppt. "
                   "Bisherige Aenderungen sind als Entwurfs-PR gesichert; zum Weitermachen im PR "
                   "`@claude` bzw. `@mistral` mit dem naechsten Teilschritt kommentieren.\n\n"
                   "Letzte Meldung des Agenten:\n\n" + (last_text or "(keine)"))
    elif error:
        summary = f"**Fehler:** `{error[:500]}`\n\nLetzte Meldung des Agenten:\n\n" + (last_text or "(keine)")
    cost = getattr(result, "total_cost_usd", None) if result else None
    turns = getattr(result, "num_turns", None) if result else None

    status = "success" if not is_error else ("partial" if error and "maximum number of turns" in error else "error")
    with open(os.path.join(os.environ.get("RUNNER_TEMP", "."), "agent_status"), "w", encoding="utf-8") as f:
        f.write(status)

    footer = []
    if turns is not None:
        footer.append(f"{turns} Schritte")
    # Kostenangabe nur fuer Claude; bei Mistral rechnet Claude Code mit Anthropic-Preisen (falsch).
    if cost and not os.environ.get("ANTHROPIC_BASE_URL"):
        footer.append(f"ca. {cost:.2f} $")
    with open(os.path.join(os.environ.get("RUNNER_TEMP", "."), "agent_result.md"), "w", encoding="utf-8") as f:
        f.write(summary.strip() + "\n")
        if footer:
            f.write("\n<sub>" + " · ".join(footer) + "</sub>\n")

    print(json.dumps({"is_error": is_error, "turns": turns, "cost": cost}), flush=True)
    return 1 if is_error else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(run()))
