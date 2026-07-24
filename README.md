# DeltaForce Tools — Discord Bot + Admin Backend

Weapon loadout-code manager for Delta Force, served through a Discord bot and a
web admin panel. **Rewritten in Node.js (Koa + TypeScript)** — the previous
Python (FastAPI + discord.py) implementation is archived under `python-legacy/`.

```
Discord Bot  ──┐
               ├──▶  Official API  (deltaforcetools.gg /api/weapon-loadouts)
Admin Panel   ──┘        ▲ Bearer-token auth, live data
     (read-only viewer)
```

## Tech Stack

| Layer        | Before            | Now                          |
|--------------|-------------------|------------------------------|
| Web / API    | FastAPI (Python)  | **Koa 2** (TypeScript)       |
| Discord Bot  | discord.py        | **discord.js v14**           |
| Templates    | Jinja2            | **Nunjucks**                 |
| Data Source  | SQLAlchemy+SQLite | **Official weapon-loadouts API** (live, read-only) |
| Language     | Python            | **TypeScript**               |

The bot and admin panel both read live data from the official API. There is **no
local database** — the previous `data/deltaforce.db` is no longer used (archived
under `data/` for reference only). `data/uploads/` remains for static assets.

## Features

**Admin Panel (port 8000) — read-only viewer**
- Browse live weapon builds from the API (weapon / game-mode filter)
- Shows loadout code, tags, image, author — dark Delta Force theme
- No add/edit/delete (API is read-only)

**Discord Bot** (slash commands)
- `/loadout <weapon>` — search loadout codes (e.g. `/loadout CI-19`); multi-result dropdown picker
- `/loadout <weapon> mode:Havoc Warfare` — filter by game mode
- `/popular` — top builds
- `/daily`, `/auction`, `/map` — promo links
- `/help` — list all commands
- Optional auto-reply when the bot is **@mentioned** with a weapon name (off by default — set `ENABLE_AUTO_REPLY=true`)

**Reliability & production hardening**
- Global error boundary on every interaction — failures show a friendly embed instead of "bot did not respond"
- Distinguishes API-down (service unavailable) from empty results (no matches)
- Per-user cooldown (`COOLDOWN_MS`) to prevent abuse
- Weapon images downloaded server-side (CDN has Referer hotlink protection) and attached as files
- Image and API requests have timeouts; transient API failures auto-retry
- `GET /health` endpoint for monitoring / Docker `HEALTHCHECK`
- Graceful shutdown on `SIGINT`/`SIGTERM`

**API**
- `GET /api/builds` — proxy to live API (`?weapon=`, `?mode=`, `?weapon_type=`) → `{ list, total }`
- `GET /health` — `{ status, uptime, bot: { connected, username, latency } }`

## Quick Start

```bash
npm install
cp .env.example .env   # fill in DISCORD_BOT_TOKEN / DISCORD_CLIENT_ID
npm run dev            # tsx watch src/index.ts
```

- Admin panel: http://localhost:8000
- Bot + API start together in one process.

Production build:

```bash
npm run build
npm run serve          # node dist/index.js
```

## Configuration (`.env`)

| Variable             | Default                  | Description                          |
|----------------------|--------------------------|--------------------------------------|
| `DISCORD_BOT_TOKEN`  | (required)               | Discord bot token                    |
| `DISCORD_CLIENT_ID`  | (required for register) | App/Client ID — registers slash cmds |
| `DISCORD_GUILD_ID`   | (optional)              | Guild ID for instant cmd registration|
| `PORT`               | `8000`                   | Admin/API port                       |
| `API_BASE_URL`       | `http://localhost:8000` | URL the admin panel's own API (proxy) |
| `SITE_URL`           | `https://deltaforcetools.gg` | Public site URL for embeds     |
| `API_TOKEN`          | (required)               | Bearer token for the official API      |
| `EXTERNAL_API_BASE`  | `https://deltaforcetools.gg` | Base URL of the official API |
| `ENABLE_AUTO_REPLY`  | `false`                  | Auto-reply on @mention + weapon name   |
| `COOLDOWN_MS`        | `3000`                   | Min gap between queries per user (ms)  |
| `REQUEST_TIMEOUT_MS` | `8000`                   | External API request timeout (ms)      |
| `IMAGE_TIMEOUT_MS`   | `8000`                   | Image download timeout (ms)            |
| `API_RETRIES`        | `1`                      | Retries on transient API failures      |

## Discord Bot Setup

1. Create an app at https://discord.com/developers/applications → Bot → copy token.
2. Enable **Message Content Intent** in Bot settings (only needed if `ENABLE_AUTO_REPLY=true`;
   note: for servers outside your dev guild Discord requires bot *verification* to use this intent).
3. Invite with: Send Messages, Use Slash Commands, Embed Links, Attach Files.
4. Set `DISCORD_BOT_TOKEN` and `DISCORD_CLIENT_ID`. For instant testing, also set
   `DISCORD_GUILD_ID` (commands then register to that server immediately).
5. Slash commands work in any server without verification. Only the optional @mention
   auto-reply needs the Message Content Intent.

## Docker

```bash
docker build -t deltaforce-bot .
docker run -e DISCORD_BOT_TOKEN=... -e DISCORD_CLIENT_ID=... -v $(pwd)/data:/app/data -p 8000:8000 deltaforce-bot
```

## Project Layout

```
src/
  config.ts     env + path resolution
  types.ts      WeaponBuild interface
  api.ts        official weapon-loadouts API client (Bearer auth)
  server.ts     Koa app: read-only admin pages + API proxy + static
  bot.ts        discord.js bot: commands + auto-reply
  index.ts      entry: starts both
templates/       nunjucks admin templates (read-only)
data/            archived SQLite DB + static uploads (reference only)
python-legacy/   original Python implementation (reference only)
```
