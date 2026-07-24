"""
Scraper module for deltaforcetools.gg weapon builds.
Fetches build data from the website and caches it locally.
"""

import aiohttp
from bs4 import BeautifulSoup
import json
import re
import os
import time

BASE_URL = "https://deltaforcetools.gg"
CACHE_FILE = os.path.join(os.path.dirname(__file__), "builds_cache.json")
CACHE_DURATION = 3600  # 1 hour


class WeaponBuild:
    def __init__(self, weapon_name, game_mode, loadout_code, tags, build_id, author, copies):
        self.weapon_name = weapon_name
        self.game_mode = game_mode
        self.loadout_code = loadout_code
        self.tags = tags  # e.g. ["Meta Build", "All-Rounder"]
        self.build_id = build_id  # numeric ID for detail page URL
        self.author = author
        self.copies = copies

    def to_dict(self):
        return {
            "weapon_name": self.weapon_name,
            "game_mode": self.game_mode,
            "loadout_code": self.loadout_code,
            "tags": self.tags,
            "build_id": self.build_id,
            "author": self.author,
            "copies": self.copies,
        }

    @property
    def url(self):
        if self.build_id:
            return f"{BASE_URL}/weapon-builds/{self.build_id}"
        return f"{BASE_URL}/weapon-builds"

    @property
    def display_tags(self):
        return " | ".join(self.tags) if self.tags else "General"


async def fetch_builds(session: aiohttp.ClientSession) -> list[WeaponBuild]:
    """Fetch weapon builds from deltaforcetools.gg listing pages."""
    builds = []
    page = 1

    while True:
        url = f"{BASE_URL}/weapon-builds?page={page}"
        try:
            resp = await session.get(url, timeout=aiohttp.ClientTimeout(total=15))
            if resp.status != 200:
                break
            html = await resp.text()
        except Exception:
            break

        soup = BeautifulSoup(html, "lxml")
        page_builds = extract_builds_from_html(soup)

        if not page_builds:
            break

        builds.extend(page_builds)
        page += 1

        # Limit to 5 pages to avoid hammering the site
        if page > 5:
            break

    return builds


def extract_builds_from_html(soup: BeautifulSoup) -> list[WeaponBuild]:
    """Extract build data from the weapon-builds listing page HTML."""
    builds = []

    # Find build cards - they contain weapon name, game mode, loadout code
    # The site uses divs with bg-full-cover class for cards
    cards = soup.find_all("div", class_=re.compile(r"bg-full-cover"))

    for card in cards:
        text_content = card.get_text(separator="|", strip=True)
        parts = [p.strip() for p in text_content.split("|") if p.strip()]

        # Extract weapon name (usually first meaningful text)
        weapon_name = ""
        game_mode = ""
        loadout_code = ""
        tags = []
        build_id = ""
        author = "deltaforcetools.gg"
        copies = 0

        # Find loadout code pattern: "WeaponName Type-Mode-CODE" or standalone code
        code_pattern = re.compile(
            r'[A-Za-z0-9\s\-]+(?:Assault Rifle|Battle Rifle|Submachine Gun|Sniper Rifle|Light Machine Gun|Shotgun|Pistol|Designated Marksman Rifle)'
            r'\-(?:Warfare|Operations)\-[A-Z0-9]{10,}'
        )
        standalone_code = re.compile(r'^[A-Z0-9]{20,}$')

        for part in parts:
            m = code_pattern.search(part)
            if m:
                loadout_code = m.group(0).strip()
                continue
            m2 = standalone_code.match(part)
            if m2:
                loadout_code = part
                continue

        # Find game mode
        mode_set = {"Havoc Warfare", "Hazard Operations"}
        for part in parts:
            if part in mode_set:
                game_mode = part

        # Find tags
        tag_set = {
            "Meta Build", "Recommended Build", "Best Value",
            "All-Rounder", "Long-Range", "Close-Range",
            "High Burst", "Sustained Fire", "High Handling",
            "All Classes", "Assault", "Beginner-Friendly",
        }
        for part in parts:
            if part in tag_set:
                tags.append(part)

        # Find weapon name - first text that isn't a number, tag, or code
        for part in parts:
            if part in mode_set or part in tag_set:
                continue
            if part == "Copies" or part.startswith("by ") or part.startswith("Copied by"):
                continue
            if part == loadout_code:
                continue
            if re.match(r'^\d+$', part):  # pure numbers like vote counts
                continue
            # This should be the weapon name or build name
            if not weapon_name and len(part) > 1 and not re.match(r'^[A-Z0-9]{20,}$', part):
                weapon_name = part

        # Find author
        for part in parts:
            if part.startswith("by "):
                author = part[3:]

        # Find copies count
        for part in parts:
            if part.startswith("Copied by "):
                copies_str = part.replace("Copied by ", "").replace(" operators", "")
                try:
                    copies = int(copies_str)
                except ValueError:
                    copies = 0

        # Find build_id from links within the card
        links = card.find_all("a", href=True)
        for link in links:
            href = link.get("href", "")
            m = re.match(r'/weapon-builds/(\d+)', href)
            if m:
                build_id = m.group(1)
                break

        # Only add if we have a loadout code
        if loadout_code and weapon_name:
            builds.append(WeaponBuild(
                weapon_name=weapon_name,
                game_mode=game_mode,
                loadout_code=loadout_code,
                tags=tags,
                build_id=build_id,
                author=author,
                copies=copies,
            ))

    return builds


def load_cache() -> list[WeaponBuild]:
    """Load cached builds from file."""
    if not os.path.exists(CACHE_FILE):
        return []

    try:
        with open(CACHE_FILE, "r") as f:
            data = json.load(f)

        # Check cache age
        if time.time() - data.get("timestamp", 0) > CACHE_DURATION:
            return []

        return [WeaponBuild(**b) for b in data.get("builds", [])]
    except Exception:
        return []


def save_cache(builds: list[WeaponBuild]):
    """Save builds to cache file."""
    data = {
        "timestamp": time.time(),
        "builds": [b.to_dict() for b in builds],
    }
    with open(CACHE_FILE, "w") as f:
        json.dump(data, f, indent=2)


async def get_builds(session: aiohttp.ClientSession) -> list[WeaponBuild]:
    """Get builds from cache or fetch fresh data."""
    cached = load_cache()
    if cached:
        return cached

    builds = await fetch_builds(session)
    if builds:
        save_cache(builds)

    return builds


def search_builds(builds: list[WeaponBuild], query: str, mode: str = None) -> list[WeaponBuild]:
    """Search builds by weapon name and optionally by game mode."""
    query_lower = query.lower()
    results = []

    for b in builds:
        name_match = b.weapon_name.lower() == query_lower or query_lower in b.weapon_name.lower()
        mode_match = not mode or mode.lower() in b.game_mode.lower()

        if name_match and mode_match:
            results.append(b)

    # Sort by copies (most popular first)
    results.sort(key=lambda b: b.copies, reverse=True)
    return results
