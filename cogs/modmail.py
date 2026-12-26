import io
from datetime import datetime, timezone
import discord
from discord.ext import commands

CATEGORIES = {
    "partnership": {
        "label": "Partnership",
        "emoji": "🤝",
        "description": "Server partnerships and ad exchanges",
        "q1": "Server name and member count?",
        "q2": "Paste your server invite link and ad description:",
    },
    "report": {
        "label": "Report Member",
        "emoji": "🚨",
        "description": "Report rule-breaking or harassment",
        "q1": "Username and User ID of the person?",
        "q2": "Describe what happened and provide proof links:",
    },
    "gw_host": {
        "label": "GW Host / Sponsor",
        "emoji": "🎁",
        "description": "Sponsor or host a giveaway",
        "q1": "What prize are you sponsoring?",
        "q2": "Duration, number of winners, and requirements:",
    },
    "gw_claim": {
        "label": "GW Claim",
        "emoji": "🏆",
        "description": "Claim a giveaway prize you won",
        "q1": "Which giveaway did you win?",
        "q2": "Any extra details needed to receive your prize:",
    },
    "blacklist": {
        "label": "Blacklist / Appeal",
        "emoji": "⛔",
        "description": "Blacklist reports or appeals",
        "q1": "Is this a Blacklist Report or Appeal?",
        "q2": "Provide full details, IDs, and evidence:",
    },
    "support": {
        "label": "General Support",
        "emoji": "💬",
        "description": "General questions or help",
        "q1": "Short summary of your issue?",
        "q2": "Explain in detail how we can help:",
    },
}


class SetupView(discord.ui.View):
    def __init__(self, bot: commands.Bot, guild_id: int):
        super().__init__(timeout=180)
        self.bot = bot
        self.guild_id = guild_id

    @discord.ui.select(
        cls=discord.ui.ChannelSelect,
        channel_types=[discord.ChannelType.forum],
        placeholder="1. Choose Modmail Forum Channel...",
    )
    async def select_forum(
        self, interaction: discord.Interaction, select: discord.ui.ChannelSelect
    ):
        ch = select.values[0]
        self.bot.db.set_guild_field(self.guild_id, "modmail_forum_id", ch.id)
        await interaction.response.send_message(
            f"✅ Modmail Forum set to {ch.mention}!", ephemeral=True
        )

    @discord.ui.select(
        cls=discord.ui.ChannelSelect,
        channel_types=[discord.ChannelType.text],
        placeholder="2. Choose Transcript Log Channel...",
    )
    async def select_log(
        self, interaction: discord.Interaction, select: discord.ui.ChannelSelect
    ):
        ch = select.values[0]
        self.bot.db.set_guild_field(self.guild_id, "log_channel_id", ch.id)
        await interaction.response.send_message(
            f"✅ Log Channel set to {ch.mention}!", ephemeral=True
        )


