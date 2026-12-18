# protronic/ai-agent

Zentraler KI-Coding-Agent für die Repos der Organisation **protronic**. Workflow, Agent-Skript,
Modelle, Limits und Labels stehen nur hier. Jedes Repo ruft den Workflow mit einer kurzen Datei
auf, in der nur seine Auslöser und sein Setup stehen.

## Benutzen

Ein **Label** am Issue oder ein **Kommentar** in einem Issue oder Pull Request startet den Agenten:

| Label / Kommentar | Hauptagent | `worker` | `worker-fast` | max. Schritte Hauptagent |
|---|---|---|---|---|
| `ai:claude` / `@claude …` | Claude Fable 5.2 (plant, verteilt, prüft) | Mistral 5 Flash (`max`) | DeepSeek V4.1 Flash (1017, `max`) | 300 |
| `ai:claude-opus` / `@claude-opus …` | Claude Opus 5.5 | Claude Sonnet 5.5 | Claude Haiku 5.5 | 300 |
| `ai:mistral` / `@mistral …` | Mistral Large 4 (`high`) | Mistral Large 4 (`high`) | Mistral Large 4 (`low`) | 600 |
| `ai:mistral-glm` / `@mistral-glm …` | GLM-5.4 (`max`) | GLM-5.4 (`max`) | DeepSeek V4.1 Flash (1017, `max`) | 600 |
| `ai:mistral-ds` / `@mistral-ds …` | DeepSeek V4.1 Flash (1017, `max`) | DeepSeek V4.1 Flash (1017, `max`) | – | 600 |

In Klammern steht die Denkstufe (`reasoning_effort`), bei DeepSeek davor die Modellversion
(`deepseek-v4-1-flash-1017`). Die Mistral-Modelle denken auf ihrer höchsten Stufe; bei Mistral Large 4
ist das `high`, `xhigh` und `max` lehnt die Mistral-API dort ab. Die Claude-Modelle nutzen die
Standardstufe von Claude Code. `ai:mistral-ds` hat keinen `worker-fast`, er wäre gleich dem `worker`.
Das frühere `ai:mistral-large` / `@mistral-large` startet weiterhin `ai:mistral` (Mistral Large 4),
das Label wird aber nicht mehr angelegt.

Bei `ai:claude` ändert Fable selbst keine Dateien (Edit und Write sind für den Hauptagenten gesperrt): Es schneidet den Auftrag, beauftragt Worker, prüft ihre Ergebnisse mit Build und Tests und lässt nachbessern. Abschalten pro Repo mit `claude-delegate: false` in der Aufrufdatei.

Jeder Worker hat bis zu 200 eigene Schritte; der Job läuft höchstens 300 Minuten.
Mistral 5 Flash (`mistral-5-0-flash`), GLM-5.4, DeepSeek V4.1 Flash (1017) und Mistral Large 4 laufen über die Mistral-API.

- Labels setzen kann, wer mindestens Triage-Rechte hat; per Kommentar starten nur Org-Mitglieder und Collaborators.
- Ohne Label oder Kommentar: **Actions → AI Coding Agent → Run workflow** mit Issue-Nummer und Variante (braucht Schreibrechte).
- Status am Issue: `in progress` während des Laufs, danach `ai:done`, `ai:partial` (Schrittlimit erreicht oder ein Worker ohne Ergebnis, Teilergebnis als Entwurfs-PR) oder `ai:failed`. Zum erneuten Starten das Label wieder setzen.
- **Issue:** Branch `ai/issue-<nr>-<run>`, Pull Request, Zusammenfassung als Kommentar.
- **Pull Request:** Commit auf den PR-Branch, Zusammenfassung als Kommentar.
- Änderungen unter `.github/` werden nie mitcommittet.
- Pull Requests und Pushes mit dem `GITHUB_TOKEN` starten keine anderen Workflows. Für CI den PR
  einmal schließen und wieder öffnen.

### Große Aufträge: planen und Teilaufgaben abarbeiten

