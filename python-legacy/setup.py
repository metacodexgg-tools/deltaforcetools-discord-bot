#!/usr/bin/env python3
"""
Setup script for DeltaForce Tools Discord Bot.
Run this once to generate all project files.
"""

import os
import sys

# Create directories
dirs = ['templates', 'data', 'data/uploads']
for d in dirs:
    os.makedirs(d, exist_ok=True)
    print(f"Created directory: {d}")

# db.py
with open('db.py', 'w', encoding='utf-8') as f:
    f.write('''from sqlalchemy import Column, Integer, String, Text, Boolean, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "deltaforce.db")
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "uploads")
os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"), exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
Base = declarative_base()
SessionLocal = sessionmaker(bind=engine)


class WeaponBuild(Base):
    __tablename__ = "weapon_builds"
    id = Column(Integer, primary_key=True, autoincrement=True)
    weapon_name = Column(String(100), nullable=False)
    weapon_type = Column(String(50), nullable=False, default="Assault Rifle")
    game_mode = Column(String(50), nullable=False)
    loadout_code = Column(Text, nullable=False)
    tags = Column(String(200), default="")
    description = Column(Text, default="")
    image_url = Column(String(500), default="")
    author = Column(String(100), default="deltaforcetools.gg")
    is_active = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)


Base.metadata.create_all(engine)
''')
print("Created db.py")

