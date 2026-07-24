import os

BOT_CODE = r'''import discord
from discord.ext import commands
import aiohttp
import os

BOT_TOKEN = os.environ.get("DISCORD_BOT_TOKEN", "")
API_BASE = os.environ.get("API_BASE_URL", "http://localhost:8000")
SITE_URL = os.environ.get("SITE_URL", "https://deltaforcetools.gg")
ALLOWED_CHANNEL_IDS = set()

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="/", intents=intents)


async def api_get_builds(weapon=None, mode=None):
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


def build_embed_single(build):
    tags = build.get("tags", "")
    desc = build.get("description", "")
    embed = discord.Embed(
        title=f"\U0001f3af {build['weapon_name']} \u2014 {build['game_mode']}",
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
    embed.add_field(name="\U0001f517 Full Build", value=f"[deltaforcetools.gg]({SITE_URL}/weapon-builds)", inline=False)
    if desc:
        embed.add_field(name="Tips", value=desc, inline=False)
    embed.set_footer(text="\U0001f525 deltaforcetools.gg \u2014 Map, Auction Prices & Weapon Builds\nFeatures: 3D Map | Auction Tracker | Daily Codes | Upload Your Build \u2192")
    return embed


class BuildDropdownView(discord.ui.View):
    def __init__(self, results):
        super().__init__(timeout=300)
        self.results = results
        options = []
        for i, b in enumerate(results[:25]):
            mode = b.get("game_mode", "Unknown")
            tags = b.get("tags", "")
            label = f"{b['weapon_name']} - {mode}"
            if len(label) > 100:
                label = label[:97] + "..."
            desc_text = tags[:100] if tags else b.get("weapon_type", "")
            options.append(discord.SelectOption(
                label=label,
                description=desc_text,
                value=str(i),
                default=(i == 0),
            ))
        self.select = discord.ui.Select(
            placeholder=f"Select a build ({len(results)} available)...",
            options=options,
        )
        self.select.callback = self.on_select
        self.add_item(self.select)

    async def on_select(self, interaction):
        idx = int(self.select.values[0])
        if idx < len(self.results):
            selected = self.results[idx]
            new_embed = build_embed_single(selected)
            for opt in self.select.options:
                opt.default = (opt.value == str(idx))
            await interaction.response.edit_message(embed=new_embed, view=self)


def build_embed_with_dropdown(results, query):
    if not results:
        embed = discord.Embed(
            title="No Results Found",
            description=f"No loadout found for **{query}**.\nCheck all builds at: {SITE_URL}/weapon-builds",
            color=discord.Color.red(),
        )
        embed.add_field(name="Try", value="/loadout CI-19, /loadout AKM, /loadout K416", inline=False)
        return embed, None
    top = results[0]
    embed = build_embed_single(top)
    if len(results) == 1:
        return embed, None
    view = BuildDropdownView(results)
    return embed, view


@bot.tree.command(name="loadout", description="Search weapon loadout code")
async def loadout_cmd(interaction: discord.Interaction, weapon: str, mode: str = None):
    await interaction.response.defer()
    results = await api_get_builds(weapon=weapon, mode=mode)
    embed, view = build_embed_with_dropdown(results, weapon)
    if view:
        await interaction.followup.send(embed=embed, view=view)
    else:
        await interaction.followup.send(embed=embed)


@bot.tree.command(name="popular", description="Show popular loadouts")
async def popular_cmd(interaction: discord.Interaction, mode: str = None):
    await interaction.response.defer()
    results = await api_get_builds(mode=mode)
    top_builds = results[:5]
    embed = discord.Embed(title="\U0001f525 Most Popular Loadouts", color=discord.Color.gold())
    for i, b in enumerate(top_builds[:5], 1):
        tags = b.get("tags", "")
        embed.add_field(
            name=f"#{i} {b['weapon_name']} ({b['game_mode']})",
            value=f"```\n{b['loadout_code']}\n```\n{tags} | [Details]({SITE_URL}/weapon-builds)",
            inline=False,
        )
    embed.set_footer(text="\U0001f525 deltaforcetools.gg")
    await interaction.followup.send(embed=embed)


@bot.tree.command(name="daily", description="Daily codes")
async def daily_cmd(interaction: discord.Interaction):
    embed = discord.Embed(title="\U0001f4cb Daily Codes", description=f"\U0001f449 [Check Daily Codes \u2192]({SITE_URL})", color=discord.Color.blue())
    embed.set_footer(text="\U0001f525 deltaforcetools.gg \u2014 Updated daily!")
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="auction", description="Auction house prices")
async def auction_cmd(interaction: discord.Interaction):
    embed = discord.Embed(title="\U0001f4b0 Auction House", description=f"\U0001f449 [Auction Tracker \u2192]({SITE_URL}/auction)", color=discord.Color.purple())
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="map", description="3D interactive map")
async def map_cmd(interaction: discord.Interaction):
    embed = discord.Embed(title="\U0001f5fa\ufe0f 3D Map", description=f"\U0001f449 [Open Map \u2192]({SITE_URL})", color=discord.Color.teal())
    await interaction.response.send_message(embed=embed)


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
async def on_message(message):
    if message.author.bot:
        return
    if message.content.startswith("/"):
        return
    weapon_keywords = ["ci-19","akm","k416","aug","as val","ak-12","m7","smg-45","s12k","mp5","m249","vector","scar-h","m4a1","aks-74","sr-25","sr-3m","awm","vss","g3","mcx","sg552","m16a4","car-15","r93","sv-98","mp7"]
    content_lower = message.content.lower()
    triggers = ["build","loadout","改枪","改枪码","code","配装","best"]
    if any(t in content_lower for t in triggers):
        for w in weapon_keywords:
            if w in content_lower:
                results = await api_get_builds(weapon=w)
                if results:
                    embed, view = build_embed_with_dropdown(results, w)
                    if view:
                        await message.reply(embed=embed, view=view)
                    else:
                        await message.reply(embed=embed)
                break


def main():
    if not BOT_TOKEN:
        print("ERROR: Set DISCORD_BOT_TOKEN env var")
        return
    print(f"API backend: {API_BASE}")
    print(f"Site URL: {SITE_URL}")
    bot.run(BOT_TOKEN)


if __name__ == "__main__":
    main()
'''

target = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot.py")
with open(target, "w", encoding="utf-8") as f:
    f.write(BOT_CODE)
print(f"bot.py has been written to {target}")
print(f"File size: {os.path.getsize(target)} bytes")

# Verify
with open(target, "r", encoding="utf-8") as f:
    content = f.read()
    print(f"Has dropdown: {'BuildDropdownView' in content}")
    print(f"Has defer (no defer_thinking): {'defer()' in content and 'defer_thinking' not in content}")
    print(f"No 'Other Builds': {'Other Builds' not in content}")
