# protronic/ai-agent

Wiederverwendbarer KI-Coding-Agent für die Repos der Organisation **protronic**.

## AI Coding Agent (`@claude` / `@mistral`)

Ein **Label** am Issue oder ein **Kommentar** in einem Issue/PR startet einen Coding-Agenten:

| Label / Kommentar | Modell | Secret (Org) |
|---|---|---|
| `ai:claude` / `@claude …` | Claude (Python Claude Agent SDK) | `CLAUDE_API_KEY` |
| `ai:mistral` / `@mistral …` | GLM-5.3, von Mistral in der EU gehostet, über einen jobinternen LiteLLM-Proxy | `MISTRAL_API_KEY` |

- Labels setzen kann nur, wer mindestens Triage-Rechte hat; per Kommentar nur Org-Mitglieder und Collaborators.
- Status am Issue: `in progress` während des Laufs, danach `ai:done` bzw. `ai:failed`. Zum erneuten Starten das Label wieder setzen.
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

Weitere Eingaben: `max-turns` (Claude, Standard 60), `max-turns-mistral` (Standard 80), `mistral-model` (Standard
`mistral/zai-glm-5-3`; Alternativen z. B. `mistral/mistral-large-4`, `mistral/devstral-latest`), `agent-ref` (Ref dieses Repos für das Agent-Skript).

Projektregeln (Build- und Testbefehle, Stil, Verbote) gehören in die `CLAUDE.md` des
jeweiligen Repos; der Agent liest sie bei jedem Lauf.

### Dateien

- `.github/workflows/ai-agent.yml` – wiederverwendbarer Workflow (`workflow_call`)
- `scripts/ai_agent.py` – Agent-Skript (Claude Agent SDK)
- `workflow-templates/` – Vorlage zum Kopieren bzw. für `protronic/.github`
