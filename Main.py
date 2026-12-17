import asyncio
import json
import os
from pathlib import Path
import discord
from discord.ext import commands
from database import BotDB
from keep_alive import start_keep_alive

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
DB_PATH = BASE_DIR / "bot_data.db"
COGS_DIR = BASE_DIR / "cogs"


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        default_cfg = {
            "token": "YOUR_BOT_TOKEN_HERE",
            "support_server_invite": "https://discord.gg/",
            "bot_log_channel_id": 0,
            "default_prefix": "!",
            "default_color": "#5865F2",
        }
        CONFIG_PATH.write_text(json.dumps(default_cfg, indent=2), encoding="utf-8")
        return default_cfg

    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


config = load_config()
db = BotDB(str(DB_PATH))
DEFAULT_PREFIX = config.get("default_prefix", "!")


async def get_prefix(bot_instance: commands.Bot, message: discord.Message):
    if not message.guild:
        return commands.when_mentioned_or(DEFAULT_PREFIX)(bot_instance, message)

    settings = db.get_guild(message.guild.id)
    prefix = (settings.get("prefix") if settings else None) or DEFAULT_PREFIX
    return commands.when_mentioned_or(prefix)(bot_instance, message)


intents = discord.Intents.default()
intents.messages = True
intents.message_content = True
intents.dm_messages = True
intents.members = True


class ModmailBot(commands.Bot):
    def __init__(self):
        super().__init__(
            command_prefix=get_prefix,
            intents=intents,
            help_command=commands.DefaultHelpCommand(),
        )
        self.config = config
        self.db = db

    async def setup_hook(self):
        COGS_DIR.mkdir(exist_ok=True)
        for file_path in sorted(COGS_DIR.glob("*.py")):
            if file_path.name.startswith("_"):
                continue
            ext_name = f"cogs.{file_path.stem}"
            try:
                await self.load_extension(ext_name)
                print(f"Loaded extension: {ext_name}")
            except Exception as exc:
                print(f"Failed to load {ext_name}: {exc}")

    async def on_ready(self):
        print(f"Logged in as {self.user} (ID: {self.user.id}) | Servers: {len(self.guilds)}")

    async def on_guild_join(self, guild: discord.Guild):
        self.db.ensure_guild(guild.id)
        log_channel_id = int(self.config.get("bot_log_channel_id") or 0)
        if not log_channel_id:
            return

        channel = self.get_channel(log_channel_id)
        if isinstance(channel, (discord.TextChannel, discord.Thread)):
            embed = discord.Embed(
                title="Joined New Server",
                color=discord.Color.green(),
            )
            embed.add_field(name="Server", value=f"{guild.name} (`{guild.id}`)", inline=False)
            embed.add_field(name="Members", value=str(guild.member_count or "Unknown"), inline=True)
            embed.add_field(name="Total Servers", value=str(len(self.guilds)), inline=True)
            if guild.icon:
                embed.set_thumbnail(url=guild.icon.url)
            await channel.send(embed=embed)

    async def on_command_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.CommandNotFound):
            return
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("You do not have permission to use that command.")
            return
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(f"Missing argument: `{error.param.name}`.")
            return
        if isinstance(error, commands.BadArgument):
            await ctx.send("One of the arguments you entered was invalid.")
            return

        print(f"Unhandled error in command '{ctx.command}': {error}")


bot = ModmailBot()


async def main():
    start_keep_alive()

    token = os.getenv("DISCORD_BOT_TOKEN") or config.get("token", "")
    if not token or token == "YOUR_BOT_TOKEN_HERE":
        raise RuntimeError(
            "Set DISCORD_BOT_TOKEN in your environment variables or config.json before running main.py."
        )

    async with bot:
        await bot.start(token)


if __name__ == "__main__":
    asyncio.run(main())
