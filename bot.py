import os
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
        app = web.Application()
        async def health(request):
            return web.Response(text="Online" if self.is_ready() else "Not ready", status=200 if self.is_ready() else 503)
        app.router.add_get("/", health)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        await web.TCPSite(self.runner, "0.0.0.0", int(os.getenv("PORT", "10000"))).start()
        await tree.sync()

client = Bot(intents=intents)
tree = app_commands.CommandTree(client)

async def authorized(i):
    if i.guild and i.user.id == i.guild.owner_id:
        return True
    await i.response.send_message("Nur der Server-Owner darf den Schutz verwalten.", ephemeral=True)
    return False

async def restore(member):
    if member.voice and member.voice.mute:
        try:
            await member.edit(mute=False, reason="Owner-authorized voice protection")
        except discord.HTTPException:
            logging.exception("Unmute failed")

@client.event
async def on_voice_state_update(member, before, after):
    if after.channel and after.mute and (not before.mute or before.channel != after.channel) and (member.guild.id, member.id) in protected:
        await restore(member)

@tree.command(description="Voice-Schutz aktivieren")
@app_commands.guild_only()
@app_commands.default_permissions(administrator=True)
async def protect(i: discord.Interaction, user: discord.Member):
    if not await authorized(i):
        return
    protected.add((i.guild_id, user.id))
    await i.response.send_message("Schutz aktiviert.", ephemeral=True)
    await restore(user)

@tree.command(description="Voice-Schutz entfernen")
@app_commands.guild_only()
@app_commands.default_permissions(administrator=True)
async def unprotect(i: discord.Interaction, user: discord.Member):
    if not await authorized(i):
        return
    protected.discard((i.guild_id, user.id))
    await i.response.send_message("Schutz entfernt.", ephemeral=True)

@tree.command(name="protected", description="Geschützte Mitglieder anzeigen")
@app_commands.guild_only()
@app_commands.default_permissions(administrator=True)
async def protected_list(i: discord.Interaction):
    if not await authorized(i):
        return
    rows = [f"<@{u}>" for g, u in protected if g == i.guild_id]
    await i.response.send_message(("\n".join(rows) or "Keine Mitglieder.")[:1900], ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

client.run(os.environ["DISCORD_TOKEN"])
