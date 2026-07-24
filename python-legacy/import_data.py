"""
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
                    r'[A-Za-z0-9\s\-]+(?:Assault Rifle|Battle Rifle|Submachine Gun|Sniper Rifle|Light Machine Gun|Shotgun|Pistol|Designated Marksman Rifle)'
                    r'\-(?:Warfare|Operations)\-[A-Z0-9]{10,}'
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
                    if re.match(r'^\d+$', part):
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
    print(f"\nImported {len(builds)} builds: {builds}")


if __name__ == "__main__":
    asyncio.run(fetch_and_import())
