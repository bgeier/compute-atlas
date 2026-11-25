# compute-atlas dev container

Runs compute-atlas (Pythia's engine + Osiris + the atlas) in Docker so nothing but Docker Desktop and Ollama touches the Mac.

## Open it

In VS Code: **Reopen in Container**. Or from a terminal:

```bash
.devcontainer/compose up -d
```

Then open **http://localhost:3020/atlas** for the data center atlas, or **http://localhost:3020** for the Osiris globe.
Press **PYTHIA** at the bottom for the oracle deck, or **ASK** to chat. The engine API and
its docs are at http://localhost:8098/docs. (Ports 3020/8098 leave Pythia's 3010/8088 free.)

The app doesn't forecast when it starts (a local model keeps the GPU busy for minutes); the
deck shows the last forecasts until you press **Predict**. `BOOT_FORECAST=true` in `.env`
restores upstream's forecast-on-start.

Osiris runs as a production build: `run-app.sh` builds it on start (skipped when no source
changed) and serves it with `next start`, so pages load in well under a second. After editing
files in `integrations/osiris/`, restart the app to rebuild. For instant reloads while editing,
set `OSIRIS_MODE=dev` in `.env` (slower first loads; use `localhost`, not `127.0.0.1`). If the
build fails, the app falls back to the dev server and says so in the logs.

## What runs where

| Where | What |
|---|---|
| `app` container | Engine (`:8088`, published as `:8098`) + Osiris UI with `/atlas` (`:3000`, published as `:3020`) |
| `deps` container (one-shot) | `uv sync`, clones Osiris into `vendor/osiris`, applies the overlay, `npm ci` |
| Your Mac | Ollama only. Docker on macOS can't use the GPU, so the model stays on the host and the container calls `host.docker.internal:11434` |

Ports are bound to `127.0.0.1`, so Pythia isn't reachable from your network.

## The Osiris overlay

Pythia ships its UI as an overlay for [Osiris](https://github.com/simplifaisoul/osiris).
`apply-overlay.sh` copies the overlay's components and API routes into `vendor/osiris`, then
applies `osiris-overlay.patch`. INSTALL.md describes far more edits to Osiris's own files than
the overlay ships as code, so the patch wires up only part of them:

- a bottom bar with **PYTHIA** (oracle deck), **ASK** (chat) and the status/model picker
- the Global Health Score badge, and browser notifications for signal rules
- a tile-proxy fix (Carto rejects Osiris's old custom User-Agent)
- Osiris's analytics middleware disabled (it posted page views and visitor IPs to its author's server)

## Security

The engine API has no authentication, so it is fenced in instead:

- Ports are published on the Mac's loopback only, and Next.js telemetry is off.
- The engine only answers to known Host names (`ENGINE_ALLOWED_HOSTS`) and refuses
  cross-origin browser requests (`ENGINE_CORS_ORIGINS`, empty by default). The UI's
  `/api/engine` proxy applies the same checks. Together these stop a web page in your
  browser from driving the engine, directly or via DNS rebinding.
- `~/.ssh` is not mounted. The `pythia` MCP server hands agents text from feeds anyone can
  write (Manifold, Hacker News, news), so agents here must not be able to read keys.
  VS Code forwards your SSH agent for git; from a terminal, push from the Mac.

Not wired up: forecast rings on the globe, the new map layers, the market/headline tickers,
and the Filings/Contracts/Signals windows. The engine still ingests every feed.

Osiris is pinned to `OSIRIS_REF` (in `.env`), the last commit before Pythia's own last
commit. To change the patch, edit files in `vendor/osiris`, then:

```bash
git -C vendor/osiris diff -- src/app/page.tsx src/app/api/proxy-tiles/route.ts src/middleware.ts > .devcontainer/osiris-overlay.patch
```

## Settings

`.devcontainer/.env` (created from `.env.example` on first open) sets the ports, the model
(`LLM_MODEL`, any name from `ollama list`) and any engine setting from the repo's
`.env.example`. After changing it:

```bash
.devcontainer/compose up -d app
```

Logs: `.devcontainer/compose logs -f app`.

## Using Claude instead of Ollama

Uncomment the Claude block in `.devcontainer/.env` (`LLM_PROVIDER=anthropic`,
`LLM_MODEL=claude-haiku-5-5`, `ANTHROPIC_API_KEY`, `LLM_DAILY_BUDGET_USD`) and restart the app.
A forecast then takes seconds, costs about a cent with Haiku, and leaves the GPU alone. Feed
text and your ASK questions go to Anthropic.

Spend is capped two ways:

- **Engine (soft):** each call's token usage is priced and added to `runs/spend.json`. Once the
  day's total reaches `LLM_DAILY_BUDGET_USD` (default 1.00), the engine stops calling Claude
  until 00:00 UTC: forecasts fail with "daily LLM budget reached" and ASK answers with it. Calls
  already running finish, so it can overshoot by a few cents. See `curl -s localhost:8098/spend`.
- **Anthropic (hard):** make the key in its own Console workspace with a monthly spend limit,
  and leave credit auto-reload off.

The key only reaches the `app` container, not the dev container where agents run.
