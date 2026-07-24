"""
Delta Force Tools Discord Bot
Reads weapon build data from the admin backend API.
Features: Slash commands, dropdown menu for multiple builds, site promotion.
"""

import discord
from discord.ext import commands
import aiohttp
import os

# --- Configuration ---
BOT_TOKEN = os.environ.get("DISCORD_BOT_TOKEN", "")
API_BASE = os.environ.get("API_BASE_URL", "http://localhost:8000")
SITE_URL = os.environ.get("SITE_URL", "https://deltaforcetools.gg")
ALLOWED_CHANNEL_IDS = set()

# --- Bot Setup ---
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="/", intents=intents)


# ==================== API Helper ====================

async def api_get_builds(weapon: str = None, mode: str = None) -> list:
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


# ==================== Embed Builder ====================

def build_embed_single(build: dict) -> discord.Embed:
    """Create embed for a single build (used in dropdown callback)."""
    tags = build.get("tags", "")
    desc = build.get("description", "")

    embed = discord.Embed(
        title=f"🎯 {build['weapon_name']} — {build['game_mode']}",
        description=f"**Loadout Code:**\n```\n{build['loadout_code']}\n```",
        color=discord.Color.green(),
    )

    if tags:
        embed.add_field(name="Tags", value=tags, inline=True)
    embed.add_field(name="Author", value=build.get("author", ""), inline=True)
    embed.add_field(name="Type", value=build.get("weapon_type", ""), inline=True)

    img_url = build.get("image_url", "")
    if img_url:
        if img_url.startswith("/"):
            img_url = f"{API_BASE}{img_url}"
        embed.set_image(url=img_url)

    embed.add_field(
        name="🔗 View Full Build",
        value=f"[Open on deltaforcetools.gg]({SITE_URL}/weapon-builds)",
        inline=False,
    )

    if desc:
        embed.add_field(name="Tips", value=desc, inline=False)

    embed.set_footer(
        text="🔥 deltaforcetools.gg — Map, Auction Prices & Weapon Builds\n"
             "Features: 3D Map | Auction Tracker | Daily Codes | Upload Your Build →"
    )
    return embed


def build_embed_with_dropdown(results: list, query: str) -> tuple:
    """Create embed + dropdown for search results.
    Returns (embed, view) tuple.
    """
    if not results:
        embed = discord.Embed(
            title="No Results Found",
            description=f"No loadout found for **{query}**.\n"
                        f"Check all builds at: {SITE_URL}/weapon-builds",
            color=discord.Color.red(),
        )
        embed.add_field(
            name="Try Searching",
            value="Use `/loadout CI-19`, `/loadout AKM`, `/loadout K416` etc.",
            inline=False,
        )
        return embed, None

    top = results[0]
    embed = build_embed_single(top)

    # If only one result, no dropdown needed
    if len(results) == 1:
        return embed, None

    # Build dropdown options
    options = []
    for i, b in enumerate(results[:25]):  # Discord max 25 options
        mode = b.get("game_mode", "Unknown")
        tags = b.get("tags", "")
        label = f"{b['weapon_name']} - {mode}"
        # Discord option label max 100 chars
        if len(label) > 100:
            label = label[:97] + "..."
        description = tags[:100] if tags else b.get("weapon_type", "")
        options.append(discord.SelectOption(
            label=label,
            description=description,
            value=str(i),
            default=(i == 0),  # First one is selected by default
        ))

    select = discord.ui.Select(
        placeholder=f"Select a build ({len(results)} available)...",
        options=options,
        custom_id="build_select",
    )

    async def select_callback(interaction: discord.Interaction):
        idx = int(select.values[0])
        if idx < len(results):
            selected = results[idx]
            new_embed = build_embed_single(selected)
            # Update the default option
            for opt in select.options:
                opt.default = (opt.value == str(idx))
            await interaction.response.edit_message(embed=new_embed, view=view)

    select.callback = select_callback

    view = discord.ui.View()
    view.add_item(select)

    return embed, view


# ==================== Slash Commands ====================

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

    await interaction.response.defer()

    results = await api_get_builds(weapon=weapon, mode=mode)
    embed, view = build_embed_with_dropdown(results, weapon)

    if view:
        await interaction.followup.send(embed=embed, view=view)
    else:
        await interaction.followup.send(embed=embed)


