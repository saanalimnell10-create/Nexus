import discord
from discord.ext import commands

ROLE_PACKS = {
    "pings": {
        "label": "Ping Roles",
        "emoji": "🔔",
        "roles": [
            ("Announcements Ping", None),
            ("Giveaway Ping", None),
            ("Event Ping", None),
            ("Poll Ping", None),
            ("Partner Ping", None),
            ("Revive Chat Ping", None),
        ],
    },
    "colors": {
        "label": "Color Roles",
        "emoji": "🎨",
        "roles": [
            ("Red", discord.Color.red()),
            ("Orange", discord.Color.orange()),
            ("Yellow", discord.Color.gold()),
            ("Green", discord.Color.green()),
            ("Blue", discord.Color.blue()),
            ("Purple", discord.Color.purple()),
            ("Pink", discord.Color.magenta()),
        ],
    },
    "age": {
        "label": "Age Range Roles",
        "emoji": "🎂",
        "roles": [
            ("13-15", None),
            ("16-17", None),
            ("18+", None),
        ],
    },
    "pronouns": {
        "label": "Pronoun Roles",
        "emoji": "💬",
        "roles": [
            ("He/Him", None),
            ("She/Her", None),
            ("They/Them", None),
            ("Any Pronouns", None),
        ],
    },
    "levels": {
        "label": "Level Milestone Roles",
        "emoji": "⭐",
        "roles": [
            ("Level 1 - Newcomer", discord.Color.light_grey()),
            ("Level 5 - Regular", discord.Color.teal()),
            ("Level 10 - Active", discord.Color.blurple()),
            ("Level 20 - Veteran", discord.Color.gold()),
            ("Level 50 - Legend", discord.Color.brand_red()),
        ],
    },
}


class SelfRoleSelect(discord.ui.Select):
    def __init__(self, pack_key: str, role_names: list[str]):
        self.pack_key = pack_key
        options = [
            discord.SelectOption(label=name[:100], value=name[:100])
            for name in role_names[:25]
        ]
        super().__init__(
            placeholder=f"Toggle {ROLE_PACKS[pack_key]['label']}...",
            min_values=0,
            max_values=len(options),
            options=options,
            custom_id=f"self_role_select:{pack_key}",
        )

    async def callback(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return

        pack_role_names = {name for name, _ in ROLE_PACKS[self.pack_key]["roles"]}
        selected_names = set(self.values)

        to_add = []
        to_remove = []

        for r_name in pack_role_names:
            role = discord.utils.get(interaction.guild.roles, name=r_name)
            if not role:
                continue
            has_role = role in interaction.user.roles
            wants_role = r_name in selected_names
            if wants_role and not has_role:
                to_add.append(role)
            elif not wants_role and has_role:
                to_remove.append(role)

        try:
            if to_add:
                await interaction.user.add_roles(*to_add, reason="Self-role panel selection")
            if to_remove:
                await interaction.user.remove_roles(*to_remove, reason="Self-role panel deselection")
            await interaction.response.send_message(
                f"✅ Updated your **{ROLE_PACKS[self.pack_key]['label']}** roles!",
                ephemeral=True,
            )
        except discord.Forbidden:
            await interaction.response.send_message(
                "❌ I need **Manage Roles** above those roles to assign or remove them.",
                ephemeral=True,
            )


class SelfRoleView(discord.ui.View):
    def __init__(self, pack_key: str, role_names: list[str]):
        super().__init__(timeout=None)
        self.add_item(SelfRoleSelect(pack_key, role_names))


class AutoSetupView(discord.ui.View):
    def __init__(self, cog: "RolesSetup", guild: discord.Guild):
        super().__init__(timeout=180)
        self.cog = cog
        self.guild = guild
        self.selected_packs: list[str] = []

        options = [
            discord.SelectOption(
                label=cfg["label"],
                value=key,
                emoji=cfg["emoji"],
                description=f"Creates {len(cfg['roles'])} roles without duplicates",
            )
            for key, cfg in ROLE_PACKS.items()
        ]
        self.pack_select = discord.ui.Select(
            placeholder="Select role packs to create...",
            min_values=1,
            max_values=len(options),
            options=options,
        )
        self.pack_select.callback = self.on_select
        self.add_item(self.pack_select)

    async def on_select(self, interaction: discord.Interaction):
        self.selected_packs = list(self.pack_select.values)
        await interaction.response.send_message(
            f"Selected packs: `{', '.join(self.selected_packs)}`. Click **Create Selected Roles** below.",
            ephemeral=True,
        )

    @discord.ui.button(label="Create Selected Roles", style=discord.ButtonStyle.success)
    async def create_roles_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.selected_packs:
            await interaction.response.send_message(
                "⚠️ Pick at least one role pack from the dropdown first.", ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=True)
        created_count = 0
        skipped_count = 0

        for pack_key in self.selected_packs:
            pack = ROLE_PACKS[pack_key]
            for role_name, color in pack["roles"]:
                existing = discord.utils.get(self.guild.roles, name=role_name)
                if existing:
                    skipped_count += 1
                    continue
                try:
                    await self.guild.create_role(
                        name=role_name,
                        color=color or discord.Color.default(),
                        mentionable=(pack_key == "pings"),
                        reason="Auto-setup role creation",
                    )
                    created_count += 1
                except discord.Forbidden:
                    await interaction.followup.send(
                        "❌ Missing **Manage Roles** permission. Move my bot role higher in Server Settings > Roles.",
                        ephemeral=True,
                    )
                    return

        await interaction.followup.send(
            f"✅ Done! Created **{created_count}** new role(s) and skipped **{skipped_count}** existing role(s).",
            ephemeral=True,
        )


class RolesSetup(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Register persistent views for all packs so buttons/menus survive restarts
        for key, cfg in ROLE_PACKS.items():
            names = [r_name for r_name, _ in cfg["roles"]]
            self.bot.add_view(SelfRoleView(key, names))

    @commands.command()
    @commands.has_permissions(administrator=True)
    async def autosetup(self, ctx: commands.Context):
        """Interactive role pack creator (pings, colors, age ranges, pronouns, levels)."""
        embed = discord.Embed(
            title="🛠️ Server Role Auto-Setup",
            description=(
                "Choose which role packs you want to create in **this server**.\n"
                "Existing roles with the same name are automatically skipped."
            ),
            color=discord.Color.blurple(),
        )
        await ctx.send(embed=embed, view=AutoSetupView(self, ctx.guild))

    @commands.command()
    @commands.has_permissions(administrator=True)
    async def rolepanel(self, ctx: commands.Context, pack_key: str):
        """Posts a self-role dropdown for a pack: pings, colors, age, pronouns, levels."""
        key = pack_key.lower()
        if key not in ROLE_PACKS:
            valid = ", ".join(f"`{k}`" for k in ROLE_PACKS)
            await ctx.send(f"❌ Unknown pack `{pack_key}`. Choose from: {valid}")
            return

        pack = ROLE_PACKS[key]
        names = [r_name for r_name, _ in pack["roles"]]
        embed = discord.Embed(
            title=f"{pack['emoji']} {pack['label']}",
            description="Select or deselect roles from the dropdown below to update your profile.",
            color=discord.Color.blurple(),
        )
        await ctx.send(embed=embed, view=SelfRoleView(key, names))

    @commands.command()
    async def ping(self, ctx: commands.Context):
        """Shows WebSocket latency."""
        latency_ms = round(self.bot.latency * 1000)
        await ctx.send(f"🏓 Pong! Latency: **{latency_ms} ms**")


async def setup(bot: commands.Bot):
    await bot.add_cog(RolesSetup(bot))
