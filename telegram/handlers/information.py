from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from telegram.keyboards.information_keyboards import InformationKeyboards
from telegram.locales import all_texts

router = Router(name="information")

INFORMATION_TEXT = (
    "ℹ️ <b>Информация</b>\n━━━━━━━━━━━━━\n"
    "🤖 <b>Module FunPay</b> — бесплатный бот для продавцов FunPay. Автоматизируй продажи."
)


@router.message(F.text.func(lambda text: text in all_texts("mm_info")))
async def show_information(message: Message) -> None:
    await message.answer(
        INFORMATION_TEXT,
        reply_markup=InformationKeyboards.main(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "info:back")
async def close_information(callback: CallbackQuery) -> None:
    await callback.answer()
    await callback.message.delete()