class TicketModal(discord.ui.Modal):
    def __init__(self, cog: "Modmail", guild_id: int, category_key: str):
        cat = CATEGORIES[category_key]
        super().__init__(title=f"Open Ticket: {cat['label']}"[:45])
        self.cog = cog
        self.guild_id = guild_id
        self.category_key = category_key

        self.q1 = discord.ui.TextInput(
            label=cat["q1"][:45],
            style=discord.TextStyle.short,
            required=True,
            max_length=200,
        )
        self.q2 = discord.ui.TextInput(
            label=cat["q2"][:45],
            style=discord.TextStyle.paragraph,
            required=True,
            max_length=1500,
        )
        self.add_item(self.q1)
        self.add_item(self.q2)

    async def on_submit(self, interaction: discord.Interaction):
        db = self.cog.bot.db
        if db.is_blocked(self.guild_id, interaction.user.id):
            await interaction.response.send_message(
                "⛔ You are blocked from opening tickets in this server.", ephemeral=True
            )
            return

        if db.get_ticket_by_user(interaction.user.id):
            await interaction.response.send_message(
                "⚠️ You already have an open ticket! Just message me in DMs.",
                ephemeral=True,
            )
            return

        settings = db.get_guild(self.guild_id)
        forum_id = settings.get("modmail_forum_id")
        forum = self.cog.bot.get_channel(forum_id) if forum_id else None
        if not isinstance(forum, discord.ForumChannel):
            await interaction.response.send_message(
                "❌ Modmail isn't set up yet! Ask an admin to run `!setup`.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)

        cat = CATEGORIES[self.category_key]
        color = self.cog.get_color(self.guild_id)

        ticket_embed = discord.Embed(
            title=f"{cat['emoji']} {cat['label']}",
            color=color,
            timestamp=datetime.now(timezone.utc),
        )
        ticket_embed.set_author(
            name=f"{interaction.user} ({interaction.user.id})",
            icon_url=interaction.user.display_avatar.url,
        )
        ticket_embed.add_field(name=self.q1.label, value=self.q1.value, inline=False)
        ticket_embed.add_field(name=self.q2.label, value=self.q2.value, inline=False)

        count = db.get_user_ticket_count(interaction.user.id, self.guild_id) + 1
        info_embed = discord.Embed(title="👤 User Info", color=discord.Color.teal())
        info_embed.add_field(
            name="User",
            value=f"{interaction.user.mention} (`{interaction.user.id}`)",
            inline=False,
        )
        info_embed.add_field(
            name="Account Created",
            value=f"<t:{int(interaction.user.created_at.timestamp())}:R>",
            inline=True,
        )
        info_embed.add_field(name="Ticket #", value=str(count), inline=True)

        created = await forum.create_thread(
            name=f"[{cat['label']}] {interaction.user.name} - {interaction.user.id}"[:100],
            content=f"🆕 **[{cat['label'].upper()}]** Ticket opened by {interaction.user.mention}",
            embeds=[ticket_embed, info_embed],
            view=TicketControlView(self.cog),
        )

        db.create_ticket(
            interaction.user.id, self.guild_id, created.thread.id, self.category_key
        )
        await interaction.followup.send(
            f"📬 **Ticket opened in {cat['label']}!** Check your DMs.", ephemeral=True
        )
        try:
            await interaction.user.send(
                f"📬 **Ticket Created!** ({cat['label']})\n"
                "You can reply directly here to send more details or images to our staff team."
            )
        except discord.Forbidden:
            pass


class TicketCategorySelect(discord.ui.Select):
    def __init__(self, cog: "Modmail"):
        self.cog = cog
        options = [
            discord.SelectOption(
                label=cfg["label"],
                value=key,
                emoji=cfg["emoji"],
                description=cfg["description"][:100],
            )
            for key, cfg in CATEGORIES.items()
        ]
        super().__init__(
            placeholder="Select a ticket category...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="modmail_category_select",
        )

    async def callback(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message(
                "Please use this menu from a server ticket panel!", ephemeral=True
            )
            return
        await interaction.response.send_modal(
            TicketModal(self.cog, interaction.guild.id, self.values[0])
        )


class TicketCategoryView(discord.ui.View):
    def __init__(self, cog: "Modmail"):
        super().__init__(timeout=None)
        self.add_item(TicketCategorySelect(cog))


class TicketControlView(discord.ui.View):
    def __init__(self, cog: "Modmail"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(
        label="Claim", style=discord.ButtonStyle.primary, custom_id="modmail_claim_btn"
    )
    async def claim_btn(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if not self.cog.is_modmail_thread(interaction.channel):
            return
        self.cog.bot.db.set_claimed_by(interaction.channel.id, interaction.user.id)
        await interaction.response.send_message(
            f"🙋 Ticket claimed by {interaction.user.mention}."
        )

    @discord.ui.button(
        label="Toggle Urgent",
        style=discord.ButtonStyle.danger,
        custom_id="modmail_urgent_btn",
    )
    async def urgent_btn(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if not self.cog.is_modmail_thread(interaction.channel):
            return
        ticket = self.cog.bot.db.get_ticket_by_thread(interaction.channel.id)
        if not ticket:
            return
        new_prio = "normal" if ticket["priority"] == "urgent" else "urgent"
        self.cog.bot.db.set_priority(interaction.channel.id, new_prio)
        await interaction.response.send_message(
            "🚨 Marked as **URGENT**." if new_prio == "urgent" else "ℹ️ Reset to **Normal**."
        )

    @discord.ui.button(
        label="Close Ticket",
        style=discord.ButtonStyle.secondary,
        custom_id="modmail_close_btn",
    )
    async def close_btn(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if not self.cog.is_modmail_thread(interaction.channel):
            return
        await interaction.response.send_message(
            "🔒 Closing ticket and saving transcript..."
        )
        await self.cog.close_ticket_flow(
            interaction.channel, interaction.user, "Closed via button"
        )


class Modmail(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.mirrored_messages: dict[int, tuple[int, int]] = {}
        self.bot.add_view(TicketControlView(self))
        self.bot.add_view(TicketCategoryView(self))

    def get_color(self, guild_id: int) -> int:
        settings = self.bot.db.get_guild(guild_id)
        hex_str = (settings.get("embed_color") or "#5865F2").lstrip("#")
        try:
            return int(hex_str, 16)
        except ValueError:
            return 0x5865F2

    def is_modmail_thread(self, channel) -> bool:
        if not isinstance(channel, discord.Thread) or not channel.guild:
            return False
        settings = self.bot.db.get_guild(channel.guild.id)
        return channel.parent_id == settings.get("modmail_forum_id")

    async def send_reply_to_user(
        self,
        source_msg: discord.Message,
        content: str,
        attachments,
        anonymous: bool = False,
    ):
        ticket = self.bot.db.get_ticket_by_thread(source_msg.channel.id)
        if not ticket:
            await source_msg.channel.send("⚠️ No active ticket linked to this thread.")
            return

        user = await self.bot.fetch_user(ticket["user_id"])
        settings = self.bot.db.get_guild(ticket["guild_id"])
        anon_name = settings.get("anon_name") or "Staff Team"

        embed = discord.Embed(
            description=content or "*[Attachment]*",
            color=discord.Color.gold() if anonymous else discord.Color.green(),
            timestamp=datetime.now(timezone.utc),
        )
        if anonymous:
            embed.set_author(name=anon_name, icon_url=self.bot.user.display_avatar.url)
        else:
            embed.set_author(
                name=f"{source_msg.author.display_name} (Staff)",
                icon_url=source_msg.author.display_avatar.url,
            )

        try:
            await user.send(
                embed=embed, files=[await a.to_file() for a in attachments]
            )
            await source_msg.add_reaction("🕵️" if anonymous else "📨")
        except discord.Forbidden:
            await source_msg.channel.send(
                "❌ Could not DM user (DMs disabled or bot blocked)."
            )

    async def close_ticket_flow(
        self, thread: discord.Thread, closed_by: discord.User, reason: str
    ):
        ticket = self.bot.db.get_ticket_by_thread(thread.id)
        if ticket:
            user_id = ticket["user_id"]
            guild_id = ticket["guild_id"]
            self.bot.db.delete_ticket_by_thread(thread.id)
            try:
                user = await self.bot.fetch_user(user_id)
                await user.send(f"🔒 **Ticket Closed.**\n**Reason:** {reason}")
            except discord.Forbidden:
                pass

            settings = self.bot.db.get_guild(guild_id)
            log_id = settings.get("log_channel_id")
            log_channel = self.bot.get_channel(log_id) if log_id else None
            if isinstance(log_channel, (discord.TextChannel, discord.Thread)):
                lines = [
                    f"MODMAIL TRANSCRIPT - {thread.name}",
                    f"Closed by: {closed_by}",
                    f"Reason: {reason}",
                    "=" * 50,
                    "",
                ]
                async for m in thread.history(limit=500, oldest_first=True):
                    ts = m.created_at.strftime("%Y-%m-%d %H:%M UTC")
                    text = m.content or (m.embeds[0].description if m.embeds else "")
                    if text:
                        lines.append(f"[{ts}] {m.author}: {text}")

                file = discord.File(
                    io.BytesIO("\n".join(lines).encode("utf-8")),
                    filename=f"transcript-{user_id}.txt",
                )
                embed = discord.Embed(
                    title="📁 Ticket Closed",
                    color=discord.Color.red(),
                    timestamp=datetime.now(timezone.utc),
                )
                embed.add_field(name="Thread", value=thread.name, inline=False)
                embed.add_field(name="User ID", value=f"`{user_id}`", inline=True)
                embed.add_field(
                    name="Closed By", value=closed_by.mention, inline=True
                )
                embed.add_field(name="Reason", value=reason, inline=False)
                await log_channel.send(embed=embed, file=file)

        await thread.send(f"🔒 **Ticket closed.** Reason: *{reason}*")
        await thread.edit(archived=True, locked=True)

    # --- LISTENERS ---

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author == self.bot.user:
            return

        # 1. Incoming DM from user
        if isinstance(message.channel, discord.DMChannel):
            ticket = self.bot.db.get_ticket_by_user(message.author.id)
            if not ticket:
                await message.channel.send(
                    "👋 To open a ticket, use the **ticket panel** inside the server!"
                )
                return

            thread = self.bot.get_channel(ticket["thread_id"])
            if thread is None:
                try:
                    thread = await self.bot.fetch_channel(ticket["thread_id"])
                except discord.NotFound:
                    self.bot.db.delete_ticket_by_thread(ticket["thread_id"])
                    await message.channel.send(
                        "⚠️ Your previous ticket was closed. Please open a new one from the server!"
                    )
                    return

            embed = discord.Embed(
                description=message.content or "*[Attachment]*",
                color=self.get_color(ticket["guild_id"]),
                timestamp=datetime.now(timezone.utc),
            )
            embed.set_author(
                name=f"{message.author.display_name} ({message.author.id})",
                icon_url=message.author.display_avatar.url,
            )
            sent = await thread.send(
                embed=embed, files=[await a.to_file() for a in message.attachments]
            )
            self.mirrored_messages[message.id] = (thread.id, sent.id)
            await message.add_reaction("✅")
            return

        # 2. Staff reply inside Modmail thread
        if self.is_modmail_thread(message.channel):
            settings = self.bot.db.get_guild(message.guild.id)
            prefix = settings.get("prefix") or self.bot.config.get("default_prefix", "!")
            if message.content.startswith(prefix):
                return
            await self.send_reply_to_user(
                message, message.content, message.attachments, anonymous=False
            )

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if after.author.bot or not isinstance(after.channel, discord.DMChannel):
            return
        if before.content == after.content:
            return
        mapped = self.mirrored_messages.get(after.id)
        if not mapped:
            return
        thread_id, staff_msg_id = mapped
        channel = self.bot.get_channel(thread_id)
        if isinstance(channel, discord.Thread):
            try:
                staff_msg = await channel.fetch_message(staff_msg_id)
                embed = discord.Embed(
                    title="✏️ User Edited Message",
                    description=f"**Before:** {before.content or '*[Empty]*'}\n**After:** {after.content or '*[Empty]*'}",
                    color=discord.Color.orange(),
                    timestamp=datetime.now(timezone.utc),
                )
                await staff_msg.reply(embed=embed, mention_author=False)
            except discord.NotFound:
                pass

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if message.author.bot or not isinstance(message.channel, discord.DMChannel):
            return
        mapped = self.mirrored_messages.get(message.id)
        if not mapped:
            return
        thread_id, staff_msg_id = mapped
        channel = self.bot.get_channel(thread_id)
        if isinstance(channel, discord.Thread):
            try:
                staff_msg = await channel.fetch_message(staff_msg_id)
                embed = discord.Embed(
                    title="🗑️ User Deleted Message",
                    description=message.content or "*[No text content]*",
                    color=discord.Color.dark_red(),
                    timestamp=datetime.now(timezone.utc),
                )
                await staff_msg.reply(embed=embed, mention_author=False)
            except discord.NotFound:
                pass

    # --- ADMIN / SETUP COMMANDS ---

    @commands.command()
    @commands.has_permissions(administrator=True)
    async def setup(self, ctx):
        """Interactive setup wizard for this server."""
        embed = discord.Embed(
            title="⚙️ Modmail Setup Wizard",
            description="Use the dropdowns below to pick your **Modmail Forum Channel** and **Log Channel**.",
            color=self.get_color(ctx.guild.id),
        )
        await ctx.send(embed=embed, view=SetupView(self.bot, ctx.guild.id))

    @commands.command()
    @commands.has_permissions(administrator=True)
    async def setprefix(self, ctx, new_prefix: str):
        self.bot.db.set_guild_field(ctx.guild.id, "prefix", new_prefix)
        await ctx.send(f"✅ Server prefix set to `{new_prefix}`")

    @commands.command()
    @commands.has_permissions(administrator=True)
    async def setcolor(self, ctx, hex_color: str):
        clean = hex_color.lstrip("#")
        try:
            int(clean, 16)
            self.bot.db.set_guild_field(ctx.guild.id, "embed_color", f"#{clean}")
            await ctx.send(
                embed=discord.Embed(
                    title=f"🎨 Embed color updated to #{clean}", color=int(clean, 16)
                )
            )
        except ValueError:
    