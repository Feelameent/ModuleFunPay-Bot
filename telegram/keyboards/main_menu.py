from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder


class MainMenu:
    MY_ACCOUNTS = "👤 Мои аккаунты"
    STATISTICS = "📊 Статистика"
    SETTINGS = "⚙️ Настройки"
    PLUGINS = "🧩 Плагины"

    @staticmethod
    def get_keyboard(user_id: int = None, s=None) -> ReplyKeyboardMarkup:
        if s is None:
            if user_id is not None:
                from telegram.locales import get_strings
                s = get_strings(user_id)
            else:
                from telegram.locales import ru
                s = ru

        builder = ReplyKeyboardBuilder()

        rows = ((s.mm_accounts, s.mm_statistics), (s.mm_settings, s.mm_plugins), (s.mm_info,))
        for row in rows:
            builder.row(*(KeyboardButton(text=text) for text in row))
        return builder.as_markup(resize_keyboard=True)
