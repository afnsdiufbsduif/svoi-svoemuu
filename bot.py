"""
Telegram-бот — точка входа. 
Кнопка «Открыть приложение» открывает Mini App.
Все сложные сценарии (подтверждение записей, уведомления) — через бота.
"""
import asyncio
import logging
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, WebAppInfo
from aiogram.filters import CommandStart
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton

from config import BOT_TOKEN, WEBAPP_URL
import database as db
from reminders import send_reminders

logging.basicConfig(level=logging.INFO)

def main_kb():
    return ReplyKeyboardMarkup(keyboard=[[
        KeyboardButton(text="🗓 Открыть приложение", web_app=WebAppInfo(url=WEBAPP_URL))
    ], [
        KeyboardButton(text="📋 Мои записи"),
        KeyboardButton(text="🛠 Кабинет мастера"),
    ]], resize_keyboard=True)

async def main():
    bot = Bot(token=BOT_TOKEN, parse_mode="HTML")
    dp = Dispatcher(storage=MemoryStorage())

    @dp.message(CommandStart())
    async def start(message: Message):
        await message.answer(
            f"👋 Привет, <b>{message.from_user.first_name}</b>!\n\n"
            "Я помогу найти мастера рядом с домом и записаться.\n"
            "Нажми кнопку ниже чтобы открыть приложение 👇",
            reply_markup=main_kb()
        )

    @dp.message(F.text == "📋 Мои записи")
    async def my_bookings(message: Message):
        bookings = await db.get_client_bookings(message.from_user.id)
        if not bookings:
            await message.answer("У тебя пока нет записей.\nОткрой приложение чтобы найти мастера 👇", reply_markup=main_kb())
            return
        from config import CATEGORIES
        lines = []
        status_icons = {"pending":"🕐","confirmed":"✅","done":"🏁","cancelled":"❌"}
        for b in bookings[:10]:
            icon = status_icons.get(b["status"],"?")
            lines.append(f"{icon} <b>{b['date']} {b['time']}</b> — {b['title']}\n   {b['master_name']}  💰 {b['price']} ₽")
        await message.answer("📋 <b>Твои записи:</b>\n\n" + "\n\n".join(lines))

    @dp.message(F.text == "🛠 Кабинет мастера")
    async def cabinet(message: Message):
        master = await db.get_master(message.from_user.id)
        if not master:
            kb = InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="📝 Зарегистрироваться как мастер", web_app=WebAppInfo(url=WEBAPP_URL+"#register"))
            ]])
            await message.answer("Ты ещё не зарегистрирован как мастер.\nОткрой приложение и заполни профиль 👇", reply_markup=kb)
            return
        stats = await db.get_master_stats(message.from_user.id)
        bookings = await db.get_master_bookings(message.from_user.id)
        await message.answer(
            f"🛠 <b>Кабинет мастера</b>\n\n"
            f"👤 {master['name']}\n"
            f"{'🟢 Принимаю записи' if master['is_active'] else '🔴 Не принимаю'}\n\n"
            f"📬 Ждут подтверждения: <b>{len([b for b in bookings if b['status']=='pending'])}</b>\n"
            f"✅ Предстоящих: <b>{stats['upcoming_count'] if stats else 0}</b>\n"
            f"🏁 Выполнено: <b>{stats['done_count'] if stats else 0}</b>\n"
            f"💰 Заработано: <b>{stats['total_earned'] if stats else 0} ₽</b>",
            reply_markup=main_kb()
        )

    # ── Booking notifications (called from server) ──
    @dp.callback_query(F.data.startswith("confirm:"))
    async def confirm_booking(call: CallbackQuery):
        bid = int(call.data.split(":")[1])
        booking = await db.get_booking(bid)
        await db.update_booking_status(bid, "confirmed")
        await call.answer("✅ Запись подтверждена")
        await call.message.edit_reply_markup()
        try:
            await bot.send_message(booking["client_id"],
                f"✅ Мастер подтвердил запись на <b>{booking['date']}</b> в <b>{booking['time']}</b>!")
        except Exception: pass

    @dp.callback_query(F.data.startswith("reject:"))
    async def reject_booking(call: CallbackQuery):
        bid = int(call.data.split(":")[1])
        booking = await db.get_booking(bid)
        await db.update_booking_status(bid, "cancelled")
        await call.answer("Запись отклонена")
        await call.message.edit_reply_markup()
        try:
            await bot.send_message(booking["client_id"],
                f"❌ Мастер не может принять тебя {booking['date']} в {booking['time']}. Выбери другое время.")
        except Exception: pass

    @dp.callback_query(F.data.startswith("done:"))
    async def done_booking(call: CallbackQuery):
        bid = int(call.data.split(":")[1])
        booking = await db.get_booking(bid)
        await db.update_booking_status(bid, "done")
        await call.answer("🏁 Выполнено!")
        await call.message.edit_reply_markup()
        stars_kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=s, callback_data=f"rate:{bid}:{i+1}")
            for i,s in enumerate(["⭐","⭐⭐","⭐⭐⭐","⭐⭐⭐⭐","⭐⭐⭐⭐⭐"])
        ]])
        try:
            await bot.send_message(booking["client_id"],
                f"🏁 Работа выполнена!\nОставь отзыв для мастера:", reply_markup=stars_kb)
        except Exception: pass

    @dp.callback_query(F.data.startswith("rate:"))
    async def rate(call: CallbackQuery):
        _, bid, rating = call.data.split(":")
        booking = await db.get_booking(int(bid))
        await db.add_review(int(bid), call.from_user.id, booking["master_id"], int(rating))
        await call.answer("Спасибо за отзыв! ⭐")
        await call.message.edit_text(f"{"⭐"*int(rating)} Отзыв сохранён, спасибо!")

    await db.init_db()
    asyncio.create_task(send_reminders(bot))
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