# admin.py
with open('admin.py', 'w', encoding='utf-8') as f:
    f.write('''"""
FastAPI backend: Admin panel + API for Discord bot to read data.
"""

from fastapi import FastAPI, Depends, Request, Form, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from jinja2 import Environment, FileSystemLoader
import shutil
import os
import uuid

from db import WeaponBuild, get_db, SessionLocal, UPLOAD_DIR

app = FastAPI(title="DeltaForce Tools Admin")

# Static files & templates
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "templates")
os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(TEMPLATES_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

# Use Jinja2 directly (not Starlette's Jinja2Templates which has cache_key bugs)
jinja_env = Environment(loader=FileSystemLoader(TEMPLATES_DIR), auto_reload=True, cache_size=0)


def render(template_name: str, context: dict) -> HTMLResponse:
    """Render a Jinja2 template and return HTMLResponse."""
    template = jinja_env.get_template(template_name)
    html = template.render(**context)
    return HTMLResponse(content=html)


# ==================== API (for Discord bot) ====================

@app.get("/api/builds", tags=["API"])
def api_list_builds(
    weapon: str = None,
    mode: str = None,
    active_only: bool = True,
):
    """List all builds, with optional filter by weapon name or game mode."""
    db = SessionLocal()
    query = db.query(WeaponBuild)

    if active_only:
        query = query.filter(WeaponBuild.is_active == True)

    if weapon:
        query = query.filter(WeaponBuild.weapon_name.ilike(f"%{weapon}%"))

    if mode:
        query = query.filter(WeaponBuild.game_mode.ilike(f"%{mode}%"))

    builds = query.order_by(WeaponBuild.sort_order, WeaponBuild.id).all()
    db.close()

    return [
        {
            "id": b.id,
            "weapon_name": b.weapon_name,
            "weapon_type": b.weapon_type,
            "game_mode": b.game_mode,
            "loadout_code": b.loadout_code,
            "tags": b.tags,
            "description": b.description,
            "image_url": b.image_url,
            "author": b.author,
            "sort_order": b.sort_order,
            "is_active": b.is_active,
        }
        for b in builds
    ]


@app.get("/api/builds/{build_id}", tags=["API"])
def api_get_build(build_id: int):
    """Get a single build by ID."""
    db = SessionLocal()
    build = db.query(WeaponBuild).filter(WeaponBuild.id == build_id).first()
    db.close()

    if not build:
        raise HTTPException(404, "Build not found")

    return {
        "id": build.id,
        "weapon_name": build.weapon_name,
        "weapon_type": build.weapon_type,
        "game_mode": build.game_mode,
        "loadout_code": build.loadout_code,
        "tags": build.tags,
        "description": build.description,
        "image_url": build.image_url,
        "author": build.author,
        "sort_order": build.sort_order,
        "is_active": build.is_active,
    }


# ==================== Admin Pages ====================

@app.get("/", response_class=HTMLResponse)
def admin_index(request: Request):
    """Admin dashboard: list all builds."""
    db = SessionLocal()
    builds = db.query(WeaponBuild).order_by(WeaponBuild.sort_order, WeaponBuild.id).all()
    db.close()

    # Convert SQLAlchemy objects to dicts for template compatibility
    builds_data = [
        {
            "id": b.id,
            "weapon_name": b.weapon_name,
            "weapon_type": b.weapon_type,
            "game_mode": b.game_mode,
            "loadout_code": b.loadout_code,
            "tags": b.tags,
            "description": b.description,
            "image_url": b.image_url,
            "author": b.author,
            "is_active": b.is_active,
            "sort_order": b.sort_order,
        }
        for b in builds
    ]

    return render("index.html", {"request": request, "builds": builds_data})


@app.get("/add", response_class=HTMLResponse)
def admin_add_form(request: Request):
    """Form to add a new build."""
    return render("form.html", {
        "request": request,
        "build": None,
        "action": "/add",
        "title": "Add New Build",
    })


@app.post("/add")
def admin_add_build(
    weapon_name: str = Form(...),
    weapon_type: str = Form("Assault Rifle"),
    game_mode: str = Form(...),
    loadout_code: str = Form(...),
    tags: str = Form(""),
    description: str = Form(""),
    author: str = Form("deltaforcetools.gg"),
    sort_order: int = Form(0),
    is_active: bool = Form(True),
    image: UploadFile = File(None),
):
    db = SessionLocal()
    build = WeaponBuild(
        weapon_name=weapon_name,
        weapon_type=weapon_type,
        game_mode=game_mode,
        loadout_code=loadout_code,
        tags=tags,
        description=description,
        author=author,
        sort_order=sort_order,
        is_active=is_active,
    )

    if image and image.filename:
        ext = os.path.splitext(image.filename)[1]
        filename = f"{uuid.uuid4().hex}{ext}"
        filepath = os.path.join(UPLOAD_DIR, filename)
        with open(filepath, "wb") as f:
            shutil.copyfileobj(image.file, f)
        build.image_url = f"/uploads/{filename}"

    db.add(build)
    db.commit()
    db.close()

    return RedirectResponse("/", status_code=303)


@app.get("/edit/{build_id}", response_class=HTMLResponse)
def admin_edit_form(request: Request, build_id: int):
    db = SessionLocal()
    build = db.query(WeaponBuild).filter(WeaponBuild.id == build_id).first()
    db.close()

    if not build:
        raise HTTPException(404, "Build not found")

    build_dict = {
        "id": build.id,
        "weapon_name": build.weapon_name,
        "weapon_type": build.weapon_type,
        "game_mode": build.game_mode,
        "loadout_code": build.loadout_code,
        "tags": build.tags,
        "description": build.description,
        "image_url": build.image_url,
        "author": build.author,
        "is_active": build.is_active,
        "sort_order": build.sort_order,
    }

    return render("form.html", {
        "request": request,
        "build": build_dict,
        "action": f"/edit/{build_id}",
        "title": "Edit Build",
    })


@app.post("/edit/{build_id}")
def admin_edit_build(
    build_id: int,
    weapon_name: str = Form(...),
    weapon_type: str = Form("Assault Rifle"),
    game_mode: str = Form(...),
    loadout_code: str = Form(...),
    tags: str = Form(""),
    description: str = Form(""),
    author: str = Form("deltaforcetools.gg"),
    sort_order: int = Form(0),
    is_active: bool = Form(True),
    image: UploadFile = File(None),
):
    db = SessionLocal()
    build = db.query(WeaponBuild).filter(WeaponBuild.id == build_id).first()

    if not build:
        db.close()
        raise HTTPException(404, "Build not found")

    build.weapon_name = weapon_name
    build.weapon_type = weapon_type
    build.game_mode = game_mode
    build.loadout_code = loadout_code
    build.tags = tags
    build.description = description
    build.author = author
    build.sort_order = sort_order
    build.is_active = is_active

    if image and image.filename:
        ext = os.path.splitext(image.filename)[1]
        filename = f"{uuid.uuid4().hex}{ext}"
        filepath = os.path.join(UPLOAD_DIR, filename)
        with open(filepath, "wb") as f:
            shutil.copyfileobj(image.file, f)
        build.image_url = f"/uploads/{filename}"

    db.commit()
    db.close()

    return RedirectResponse("/", status_code=303)


@app.post("/delete/{build_id}")
def admin_delete_build(build_id: int):
    db = SessionLocal()
    build = db.query(WeaponBuild).filter(WeaponBuild.id == build_id).first()

    if not build:
        db.close()
        raise HTTPException(404, "Build not found")

    # Delete associated image file
    if build.image_url and build.image_url.startswith("/uploads/"):
        img_path = os.path.join(UPLOAD_DIR, build.image_url.replace("/uploads/", ""))
        if os.path.exists(img_path):
            os.remove(img_path)

    db.delete(build)
    db.commit()
    db.close()

    return RedirectResponse("/", status_code=303)


@app.post("/toggle/{build_id}")
def admin_toggle_active(build_id: int):
    db = SessionLocal()
    build = db.query(WeaponBuild).filter(WeaponBuild.id == build_id).first()

    if not build:
        db.close()
        raise HTTPException(404, "Build not found")

    build.is_active = not build.is_active
    db.commit()
    db.close()

    return RedirectResponse("/", status_code=303)
''')
print("Created admin.py")

