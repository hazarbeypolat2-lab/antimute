import os
import asyncio
import logging
import discord
from discord import app_commands
from aiohttp import web

logging.basicConfig(level=logging.INFO)
intents = discord.Intents.default()
intents.voice_states = True
protected = set()

class Bot(discord.Client):
    async def setup_hook(self):
        await tree.sync()

client = Bot(intents=intents)
tree = app_commands.CommandTree(client)

async def authorized(i):
    if i.guild and (i.user.id == i.guild.owner_id or (isinstance(i.user, discord.Member) and any(role.id == 1516554204661940256 for role in i.user.roles))):
        return True
    await i.response.send_message("Nur der Server-Owner oder die freigegebene Co-Owner-Rolle darf den Schutz verwalten.", ephemeral=True)
    return False

async def restore(member):
    if member.voice and (member.voice.mute or member.voice.deaf):
        try:
            changes = {}
            if member.voice.mute:
                changes["mute"] = False
            if member.voice.deaf:
                changes["deafen"] = False
            await member.edit(**changes, reason="Owner-authorized voice protection")
        except discord.HTTPException:
            logging.exception("Unmute failed")

@client.event
async def on_voice_state_update(member, before, after):
    if after.channel and (after.mute or after.deaf) and ((after.mute and not before.mute) or (after.deaf and not before.deaf) or before.channel != after.channel) and (member.guild.id, member.id) in protected:
        await restore(member)

@tree.command(description="Voice-Schutz aktivieren")
@app_commands.guild_only()
async def protect(i: discord.Interaction, user: discord.Member):
    if not await authorized(i):
        return
    protected.add((i.guild_id, user.id))
    await i.response.send_message("Schutz aktiviert.", ephemeral=True)
    await restore(user)

@tree.command(description="Voice-Schutz entfernen")
@app_commands.guild_only()
async def unprotect(i: discord.Interaction, user: discord.Member):
    if not await authorized(i):
        return
    protected.discard((i.guild_id, user.id))
    await i.response.send_message("Schutz entfernt.", ephemeral=True)

@tree.command(name="protected", description="Geschützte Mitglieder anzeigen")
@app_commands.guild_only()
async def protected_list(i: discord.Interaction):
    if not await authorized(i):
        return
    rows = [f"<@{u}>" for g, u in protected if g == i.guild_id]
    await i.response.send_message(("\n".join(rows) or "Keine Mitglieder.")[:1900], ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

async def main():
    app = web.Application()
    async def health(request):
        return web.Response(text="Online" if client.is_ready() else "Waiting for Discord", status=200 if client.is_ready() else 503)
    async def live(request):
        return web.Response(text="Process running")
    app.router.add_get("/", health)
    app.router.add_get("/live", live)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", "10000"))).start()
    delay = 1800
    try:
        while True:
            try:
                await client.start(os.environ["DISCORD_TOKEN"])
                break
            except discord.HTTPException as exc:
                if exc.status != 429:
                    raise
                logging.warning("Discord rate limit; waiting %s seconds", delay)
                await client.close()
                await asyncio.sleep(delay)
                client.clear()
                delay = min(delay * 2, 14400)
    finally:
        await client.close()
        await runner.cleanup()

asyncio.run(main())
