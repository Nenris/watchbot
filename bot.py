import os
import re
import logging
import asyncio

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command

from database import db
from tmdb import search_tmdb

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ["BOT_TOKEN"]

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

WATCH_PATTERN = re.compile(r"^посмотреть\s+(.+)$", re.IGNORECASE)

TYPE_EMOJI = {
    "movie":     "🎬",
    "tv":        "📺",
    "animation": "🎨",
    "unknown":   "❓",
}

TYPE_LABEL = {
    "movie":     "Фильмы",
    "tv":        "Сериалы",
    "animation": "Мультфильмы",
    "unknown":   "Остальное",
}

ALL_TYPES = list(TYPE_LABEL.keys())


# ─── Клавиатуры ───────────────────────────────────────────────────────────────

def category_keyboard(watched: bool = False) -> InlineKeyboardMarkup:
    """Кнопки выбора категории."""
    w = "1" if watched else "0"
    rows = []
    for t in ALL_TYPES:
        rows.append([InlineKeyboardButton(
            text=f"{TYPE_EMOJI[t]} {TYPE_LABEL[t]}",
            callback_data=f"cat:{t}:{w}"
        )])
    rows.append([
        InlineKeyboardButton(text="📋 Всё сразу", callback_data=f"cat:all:{w}"),
    ])
    if watched:
        rows.append([InlineKeyboardButton(
            text="🔙 К непросмотренному", callback_data="cat_switch:0"
        )])
    else:
        rows.append([InlineKeyboardButton(
            text="✅ Показать просмотренное", callback_data="cat_switch:1"
        )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def back_keyboard(watched_str: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="◀️ Назад к категориям", callback_data=f"cat_switch:{watched_str}")
    ]])


# ─── Форматирование ───────────────────────────────────────────────────────────

def _item_line(item: dict) -> str:
    status = "✅ " if item["watched"] else ""
    year   = f" ({item['year']})" if item.get("year") else ""
    return f"  {status}{item['title']}{year}  <code>#{item['id']}</code>"


def format_items(items: list[dict], media_type: str, watched: bool) -> str:
    watched_label = "просмотренное" if watched else "к просмотру"

    if not items:
        if media_type == "all":
            return f"📭 Список «{watched_label}» пуст!"
        label = TYPE_LABEL.get(media_type, media_type)
        return f"📭 В категории «{label}» ({watched_label}) пусто!"

    if media_type == "all":
        by_type: dict[str, list] = {}
        for item in items:
            by_type.setdefault(item["media_type"], []).append(item)

        lines = [f"🍿 <b>Список {watched_label}:</b>"]
        for t in ALL_TYPES:
            group = by_type.get(t, [])
            if not group:
                continue
            lines.append(f"\n{TYPE_EMOJI[t]} <b>{TYPE_LABEL[t]}</b>")
            for item in group:
                lines.append(_item_line(item))
        return "\n".join(lines)
    else:
        emoji = TYPE_EMOJI.get(media_type, "❓")
        label = TYPE_LABEL.get(media_type, media_type)
        lines = [f"{emoji} <b>{label} — {watched_label}:</b>\n"]
        for item in items:
            lines.append(_item_line(item))
        return "\n".join(lines)


# ─── /list ────────────────────────────────────────────────────────────────────

@dp.message(Command("list"))
async def cmd_list(message: Message):
    await message.reply(
        "Выбери категорию:",
        reply_markup=category_keyboard(watched=False)
    )


# ─── Колбэк: переключение просмотренное / непросмотренное ─────────────────────

@dp.callback_query(F.data.startswith("cat_switch:"))
async def cat_switch(callback: CallbackQuery):
    watched = callback.data.split(":")[1] == "1"
    watched_label = "просмотренное ✅" if watched else "к просмотру 🍿"
    await callback.message.edit_text(
        f"Выбери категорию ({watched_label}):",
        reply_markup=category_keyboard(watched=watched)
    )
    await callback.answer()


# ─── Колбэк: выбор категории → показ списка ───────────────────────────────────

@dp.callback_query(F.data.startswith("cat:"))
async def cat_selected(callback: CallbackQuery):
    _, media_type, watched_str = callback.data.split(":")
    watched = watched_str == "1"

    items = await db.get_items(
        watched=watched,
        media_type=None if media_type == "all" else media_type
    )
    text = format_items(items, media_type, watched)

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=back_keyboard(watched_str)
    )
    await callback.answer()


# ─── Добавление «посмотреть ...» ─────────────────────────────────────────────