# bot.py
with open('bot.py', 'w', encoding='utf-8') as f:
    f.write('''"""
Delta Force Tools Discord Bot
Reads weapon build data from the admin backend API.
"""

import discord
from discord.ext import commands
import aiohttp
import os

# --- Configuration ---
BOT_TOKEN = os.environ.get("DISCORD_BOT_TOKEN", "")
API_BASE = os.environ.get("API_BASE_URL", "http://localhost:8000")  # Admin backend URL
SITE_URL = os.environ.get("SITE_URL", "https://deltaforcetools.gg")
ALLOWED_CHANNEL_IDS = set()  # Empty = all channels; set numeric IDs to restrict

# --- Bot Setup ---
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="/", intents=intents)


async def api_get_builds(weapon: str = None, mode: str = None) -> list:
    """Fetch builds from the admin backend API."""
    params = {"active_only": "true"}
    if weapon:
        params["weapon"] = weapon
    if mode:
        params["mode"] = mode

    async with aiohttp.ClientSession() as session:
        resp = await session.get(f"{API_BASE}/api/builds", params=params, timeout=aiohttp.ClientTimeout(total=10))
        if resp.status == 200:
            return await resp.json()
        return []


def build_embed(results: list, query: str) -> discord.Embed:
    """Create Discord embed for search results."""
    if not results:
        embed = discord.Embed(
            title="No Results Found",
            description=f"No loadout found for **{query}**.\\n"
                        f"Check all builds at: {SITE_URL}/weapon-builds",
            color=discord.Color.red(),
        )
        embed.add_field(
            name="Try Searching",
            value="Use `/loadout CI-19`, `/loadout AKM`, `/loadout K416` etc.",
            inline=False,
        )
        return embed

    top = results[0]
    tags = top.get("tags", "")
    desc = top.get("description", "")

    embed = discord.Embed(
        title=f"🎯 {top['weapon_name']} — {top['game_mode']}",
        description=f"**Loadout Code:**\\n```\\n{top['loadout_code']}\\n```",
        color=discord.Color.green(),
    )

    if tags:
        embed.add_field(name="Tags", value=tags, inline=True)
    embed.add_field(name="Author", value=top.get("author", ""), inline=True)
    embed.add_field(name="Type", value=top.get("weapon_type", ""), inline=True)

    # Add image if available
    img_url = top.get("image_url", "")
    if img_url:
        # Make full URL if it's a relative path
        if img_url.startswith("/"):
            img_url = f"{API_BASE}{img_url}"
        embed.set_image(url=img_url)

    embed.add_field(
        name="🔗 View Full Build",
        value=f"[Open on deltaforcetools.gg]({SITE_URL}/weapon-builds)",
        inline=False,
    )

    # Show description if available
    if desc:
        embed.add_field(name="Tips", value=desc, inline=False)

    # Other builds
    if len(results) > 1:
        other_lines = []
        for b in results[1:5]:
            t = b.get("tags", "")
            other_lines.append(f"• **{b['weapon_name']}** ({b['game_mode']}) — `{b['loadout_code'][:30]}...`  [{t}]")

        embed.add_field(
            name=f"Other Builds ({len(results)-1} more)",
            value="\\n".join(other_lines),
            inline=False,
        )

    # Site promotion
    embed.set_footer(
        text="🔥 deltaforcetools.gg — Map, Auction Prices & Weapon Builds\\n"
             "Features: 3D Map | Auction Tracker | Daily Codes | Upload Your Build →"
    )

    return embed


# --- Slash Commands ---
@bot.tree.command(name="loadout", description="Search weapon loadout/改枪码 by weapon name")
async def loadout_cmd(interaction: discord.Interaction, weapon: str, mode: str = None):
    """Search for weapon loadout codes.

    Args:
        weapon: Weapon name (CI-19, AKM, K416, AUG, etc.)
        mode: Game mode: "warfare" or "operations" (optional)
    """
    if ALLOWED_CHANNEL_IDS and interaction.channel_id not in ALLOWED_CHANNEL_IDS:
        await interaction.response.send_message("Not available in this channel.", ephemeral=True)
        return

    await interaction.response.defer_thinking()

    results = await api_get_builds(weapon=weapon, mode=mode)
    embed = build_embed(results, weapon)
    await interaction.followup.send(embed=embed)


@bot.tree.command(name="popular", description="Show the most popular weapon loadouts")
async def popular_cmd(interaction: discord.Interaction, mode: str = None):
    """Show top 5 most popular builds."""
    if ALLOWED_CHANNEL_IDS and interaction.channel_id not in ALLOWED_CHANNEL_IDS:
        await interaction.response.send_message("Not available in this channel.", ephemeral=True)
        return

    await interaction.response.defer_thinking()

    results = await api_get_builds(mode=mode)
    # Show all builds (popular ones are sorted by sort_order in admin)
    top_builds = results[:5]

    embed = discord.Embed(title="🔥 Most Popular Loadouts", color=discord.Color.gold())

    for i, b in enumerate(top_builds, 1):
        tags = b.get("tags", "")
        img_url = b.get("image_url", "")
        if img_url and img_url.startswith("/"):
            img_url = f"{API_BASE}{img_url}"

        embed.add_field(
            name=f"#{i} — {b['weapon_name']} ({b['game_mode']})",
            value=f"```\\n{b['loadout_code']}\\n```\\n"
                  f"{tags} | [Details]({SITE_URL}/weapon-builds)",
            inline=False,
        )

    embed.set_footer(text="🔥 deltaforcetools.gg — Map, Auction Prices & Weapon Builds")
    await interaction.followup.send(embed=embed)


@bot.tree.command(name="daily", description="Get today's daily codes")
async def daily_cmd(interaction: discord.Interaction):
    embed = discord.Embed(
        title="📋 Daily Codes",
        description=f"Get today's free codes!\\n\\n👉 [Check Daily Codes →]({SITE_URL})",
        color=discord.Color.blue(),
    )
    embed.set_footer(text="🔥 deltaforcetools.gg — Updated daily!")
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="auction", description="Check auction house prices")
async def auction_cmd(interaction: discord.Interaction):
    embed = discord.Embed(
        title="💰 Auction House Prices",
        description=f"Track prices, profit & sell timing!\\n\\n👉 [Auction Tracker →]({SITE_URL}/auction)",
        color=discord.Color.purple(),
    )
    embed.set_footer(text="🔥 deltaforcetools.gg — Real-time auction data")
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="map", description="View 3D interactive map")
async def map_cmd(interaction: discord.Interaction):
    embed = discord.Embed(
        title="🗺️ 3D Interactive Map",
        description=f"Explore Zero Dam, Layali Grove, Space City & Brakkesh!\\n\\n👉 [Open Map →]({SITE_URL})",
        color=discord.Color.teal(),
    )
    embed.set_footer(text="🔥 deltaforcetools.gg — Loot, extracts & more")
    await interaction.response.send_message(embed=embed)


# --- Events ---
@bot.event
async def on_ready():
    print(f"Bot logged in as {bot.user} (ID: {bot.user.id})")
    print("Syncing slash commands...")
    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} slash commands")
    except Exception as e:
        print(f"Failed to sync: {e}")


@bot.event
async def on_message(message: discord.Message):
    """Natural language detection for weapon queries."""
    if message.author.bot:
        return
    if ALLOWED_CHANNEL_IDS and message.channel.id not in ALLOWED_CHANNEL_IDS:
        return

    weapon_keywords = [
        "ci-19", "akm", "k416", "aug", "as val", "ak-12", "m7",
        "smg-45", "s12k", "svd", "mp5", "m249", "pp-19", "sr-25",
        "vector", "scar-h", "scar-l", "g36", "m4a1", "pkp", "qbz-95",
        "aks-74",
    ]

    content_lower = message.content.lower()
    triggers = ["build", "loadout", "改枪", "改枪码", "code", "配装", "best"]
    has_trigger = any(t in content_lower for t in triggers)
    mentioned_weapon = None

    for w in weapon_keywords:
        if w in content_lower:
            mentioned_weapon = w
            break

    if has_trigger and mentioned_weapon:
        results = await api_get_builds(weapon=mentioned_weapon)
        if results:
            embed = build_embed(results, mentioned_weapon)
            await message.reply(embed=embed)


def main():
    if not BOT_TOKEN:
        print("ERROR: Set DISCORD_BOT_TOKEN env var")
        print("  export DISCORD_BOT_TOKEN='your-token'")
        return

    print(f"API backend: {API_BASE}")
    print(f"Site URL: {SITE_URL}")
    bot.run(BOT_TOKEN)


if __name__ == "__main__":
    main()
''')
print("Created bot.py")

