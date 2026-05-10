from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest

log = logging.getLogger(__name__)


async def try_delete_message(bot: Bot, chat_id: int, message_id: int | None) -> None:
    if message_id is None:
        return
    try:
        await bot.delete_message(chat_id, message_id)
    except TelegramBadRequest as e:
        log.debug("delete_message %s/%s: %s", chat_id, message_id, e)


async def try_delete_messages(bot: Bot, chat_id: int, ids: list[int]) -> None:
    for mid in ids:
        await try_delete_message(bot, chat_id, mid)
