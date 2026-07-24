"""
DeltaForce Tools Discord Bot — All-in-One
Download this file, run: python run.py
Requires: pip install discord.py aiohttp fastapi uvicorn sqlalchemy jinja2 python-multipart beautifulsoup4 lxml Pillow
"""

import os
import sys
import asyncio
import threading
import time
import shutil
import uuid
import re

# ==================== Config ====================
BOT_TOKEN = os.environ.get("DISCORD_BOT_TOKEN", "")
API_BASE = "http://localhost:8000"
SITE_URL = "https://deltaforcetools.gg"
PORT = 8000

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
DB_PATH = os.path.join(DATA_DIR, "deltaforce.db")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

# ==================== Database ====================
from sqlalchemy import Column, Integer, String, Text, Boolean, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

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


def build_to_dict(b):
    return {
        "id": b.id, "weapon_name": b.weapon_name, "weapon_type": b.weapon_type,
        "game_mode": b.game_mode, "loadout_code": b.loadout_code,
        "tags": b.tags, "description": b.description, "image_url": b.image_url,
        "author": b.author, "is_active": b.is_active, "sort_order": b.sort_order,
    }


# ==================== Data Import ====================
async def import_data():
    db = SessionLocal()
    if db.query(WeaponBuild).count() > 0:
        print(f"  Database already has {db.query(WeaponBuild).count()} builds, skip import.")
        db.close()
        return

    import aiohttp
    from bs4 import BeautifulSoup

    base_url = "https://deltaforcetools.gg"
    count = 0
    page = 1

    async with aiohttp.ClientSession() as session:
        while page <= 5:
            print(f"  Fetching page {page}...")
            try:
                resp = await session.get(f"{base_url}/weapon-builds?page={page}", timeout=aiohttp.ClientTimeout(total=15))
                if resp.status != 200:
                    break
                html = await resp.text()
            except Exception as e:
                print(f"  Error fetching page {page}: {e}")
                break

            soup = BeautifulSoup(html, "lxml")
            cards = soup.find_all("div", class_=re.compile(r"bg-full-cover"))
            if not cards:
                break

            for card in cards:
                parts = [p.strip() for p in card.get_text(separator="|", strip=True).split("|") if p.strip()]

                code_pat = re.compile(
                    r'[A-Za-z0-9\s\-]+(?:Assault Rifle|Battle Rifle|Submachine Gun|Sniper Rifle|Light Machine Gun|Shotgun|Pistol|Designated Marksman Rifle)'
                    r'\-(?:Warfare|Operations)\-[A-Z0-9]{10,}'
                )
                standalone = re.compile(r'^[A-Z0-9]{20,}$')

                loadout_code = ""
                for p in parts:
                    m = code_pat.search(p)
                    if m:
                        loadout_code = m.group(0).strip()
                        break
                    if standalone.match(p):
                        loadout_code = p
                        break

                game_mode = ""
                for p in parts:
                    if p in {"Havoc Warfare", "Hazard Operations"}:
                        game_mode = p

                tag_set = {"Meta Build", "Recommended Build", "Best Value", "All-Rounder",
                           "Long-Range", "Close-Range", "High Burst", "Sustained Fire",
                           "High Handling", "All Classes", "Assault", "Beginner-Friendly"}
                tags = [p for p in parts if p in tag_set]

                weapon_name = ""
                for p in parts:
                    if p in {"Havoc Warfare", "Hazard Operations"} or p in tag_set:
                        continue
                    if p == "Copies" or p.startswith("by ") or p.startswith("Copied by"):
                        continue
                    if p == loadout_code or re.match(r'^\d+$', p):
                        continue
                    if not weapon_name and len(p) > 1 and not re.match(r'^[A-Z0-9]{20,}$', p):
                        weapon_name = p

                author = "deltaforcetools.gg"
                for p in parts:
                    if p.startswith("by "):
                        author = p[3:]

                if loadout_code and weapon_name:
                    db.add(WeaponBuild(
                        weapon_name=weapon_name, game_mode=game_mode,
                        loadout_code=loadout_code, tags=", ".join(tags),
                        author=author, is_active=True,
                    ))
                    count += 1
            page += 1

    db.commit()
    db.close()
    print(f"  Imported {count} builds.")


