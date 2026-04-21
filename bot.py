import os
import re
import logging
import asyncio

from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton,
)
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

BTN_LIST   = "📋 Список"
BTN_RANDOM = "🎲 Случайный"
BTN_HELP   = "❓ Помощь"


# ─── Reply Keyboard ───────────────────────────────────────────────────────────

def main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_LIST), KeyboardButton(text=BTN_RANDOM)],
            [KeyboardButton(text=BTN_HELP)],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


# ─── Inline: выбор категории ──────────────────────────────────────────────────

def category_keyboard(watched: bool = False) -> InlineKeyboardMarkup:
    w = "1" if watched else "0"
    rows = []
    for t in ALL_TYPES:
        rows.append([InlineKeyboardButton(
            text=f"{TYPE_EMOJI[t]} {TYPE_LABEL[t]}",
            callback_data=f"cat:{t}:{w}"
        )])
    rows.append([InlineKeyboardButton(text="📋 Всё сразу", callback_data=f"cat:all:{w}")])
    if watched:
        rows.append([InlineKeyboardButton(text="🔙 К непросмотренному", callback_data="cat_switch:0")])
    else:
        rows.append([InlineKeyboardButton(text="✅ Просмотренное",       callback_data="cat_switch:1")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ─── Inline: список с кнопками под каждым фильмом ────────────────────────────

def list_keyboard(items: list[dict], media_type: str, watched: bool) -> InlineKeyboardMarkup:
    """
    Каждый фильм — отдельная строка с текстом + две кнопки под ней.
    Внизу — кнопка «Назад к категориям».
    """
    watched_str = "1" if watched else "0"
    rows = []

    # Группируем если показываем всё сразу
    if media_type == "all":
        by_type: dict[str, list] = {}
        for item in items:
            by_type.setdefault(item["media_type"], []).append(item)
        ordered = []
        for t in ALL_TYPES:
            ordered.extend(by_type.get(t, []))
    else:
        ordered = items

    for item in ordered:
        year_str = f" ({item['year']})" if item.get("year") else ""
        emoji    = TYPE_EMOJI[item["media_type"]]
        status   = "✅ " if item["watched"] else ""
        label    = f"{status}{emoji} {item['title']}{year_str}"

        # Строка-заголовок (некликабельная — просто текст через callback no-op)
        rows.append([InlineKeyboardButton(text=label, callback_data="noop")])

        # Кнопки действий
        action_row = []
        if not item["watched"]:
            action_row.append(InlineKeyboardButton(
                text="✅ Просмотрели",
                callback_data=f"item_watched:{item['id']}:{media_type}:{watched_str}"
            ))
        action_row.append(InlineKeyboardButton(
            text="🗑 Удалить",
            callback_data=f"item_delete:{item['id']}:{media_type}:{watched_str}"
        ))
        rows.append(action_row)

    rows.append([InlineKeyboardButton(
        text="◀️ Назад к категориям",
        callback_data=f"cat_switch:{watched_str}"
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def list_header(media_type: str, watched: bool) -> str:
    watched_label = "просмотренное" if watched else "к просмотру"
    if media_type == "all":
        return f"🍿 <b>Список {watched_label}:</b>"
    emoji = TYPE_EMOJI.get(media_type, "❓")
    label = TYPE_LABEL.get(media_type, media_type)
    return f"{emoji} <b>{label} — {watched_label}:</b>"


def empty_text(media_type: str, watched: bool) -> str:
    watched_label = "просмотренное" if watched else "к просмотру"
    if media_type == "all":
        return f"📭 Список «{watched_label}» пуст!"
    label = TYPE_LABEL.get(media_type, media_type)
    return f"📭 В категории «{label}» ({watched_label}) пусто!"


async def render_list(
    target,            # CallbackQuery или Message — куда отправлять/редактировать
    media_type: str,
    watched: bool,
    edit: bool = True, # True = edit_text, False = answer (новое сообщение)
):
    items = await db.get_items(
        watched=watched,
        media_type=None if media_type == "all" else media_type,
    )

    if not items:
        text = empty_text(media_type, watched)
        kb   = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="◀️ Назад", callback_data=f"cat_switch:{'1' if watched else '0'}")
        ]])
    else:
        text = list_header(media_type, watched)
        kb   = list_keyboard(items, media_type, watched)

    if edit:
        await target.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    else:
        await target.answer(text, parse_mode="HTML", reply_markup=kb)


# ─── /start, /help ───────────────────────────────────────────────────────────

@dp.message(Command(commands=["start", "help"]))
async def cmd_help(message: Message):
    await message.answer(
        "🍿 <b>WatchBot — список фильмов для двоих</b>\n\n"
        "<b>Добавить в список:</b>\n"
        "Напиши в чат: <code>посмотреть Интерстеллар</code>\n\n"
        "<b>Кнопки на панели:</b>\n"
        f"{BTN_LIST} — открыть список по категориям\n"
        f"{BTN_RANDOM} — случайный выбор на вечер\n"
        f"{BTN_HELP} — эта справка\n\n"
        "<i>Отметить просмотренным и удалить можно прямо из списка — "
        "кнопки появятся под каждым фильмом.</i>",
        parse_mode="HTML",
        reply_markup=main_keyboard(),
    )


@dp.message(F.text == BTN_HELP)
async def btn_help(message: Message):
    await cmd_help(message)


# ─── 📋 Список / /list ────────────────────────────────────────────────────────

@dp.message(F.text == BTN_LIST)
@dp.message(Command("list"))
async def cmd_list(message: Message):
    await message.answer("Выбери категорию:", reply_markup=category_keyboard(watched=False))


# ─── Inline: переключение непросмотренное / просмотренное ─────────────────────

@dp.callback_query(F.data.startswith("cat_switch:"))
async def cat_switch(callback: CallbackQuery):
    watched = callback.data.split(":")[1] == "1"
    label   = "просмотренное ✅" if watched else "к просмотру 🍿"
    await callback.message.edit_text(
        f"Выбери категорию ({label}):",
        reply_markup=category_keyboard(watched=watched),
    )
    await callback.answer()


# ─── Inline: выбор категории → список с кнопками ─────────────────────────────

@dp.callback_query(F.data.startswith("cat:"))
async def cat_selected(callback: CallbackQuery):
    _, media_type, watched_str = callback.data.split(":")
    watched = watched_str == "1"
    await render_list(callback, media_type, watched, edit=True)
    await callback.answer()


# ─── Inline: ✅ Просмотрели ───────────────────────────────────────────────────

@dp.callback_query(F.data.startswith("item_watched:"))
async def item_watched(callback: CallbackQuery):
    _, item_id_str, media_type, watched_str = callback.data.split(":")
    item_id = int(item_id_str)

    item = await db.get_item(item_id)
    if item:
        await db.mark_watched(item_id)
        emoji = TYPE_EMOJI[item["media_type"]]
        await callback.answer(f"✅ {emoji} {item['title']} — отмечено!", show_alert=False)
    else:
        await callback.answer("Запись не найдена.", show_alert=True)
        return

    # Обновляем список на месте
    watched = watched_str == "1"
    await render_list(callback, media_type, watched, edit=True)


# ─── Inline: 🗑 Удалить ───────────────────────────────────────────────────────

@dp.callback_query(F.data.startswith("item_delete:"))
async def item_delete(callback: CallbackQuery):
    _, item_id_str, media_type, watched_str = callback.data.split(":")
    item_id = int(item_id_str)

    item = await db.get_item(item_id)
    if item:
        await db.delete_item(item_id)
        emoji = TYPE_EMOJI[item["media_type"]]
        await callback.answer(f"🗑 {emoji} {item['title']} — удалено!", show_alert=False)
    else:
        await callback.answer("Запись не найдена.", show_alert=True)
        return

    # Обновляем список на месте
    watched = watched_str == "1"
    await render_list(callback, media_type, watched, edit=True)


# ─── Inline: no-op (заголовок фильма — некликабельный) ───────────────────────

@dp.callback_query(F.data == "noop")
async def noop(callback: CallbackQuery):
    await callback.answer()


# ─── 🎲 Случайный / /random ───────────────────────────────────────────────────

@dp.message(F.text == BTN_RANDOM)
@dp.message(Command("random"))
async def cmd_random(message: Message):
    item = await db.get_random_item()
    if not item:
        await message.answer("📭 Список пуст — добавьте что-нибудь!")
        return

    emoji    = TYPE_EMOJI[item["media_type"]]
    year_str = f" ({item['year']})" if item.get("year") else ""

    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Просмотрели", callback_data=f"item_watched:{item['id']}:all:0"),
        InlineKeyboardButton(text="🎲 Другой",      callback_data="random_again"),
    ]])
    await message.answer(
        f"🎲 Случайный выбор:\n\n{emoji} <b>{item['title']}</b>{year_str}",
        parse_mode="HTML",
        reply_markup=kb,
    )


