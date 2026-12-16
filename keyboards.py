from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from texts import t

def lang_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang_ru"),
            InlineKeyboardButton(text="🇬🇧 English", callback_data="lang_en")
        ],
        [
            InlineKeyboardButton(text="🇩🇪 Deutsch", callback_data="lang_de"),
            InlineKeyboardButton(text="🇵🇱 Polski", callback_data="lang_pl")
        ]
    ])

def main_menu_kb(lang: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t(lang, "btn_file"), callback_data="menu_file")],
        [InlineKeyboardButton(text=t(lang, "btn_url"), callback_data="menu_url")],
        [InlineKeyboardButton(text=t(lang, "btn_osint"), callback_data="menu_osint")],
        [InlineKeyboardButton(text=t(lang, "btn_av"), callback_data="menu_av")],
        [InlineKeyboardButton(text=t(lang, "btn_games"), callback_data="menu_games")],
        [InlineKeyboardButton(text=t(lang, "btn_settings"), callback_data="menu_settings")]
    ])