"""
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