1. **Planen:** Label `ai:plan` am Issue (plant mit `ai:claude`) oder Kommentar `@<agent> /plan …`, z. B.
   `@claude-opus /plan nur Phase 1`. Der Agent ändert nichts, sondern zerlegt den Auftrag in höchstens 12
   Teilaufgaben (`max-sub-issues`). Vorhandene Arbeitspakete im Issue übernimmt er, erledigte (`[x]`)
   lässt er weg. Er schneidet die Teilaufgaben bewusst nicht zu fein: Jede ist ein Ergebnis, das sich
   als Ganzes prüfen lässt, und unabhängige Teile darin stehen unter „Parallele Teile“, damit der Lauf
   sie an mehrere Worker verteilt. Daraus werden **Sub-Issues** des Haupt-Issues, dazu der Branch `ai/issue-<nr>` und eine
   Checkliste „Umsetzungsplan“ in der Beschreibung. Teilaufgaben, die kein Agent erledigen kann (Abnahme
   auf dem Server, Kontoeinstellungen, anderes Repository), bekommen das Label `ai:manual`.
2. **Prüfen:** Sub-Issues lesen und bei Bedarf ändern, schließen oder ergänzen (neue Teilaufgaben als
   `- [ ] #<nr>` in die Checkliste schreiben und `<!-- ai-agent: parent=<haupt-nr> -->` in ihre Beschreibung).
3. **Abarbeiten:** Label `ai:run` am Haupt-Issue. Die Sub-Issues laufen **nacheinander** mit der
   Variante aus dem Plan; jedes setzt auf `ai/issue-<nr>` auf, pusht dorthin, wird abgehakt und
   geschlossen und startet das nächste. An einem `ai:manual`-Sub-Issue wartet die Kette, bis ein Mensch es
   schließt und erneut `ai:run` setzt; ebenso nach einem Fehler oder Schrittlimit.