# ==================== Admin Backend (FastAPI) ====================
INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>DeltaForce Tools Admin</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#0f1117;color:#e0e0e0;min-height:100vh}
.header{background:#1a1d2e;padding:20px 30px;border-bottom:2px solid #2d5a3d;display:flex;justify-content:space-between;align-items:center}
.header h1{color:#4ade80;font-size:24px}.header h1 span{color:#888;font-size:14px;margin-left:10px}
.btn{padding:8px 16px;border:none;border-radius:6px;cursor:pointer;font-size:14px;transition:all .2s;text-decoration:none;display:inline-block}
.btn-green{background:#22c55e;color:#000}.btn-green:hover{background:#4ade80}
.btn-red{background:#ef4444;color:#fff}.btn-red:hover{background:#dc2626}
.btn-yellow{background:#eab308;color:#000}.btn-yellow:hover{background:#facc15}
.btn-blue{background:#3b82f6;color:#fff}.btn-blue:hover{background:#60a5fa}
.btn-sm{padding:4px 10px;font-size:12px}
.stats{display:flex;gap:20px;padding:20px 30px}
.stat-card{background:#1a1d2e;border-radius:8px;padding:15px 20px;min-width:120px}
.stat-card .label{color:#888;font-size:12px}.stat-card .value{color:#4ade80;font-size:24px;font-weight:bold}
.container{padding:20px 30px}
.builds-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:15px}
.card{background:#1a1d2e;border-radius:10px;padding:15px;border:1px solid #2a2d3e;position:relative;transition:border-color .2s}
.card:hover{border-color:#2d5a3d}.card.inactive{opacity:.5;border-color:#ef4444}
.card-header{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}
.card-header .name{font-size:18px;font-weight:bold;color:#4ade80}
.card-header .mode{font-size:13px;color:#888;background:#2a2d3e;padding:3px 8px;border-radius:4px}
.card .code{background:#111;border:1px solid #333;border-radius:6px;padding:8px 12px;font-family:monospace;font-size:13px;color:#fbbf24;word-break:break-all;margin:8px 0}
.card .tags{font-size:12px;color:#a78bfa;margin-bottom:8px}
.card .desc{font-size:13px;color:#999;margin-bottom:8px}
.card img{width:100%;height:140px;object-fit:cover;border-radius:6px;margin-bottom:8px}
.card .actions{display:flex;gap:8px;justify-content:flex-end}
.empty{text-align:center;padding:60px;color:#666}.empty p{font-size:18px;margin-bottom:15px}
</style>
</head>
<body>
<div class="header">
<h1>DeltaForce Tools Admin<span>Weapon Build Manager</span></h1>
<a href="/add" class="btn btn-green">+ Add Build</a>
</div>
<div class="stats">
<div class="stat-card"><div class="label">Total Builds</div><div class="value">{{ builds|length }}</div></div>
<div class="stat-card"><div class="label">Active</div><div class="value">{{ active_count }}</div></div>
<div class="stat-card"><div class="label">Inactive</div><div class="value">{{ inactive_count }}</div></div>
</div>
<div class="container">
{% if builds %}
<div class="builds-grid">
{% for b in builds %}
<div class="card {{ 'inactive' if not b.is_active else '' }}">
<div class="card-header"><span class="name">{{ b.weapon_name }}</span><span class="mode">{{ b.game_mode }}</span></div>
{% if b.image_url %}<img src="{{ b.image_url }}" alt="{{ b.weapon_name }}">{% endif %}
{% if b.tags %}<div class="tags">{{ b.tags }}</div>{% endif %}
{% if b.description %}<div class="desc">{{ b.description }}</div>{% endif %}
<div class="code">{{ b.loadout_code }}</div>
<div class="actions">
<a href="/edit/{{ b.id }}" class="btn btn-blue btn-sm">Edit</a>
<form action="/toggle/{{ b.id }}" method="post" style="display:inline">
<button type="submit" class="btn btn-yellow btn-sm">{{ 'Enable' if not b.is_active else 'Disable' }}</button>
</form>
<form action="/delete/{{ b.id }}" method="post" style="display:inline" onsubmit="return confirm('Delete {{ b.weapon_name }}?')">
<button type="submit" class="btn btn-red btn-sm">Delete</button>
</form>
</div>
</div>
{% endfor %}
</div>
{% else %}
<div class="empty"><p>No builds yet. Add your first weapon build!</p><a href="/add" class="btn btn-green">+ Add Build</a></div>
{% endif %}
</div>
</body>
</html>"""

FORM_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>{{ title }}</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#0f1117;color:#e0e0e0;min-height:100vh}
.header{background:#1a1d2e;padding:20px 30px;border-bottom:2px solid #2d5a3d;display:flex;justify-content:space-between;align-items:center}
.header h1{color:#4ade80;font-size:20px}
.btn{padding:8px 16px;border:none;border-radius:6px;cursor:pointer;font-size:14px;transition:all .2s;text-decoration:none;display:inline-block}
.btn-outline{background:transparent;color:#888;border:1px solid #333}.btn-outline:hover{border-color:#4ade80;color:#4ade80}
.btn-green{background:#22c55e;color:#000}.btn-green:hover{background:#4ade80}
.container{max-width:600px;margin:30px auto}
.form-card{background:#1a1d2e;border-radius:10px;padding:30px;border:1px solid #2a2d3e}
.form-group{margin-bottom:20px}
.form-group label{display:block;color:#888;font-size:13px;margin-bottom:6px}
.form-group input,.form-group textarea,.form-group select{width:100%;padding:10px 14px;background:#111;border:1px solid #333;border-radius:6px;color:#e0e0e0;font-size:14px}
.form-group input:focus,.form-group textarea:focus,.form-group select:focus{border-color:#4ade80;outline:none}
.form-group textarea{min-height:80px;resize:vertical}
.form-group .checkbox-row{display:flex;align-items:center;gap:10px}
.form-group .checkbox-row input[type=checkbox]{width:20px;height:20px;accent-color:#4ade80}
.form-group .hint{font-size:12px;color:#666;margin-top:4px}
.current-image{margin-top:8px}.current-image img{max-width:100%;max-height:200px;border-radius:6px}
.actions{display:flex;gap:12px;margin-top:25px}
</style>
</head>
<body>
<div class="header"><h1>{{ title }}</h1><a href="/" class="btn btn-outline">Back to List</a></div>
<div class="container">
<form class="form-card" action="{{ action }}" method="post" enctype="multipart/form-data">
<div class="form-group">
<label>Weapon Name *</label>
<input type="text" name="weapon_name" required value="{{ build.weapon_name if build else '' }}" placeholder="e.g. CI-19, AKM, K416, AS Val">
<div class="hint">This is what users search for in Discord</div>
</div>
<div class="form-group"><label>Weapon Type</label><select name="weapon_type">
<option value="Assault Rifle" {{ 'selected' if build and build.weapon_type == 'Assault Rifle' else '' }}>Assault Rifle</option>
<option value="Battle Rifle" {{ 'selected' if build and build.weapon_type == 'Battle Rifle' else '' }}>Battle Rifle</option>
<option value="Submachine Gun" {{ 'selected' if build and build.weapon_type == 'Submachine Gun' else '' }}>Submachine Gun</option>
<option value="Shotgun" {{ 'selected' if build and build.weapon_type == 'Shotgun' else '' }}>Shotgun</option>
<option value="Sniper Rifle" {{ 'selected' if build and build.weapon_type == 'Sniper Rifle' else '' }}>Sniper Rifle</option>
<option value="Designated Marksman Rifle" {{ 'selected' if build and build.weapon_type == 'Designated Marksman Rifle' else '' }}>DMR</option>
<option value="Light Machine Gun" {{ 'selected' if build and build.weapon_type == 'Light Machine Gun' else '' }}>Light Machine Gun</option>
<option value="Pistol" {{ 'selected' if build and build.weapon_type == 'Pistol' else '' }}>Pistol</option>
</select></div>
<div class="form-group"><label>Game Mode *</label><select name="game_mode">
<option value="Havoc Warfare" {{ 'selected' if build and build.game_mode == 'Havoc Warfare' else '' }}>Havoc Warfare</option>
<option value="Hazard Operations" {{ 'selected' if build and build.game_mode == 'Hazard Operations' else '' }}>Hazard Operations</option>
</select></div>
<div class="form-group"><label>Loadout Code *</label>
<textarea name="loadout_code" required>{{ build.loadout_code if build else '' }}</textarea>
<div class="hint">The code users copy into the game</div></div>
<div class="form-group"><label>Tags</label>
<input type="text" name="tags" value="{{ build.tags if build else '' }}" placeholder="Meta Build, All-Rounder, Long-Range">
<div class="hint">Comma-separated tags shown in Discord embed</div></div>
<div class="form-group"><label>Description</label>
<textarea name="description">{{ build.description if build else '' }}</textarea></div>
<div class="form-group"><label>Author</label>
<input type="text" name="author" value="{{ build.author if build else 'deltaforcetools.gg' }}"></div>
<div class="form-group"><label>Image</label>
<input type="file" name="image" accept="image/*">
{% if build and build.image_url %}<div class="current-image"><div class="hint">Current image:</div><img src="{{ build.image_url }}" alt="current"></div>{% endif %}
</div>
<div class="form-group"><label>Sort Order</label>
<input type="number" name="sort_order" value="{{ build.sort_order if build else 0 }}" placeholder="0"></div>
<div class="form-group"><div class="checkbox-row">
<input type="checkbox" name="is_active" value="true" {{ 'checked' if build and build.is_active else 'checked' if not build else '' }}>
<label>Active (visible in Discord bot)</label>
</div></div>
<div class="actions">
<button type="submit" class="btn btn-green">Save</button>
<a href="/" class="btn btn-outline">Cancel</a>
</div>
</form>
</div>
</body>
</html>"""


def create_admin_app():
    from fastapi import FastAPI, Request, Form, UploadFile, File, HTTPException
    from fastapi.responses import HTMLResponse, RedirectResponse
    from fastapi.staticfiles import StaticFiles
    from jinja2 import Environment, FileSystemLoader
    import io

    app = FastAPI()
    static_dir = os.path.join(BASE_DIR, "static")
    os.makedirs(static_dir, exist_ok=True)
    app.mount("/static", StaticFiles(directory=static_dir), name="static")
    app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

    # Write templates to disk (jinja2 needs files)
    tpl_dir = os.path.join(BASE_DIR, "templates")
    os.makedirs(tpl_dir, exist_ok=True)
    with open(os.path.join(tpl_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(INDEX_HTML)
    with open(os.path.join(tpl_dir, "form.html"), "w", encoding="utf-8") as f:
        f.write(FORM_HTML)

    jinja_env = Environment(loader=FileSystemLoader(tpl_dir), auto_reload=True, cache_size=0)

    def render(name, ctx):
        return HTMLResponse(content=jinja_env.get_template(name).render(**ctx))

    @app.get("/api/builds")
    def api_list(weapon: str = None, mode: str = None, active_only: bool = True):
        db = SessionLocal()
        q = db.query(WeaponBuild)
        if active_only:
            q = q.filter(WeaponBuild.is_active == True)
        if weapon:
            q = q.filter(WeaponBuild.weapon_name.ilike(f"%{weapon}%"))
        if mode:
            q = q.filter(WeaponBuild.game_mode.ilike(f"%{mode}%"))
        builds = q.order_by(WeaponBuild.sort_order, WeaponBuild.id).all()
        db.close()
        return [build_to_dict(b) for b in builds]

    @app.get("/api/builds/{bid}")
    def api_get(bid: int):
        db = SessionLocal()
        b = db.query(WeaponBuild).filter(WeaponBuild.id == bid).first()
        db.close()
        if not b:
            raise HTTPException(404, "Not found")
        return build_to_dict(b)

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request):
        db = SessionLocal()
        builds = db.query(WeaponBuild).order_by(WeaponBuild.sort_order, WeaponBuild.id).all()
        db.close()
        data = [build_to_dict(b) for b in builds]
        active = sum(1 for b in data if b["is_active"])
        return render("index.html", {"request": request, "builds": data, "active_count": active, "inactive_count": len(data) - active})

    @app.get("/add", response_class=HTMLResponse)
    def add_form(request: Request):
        return render("form.html", {"request": request, "build": None, "action": "/add", "title": "Add New Build"})

    @app.post("/add")
    def add_build(weapon_name: str = Form(...), weapon_type: str = Form("Assault Rifle"),
                  game_mode: str = Form(...), loadout_code: str = Form(...), tags: str = Form(""),
                  description: str = Form(""), author: str = Form("deltaforcetools.gg"),
                  sort_order: int = Form(0), is_active: bool = Form(True), image: UploadFile = File(None)):
        db = SessionLocal()
        b = WeaponBuild(weapon_name=weapon_name, weapon_type=weapon_type, game_mode=game_mode,
                        loadout_code=loadout_code, tags=tags, description=description,
                        author=author, sort_order=sort_order, is_active=is_active)
        if image and image.filename:
            ext = os.path.splitext(image.filename)[1]
            fn = f"{uuid.uuid4().hex}{ext}"
            with open(os.path.join(UPLOAD_DIR, fn), "wb") as f:
                shutil.copyfileobj(image.file, f)
            b.image_url = f"/uploads/{fn}"
        db.add(b)
        db.commit()
        db.close()
        return RedirectResponse("/", status_code=303)

    @app.get("/edit/{bid}", response_class=HTMLResponse)
    def edit_form(request: Request, bid: int):
        db = SessionLocal()
        b = db.query(WeaponBuild).filter(WeaponBuild.id == bid).first()
        db.close()
        if not b:
            raise HTTPException(404, "Not found")
        return render("form.html", {"request": request, "build": build_to_dict(b), "action": f"/edit/{bid}", "title": "Edit Build"})

    @app.post("/edit/{bid}")
    def edit_build(bid: int, weapon_name: str = Form(...), weapon_type: str = Form("Assault Rifle"),
                   game_mode: str = Form(...), loadout_code: str = Form(...), tags: str = Form(""),
                   description: str = Form(""), author: str = Form("deltaforcetools.gg"),
                   sort_order: int = Form(0), is_active: bool = Form(True), image: UploadFile = File(None)):
        db = SessionLocal()
        b = db.query(WeaponBuild).filter(WeaponBuild.id == bid).first()
        if not b:
            db.close()
            raise HTTPException(404, "Not found")
        b.weapon_name = weapon_name; b.weapon_type = weapon_type; b.game_mode = game_mode
        b.loadout_code = loadout_code; b.tags = tags; b.description = description
        b.author = author; b.sort_order = sort_order; b.is_active = is_active
        if image and image.filename:
            ext = os.path.splitext(image.filename)[1]
            fn = f"{uuid.uuid4().hex}{ext}"
            with open(os.path.join(UPLOAD_DIR, fn), "wb") as f:
                shutil.copyfileobj(image.file, f)
            b.image_url = f"/uploads/{fn}"
        db.commit()
        db.close()
        return RedirectResponse("/", status_code=303)

    @app.post("/delete/{bid}")
    def delete_build(bid: int):
        db = SessionLocal()
        b = db.query(WeaponBuild).filter(WeaponBuild.id == bid).first()
        if not b:
            db.close()
            raise HTTPException(404, "Not found")
        if b.image_url and b.image_url.startswith("/uploads/"):
            p = os.path.join(UPLOAD_DIR, b.image_url.replace("/uploads/", ""))
            if os.path.exists(p):
                os.remove(p)
        db.delete(b)
        db.commit()
        db.close()
        return RedirectResponse("/", status_code=303)

    @app.post("/toggle/{bid}")
    def toggle_build(bid: int):
        db = SessionLocal()
        b = db.query(WeaponBuild).filter(WeaponBuild.id == bid).first()
        if not b:
            db.close()
            raise HTTPException(404, "Not found")
        b.is_active = not b.is_active
        db.commit()
        db.close()
        return RedirectResponse("/", status_code=303)

    return app


# ==================== Discord Bot ====================
def create_bot():
    import discord
    from discord.ext import commands
    import aiohttp

    intents = discord.Intents.default()
    intents.message_content = True
    bot = commands.Bot(command_prefix="/", intents=intents)

    async def api_get(weapon=None, mode=None):
        params = {"active_only": "true"}
        if weapon:
            params["weapon"] = weapon
        if mode:
            params["mode"] = mode
        async with aiohttp.ClientSession() as s:
            r = await s.get(f"{API_BASE}/api/builds", params=params, timeout=aiohttp.ClientTimeout(total=10))
            return await r.json() if r.status == 200 else []

    def make_embed(results, query):
        if not results:
            e = discord.Embed(title="No Results Found",
                              description=f"No loadout found for **{query}**.\nCheck: {SITE_URL}/weapon-builds",
                              color=discord.Color.red())
            e.add_field(name="Try", value="`/loadout CI-19`, `/loadout AKM`, `/loadout K416`", inline=False)
            return e

        top = results[0]
        e = discord.Embed(title=f"🎯 {top['weapon_name']} — {top['game_mode']}",
                          description=f"**Loadout Code:**\n```\n{top['loadout_code']}\n```",
                          color=discord.Color.green())
        if top.get("tags"):
            e.add_field(name="Tags", value=top["tags"], inline=True)
        e.add_field(name="Author", value=top.get("author", ""), inline=True)
        e.add_field(name="Type", value=top.get("weapon_type", ""), inline=True)
        img = top.get("image_url", "")
        if img:
            if img.startswith("/"):
                img = f"{API_BASE}{img}"
            e.set_image(url=img)
        e.add_field(name="🔗 Full Build", value=f"[Open →]({SITE_URL}/weapon-builds)", inline=False)
        if top.get("description"):
            e.add_field(name="Tips", value=top["description"], inline=False)
        if len(results) > 1:
            lines = [f"• **{b['weapon_name']}** ({b['game_mode']}) — `{b['loadout_code'][:30]}...`" for b in results[1:5]]
            e.add_field(name=f"More ({len(results)-1})", value="\n".join(lines), inline=False)
        e.set_footer(text="🔥 deltaforcetools.gg — Map, Auction, Daily Codes, 3D Map")
        return e

    @bot.tree.command(name="loadout", description="Search weapon loadout code")
    async def loadout_cmd(interaction: discord.Interaction, weapon: str, mode: str = None):
        await interaction.response.defer_thinking()
        results = await api_get(weapon=weapon, mode=mode)
        await interaction.followup.send(embed=make_embed(results, weapon))

    @bot.tree.command(name="popular", description="Show most popular loadouts")
    async def popular_cmd(interaction: discord.Interaction, mode: str = None):
        await interaction.response.defer_thinking()
        results = await api_get(mode=mode)[:5]
        e = discord.Embed(title="🔥 Most Popular Loadouts", color=discord.Color.gold())
        for i, b in enumerate(results[:5], 1):
            e.add_field(name=f"#{i} — {b['weapon_name']} ({b['game_mode']})",
                        value=f"```\n{b['loadout_code']}\n```\n{b.get('tags','')} | [Details]({SITE_URL}/weapon-builds)",
                        inline=False)
        e.set_footer(text="🔥 deltaforcetools.gg")
        await interaction.followup.send(embed=e)

    @bot.tree.command(name="daily", description="Get today's daily codes")
    async def daily_cmd(interaction: discord.Interaction):
        e = discord.Embed(title="📋 Daily Codes", description=f"👉 [Check Daily Codes →]({SITE_URL})", color=discord.Color.blue())
        await interaction.response.send_message(embed=e)

    @bot.tree.command(name="auction", description="Check auction house prices")
    async def auction_cmd(interaction: discord.Interaction):
        e = discord.Embed(title="💰 Auction House", description=f"👉 [Auction Tracker →]({SITE_URL}/auction)", color=discord.Color.purple())
        await interaction.response.send_message(embed=e)

    @bot.tree.command(name="map", description="View 3D interactive map")
    async def map_cmd(interaction: discord.Interaction):
        e = discord.Embed(title="🗺️ 3D Map", description=f"👉 [Open Map →]({SITE_URL})", color=discord.Color.teal())
        await interaction.response.send_message(embed=e)

    @bot.event
    async def on_ready():
        print(f"  Bot logged in as {bot.user} (ID: {bot.user.id})")
        try:
            synced = await bot.tree.sync()
            print(f"  Synced {len(synced)} slash commands")
        except Exception as e:
            print(f"  Sync failed: {e}")

    @bot.event
    async def on_message(message):
        if message.author.bot:
            return
        keywords = ["ci-19", "akm", "k416", "aug", "as val", "ak-12", "m7", "smg-45",
                     "s12k", "svd", "mp5", "m249", "pp-19", "sr-25", "vector",
                     "scar-h", "g36", "m4a1", "pkp", "qbz-95", "aks-74"]
        triggers = ["build", "loadout", "改枪", "code", "配装", "best"]
        cl = message.content.lower()
        if any(t in cl for t in triggers):
            for w in keywords:
                if w in cl:
                    results = await api_get(weapon=w)
                    if results:
                        await message.reply(embed=make_embed(results, w))
                    break

    return bot


# ==================== Main ====================
def main():
    print("=" * 50)
    print("  DeltaForce Tools — Discord Bot + Admin")
    print("=" * 50)

    # Step 1: Import data
    print("\n[1/3] Importing weapon builds from deltaforcetools.gg...")
    asyncio.run(import_data())

    # Step 2: Start admin backend in background thread
    print("\n[2/3] Starting admin panel on port %d..." % PORT)
    import uvicorn
    app = create_admin_app()
    config = uvicorn.Config(app, host="0.0.0.0", port=PORT, log_level="warning")
    server = uvicorn.Server(config)
    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()
    time.sleep(2)
    print(f"  Admin panel: http://localhost:{PORT}")
    print(f"  API: http://localhost:{PORT}/api/builds")

    # Step 3: Start Discord bot
    print("\n[3/3] Starting Discord bot...")
    if not BOT_TOKEN or BOT_TOKEN == "YOUR_TOKEN_HERE":
        print("  ERROR: No bot token found!")
        print("  Set it: set DISCORD_BOT_TOKEN=your-token")
        print("  Or edit BOT_TOKEN at top of this file.")
        return

    bot = create_bot()
    bot.run(BOT_TOKEN)


if __name__ == "__main__":
    main()