@dp.message(F.text.regexp(r"(?i)^посмотреть\s+.+"))
async def handle_watch_message(message: Message):
    match = WATCH_PATTERN.match(message.text.strip())
    if not match:
        return

    raw_title = match.group(1).strip()
    status_msg = await message.reply(f"🔍 Ищу «{raw_title}»...")
    tmdb_result = await search_tmdb(raw_title)

    if tmdb_result:
        title      = tmdb_result["title"]
        media_type = tmdb_result["media_type"]
        year       = tmdb_result.get("year")
        tmdb_id    = tmdb_result.get("tmdb_id")
    else:
        title      = raw_title
        media_type = "unknown"
        year       = None
        tmdb_id    = None

    item_id = await db.add_item(title, media_type, year, tmdb_id, message.from_user.full_name)

    emoji    = TYPE_EMOJI[media_type]
    year_str = f" ({year})" if year else ""
    label    = TYPE_LABEL[media_type]

    await status_msg.edit_text(
        f"{emoji} Добавлено в список!\n"
        f"<b>{title}</b>{year_str}\n"
        f"Тип: {label}  |  ID: <code>#{item_id}</code>",
        parse_mode="HTML"
    )


# ─── /watched ─────────────────────────────────────────────────────────────────

@dp.message(Command("watched"))
async def cmd_watched(message: Message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply("Укажи ID: /watched 5\nID виден в списке рядом с названием.")
        return

    raw = args[1].strip().lstrip("#")
    if not raw.isdigit():
        await message.reply("ID должен быть числом. Пример: /watched 5")
        return

    item_id = int(raw)
    item = await db.get_item(item_id)
    if not item:
        await message.reply(f"Не нашёл запись #{item_id}.")
        return

    await db.mark_watched(item_id)
    emoji = TYPE_EMOJI[item["media_type"]]
    await message.reply(
        f"✅ Отмечено как просмотренное:\n{emoji} <b>{item['title']}</b>",
        parse_mode="HTML"
    )


# ─── /delete ──────────────────────────────────────────────────────────────────

@dp.message(Command("delete"))
async def cmd_delete(message: Message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply("Укажи ID: /delete 5")
        return

    raw = args[1].strip().lstrip("#")
    if not raw.isdigit():
        await message.reply("ID должен быть числом. Пример: /delete 5")
        return

    item_id = int(raw)
    item = await db.get_item(item_id)
    if not item:
        await message.reply(f"Не нашёл запись #{item_id}.")
        return

    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🗑 Да, удалить", callback_data=f"del_confirm:{item_id}"),
        InlineKeyboardButton(text="❌ Отмена",       callback_data="del_cancel"),
    ]])
    emoji = TYPE_EMOJI[item["media_type"]]
    await message.reply(
        f"Удалить {emoji} <b>{item['title']}</b>?",
        parse_mode="HTML",
        reply_markup=keyboard
    )


@dp.callback_query(F.data.startswith("del_confirm:"))
async def del_confirm(callback: CallbackQuery):
    item_id = int(callback.data.split(":")[1])
    item = await db.get_item(item_id)
    if item:
        await db.delete_item(item_id)
        emoji = TYPE_EMOJI[item["media_type"]]
        await callback.message.edit_text(
            f"🗑 Удалено: {emoji} <b>{item['title']}</b>", parse_mode="HTML"
        )
    else:
        await callback.message.edit_text("Уже удалено.")
    await callback.answer()


@dp.callback_query(F.data == "del_cancel")
async def del_cancel(callback: CallbackQuery):
    await callback.message.edit_text("Отменено.")
    await callback.answer()


# ─── /random ──────────────────────────────────────────────────────────────────

@dp.message(Command("random"))
async def cmd_random(message: Message):
    item = await db.get_random_item()
    if not item:
        await message.reply("📭 Список пуст — добавьте что-нибудь!")
        return

    emoji    = TYPE_EMOJI[item["media_type"]]
    year_str = f" ({item['year']})" if item.get("year") else ""
    await message.reply(
        f"🎲 Случайный выбор:\n\n{emoji} <b>{item['title']}</b>{year_str}\n\n"
        f"Если устраивает — /watched {item['id']}",
        parse_mode="HTML"
    )


# ─── /help, /start ────────────────────────────────────────────────────────────

@dp.message(Command(commands=["help", "start"]))
async def cmd_help(message: Message):
    await message.reply(
        "🍿 <b>WatchBot — список фильмов для двоих</b>\n\n"
        "<b>Добавить:</b>\n"
        "Напиши в чат: <code>посмотреть Интерстеллар</code>\n\n"
        "<b>Команды:</b>\n"
        "/list — выбрать категорию и посмотреть список\n"
        "/watched 5 — отметить #5 просмотренным\n"
        "/delete 5 — удалить #5\n"
        "/random — случайный выбор на вечер\n"
        "/help — эта справка\n\n"
        "<i>ID виден в списке рядом с названием: #5</i>",
        parse_mode="HTML"
    )


async def main():
    await db.init()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