@dp.callback_query(F.data == "random_again")
async def random_again(callback: CallbackQuery):
    item = await db.get_random_item()
    if not item:
        await callback.message.edit_text("📭 Список пуст!")
        await callback.answer()
        return

    emoji    = TYPE_EMOJI[item["media_type"]]
    year_str = f" ({item['year']})" if item.get("year") else ""

    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Просмотрели", callback_data=f"item_watched:{item['id']}:all:0"),
        InlineKeyboardButton(text="🎲 Другой",      callback_data="random_again"),
    ]])
    await callback.message.edit_text(
        f"🎲 Случайный выбор:\n\n{emoji} <b>{item['title']}</b>{year_str}",
        parse_mode="HTML",
        reply_markup=kb,
    )
    await callback.answer()


# ─── Добавление «посмотреть ...» ─────────────────────────────────────────────

@dp.message(F.text.regexp(r"(?i)^посмотреть\s+.+"))
async def handle_watch_message(message: Message):
    match = WATCH_PATTERN.match(message.text.strip())
    if not match:
        return

    raw_title  = match.group(1).strip()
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

    item_id  = await db.add_item(title, media_type, year, tmdb_id, message.from_user.full_name)
    emoji    = TYPE_EMOJI[media_type]
    year_str = f" ({year})" if year else ""
    label    = TYPE_LABEL[media_type]

    await status_msg.edit_text(
        f"{emoji} Добавлено в список!\n"
        f"<b>{title}</b>{year_str}\n"
        f"Тип: {label}",
        parse_mode="HTML",
    )


# ─── Запуск ───────────────────────────────────────────────────────────────────

async def main():
    await db.init()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
