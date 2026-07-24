# DeltaForce Tools — Discord Bot + Admin Backend

A system for managing and serving Delta Force weapon loadout codes via Discord bot, with a web admin panel for data management.

## Architecture

```
Admin Panel (Web)  →  SQLite DB  →  API Endpoint  →  Discord Bot
     ↑                                              ↓
  You add/edit builds                     Users query via /loadout etc.
```

## Features

**Admin Panel (port 8000):**
- Add/edit/delete weapon builds with image upload
- Toggle builds active/inactive (inactive = hidden from Discord bot)
- Tag builds (Meta, Recommended, etc.)
- Sort order control
- Dark theme UI matching Delta Force style

**Discord Bot:**
- `/loadout <weapon>` — Search loadout codes (e.g. `/loadout CI-19`)
- `/loadout <weapon> mode:warfare` — Filter by game mode
- `/popular` — Show top builds
- `/daily` — Link to daily codes
- `/auction` — Link to auction tracker
- `/map` — Link to 3D map
- Auto-detect weapon queries in chat ("best AKM build?" → auto-reply)

**API:**
- `GET /api/builds` — List all active builds
- `GET /api/builds?weapon=AKM` — Search by name
- `GET /api/builds?mode=Operations` — Filter by mode
- `GET /api/builds/{id}` — Get single build

## Quick Start

1. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

2. Import initial data from deltaforcetools.gg (optional):
   ```
   python import_data.py
   ```
   Or add builds manually via the admin panel.

3. Start the admin backend:
   ```
   uvicorn admin:app --host 0.0.0.0 --port 8000
   ```

4. Open admin panel: http://localhost:8000
   - Add weapon builds with loadout code, tags, and images
   - Upload weapon screenshots/images for Discord embed display

5. Configure and start the Discord bot:
   ```
   export DISCORD_BOT_TOKEN='your-bot-token'
   export API_BASE_URL='http://localhost:8000'  # or your deployed backend URL
   export SITE_URL='https://deltaforcetools.gg'
   python bot.py
   ```

## Discord Bot Setup

1. Go to https://discord.com/developers/applications
2. Create Application → Bot → Copy Token
3. Enable **Message Content Intent** in Bot settings
4. Generate OAuth2 URL with permissions:
   - Send Messages
   - Use Slash Commands
   - Embed Links
   - Attach Files
5. Invite bot to your server

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `DISCORD_BOT_TOKEN` | (required) | Discord bot token |
| `API_BASE_URL` | `http://localhost:8000` | Admin backend URL |
| `SITE_URL` | `https://deltaforcetools.gg` | Website URL for links |

## Deployment

For production, deploy the admin backend on a VPS and point the bot's `API_BASE_URL` to it:

```bash
# Backend (with HTTPS via nginx)
uvicorn admin:app --host 0.0.0.0 --port 8000

# Bot (can run on same or different server)
export API_BASE_URL='https://your-domain.com'
export DISCORD_BOT_TOKEN='...'
python bot.py
```

Or use Docker:
```bash
docker build -t deltaforce-bot .
docker run -e DISCORD_BOT_TOKEN=... -e API_BASE_URL=... deltaforce-bot
```

## Data Management

All data is in SQLite: `data/deltaforce.db`
Images are stored in: `data/uploads/`

- Add builds via admin panel (recommended)
- Or use `import_data.py` to seed from deltaforcetools.gg
- Toggle active/inactive to control what appears in Discord
- Upload images that appear in Discord embeds
