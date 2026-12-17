import discord
from discord.ext import commands


class HelpCategorySelect(discord.ui.Select):
    def __init__(self, bot: commands.Bot, prefix: str, author_id: int):
        self.bot = bot
        self.prefix = prefix
        self.author_id = author_id

        options = [
            discord.SelectOption(
                label="Overview",
                value="overview",
                emoji="📖",
                description="Bot overview and quick start guide",
            ),
            discord.SelectOption(
                label="Setup & Customization",
                value="setup",
                emoji="⚙️",
                description="Prefix, colors, nickname, forum, and panel",
            ),
            discord.SelectOption(
                label="Modmail & Staff",
                value="modmail",
                emoji="🎫",
                description="Tickets, notes, snippets, blocklist, transcripts",
            ),
            discord.SelectOption(
                label="Roles & Utility",
                value="roles",
                emoji="🎭",
                description="Auto-setup role packs, self-roles, and bot links",
            ),
        ]
        super().__init__(
            placeholder="Choose a help category...",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                "Run the help command yourself to use this menu.", ephemeral=True
            )
            return

        embed = self.build_embed(self.values[0])
        await interaction.response.edit_message(embed=embed)

    def build_embed(self, category: str) -> discord.Embed:
        p = self.prefix
        if category == "setup":
            embed = discord.Embed(
                title="⚙️ Setup & Server Customization",
                description="Configure the bot per server (Admin permissions required).",
                color=discord.Color.blurple(),
            )
            embed.add_field(
                name="Wizard & Panel",
                value=(
                    f"`{p}setup` — Pick Modmail Forum & Log channels\n"
                    f"`{p}panel` — Post the ticket category dropdown panel"
                ),
                inline=False,
            )
            embed.add_field(
                name="Appearance & Prefix",
                value=(
                    f"`{p}prefix` — Show active server prefix\n"
                    f"`{p}setprefix <prefix>` — Change command prefix\n"
                    f"`{p}setcolor <#hex>` — Change embed accent color\n"
                    f"`{p}setnick <name>` — Set bot nickname in this server\n"
                    f"`{p}setanon <name>` — Set anonymous staff reply label"
                ),
                inline=False,
            )
            return embed

        if category == "modmail":
            embed = discord.Embed(
                title="🎫 Modmail & Staff Tools",
                description="Manage tickets, user notes, snippets, and transcripts.",
                color=discord.Color.green(),
            )
            embed.add_field(
                name="Ticket Actions",
                value=(
                    f"`{p}claim` — Claim the current ticket thread\n"
                    f"`{p}a <text>` — Reply anonymously to the user\n"
                    f"`{p}reopen [user_id]` — Reopen a closed ticket thread\n"
                    f"`{p}close [reason]` — Close ticket & save transcript"
                ),
                inline=False,
            )
            embed.add_field(
                name="Notes, Snippets & Blocklist",
                value=(
                    f"`{p}note <text>` / `{p}notes` — Save or view internal staff notes\n"
                    f"`{p}addsnip <name> <text>` — Save a reusable reply snippet\n"
                    f"`{p}s <name>` / `{p}snips` — Send a snippet or list all snippets\n"
                    f"`{p}block <user_id> [reason]` / `{p}unblock <user_id>` — Manage DM blocklist"
                ),
                inline=False,
            )
            return embed

        if category == "roles":
            embed = discord.Embed(
                title="🎭 Roles & Utility",
                description="Auto-create role packs, self-role panels, and support links.",
                color=discord.Color.gold(),
            )
            embed.add_field(
                name="Role Auto-Setup",
                value=(
                    f"`{p}autosetup` — Pick role packs (pings, colors, age, pronouns, levels)\n"
                    f"`{p}rolepanel <pack>` — Post a self-role dropdown (`pings`, `colors`, `age`, `pronouns`, `levels`)"
                ),
                inline=False,
            )
            embed.add_field(
                name="Bot & Server Info",
                value=(
                    f"`{p}support` — Get Support Server & Bot Invite links\n"
                    f"`{p}ping` — Check bot latency"
                ),
                inline=False,
            )
            return embed

        embed = discord.Embed(
            title=f"📖 {self.bot.user.name} Help Menu",
            description=(
                f"Active prefix here: **`{p}`** (you can also mention {self.bot.user.mention}).\n"
                "Select a category below to view commands."
            ),
            color=discord.Color.blurple(),
        )
        embed.add_field(
            name="Quick Start for Admins",
            value=(
                f"1. Run `{p}setup` to choose your Modmail forum and log channel.\n"
                f"2. Run `{p}panel` in your support channel so members can open tickets.\n"
                f"3. Run `{p}autosetup` to generate starter roles without duplicates."
            ),
            inline=False,
        )
        return embed


class HelpView(discord.ui.View):
    def __init__(self, bot: commands.Bot, prefix: str, author_id: int):
        super().__init__(timeout=180)
        self.add_item(HelpCategorySelect(bot, prefix, author_id))


class HelpCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def get_active_prefix(self, ctx: commands.Context) -> str:
        default_prefix = self.bot.config.get("default_prefix", "!")
        if not ctx.guild:
            return default_prefix
        settings = self.bot.db.get_guild(ctx.guild.id)
        return (settings.get("prefix") if settings else None) or default_prefix

    @commands.command(name="help", aliases=["h"])
    async def help_command(self, ctx: commands.Context, section: str | None = None):
        """Interactive help menu with category dropdown."""
        prefix = self.get_active_prefix(ctx)
        selector = HelpCategorySelect(self.bot, prefix, ctx.author.id)
        valid = {"overview", "setup", "modmail", "roles"}
        chosen = section.lower() if section and section.lower() in valid else "overview"
        embed = selector.build_embed(chosen)
        await ctx.send(embed=embed, view=HelpView(self.bot, prefix, ctx.author.id))


async def setup(bot: commands.Bot):
    # Replace default help command cleanly so !help uses our interactive menu
    bot.remove_command("help")
    await bot.add_cog(HelpCog(bot))
