import asyncio
import os
import re
from typing import Optional
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()


def env_int(name: str, default: int = 0) -> int:
    raw = os.getenv(name, "").strip()
    return int(raw) if raw.isdigit() else default


TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
PANEL_CHANNEL_ID = env_int("PANEL_CHANNEL_ID", 0)
LOG_CHANNEL_ID = env_int("LOG_CHANNEL_ID", 0)
TICKET_CATEGORY_ID = env_int("TICKET_CATEGORY_ID", 0)

CATEGORY_OVERRIDES = {
    "game_roles": env_int("CATEGORY_GAME_ROLES_ID", 0),
    "smp_whitelist": env_int("CATEGORY_WHITELIST_ID", 0),
    "staff": env_int("CATEGORY_STAFF_ID", 0),
    "tiertest": env_int("CATEGORY_TIERTEST_ID", 0),
    "donate": env_int("CATEGORY_DONATE_ID", 0),
}

ROLE_STAFF_ID = env_int("ROLE_STAFF_ID", 0)
ROLE_TESTER_MC_ID = env_int("ROLE_TESTER_MC_ID", 0)
ROLE_TESTER_BS_ID = env_int("ROLE_TESTER_BS_ID", 0)
ROLE_TESTER_RB_ID = env_int("ROLE_TESTER_RB_ID", 0)

EMBED_COLOR = 0x2E7D32
ICON_PATH = "assets/server-icon.png"


def safe_channel_name(prefix: str, user: discord.User | discord.Member) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]", "", user.name.lower()) or "user"
    return f"{prefix}-{clean}"[:95]


def resolve_ticket_category(
    guild: discord.Guild, ticket_key: Optional[str] = None
) -> Optional[discord.CategoryChannel]:
    specific_id = CATEGORY_OVERRIDES.get(ticket_key or "", 0)
    target_id = specific_id or TICKET_CATEGORY_ID
    if not target_id:
        return None
    ch = guild.get_channel(target_id)
    return ch if isinstance(ch, discord.CategoryChannel) else None


async def send_log(guild: discord.Guild, embed: discord.Embed):
    if not LOG_CHANNEL_ID:
        return
    log_channel = guild.get_channel(LOG_CHANNEL_ID)
    if isinstance(log_channel, discord.TextChannel):
        await log_channel.send(embed=embed)


async def build_panel_message_payload() -> tuple[discord.Embed, Optional[discord.File]]:
    embed = discord.Embed(
        title="Открыть Тикет?",
        description=(
            "> Если вам нужно обратиться в поддержку или получить проходку на смп, "
            "нажмите на кнопку, соответствующую типу тикета, который вы хотите открыть."
        ),
        color=EMBED_COLOR,
    )
    file = None
    if os.path.exists(ICON_PATH):
        embed.set_thumbnail(url="attachment://server-icon.png")
        file = discord.File(ICON_PATH, filename="server-icon.png")
    return embed, file


async def create_ticket_channel(
    interaction: discord.Interaction,
    ticket_key: str,
    prefix: str,
    title: str,
    fields: list[tuple[str, str]],
    ping_role_id: int = 0,
    extra_note: Optional[str] = None,
):
    guild = interaction.guild
    if guild is None:
        return await interaction.response.send_message(
            "Команда работает только на сервере.", ephemeral=True
        )

    category = resolve_ticket_category(guild, ticket_key=ticket_key)

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        interaction.user: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            attach_files=True,
            embed_links=True,
            read_message_history=True,
        ),
        guild.me: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            manage_channels=True,
            manage_messages=True,
            read_message_history=True,
        ),
    }

    role_ids_to_allow = {r for r in (ROLE_STAFF_ID, ping_role_id) if r}
    for r_id in role_ids_to_allow:
        role = guild.get_role(r_id)
        if role:
            overwrites[role] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                attach_files=True,
                read_message_history=True,
            )

    channel = await guild.create_text_channel(
        name=safe_channel_name(prefix, interaction.user),
        category=category,
        overwrites=overwrites,
        topic=f"type={ticket_key} | author_id={interaction.user.id} | title={title}",
    )

    embed = discord.Embed(
        title=title,
        color=EMBED_COLOR,
        description=f"Тикет открыл(а): {interaction.user.mention}",
    )
    for name, value in fields:
        embed.add_field(
            name=name,
            value=(value[:1020] if value else "—"),
            inline=False,
        )
    if extra_note:
        embed.add_field(name="Примечание", value=extra_note, inline=False)

    if os.path.exists(ICON_PATH):
        embed.set_thumbnail(url="attachment://server-icon.png")
        file = discord.File(ICON_PATH, filename="server-icon.png")
    else:
        file = None

    mentions = [interaction.user.mention]
    if ping_role_id:
        role = guild.get_role(ping_role_id)
        if role:
            mentions.append(role.mention)

    await channel.send(
        content=" ".join(mentions),
        embed=embed,
        file=file,
        view=CloseTicketView(),
    )

    log_embed = discord.Embed(
        title="📥 Открыт новый тикет",
        color=EMBED_COLOR,
        timestamp=discord.utils.utcnow(),
    )
    log_embed.add_field(name="Тип тикета", value=title, inline=True)
    log_embed.add_field(
        name="Автор",
        value=f"{interaction.user.mention} (`{interaction.user.id}`)",
        inline=True,
    )
    log_embed.add_field(
        name="Канал тикета",
        value=f"{channel.mention} (`#{channel.name}`)",
        inline=True,
    )
    if category:
        log_embed.add_field(name="Категория", value=category.name, inline=True)

    for name, value in fields:
        log_embed.add_field(
            name=name,
            value=(value[:1020] if value else "—"),
            inline=False,
        )

    await send_log(guild, log_embed)

    await interaction.response.send_message(
        f"Тикет создан: {channel.mention}", ephemeral=True
    )


class CloseTicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Закрыть тикет",
        style=discord.ButtonStyle.danger,
        emoji="🔒",
        custom_id="mt_ticket_close",
    )
    async def close_ticket(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        channel = interaction.channel
        guild = interaction.guild

        if not isinstance(channel, discord.TextChannel) or guild is None:
            return await interaction.response.send_message(
                "Не удалось закрыть канал.", ephemeral=True
            )

        await interaction.response.send_message(
            "Тикет будет закрыт и удалён через 5 секунд...", ephemeral=False
        )

        log_embed = discord.Embed(
            title="🔒 Тикет закрыт",
            color=0xC62828,
            timestamp=discord.utils.utcnow(),
        )
        log_embed.add_field(name="Канал", value=f"`#{channel.name}` (`{channel.id}`)", inline=True)
        log_embed.add_field(
            name="Закрыл",
            value=f"{interaction.user.mention} (`{interaction.user.id}`)",
            inline=True,
        )
        if channel.topic:
            log_embed.add_field(name="Метаданные", value=channel.topic[:1020], inline=False)

        await send_log(guild, log_embed)
        await asyncio.sleep(5)
        await channel.delete(reason=f"Закрыт пользователем {interaction.user}")


# --- МОДАЛЬНЫЕ ОКНА ---

class GameRolesModal(discord.ui.Modal, title="Роль игровых"):
    games_nicks = discord.ui.TextInput(
        label="Список игр и игровые ники",
        style=discord.TextStyle.paragraph,
        placeholder="Например:\nMinecraft: Nick\nBrawl Stars: Nick (#TAG)\nRoblox: Nick",
        required=True,
        max_length=1000,
    )

    async def on_submit(self, interaction: discord.Interaction):
        await create_ticket_channel(
            interaction=interaction,
            ticket_key="game_roles",
            prefix="games",
            title="🎮 Заявка на игровые роли",
            fields=[("Список игр и игровые ники", self.games_nicks.value)],
            ping_role_id=ROLE_STAFF_ID,
        )


class SmpWhitelistModal(discord.ui.Modal, title="SMP Whitelist"):
    age_playtime = discord.ui.TextInput(
        label="1. Возраст | 2. Плейтайм в неделю",
        placeholder="Например: 16 лет | ~15-20 часов в неделю",
        required=True,
        max_length=200,
    )
    mc_nick = discord.ui.TextInput(
        label="3. Майнкрафт ник",
        placeholder="Точный игровой ник",
        required=True,
        max_length=64,
    )
    mic = discord.ui.TextInput(
        label="4. Есть ли микрофон в Discord и Minecraft?",
        placeholder="Да / Нет",
        required=True,
        max_length=100,
    )
    clipping = discord.ui.TextInput(
        label="5. Будете клипать наш SMP ради продвижения?",
        style=discord.TextStyle.short,
        placeholder="Да / Иногда / Нет",
        required=True,
        max_length=200,
    )
    rules = discord.ui.TextInput(
        label="6. Вы прочли все правила?",
        placeholder="Да / Нет",
        required=True,
        max_length=100,
    )

    async def on_submit(self, interaction: discord.Interaction):
        await create_ticket_channel(
            interaction=interaction,
            ticket_key="smp_whitelist",
            prefix="whitelist",
            title="🌍 Заявка на SMP Whitelist",
            fields=[
                ("1. Возраст / 2. Плейтайм в неделю", self.age_playtime.value),
                ("3. Майнкрафт ник", self.mc_nick.value),
                ("4. Микрофон в Discord и Minecraft", self.mic.value),
                ("5. Клипать SMP ради продвижения", self.clipping.value),
                ("6. Прочли все правила?", self.rules.value),
            ],
            ping_role_id=ROLE_STAFF_ID,
        )


class StaffApplicationModal(discord.ui.Modal, title="Подача в стафф"):
    age_role = discord.ui.TextInput(
        label="1. Возраст | 2. Роль (дизайнер/модер/тех)",
        placeholder="Например: 16 | Тех-админ",
        required=True,
        max_length=200,
    )
    why_you = discord.ui.TextInput(
        label="3. Почему именно вас взять на эту роль?",
        style=discord.TextStyle.paragraph,
        required=True,
        max_length=1000,
    )
    activity_time = discord.ui.TextInput(
        label="4. Часы активности | 8. Время на проект",
        placeholder="Например: с 18:00 до 23:00 | 3-4 часа в день",
        required=True,
        max_length=300,
    )
    mic_adequacy = discord.ui.TextInput(
        label="6. Есть ли микро? | 7. Насколько адекватны?",
        placeholder="Да | 9/10",
        required=True,
        max_length=200,
    )
    portfolio = discord.ui.TextInput(
        label="5. Примеры работ (ссылка или текст)",
        style=discord.TextStyle.paragraph,
        placeholder="Можете написать здесь или прикрепить фото прямо в тикете после открытия",
        required=False,
        max_length=1000,
    )

    async def on_submit(self, interaction: discord.Interaction):
        await create_ticket_channel(
            interaction=interaction,
            ticket_key="staff",
            prefix="staff",
            title="🛡️ Подача в стафф",
            fields=[
                ("1. Возраст / 2. Желаемая роль", self.age_role.value),
                ("3. Почему именно вы", self.why_you.value),
                ("4. Активность / 8. Время проекту", self.activity_time.value),
                ("6. Микрофон / 7. Адекватность", self.mic_adequacy.value),
                ("5. Примеры работ", self.portfolio.value or "Будут прикреплены в чате"),
            ],
            ping_role_id=ROLE_STAFF_ID,
            extra_note="Если у вас есть фото/скрины работ, прикрепите их сообщением ниже.",
        )


class TierTestModal(discord.ui.Modal):
    def __init__(
        self,
        game_label: str,
        field_label: str,
        placeholder: str,
        ping_role_id: int,
        prefix: str,
    ):
        super().__init__(title=f"Тиртест: {game_label}"[:45])
        self.game_label = game_label
        self.ping_role_id = ping_role_id
        self.prefix = prefix
        self.answer = discord.ui.TextInput(
            label=field_label[:45],
            style=discord.TextStyle.paragraph,
            placeholder=placeholder,
            required=True,
            max_length=500,
        )
        self.add_item(self.answer)

    async def on_submit(self, interaction: discord.Interaction):
        await create_ticket_channel(
            interaction=interaction,
            ticket_key="tiertest",
            prefix=self.prefix,
            title=f"⚔️ Тиртест — {self.game_label}",
            fields=[
                ("Игра", self.game_label),
                ("Ник / ID", self.answer.value),
            ],
            ping_role_id=self.ping_role_id,
        )


class DonateModal(discord.ui.Modal, title="Подтверждение Доната"):
    mc_nick = discord.ui.TextInput(
        label="Ник в Minecraft",
        placeholder="Точный игровой ник",
        required=True,
        max_length=64,
    )

    async def on_submit(self, interaction: discord.Interaction):
        await create_ticket_channel(
            interaction=interaction,
            ticket_key="donate",
            prefix="donate",
            title="💎 Подтверждение Доната",
            fields=[("Ник в Minecraft", self.mc_nick.value)],
            ping_role_id=ROLE_STAFF_ID,
            extra_note="Пожалуйста, **прикрепите чек об оплате** скриншотом или файлом прямо в этот канал.",
        )


# --- ВЫБОР ИГРЫ ДЛЯ ТИРТЕСТА ---

class TierTestGameSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label="Minecraft",
                value="mc",
                description="Тиртест по Minecraft",
                emoji="🟩",
            ),
            discord.SelectOption(
                label="Brawl Stars",
                value="bs",
                description="Обычный тиртест по Brawl Stars",
                emoji="⭐",
            ),
            discord.SelectOption(
                label="Brawl Stars High",
                value="bs_high",
                description="High тиртест по Brawl Stars",
                emoji="🔥",
            ),
            discord.SelectOption(
                label="The Strongest Battlegrounds",
                value="tsb",
                description="Тиртест в Roblox (TSB)",
                emoji="👊",
            ),
        ]
        super().__init__(
            placeholder="Выберите игру для тиртеста...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="mt_tiertest_game_select",
        )

    async def callback(self, interaction: discord.Interaction):
        choice = self.values[0]
        if choice == "mc":
            await interaction.response.send_modal(
                TierTestModal(
                    game_label="Minecraft",
                    field_label="Ник в Minecraft",
                    placeholder="Ваш точный ник в Minecraft",
                    ping_role_id=ROLE_TESTER_MC_ID,
                    prefix="tier-mc",
                )
            )
        elif choice == "bs":
            await interaction.response.send_modal(
                TierTestModal(
                    game_label="Brawl Stars",
                    field_label="ID и ник (BS / Minecraft)",
                    placeholder="Например: #TAG | Nick",
                    ping_role_id=ROLE_TESTER_BS_ID,
                    prefix="tier-bs",
                )
            )
        elif choice == "bs_high":
            await interaction.response.send_modal(
                TierTestModal(
                    game_label="Brawl Stars High",
                    field_label="ID и ник (BS / Minecraft)",
                    placeholder="Например: #TAG | Nick",
                    ping_role_id=ROLE_TESTER_BS_ID,
                    prefix="tier-bs-high",
                )
            )
        elif choice == "tsb":
            await interaction.response.send_modal(
                TierTestModal(
                    game_label="The Strongest Battlegrounds (Roblox)",
                    field_label="Ник и ID в Roblox",
                    placeholder="Например: RobloxNick | UserID",
                    ping_role_id=ROLE_TESTER_RB_ID,
                    prefix="tier-rb",
                )
            )


