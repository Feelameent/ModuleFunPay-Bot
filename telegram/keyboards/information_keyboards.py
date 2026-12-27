from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.project_links import (
    ADMIN_URL,
    COMMUNITY_CHAT_URL,
    GITHUB_URL,
    OFFICIAL_CHANNEL_URL,
    SITE_URL,
    SUPPORT_URL,
)


class InformationKeyboards:
    @staticmethod
    def main() -> InlineKeyboardMarkup:
        def link(text: str, url: str, style: str) -> InlineKeyboardButton:
            return InlineKeyboardButton(text=text, url=url, style=style)

        return InlineKeyboardMarkup(inline_keyboard=[
            [
                link("📢 Официальный канал", OFFICIAL_CHANNEL_URL, "success"),
                link("👥 Сообщество", COMMUNITY_CHAT_URL, "success"),
            ],
            [
                link("🌐 Официальный сайт", SITE_URL, "primary"),
                link("💻 GitHub", GITHUB_URL, "primary"),
            ],
            [
                link("👤 Админ", ADMIN_URL, "primary"),
                link("💬 Поддержка", SUPPORT_URL, "primary"),
            ],
        ])