# import_data.py
with open('import_data.py', 'w', encoding='utf-8') as f:
    f.write('''"""
Import initial weapon build data from deltaforcetools.gg into the admin database.
Run this once to seed the database, then manage via the admin panel.
"""

import asyncio
import aiohttp
from bs4 import BeautifulSoup
import re
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from db import WeaponBuild, SessionLocal, UPLOAD_DIR


async def fetch_and_import():
    """Scrape weapon builds from the site and import into the admin DB."""
    base_url = "https://deltaforcetools.gg"
    db = SessionLocal()

    # Check if data already exists
    existing = db.query(WeaponBuild).count()
    if existing > 0:
        print(f"Database already has {existing} builds. Skipping import.")
        print("To re-import, delete the DB file first: data/deltaforce.db")
        db.close()
        return

    builds = []
    page = 1

    async with aiohttp.ClientSession() as session:
        while True:
            url = f"{base_url}/weapon-builds?page={page}"
            print(f"Fetching page {page}...")
            try:
                resp = await session.get(url, timeout=aiohttp.ClientTimeout(total=15))
                if resp.status != 200:
                    break
                html = await resp.text()
            except Exception as e:
                print(f"Error fetching page {page}: {e}")
                break

            soup = BeautifulSoup(html, "lxml")
            cards = soup.find_all("div", class_=re.compile(r"bg-full-cover"))

            if not cards:
                break

            for card in cards:
                text_content = card.get_text(separator="|", strip=True)
                parts = [p.strip() for p in text_content.split("|") if p.strip()]

                # Extract loadout code
                code_pattern = re.compile(
                    r'[A-Za-z0-9\\s\\-]+(?:Assault Rifle|Battle Rifle|Submachine Gun|Sniper Rifle|Light Machine Gun|Shotgun|Pistol|Designated Marksman Rifle)'
                    r'\\-(?:Warfare|Operations)\\-[A-Z0-9]{10,}'
                )
                standalone_code = re.compile(r'^[A-Z0-9]{20,}$')

                loadout_code = ""
                for part in parts:
                    m = code_pattern.search(part)
                    if m:
                        loadout_code = m.group(0).strip()
                        break
                    m2 = standalone_code.match(part)
                    if m2:
                        loadout_code = part
                        break

                # Game mode
                game_mode = ""
                for part in parts:
                    if part in {"Havoc Warfare", "Hazard Operations"}:
                        game_mode = part

                # Tags
                tag_set = {
                    "Meta Build", "Recommended Build", "Best Value",
                    "All-Rounder", "Long-Range", "Close-Range",
                    "High Burst", "Sustained Fire", "High Handling",
                    "All Classes", "Assault", "Beginner-Friendly",
                }
                tags = [part for part in parts if part in tag_set]

                # Weapon name
                weapon_name = ""
                for part in parts:
                    if part in {"Havoc Warfare", "Hazard Operations"} or part in tag_set:
                        continue
                    if part == "Copies" or part.startswith("by ") or part.startswith("Copied by"):
                        continue
                    if part == loadout_code:
                        continue
                    if re.match(r'^\\d+$', part):
                        continue
                    if not weapon_name and len(part) > 1 and not re.match(r'^[A-Z0-9]{20,}$', part):
                        weapon_name = part

                # Author
                author = "deltaforcetools.gg"
                for part in parts:
                    if part.startswith("by "):
                        author = part[3:]

                if loadout_code and weapon_name:
                    build = WeaponBuild(
                        weapon_name=weapon_name,
                        weapon_type="Assault Rifle",  # Default, edit in admin
                        game_mode=game_mode,
                        loadout_code=loadout_code,
                        tags=", ".join(tags),
                        description="",
                        author=author,
                        is_active=True,
                        sort_order=0,
                    )
                    db.add(build)
                    builds.append(weapon_name)

            page += 1
            if page > 5:
                break

    db.commit()
    db.close()
    print(f"\\nImported {len(builds)} builds: {builds}")


if __name__ == "__main__":
    asyncio.run(fetch_and_import())
''')
print("Created import_data.py")

