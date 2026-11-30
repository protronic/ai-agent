# protronic/ai-agent

Wiederverwendbarer KI-Coding-Agent für die Repos der Organisation **protronic**.

## AI Coding Agent (Labels `ai:…` / Kommentare `@…`)

Ein **Label** am Issue oder ein **Kommentar** in einem Issue/PR startet einen Coding-Agenten:

| Label / Kommentar | Hauptagent | `worker` | `worker-fast` | max. Schritte Hauptagent |
|---|---|---|---|---|
| `ai:claude` / `@claude …` | Claude Fable 5.2 (plant, verteilt, prüft) | DeepSeek V4.1 Flash 1017 | – | 300 |
| `ai:claude-opus` / `@claude-opus …` | Claude Opus 5.5 | Claude Sonnet 5.5 | Claude Haiku 5.5 | 300 |
| `ai:mistral` / `@mistral …` | GLM-5.3 | GLM-5.3 | DeepSeek V4.1 Flash 1017 | 600 |
| `ai:mistral-large` / `@mistral-large …` | Mistral Large 4 | Mistral Large 4 | DeepSeek V4.1 Flash 1017 | 600 |

Jeder Worker hat zusätzlich bis zu 200 eigene Schritte; der Job läuft höchstens 300 Minuten.
GLM-5.3, DeepSeek V4.1 Flash und Mistral Large 4 laufen über die Mistral-API (von Mistral gehostet).

Der Hauptagent zerlegt größere Aufträge in unabhängige Teilaufgaben und startet dafür mehrere Subagenten
gleichzeitig (Claude Agent SDK, `agents`): `worker` für die Umsetzung, `worker-fast` (wo vorhanden) für einfache
oder mechanische Teile. Secrets (Org): `CLAUDE_API_KEY`, `MISTRAL_API_KEY`. Der Agent SDK kennt nur eine
Basis-URL; deshalb ordnet ein LiteLLM-Proxy, der nur im Job auf 127.0.0.1 läuft, die Modelle zu
(Fable → Anthropic, Worker → Mistral). `ai:claude-opus` spricht direkt mit der Anthropic-API.

- Labels setzen kann nur, wer mindestens Triage-Rechte hat; per Kommentar nur Org-Mitglieder und Collaborators.
- Status am Issue: `in progress` während des Laufs, danach `ai:done`, `ai:partial` (Schrittlimit erreicht, Teilergebnis als Entwurfs-PR) oder `ai:failed`. Zum erneuten Starten das Label wieder setzen.
- **Issue:** Branch `ai/issue-<nr>-<run>`, Pull Request, Zusammenfassung als Kommentar.
- **Pull Request:** Commit auf den PR-Branch, Zusammenfassung als Kommentar.
- Änderungen unter `.github/` werden nie mitcommittet.
- PRs/Pushes mit dem `GITHUB_TOKEN` starten keine anderen Workflows. Für CI den PR
  einmal schließen und wieder öffnen.

### In ein Repo einbauen

`workflow-templates/ai-agent.yml` nach `.github/workflows/ai-agent.yml` des Repos kopieren
und den Block `with:` anpassen. (Liegt der Ordner `workflow-templates/` zusätzlich im
Org-Repo `protronic/.github`, bietet GitHub die Vorlage unter **Actions → New workflow** an.)

```yaml
    with:
      fetch-depth: 0            # z. B. wenn der Build `git describe --tags` braucht
      node-version: "22"
      dotnet-version: "8.0.x"
      setup: |
        npm install --no-audit --no-fund
```

Weitere Eingaben: `max-turns` (Claude-Varianten, Standard 300), `max-turns-mistral` (Standard 600), `max-turns-worker` (Standard 200), `claude-model` (Standard `claude-fable-5-2`), `claude-worker-model` (Standard `mistral/deepseek-v4-1-flash-1017`), `claude-opus-model`, `subagent-model` und `fast-subagent-model` (Worker von `ai:claude-opus`), `mistral-model` (Standard `mistral/zai-glm-5-3`), `fast-worker-model` (Standard `mistral/deepseek-v4-1-flash-1017`), `mistral-large-model` (Standard `mistral/mistral-large-4`), `agent-ref` (Ref dieses Repos für das Agent-Skript).

Projektregeln (Build- und Testbefehle, Stil, Verbote) gehören in die `CLAUDE.md` des
jeweiligen Repos; der Agent liest sie bei jedem Lauf.

### Dateien

- `.github/workflows/ai-agent.yml` – wiederverwendbarer Workflow (`workflow_call`)
- `scripts/ai_agent.py` – Agent-Skript (Claude Agent SDK)
- `workflow-templates/` – Vorlage zum Kopieren bzw. für `protronic/.github`
