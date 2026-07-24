#!/bin/bash
# Start both the admin backend and Discord bot

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# --- Configuration ---
export API_BASE_URL="${API_BASE_URL:-http://localhost:8000}"
export SITE_URL="${SITE_URL:-https://deltaforcetools.gg}"
# DISCORD_BOT_TOKEN must be set externally

echo "=== DeltaForce Tools Backend + Bot ==="
echo "API URL:  $API_BASE_URL"
echo "Site URL: $SITE_URL"
echo ""

# Check if we need to import initial data
if [ ! -f "$SCRIPT_DIR/data/deltaforce.db" ]; then
    echo "No database found. Importing initial data from deltaforcetools.gg..."
    python3 "$SCRIPT_DIR/import_data.py"
    echo ""
fi

# Start admin backend
echo "Starting admin backend on port 8000..."
uvicorn admin:app --host 0.0.0.0 --port 8000 --dir "$SCRIPT_DIR" &
ADMIN_PID=$!
echo "Admin PID: $ADMIN_PID"
echo "Admin panel: http://localhost:8000"
echo "API endpoint: http://localhost:8000/api/builds"
echo ""

# Wait for backend to be ready
sleep 3

# Start Discord bot
if [ -n "$DISCORD_BOT_TOKEN" ]; then
    echo "Starting Discord bot..."
    python3 "$SCRIPT_DIR/bot.py" &
    BOT_PID=$!
    echo "Bot PID: $BOT_PID"
else
    echo "WARNING: DISCORD_BOT_TOKEN not set. Skipping bot start."
    echo "Set it with: export DISCORD_BOT_TOKEN='your-token'"
    echo "Then run: python3 bot.py"
fi

echo ""
echo "=== All services started ==="
echo "Admin panel: http://localhost:8000"
echo "Press Ctrl+C to stop all services"

# Wait for all background processes
wait