# templates/index.html
with open('templates/index.html', 'w', encoding='utf-8') as f:
    f.write('''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>DeltaForce Tools Admin</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
               background: #0f1117; color: #e0e0e0; min-height: 100vh; }
        .header { background: #1a1d2e; padding: 20px 30px; border-bottom: 2px solid #2d5a3d;
                  display: flex; justify-content: space-between; align-items: center; }
        .header h1 { color: #4ade80; font-size: 24px; }
        .header h1 span { color: #888; font-size: 14px; margin-left: 10px; }
        .btn { padding: 8px 16px; border: none; border-radius: 6px; cursor: pointer;
               font-size: 14px; transition: all 0.2s; text-decoration: none; display: inline-block; }
        .btn-green { background: #22c55e; color: #000; }
        .btn-green:hover { background: #4ade80; }
        .btn-red { background: #ef4444; color: #fff; }
        .btn-red:hover { background: #dc2626; }
        .btn-yellow { background: #eab308; color: #000; }
        .btn-yellow:hover { background: #facc15; }
        .btn-blue { background: #3b82f6; color: #fff; }
        .btn-blue:hover { background: #60a5fa; }
        .btn-sm { padding: 4px 10px; font-size: 12px; }
        .stats { display: flex; gap: 20px; padding: 20px 30px; }
        .stat-card { background: #1a1d2e; border-radius: 8px; padding: 15px 20px; min-width: 120px; }
        .stat-card .label { color: #888; font-size: 12px; }
        .stat-card .value { color: #4ade80; font-size: 24px; font-weight: bold; }
        .container { padding: 20px 30px; }
        .builds-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 15px; }
        .card { background: #1a1d2e; border-radius: 10px; padding: 15px; border: 1px solid #2a2d3e;
                position: relative; transition: border-color 0.2s; }
        .card:hover { border-color: #2d5a3d; }
        .card.inactive { opacity: 0.5; border-color: #ef4444; }
        .card-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
        .card-header .name { font-size: 18px; font-weight: bold; color: #4ade80; }
        .card-header .mode { font-size: 13px; color: #888; background: #2a2d3e; padding: 3px 8px; border-radius: 4px; }
        .card .code { background: #111; border: 1px solid #333; border-radius: 6px; padding: 8px 12px;
                     font-family: monospace; font-size: 13px; color: #fbbf24; word-break: break-all;
                     margin: 8px 0; }
        .card .tags { font-size: 12px; color: #a78bfa; margin-bottom: 8px; }
        .card .desc { font-size: 13px; color: #999; margin-bottom: 8px; }
        .card img { width: 100%; height: 140px; object-fit: cover; border-radius: 6px; margin-bottom: 8px; }
        .card .actions { display: flex; gap: 8px; justify-content: flex-end; }
        .empty { text-align: center; padding: 60px; color: #666; }
        .empty p { font-size: 18px; margin-bottom: 15px; }
    </style>
</head>
<body>
    <div class="header">
        <h1>DeltaForce Tools Admin<span>Weapon Build Manager</span></h1>
        <a href="/add" class="btn btn-green">+ Add Build</a>
    </div>

    <div class="stats">
        <div class="stat-card">
            <div class="label">Total Builds</div>
            <div class="value">{{ builds|length }}</div>
        </div>
        <div class="stat-card">
            <div class="label">Active</div>
            <div class="value">{{ builds|selectattr('is_active')|list|length }}</div>
        </div>
        <div class="stat-card">
            <div class="label">Inactive</div>
            <div class="value">{{ builds|rejectattr('is_active')|list|length }}</div>
        </div>
    </div>

    <div class="container">
        {% if builds %}
        <div class="builds-grid">
            {% for b in builds %}
            <div class="card {{ 'inactive' if not b.is_active else '' }}">
                <div class="card-header">
                    <span class="name">{{ b.weapon_name }}</span>
                    <span class="mode">{{ b.game_mode }}</span>
                </div>
                {% if b.image_url %}
                <img src="{{ b.image_url }}" alt="{{ b.weapon_name }}">
                {% endif %}
                {% if b.tags %}
                <div class="tags">{{ b.tags }}</div>
                {% endif %}
                {% if b.description %}
                <div class="desc">{{ b.description }}</div>
                {% endif %}
                <div class="code">{{ b.loadout_code }}</div>
                <div class="actions">
                    <a href="/edit/{{ b.id }}" class="btn btn-blue btn-sm">Edit</a>
                    <form action="/toggle/{{ b.id }}" method="post" style="display:inline">
                        <button type="submit" class="btn btn-yellow btn-sm">
                            {{ 'Enable' if not b.is_active else 'Disable' }}
                        </button>
                    </form>
                    <form action="/delete/{{ b.id }}" method="post" style="display:inline"
                          onsubmit="return confirm('Delete {{ b.weapon_name }}?')">
                        <button type="submit" class="btn btn-red btn-sm">Delete</button>
                    </form>
                </div>
            </div>
            {% endfor %}
        </div>
        {% else %}
        <div class="empty">
            <p>No builds yet. Add your first weapon build!</p>
            <a href="/add" class="btn btn-green">+ Add Build</a>
        </div>
        {% endif %}
    </div>
</body>
</html>
''')
print("Created templates/index.html")

