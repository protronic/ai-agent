# protronic/ai-agent

Wiederverwendbarer KI-Coding-Agent für die Repos der Organisation **protronic**.

## AI Coding Agent (`@claude` / `@mistral`)

Ein **Label** am Issue oder ein **Kommentar** in einem Issue/PR startet einen Coding-Agenten:

| Label / Kommentar | Modell | Secret (Org) | max. Schritte |
|---|---|---|---|
| `ai:claude` / `@claude …` | Claude Sonnet 5.5 (Python Claude Agent SDK) | `CLAUDE_API_KEY` | 150 |
| `ai:claude-opus` / `@claude-opus …` | Claude Opus 5.5 | `CLAUDE_API_KEY` | 150 |
| `ai:mistral` / `@mistral …` | GLM-5.3, von Mistral in der EU gehostet | `MISTRAL_API_KEY` | 300 |
| `ai:mistral-large` / `@mistral-large …` | Mistral Large 4 | `MISTRAL_API_KEY` | 300 |

Mistral-Modelle laufen über einen LiteLLM-Proxy, der nur im Job auf 127.0.0.1 läuft.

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

Weitere Eingaben: `max-turns` (Claude, Standard 150), `max-turns-mistral` (Standard 300), `claude-model`, `claude-opus-model`, `mistral-model` (Standard `mistral/zai-glm-5-3`), `mistral-large-model` (Standard `mistral/mistral-large-4`), `agent-ref` (Ref dieses Repos für das Agent-Skript).

Projektregeln (Build- und Testbefehle, Stil, Verbote) gehören in die `CLAUDE.md` des
jeweiligen Repos; der Agent liest sie bei jedem Lauf.

### Dateien

- `.github/workflows/ai-agent.yml` – wiederverwendbarer Workflow (`workflow_call`)
- `scripts/ai_agent.py` – Agent-Skript (Claude Agent SDK)
- `workflow-templates/` – Vorlage zum Kopieren bzw. für `protronic/.github`