4. **Abschluss:** Sind alle Sub-Issues geschlossen, legt der Agent einen Pull Request
   `ai/issue-<nr>` → Standard-Branch an („Closes #<nr>“).

Ein Kommentar `@claude …` in einem Sub-Issue arbeitet ebenfalls auf dem gemeinsamen Branch (z. B. zum
Nachbessern nach einem Halt), schließt das Sub-Issue aber nicht und schiebt die Kette nicht weiter: Passt
das Ergebnis, das Sub-Issue selbst schließen und `ai:run` setzen. Die Aufrufdatei braucht `actions: write` (siehe Vorlage), sonst meldet die Kette,
dass sie die nächste Teilaufgabe nicht starten kann.

## Einstellungen ändern

Alles steht in diesem Repo und gilt nach dem Merge auf `main` beim nächsten Lauf in allen Repos:

| Was | Wo |
|---|---|
| Modelle, Schrittlimits | Standardwerte der Eingaben oben in `.github/workflows/ai-agent.yml` |
| Variante → Modelle, Denkstufen je Modell | Schritt „Modell bestimmen“ |
| Proxy-Zuordnung (LiteLLM) | Schritt „LiteLLM-Proxy starten“ |
| Labels (Name, Farbe, Beschreibung) | `AI_LABELS` in `.github/workflows/ai-agent.yml` |
| Auftragstext und Regeln für den Agenten, Worker | `scripts/ai_agent.py` |
| Versionen (Agent SDK, LiteLLM) | Schritte „Agent SDK installieren“ und „LiteLLM-Proxy starten“ |

Ein einzelnes Repo kann jede Eingabe in seiner Aufrufdatei unter `with:` überschreiben
(z. B. `max-turns: 150`).

**Vor dem Merge testen:** Ein Fehler auf `main` trifft alle Repos gleichzeitig. Änderung auf einen
Branch pushen und in einem Repo auf einem eigenen Branch eine temporäre Aufrufdatei mit
`on: push`, `uses: protronic/ai-agent/.github/workflows/ai-agent.yml@<branch>` und
`issue-number: "<Test-Issue>"` anlegen. Das Agent-Skript kommt immer aus demselben Commit wie der Workflow.

`main` in diesem Repo bestimmt, was in allen Repos mit `CLAUDE_API_KEY` und `MISTRAL_API_KEY`
läuft. Schreibrechte hier entsprechend knapp halten und `main` schützen.

## Neues Repo anbinden

1. `workflow-templates/ai-agent.yml` nach `.github/workflows/ai-agent.yml` des Repos kopieren und
   den Block „Setup dieses Repos“ anpassen:

   ```yaml
       with:
         issue-number: ${{ inputs.issue }}
         variant: ${{ inputs.variant }}
         fetch-depth: 0            # z. B. wenn der Build `git describe --tags` braucht
         node-version: "22"
         dotnet-version: "8.0.x"
         setup: |
           npm install --no-audit --no-fund
   ```

2. `CLAUDE.md` mit Projektbeschreibung, Build- und Testbefehlen und Regeln anlegen; der Agent liest sie bei jedem Lauf.
3. Einmal **Actions → AI Coding Agent → Run workflow** ohne Issue-Nummer ausführen: Das legt die Labels an.
   Bereits angebundene Repos ergänzen in ihrer Aufrufdatei `actions: write` unter `permissions:`, wenn sie
   `ai:run` nutzen wollen.

Voraussetzungen: Die Org-Secrets `CLAUDE_API_KEY` und `MISTRAL_API_KEY` müssen für das Repo gelten
(im Free-Plan nur öffentliche Repos; private Repos brauchen die Secrets am Repo selbst), und in der
Organisation muss „Allow GitHub Actions to create and approve pull requests“ eingeschaltet sein.

Optional für Recherche: Org-Secret `AI_AGENT_READ_TOKEN`, ein fine-grained PAT nur zum Lesen
(Resource owner `protronic`, „Only select repositories“, Rechte Contents, Issues und Pull requests:
read). Der Agent bekommt es als `GH_TOKEN` und kann damit `gh search`, `gh api` und `gh repo clone`
für öffentliche Repos und die freigegebenen Org-Repos nutzen. Ohne das Secret recherchiert er nur
über WebFetch, `git clone` und `curl` in öffentlichen Quellen. Das Job-Token bekommt der Agent nie,
weil es schreiben darf. Abgelaufene Tokens rechtzeitig erneuern.

## Aufbau

Der Hauptagent zerlegt größere Aufträge in unabhängige Teilaufgaben und startet dafür mehrere
Subagenten gleichzeitig (Claude Agent SDK, `agents`): `worker` für die Umsetzung, `worker-fast`
(wo vorhanden) für einfache oder mechanische Teile. Der Agent SDK kennt nur eine Basis-URL; deshalb
ordnet ein LiteLLM-Proxy, der nur im Job auf 127.0.0.1 läuft, die Modelle zu (Fable → Anthropic,
Worker → Mistral). `ai:claude-opus` spricht direkt mit der Anthropic-API.

Unter jedem Ergebnis steht, wie viele Schritte und Subagenten der Lauf hatte, und darunter die Tokens
je Rolle und Modell: Eingabe (mit dem Anteil aus dem Cache) und Ausgabe, wie der Agent SDK sie zählt.
Die Zeile entsteht auch über den LiteLLM-Proxy. Unter `worker` zählen auch die kleinen Anfragen, mit
denen WebFetch eine Seite zusammenfasst, weil die CLI dafür das Worker-Modell nimmt. Im Log steht
dieselbe Aufstellung in der letzten JSON-Zeile des Schritts „Agent ausfuehren“ (`tokens`).

- `.github/workflows/ai-agent.yml` – zentraler Workflow (`workflow_call`)
- `scripts/ai_agent.py` – Agent-Skript (Claude Agent SDK), auch Planen und Teilaufgaben
- `scripts/github_plan.py` – Sub-Issues anlegen, Kette weiterschieben, Pull Request am Ende
- `workflow-templates/ai-agent.yml` – Aufrufdatei zum Kopieren
