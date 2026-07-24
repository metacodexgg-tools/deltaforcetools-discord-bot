"""
Update weapon build images from deltaforcetools.gg
Run: python update_images.py
This adds weapon image URLs to existing builds in the database.
"""

import asyncio
import aiohttp
from bs4 import BeautifulSoup
import re
import urllib.parse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db import WeaponBuild, SessionLocal


async def fetch_images():
    """Fetch weapon image URLs from deltaforcetools.gg."""
    base = "https://deltaforcetools.gg"
    results = {}

    async with aiohttp.ClientSession() as session:
        for page in range(1, 6):
            url = f"{base}/weapon-builds?page={page}"
            print(f"  Fetching page {page}...")
            try:
                resp = await session.get(url, timeout=aiohttp.ClientTimeout(total=15))
                if resp.status != 200:
                    break
                html = await resp.text()
            except Exception as e:
                print(f"  Page {page} error: {e}")
                break

            soup = BeautifulSoup(html, "lxml")
            cards = soup.find_all("div", class_=re.compile(r"bg-full-cover"))
            if not cards:
                break

            for card in cards:
                # Get build_id from link
                build_id = ""
                for link in card.find_all("a", href=True):
                    m = re.match(r'/weapon-builds/(\d+)', link.get("href", ""))
                    if m:
                        build_id = m.group(1)
                        break

                # Get image URL
                img_url = ""
                for img in card.find_all("img"):
                    src = img.get("src", "")
                    if "static.deltaforcetools.gg" in src:
                        m = re.search(r'url=([^&]+)', src)
                        if m:
                            img_url = urllib.parse.unquote(m.group(1))
                        else:
                            img_url = src
                        break

                if build_id and img_url:
                    results[build_id] = img_url

    return results


async def main():
    print("Fetching weapon images from deltaforcetools.gg...")
    images = await fetch_images()
    print(f"\nFound {len(images)} weapon images.")

    db = SessionLocal()
    builds = db.query(WeaponBuild).all()
    updated = 0

    for build in builds:
        # Try to match by looking up the loadout code pattern
        # The build_id on the website corresponds to the build
        # We match by weapon_name + game_mode since we don't store build_id
        pass

    # Better approach: re-fetch build data with IDs and match
    print("\nMatching images to database builds...")
    base = "https://deltaforcetools.gg"

    async with aiohttp.ClientSession() as session:
        for page in range(1, 6):
            url = f"{base}/weapon-builds?page={page}"
            try:
                resp = await session.get(url, timeout=aiohttp.ClientTimeout(total=15))
                if resp.status != 200:
                    break
                html = await resp.text()
            except:
                break

            soup = BeautifulSoup(html, "lxml")
            cards = soup.find_all("div", class_=re.compile(r"bg-full-cover"))
            if not cards:
                break

            for card in cards:
                parts = [p.strip() for p in card.get_text(separator="|", strip=True).split("|") if p.strip()]

                # Get build_id
                build_id = ""
                for link in card.find_all("a", href=True):
                    m = re.match(r'/weapon-builds/(\d+)', link.get("href", ""))
                    if m:
                        build_id = m.group(1)
                        break

                # Get image URL
                img_url = ""
                for img in card.find_all("img"):
                    src = img.get("src", "")
                    if "static.deltaforcetools.gg" in src:
                        m = re.search(r'url=([^&]+)', src)
                        if m:
                            img_url = urllib.parse.unquote(m.group(1))
                        else:
                            img_url = src
                        break

                if not img_url:
                    continue

                # Get loadout code
                code_pattern = re.compile(
                    r'[A-Za-z0-9\s\-]+(?:Assault Rifle|Battle Rifle|Submachine Gun|Sniper Rifle|Light Machine Gun|Shotgun|Pistol|Designated Marksman Rifle)'
                    r'\-(?:Warfare|Operations)\-[A-Z0-9]{10,}'
                )
                standalone = re.compile(r'^[A-Z0-9]{20,}$')

                loadout_code = ""
                for part in parts:
                    m = code_pattern.search(part)
                    if m:
                        loadout_code = m.group(0).strip()
                        break
                    if standalone.match(part):
                        loadout_code = part
                        break

                # Match by loadout code in database
                if loadout_code:
                    build = db.query(WeaponBuild).filter(
                        WeaponBuild.loadout_code == loadout_code
                    ).first()
                    if build and not build.image_url:
                        build.image_url = img_url
                        updated += 1
                        print(f"  Updated: {build.weapon_name} ({build.game_mode}) -> {img_url}")

    db.commit()
    db.close()
    print(f"\nDone! Updated {updated} builds with images.")


if __name__ == "__main__":
    asyncio.run(main())