# templates/form.html
with open('templates/form.html', 'w', encoding='utf-8') as f:
    f.write('''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }} — DeltaForce Tools Admin</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
               background: #0f1117; color: #e0e0e0; min-height: 100vh; }
        .header { background: #1a1d2e; padding: 20px 30px; border-bottom: 2px solid #2d5a3d;
                  display: flex; justify-content: space-between; align-items: center; }
        .header h1 { color: #4ade80; font-size: 20px; }
        .btn { padding: 8px 16px; border: none; border-radius: 6px; cursor: pointer;
               font-size: 14px; transition: all 0.2s; text-decoration: none; display: inline-block; }
        .btn-outline { background: transparent; color: #888; border: 1px solid #333; }
        .btn-outline:hover { border-color: #4ade80; color: #4ade80; }
        .btn-green { background: #22c55e; color: #000; }
        .btn-green:hover { background: #4ade80; }
        .container { max-width: 600px; margin: 30px auto; }
        .form-card { background: #1a1d2e; border-radius: 10px; padding: 30px; border: 1px solid #2a2d3e; }
        .form-group { margin-bottom: 20px; }
        .form-group label { display: block; color: #888; font-size: 13px; margin-bottom: 6px; }
        .form-group input, .form-group textarea, .form-group select {
            width: 100%; padding: 10px 14px; background: #111; border: 1px solid #333;
            border-radius: 6px; color: #e0e0e0; font-size: 14px; }
        .form-group input:focus, .form-group textarea:focus, .form-group select:focus {
            border-color: #4ade80; outline: none; }
        .form-group textarea { min-height: 80px; resize: vertical; }
        .form-group .checkbox-row { display: flex; align-items: center; gap: 10px; }
        .form-group .checkbox-row input[type=checkbox] { width: 20px; height: 20px; accent-color: #4ade80; }
        .form-group .hint { font-size: 12px; color: #666; margin-top: 4px; }
        .current-image { margin-top: 8px; }
        .current-image img { max-width: 100%; max-height: 200px; border-radius: 6px; }
        .actions { display: flex; gap: 12px; margin-top: 25px; }
    </style>
</head>
<body>
    <div class="header">
        <h1>{{ title }}</h1>
        <a href="/" class="btn btn-outline">Back to List</a>
    </div>

    <div class="container">
        <form class="form-card" action="{{ action }}" method="post" enctype="multipart/form-data">
            <div class="form-group">
                <label>Weapon Name *</label>
                <input type="text" name="weapon_name" required
                       value="{{ build.weapon_name if build else '' }}"
                       placeholder="e.g. CI-19, AKM, K416, AS Val">
                <div class="hint">This is what users search for in Discord</div>
            </div>

            <div class="form-group">
                <label>Weapon Type</label>
                <select name="weapon_type">
                    <option value="Assault Rifle" {{ 'selected' if build and build.weapon_type == 'Assault Rifle' else '' }}>Assault Rifle</option>
                    <option value="Battle Rifle" {{ 'selected' if build and build.weapon_type == 'Battle Rifle' else '' }}>Battle Rifle</option>
                    <option value="Submachine Gun" {{ 'selected' if build and build.weapon_type == 'Submachine Gun' else '' }}>Submachine Gun</option>
                    <option value="Shotgun" {{ 'selected' if build and build.weapon_type == 'Shotgun' else '' }}>Shotgun</option>
                    <option value="Sniper Rifle" {{ 'selected' if build and build.weapon_type == 'Sniper Rifle' else '' }}>Sniper Rifle</option>
                    <option value="Designated Marksman Rifle" {{ 'selected' if build and build.weapon_type == 'Designated Marksman Rifle' else '' }}>DMR</option>
                    <option value="Light Machine Gun" {{ 'selected' if build and build.weapon_type == 'Light Machine Gun' else '' }}>Light Machine Gun</option>
                    <option value="Pistol" {{ 'selected' if build and build.weapon_type == 'Pistol' else '' }}>Pistol</option>
                </select>
            </div>

            <div class="form-group">
                <label>Game Mode *</label>
                <select name="game_mode">
                    <option value="Havoc Warfare" {{ 'selected' if build and build.game_mode == 'Havoc Warfare' else '' }}>Havoc Warfare</option>
                    <option value="Hazard Operations" {{ 'selected' if build and build.game_mode == 'Hazard Operations' else '' }}>Hazard Operations</option>
                </select>
            </div>

            <div class="form-group">
                <label>Loadout Code *</label>
                <textarea name="loadout_code" required>{{ build.loadout_code if build else '' }}</textarea>
                <div class="hint">The code that users copy into the game. E.g. "AKM Assault Rifle-Warfare-6HE0B980..."</div>
            </div>

            <div class="form-group">
                <label>Tags</label>
                <input type="text" name="tags"
                       value="{{ build.tags if build else '' }}"
                       placeholder="Meta Build, All-Rounder, Long-Range">
                <div class="hint">Comma-separated tags shown in Discord embed</div>
            </div>

            <div class="form-group">
                <label>Description</label>
                <textarea name="description">{{ build.description if build else '' }}</textarea>
                <div class="hint">Optional build description or tips</div>
            </div>

            <div class="form-group">
                <label>Author</label>
                <input type="text" name="author"
                       value="{{ build.author if build else 'deltaforcetools.gg' }}">
            </div>

            <div class="form-group">
                <label>Image</label>
                <input type="file" name="image" accept="image/*">
                {% if build and build.image_url %}
                <div class="current-image">
                    <div class="hint">Current image:</div>
                    <img src="{{ build.image_url }}" alt="current">
                </div>
                {% endif %}
            </div>

            <div class="form-group">
                <label>Sort Order</label>
                <input type="number" name="sort_order"
                       value="{{ build.sort_order if build else 0 }}"
                       placeholder="0">
                <div class="hint">Lower numbers appear first. Use 0 for default ordering.</div>
            </div>

            <div class="form-group">
                <div class="checkbox-row">
                    <input type="checkbox" name="is_active" value="true"
                           {{ 'checked' if build and build.is_active else 'checked' if not build else '' }}>
                    <label>Active (visible in Discord bot)</label>
                </div>
            </div>

            <div class="actions">
                <button type="submit" class="btn btn-green">Save</button>
                <a href="/" class="btn btn-outline">Cancel</a>
            </div>
        </form>
    </div>
</body>
</html>
''')
print("Created templates/form.html")

print("\n" + "="*50)
print("Setup complete!")
print("="*50)
print("\nNext steps:")
print("1. Run: python import_data.py  (to fetch weapon builds from deltaforcetools.gg)")
print("2. Run: python admin.py  (to start the admin backend)")
print("3. Run: python bot.py  (to start the Discord bot)")
print("\nFor more details, see README.md")
