# protronic/ai-agent

Zentraler KI-Coding-Agent für die Repos der Organisation **protronic**. Workflow, Agent-Skript,
Modelle, Limits und Labels stehen nur hier. Jedes Repo ruft den Workflow mit einer kurzen Datei
auf, in der nur seine Auslöser und sein Setup stehen.

## Benutzen

Ein **Label** am Issue oder ein **Kommentar** in einem Issue oder Pull Request startet den Agenten:

| Label / Kommentar | Hauptagent | `worker` | `worker-fast` | max. Schritte Hauptagent |
|---|---|---|---|---|
| `ai:claude` / `@claude …` | Claude Fable 5.2 (plant, verteilt, prüft) | GLM-5.4 (`max`) | DeepSeek V4.1 Flash (1017, `max`) | 300 |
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

Jeder Worker hat bis zu 200 eigene Schritte; der Job läuft höchstens 300 Minuten.
GLM-5.4, DeepSeek V4.1 Flash (1017) und Mistral Large 4 laufen über die Mistral-API.

- Labels setzen kann, wer mindestens Triage-Rechte hat; per Kommentar starten nur Org-Mitglieder und Collaborators.
- Ohne Label oder Kommentar: **Actions → AI Coding Agent → Run workflow** mit Issue-Nummer und Variante (braucht Schreibrechte).
- Status am Issue: `in progress` während des Laufs, danach `ai:done`, `ai:partial` (Schrittlimit erreicht, Teilergebnis als Entwurfs-PR) oder `ai:failed`. Zum erneuten Starten das Label wieder setzen.
- **Issue:** Branch `ai/issue-<nr>-<run>`, Pull Request, Zusammenfassung als Kommentar.
- **Pull Request:** Commit auf den PR-Branch, Zusammenfassung als Kommentar.
- Änderungen unter `.github/` werden nie mitcommittet.
- Pull Requests und Pushes mit dem `GITHUB_TOKEN` starten keine anderen Workflows. Für CI den PR
  einmal schließen und wieder öffnen.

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

Voraussetzungen: Die Org-Secrets `CLAUDE_API_KEY` und `MISTRAL_API_KEY` müssen für das Repo gelten
(im Free-Plan nur öffentliche Repos; private Repos brauchen die Secrets am Repo selbst), und in der
Organisation muss „Allow GitHub Actions to create and approve pull requests“ eingeschaltet sein.

## Aufbau

Der Hauptagent zerlegt größere Aufträge in unabhängige Teilaufgaben und startet dafür mehrere
Subagenten gleichzeitig (Claude Agent SDK, `agents`): `worker` für die Umsetzung, `worker-fast`
(wo vorhanden) für einfache oder mechanische Teile. Der Agent SDK kennt nur eine Basis-URL; deshalb
ordnet ein LiteLLM-Proxy, der nur im Job auf 127.0.0.1 läuft, die Modelle zu (Fable → Anthropic,
Worker → Mistral). `ai:claude-opus` spricht direkt mit der Anthropic-API.

- `.github/workflows/ai-agent.yml` – zentraler Workflow (`workflow_call`)
- `scripts/ai_agent.py` – Agent-Skript (Claude Agent SDK)
- `workflow-templates/ai-agent.yml` – Aufrufdatei zum Kopieren
