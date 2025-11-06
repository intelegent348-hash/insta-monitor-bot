import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import Message, PreCheckoutQuery
from aiogram.fsm.storage.memory import MemoryStorage
import schedule
import time
import requests
import json
from datetime import datetime

# === ТОКЕН БОТА (уже встроен) ===
BOT_TOKEN = "8458334010:AAEAkJcOYtnC6L7DbhYnZbSuaePs_3V2KaI"

# === НАСТРОЙКИ ===
CHECK_INTERVAL = 3600  # 1 час
DATA_FILE = "users.json"
LOG_FILE = "monitor_log.json"

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# === БАЗА ДАННЫХ ===
def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"users": {}, "usernames": []}

def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

users_db = load_data()

# === ПРОВЕРКА USERNAME ===
def check_username(username):
    url = f"https://www.instagram.com/{username}/"
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
    try:
        r = requests.get(url, headers=headers, timeout=10)
        return r.status_code == 404
    except:
        return None

# === МОНИТОРИНГ ===
def monitor_job():
    print(f"[{datetime.now()}] Запуск проверки...")
    for username in users_db["usernames"]:
        if check_username(username):
            for user_id, data in users_db["users"].items():
                if data.get("paid", False):
                    try:
                        asyncio.create_task(
                            bot.send_message(
                                user_id,
                                f"🎉 @{username} теперь СВОБОДЕН!\nЗабери: instagram.com/{username}"
                            )
                        )
                    except Exception as e:
                        print(f"Ошибка отправки: {e}")
            with open(LOG_FILE, 'a', encoding='utf-8') as f:
                f.write(f"{datetime.now()} | {username} | FREE\n")

# === КОМАНДЫ ===
@dp.message(Command("start"))
async def start(message: Message):
    user_id = str(message.from_user.id)
    if user_id not in users_db["users"]:
        users_db["users"][user_id] = {"paid": False, "username": ""}
        save_data(users_db)
    
    keyboard = types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton("💎 Купить подписку", callback_data="buy")],
        [types.InlineKeyboardButton("ℹ️ Как работает", callback_data="help")]
    ])
    
    await message.answer(
        "🔍 **InstaName Hunter**\n\n"
        "Мониторим неактивные username в Instagram и шлём уведомление, когда они освободятся!\n\n"
        "💎 Подписка: 30 дней — 5⭐ (Telegram Stars)",
        reply_markup=keyboard,
        parse_mode="MarkdownV2"
    )

@dp.callback_query(F.data == "buy")
async def buy_subscription(callback: types.CallbackQuery):
    await callback.message.answer_invoice(
        title="Подписка на InstaName Hunter",
        description="Мгновенные уведомления о свободных username в Instagram",
        payload="premium_30_days",
        provider_token="",  # Пусто = Telegram Stars
        currency="XTR",
        prices=[types.LabeledPrice(label="30 дней", amount=5)],
        start_parameter="premium-sub"
    )
    await callback.answer()

@dp.callback_query(F.data == "help")
async def help_cmd(callback: types.CallbackQuery):
    await callback.message.answer(
        "📖 **Как это работает?**\n\n"
        "1. Покупаешь подписку (5⭐)\n"
        "2. Добавляешь username: `/add @nick`\n"
        "3. Бот проверяет каждые 60 мин\n"
        "4. Как только ник свободен — ты первый узнаёшь!\n\n"
        "⚠️ Instagram чистит редко — терпение!",
        parse_mode="MarkdownV2"
    )
    await callback.answer()

@dp.message(Command("add"))
async def add_username(message: Message):
    user_id = str(message.from_user.id)
    if not users_db["users"].get(user_id, {}).get("paid", False):
        await message.answer("❌ Сначала купи подписку!")
        return
    
    try:
        username = message.text.split()[1].replace("@", "").lower()
        if username not in users_db["usernames"]:
            users_db["usernames"].append(username)
            save_data(users_db)
        users_db["users"][user_id]["username"] = username
        save_data(users_db)
        await message.answer(f"✅ Мониторим @{username}")
    except:
        await message.answer("❌ Использование: /add @username")

@dp.message(Command("status"))
async def status(message: Message):
    user_id = str(message.from_user.id)
    data = users_db["users"].get(user_id, {})
    status = "✅ Активна" if data.get("paid") else "❌ Не оплачена"
    username = data.get("username", "не задан")
    await message.answer(f"📊 Статус:\nПодписка: {status}\nUsername: @{username}")

# === ОПЛАТА ===
@dp.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery):
    await bot.answer_pre_checkout_query(query.id, ok=True)

@dp.message(lambda message: message.successful_payment)
async def successful_payment(message: Message):
    user_id = str(message.from_user.id)
    users_db["users"][user_id]["paid"] = True
    save_data(users_db)
    await message.answer("🎉 Подписка активирована на 30 дней!")

# === ЗАПУСК ===
async def main():
    # Запуск мониторинга
    schedule.every(CHECK_INTERVAL).seconds.do(monitor_job)
    
    async def scheduler():
        while True:
            schedule.run_pending()
            await asyncio.sleep(1)
    
    # Запуск бота (polling для простоты)
    await asyncio.gather(
        dp.start_polling(bot),
        scheduler()
    )

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())