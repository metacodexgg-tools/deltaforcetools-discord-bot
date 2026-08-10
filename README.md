<div align="center">

# 🎯 DeltaForce Tools Bot

**The all-in-one Discord bot for Delta Force players — loadouts, daily codes, auction prices & interactive maps.**

[![Discord](https://img.shields.io/discord/1521399705786126367?color=5865F2&label=Discord&logo=discord&logoColor=white)](https://discord.gg/Y8Qbp64DZP)
[![Website](https://img.shields.io/badge/website-deltaforcetools.gg-22c55e?style=flat&logo=googlechrome&logoColor=white)](https://deltaforcetools.gg)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178c6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

</div>

---
<img width="483" height="646" alt="image" src="https://github.com/user-attachments/assets/0fd9b716-3340-4556-aa80-c2796a7bd640" />

## 🚀 Two Ways to Use This Bot

### Option A: Add the Official Bot (Zero Setup)

Click the button below to add the hosted **DeltaForce Tools Bot** to your server in seconds — no code, no hosting, no config.

<div align="center">

[![Add to Discord](https://img.shields.io/badge/Add_to_Discord-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://discord.com/oauth2/authorize?client_id=1521399705786126367&scope=bot%20applications.commands&permissions=117824)

</div>

> Every command reply includes a link back to [deltaforcetools.gg](https://deltaforcetools.gg) for deeper data (3D maps, price history, build guides).

### Option B: Self-Host the Bot

Clone this repo and run your own instance. The bot fetches live data from the same API — your data stays fresh.

```bash
git clone https://github.com/metacodexgg-tools/deltaforcetools-discord-bot.git
cd deltaforcetools-discord-bot
npm install
cp .env.example .env   # fill in your tokens
npm run dev
```

> **Note:** You'll need your own Discord bot token and an API token from deltaforcetools.gg. See [Configuration](#configuration-env) below.

---

## ✨ Features

| Command | Description |
|---------|-------------|
| `/loadout <weapon> [mode]` | Search weapon build codes (e.g. `/loadout CI-19`). Multi-result dropdown picker. |
| `/popular [mode]` | Top community loadouts right now. |
| `/daily` | Today's free redeem codes — updated daily at 08:00. |
| `/auction` | Real-time auction house price tracker. |
| `/map [map_name]` | 2D & 3D interactive maps (loot, extracts, spawns). |
| `/invite` | One-click link to add the bot to any server + live social proof. |
| `/stats` | Growth dashboard: server count, players reached, top-5 communities. |
| `/help` | List all commands. |

**Bonus:**
- 🔄 **Viral invite loop** — `/invite` is non-ephemeral, so the whole channel can see & click it
- 📊 **Growth dashboard** — built-in server leaderboard at `/growth`
- 🤖 **Auto welcome post** — bot posts a welcome message (with invite link) when joining a new server
- 🛡️ **Production-hardened** — rate limiting, error boundaries, image proxy, graceful shutdown

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|------------|
| Runtime | Node.js ≥ 20 |
| Language | TypeScript 5.7 |
| Discord SDK | discord.js v14 |
| Web Framework | Koa 2 |
| Templates | Nunjucks |
| Data Source | deltaforcetools.gg official API (live, read-only) |

---

## Quick Start (Self-Host)

### Prerequisites

1. A Discord bot application — create one at [Discord Developer Portal](https://discord.com/developers/applications)
2. Node.js 20+
3. An API token from deltaforcetools.gg

### Steps

```bash
# 1. Clone
git clone https://github.com/metacodexgg-tools/deltaforcetools-discord-bot.git
cd deltaforcetools-discord-bot

# 2. Install
npm install

# 3. Configure
cp .env.example .env
# Edit .env — fill in DISCORD_BOT_TOKEN, DISCORD_CLIENT_ID, API_TOKEN

# 4. Run (dev mode with hot reload)
npm run dev
```

### Production

```bash
npm run build
npm run serve
# Or use Docker:
docker build -t deltaforce-bot .
docker run -e DISCORD_BOT_TOKEN=... -e DISCORD_CLIENT_ID=... -e API_TOKEN=... \
  -v $(pwd)/data:/app/data -p 8000:8000 deltaforce-bot
```

---

## Configuration (`.env`)

| Variable | Default | Description |
|----------|---------|-------------|
| `DISCORD_BOT_TOKEN` | — | **Required.** Discord bot token |
| `DISCORD_CLIENT_ID` | — | **Required.** App/Client ID from Developer Portal |
| `DISCORD_GUILD_ID` | — | Optional. Guild ID for instant command registration (dev) |
| `API_TOKEN` | — | **Required.** Bearer token for deltaforcetools.gg API |
| `EXTERNAL_API_BASE` | `https://deltaforcetools.gg` | Official API base URL |
| `SITE_URL` | `https://deltaforcetools.gg` | Public site URL (shown in embed footers) |
| `SUPPORT_SERVER_URL` | — | Your community Discord invite link |
| `INVITE_PERMISSIONS` | `117824` | Permission bitfield for auto invite link |
| `PORT` | `8000` | Admin panel / API port |
| `ENABLE_AUTO_REPLY` | `false` | Auto-reply on @mention + weapon name |
| `COOLDOWN_MS` | `3000` | Min gap between queries per user |
| `REQUEST_TIMEOUT_MS` | `8000` | External API request timeout |
| `IMAGE_TIMEOUT_MS` | `8000` | Image download timeout |
| `API_RETRIES` | `1` | Retries on transient API failures |

---

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /api/builds` | Proxy to live API (`?weapon=`, `?mode=`, `?weapon_type=`) |
| `GET /api/guilds` | Fission leaderboard data (servers, members, top guilds) |
| `GET /growth` | HTML growth dashboard (server leaderboard) |
| `GET /health` | Health check for monitoring / Docker `HEALTHCHECK` |

---

## Project Layout

```
src/
  config.ts     env + path resolution + invite link generation
  types.ts      WeaponBuild interface
  api.ts        official weapon-loadouts API client (Bearer auth)
  server.ts     Koa app: admin pages + API proxy + /growth dashboard
  bot.ts        discord.js bot: commands + auto-reply + viral fission
  tracking.ts   guild/invite tracking persisted to data/guilds.json
  index.ts      entry: starts both server + bot
  status.ts     shared bot status singleton
templates/       nunjucks admin templates + growth.html
data/            guilds.json (fission data) + static uploads
python-legacy/   original Python implementation (reference only)
```

---

## Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

Areas we'd love help with:
- 🌍 Translations (i18n for bot responses)
- 🗺️ New map data / map features
- 📊 Analytics & dashboard improvements
- 🐛 Bug reports & feature requests

---

## License

[MIT](LICENSE) — free to use, modify, and distribute.

Powered by [deltaforcetools.gg](https://deltaforcetools.gg) — your go-to Delta Force tools site.

---

<div align="center">

**⭐ Star this repo if it helped you!**

[Website](https://deltaforcetools.gg) · [Discord](https://discord.gg/Y8Qbp64DZP) · [Report a Bug](../../issues)

</div>