@bot.tree.command(name="popular", description="Show the most popular weapon loadouts")
async def popular_cmd(interaction: discord.Interaction, mode: str = None):
    if ALLOWED_CHANNEL_IDS and interaction.channel_id not in ALLOWED_CHANNEL_IDS:
        await interaction.response.send_message("Not available in this channel.", ephemeral=True)
        return

    await interaction.response.defer()

    results = await api_get_builds(mode=mode)
    top_builds = results[:5]

    embed = discord.Embed(title="🔥 Most Popular Loadouts", color=discord.Color.gold())

    for i, b in enumerate(top_builds, 1):
        tags = b.get("tags", "")
        embed.add_field(
            name=f"#{i} — {b['weapon_name']} ({b['game_mode']})",
            value=f"```\n{b['loadout_code']}\n```\n"
                  f"{tags} | [Details]({SITE_URL}/weapon-builds)",
            inline=False,
        )

    embed.set_footer(text="🔥 deltaforcetools.gg — Map, Auction Prices & Weapon Builds")
    await interaction.followup.send(embed=embed)


@bot.tree.command(name="daily", description="Get today's daily codes")
async def daily_cmd(interaction: discord.Interaction):
    embed = discord.Embed(
        title="📋 Daily Codes",
        description=f"Get today's free codes!\n\n👉 [Check Daily Codes →]({SITE_URL})",
        color=discord.Color.blue(),
    )
    embed.set_footer(text="🔥 deltaforcetools.gg — Updated daily!")
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="auction", description="Check auction house prices")
async def auction_cmd(interaction: discord.Interaction):
    embed = discord.Embed(
        title="💰 Auction House Prices",
        description=f"Track prices, profit & sell timing!\n\n👉 [Auction Tracker →]({SITE_URL}/auction)",
        color=discord.Color.purple(),
    )
    embed.set_footer(text="🔥 deltaforcetools.gg — Real-time auction data")
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="map", description="View 3D interactive map")
async def map_cmd(interaction: discord.Interaction):
    embed = discord.Embed(
        title="🗺️ 3D Interactive Map",
        description=f"Explore Zero Dam, Layali Grove, Space City & Brakkesh!\n\n👉 [Open Map →]({SITE_URL})",
        color=discord.Color.teal(),
    )
    embed.set_footer(text="🔥 deltaforcetools.gg — Loot, extracts & more")
    await interaction.response.send_message(embed=embed)


# ==================== Events ====================

@bot.event
async def on_ready():
    print(f"\n{'='*50}")
    print(f"  Bot: {bot.user} (ID: {bot.user.id})")
    print(f"  Admin: http://localhost:8000")
    print(f"  Site: {SITE_URL}")
    print(f"  Syncing slash commands...")
    synced = await bot.tree.sync()
    print(f"  Synced {len(synced)} commands!")
    print(f"{'='*50}")
    print(f"  Bot is ONLINE. Try: /loadout CI-19")
    print(f"{'='*50}\n")


@bot.event
async def on_message(message: discord.Message):
    """Natural language detection for weapon queries."""
    if message.author.bot:
        return
    if message.content.startswith("/"):
        return

    if ALLOWED_CHANNEL_IDS and message.channel.id not in ALLOWED_CHANNEL_IDS:
        return

    weapon_keywords = [
        "ci-19", "akm", "k416", "aug", "as val", "ak-12", "m7",
        "smg-45", "s12k", "svd", "mp5", "m249", "pp-19", "sr-25",
        "vector", "scar-h", "scar-l", "g36", "m4a1", "pkp", "qbz-95",
        "aks-74", "sr-3m", "awm", "vss", "g3", "mcx", "sg552", "m16a4",
        "car-15", "r93", "sv-98", "mp7",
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
            embed, view = build_embed_with_dropdown(results, mentioned_weapon)
            if view:
                await message.reply(embed=embed, view=view)
            else:
                await message.reply(embed=embed)


# ==================== Main ====================

def main():
    if not BOT_TOKEN:
        print("ERROR: Set DISCORD_BOT_TOKEN env var")
        return

    print(f"API backend: {API_BASE}")
    print(f"Site URL: {SITE_URL}")
    bot.run(BOT_TOKEN)


if __name__ == "__main__":
    main()