class TierTestGameView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=180)
        self.add_item(TierTestGameSelect())


# --- ГЛАВНАЯ ПАНЕЛЬ ---

class MainTicketSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label="Роль игровых",
                value="game_roles",
                description="Указать список игр и игровые ники",
                emoji="🎮",
            ),
            discord.SelectOption(
                label="SMP Whitelist",
                value="smp_whitelist",
                description="Подать заявку на проходку на SMP",
                emoji="🌍",
            ),
            discord.SelectOption(
                label="Подача в стафф",
                value="staff",
                description="Дизайнер / Модератор / Тех-админ",
                emoji="🛡️",
            ),
            discord.SelectOption(
                label="Тиртест",
                value="tiertest",
                description="Minecraft, Brawl Stars, BS High, Roblox TSB",
                emoji="⚔️",
            ),
            discord.SelectOption(
                label="Подтверждение Доната",
                value="donate",
                description="Указать ник и прикрепить чек",
                emoji="💎",
            ),
        ]
        super().__init__(
            placeholder="Выберите категорию...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="mt_main_ticket_select",
        )

    async def callback(self, interaction: discord.Interaction):
        val = self.values[0]
        if val == "game_roles":
            await interaction.response.send_modal(GameRolesModal())
        elif val == "smp_whitelist":
            await interaction.response.send_modal(SmpWhitelistModal())
        elif val == "staff":
            await interaction.response.send_modal(StaffApplicationModal())
        elif val == "tiertest":
            await interaction.response.send_message(
                "Выберите игру для тиртеста:",
                view=TierTestGameView(),
                ephemeral=True,
            )
        elif val == "donate":
            await interaction.response.send_modal(DonateModal())


class MainTicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(MainTicketSelect())


# --- БОТ И КОМАНДЫ ---

class TicketBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        self.add_view(MainTicketView())
        self.add_view(CloseTicketView())
        await self.tree.sync()

    async def on_ready(self):
        print(f"Бот запущен как {self.user} ({self.user.id})")
        if PANEL_CHANNEL_ID and self.guilds:
            for guild in self.guilds:
                ch = guild.get_channel(PANEL_CHANNEL_ID)
                if isinstance(ch, discord.TextChannel):
                    async for msg in ch.history(limit=20):
                        if msg.author == self.user and msg.components:
                            break
                    else:
                        embed, file = await build_panel_message_payload()
                        await ch.send(embed=embed, file=file, view=MainTicketView())


bot = TicketBot()


@bot.tree.command(
    name="ticket-panel",
    description="Отправить панель открытия тикетов в указанный или текущий канал",
)
@app_commands.describe(channel="Канал, куда отправить панель (по умолчанию текущий)")
@app_commands.checks.has_permissions(administrator=True)
async def ticket_panel(
    interaction: discord.Interaction,
    channel: Optional[discord.TextChannel] = None,
):
    target_channel = channel or interaction.channel
    if not isinstance(target_channel, discord.TextChannel):
        return await interaction.response.send_message(
            "Выберите текстовый канал.", ephemeral=True
        )

    embed, file = await build_panel_message_payload()
    await target_channel.send(embed=embed, file=file, view=MainTicketView())
    await interaction.response.send_message(
        f"Панель отправлена в {target_channel.mention}.", ephemeral=True
    )


if __name__ == "__main__":
    if not TOKEN:
        raise ValueError("Не задан DISCORD_TOKEN в .env")
    bot.run(TOKEN)
