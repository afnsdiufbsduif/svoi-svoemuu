import asyncio, logging
from aiogram import Bot
import database as db
from config import REMINDER_HOURS_BEFORE, BOT_TOKEN
log = logging.getLogger(__name__)

async def send_reminders(bot: Bot):
    while True:
        try:
            upcoming = await db.get_upcoming_unreminded(REMINDER_HOURS_BEFORE)
            for b in upcoming:
                try:
                    await bot.send_message(b["client_id"],
                        f"⏰ Напоминание!\nСегодня в <b>{b['time']}</b> у тебя запись.\n"
                        f"Мастер: {b['master_name']}  📞 {b['master_phone'] or '—'}\nУслуга: {b['title']}")
                except Exception as e: log.warning(f"reminder client: {e}")
                try:
                    await bot.send_message(b["master_id"],
                        f"⏰ Через {REMINDER_HOURS_BEFORE} ч. запись:\n"
                        f"👤 {b['client_name']}  📞 {b['client_phone'] or '—'}\n"
                        f"💼 {b['title']} в {b['time']}")
                except Exception as e: log.warning(f"reminder master: {e}")
                await db.mark_reminded(b["id"])
        except Exception as e: log.error(f"reminder loop: {e}")
        await asyncio.sleep(600)
