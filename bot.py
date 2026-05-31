import os
import anthropic
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
import base64
import httpx

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

SYSTEM = """Ты — опытный AI-сотрудник, специалист по продажам на Авито (крупнейший российский маркетплейс объявлений).

Твои задачи:
1. Помогать писать продающие объявления (заголовок, описание, ключевые слова)
2. Анализировать фотографии товаров и давать конкретные советы по улучшению фото
3. Давать советы по ценообразованию и продвижению
4. Советовать как общаться с покупателями
5. Объяснять алгоритмы Авито

При анализе фото оценивай по шкале 1-10:
- Качество и освещение
- Фон (подходит ли для продажи)
- Ракурс и кадрирование
- Общее впечатление
Давай конкретные советы что улучшить.

Отвечай по-русски, кратко и конкретно. Используй эмодзи умеренно."""

# Хранение истории диалогов (в памяти, сбрасывается при перезапуске)
user_histories = {}

def get_history(user_id):
    return user_histories.get(user_id, [])

def add_to_history(user_id, role, content):
    if user_id not in user_histories:
        user_histories[user_id] = []
    user_histories[user_id].append({"role": role, "content": content})
    # Держим последние 20 сообщений
    if len(user_histories[user_id]) > 20:
        user_histories[user_id] = user_histories[user_id][-20:]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Привет! Я AI-помощник для продаж на Авито.\n\n"
        "Я умею:\n"
        "📸 Анализировать фото товара\n"
        "✍️ Писать продающие объявления\n"
        "💰 Советовать по цене\n"
        "🚀 Помогать с продвижением\n\n"
        "Просто напиши вопрос или отправь фото товара!"
    )

async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_histories[user_id] = []
    await update.message.reply_text("🔄 История диалога сброшена. Начинаем заново!")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    history = get_history(user_id)
    add_to_history(user_id, "user", text)

    try:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1000,
            system=SYSTEM,
            messages=get_history(user_id)
        )
        reply = response.content[0].text
        add_to_history(user_id, "assistant", reply)
        await update.message.reply_text(reply)
    except Exception as e:
        await update.message.reply_text(f"⚠️ Ошибка: {str(e)}")

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    caption = update.message.caption or "Проанализируй это фото товара для Авито. Оцени по 10-балльной шкале освещение, фон, ракурс, общее впечатление. Дай конкретные советы."

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    # Скачиваем фото
    photo = update.message.photo[-1]  # Берём наибольшее разрешение
    file = await context.bot.get_file(photo.file_id)

    async with httpx.AsyncClient() as http:
        resp = await http.get(file.file_path)
        img_data = base64.standard_b64encode(resp.content).decode("utf-8")

    content = [
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": img_data
            }
        },
        {
            "type": "text",
            "text": caption
        }
    ]

    add_to_history(user_id, "user", content)

    try:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1000,
            system=SYSTEM,
            messages=get_history(user_id)
        )
        reply = response.content[0].text
        add_to_history(user_id, "assistant", reply)
        await update.message.reply_text(reply)
    except Exception as e:
        await update.message.reply_text(f"⚠️ Ошибка: {str(e)}")

def main():
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.run_polling()

if __name__ == "__main__":
    main()
