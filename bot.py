#! /usr/bin/env python

import os
import json
import requests
import uuid
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

QA = {}
MODE = {}
GIGACHAT_TOKEN = None
GIGACHAT_AUTH_KEY = os.environ.get("GIGACHAT_AUTH_KEY")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    MODE[update.effective_chat.id] = "db"
    keyboard = [
        [KeyboardButton("📋 Список вопросов"), KeyboardButton("🤖 Режим ИИ")],
        [KeyboardButton("🗑️ Очистить историю")],
    ]
    await update.message.reply_text(
        "🚂 Задайте вопрос:",
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True),
    )


async def toggle_mode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    current_mode = MODE.get(chat_id, "db")
    if current_mode == "db":
        MODE[chat_id] = "ai"
        keyboard = [
            [KeyboardButton("📋 Режим БД")],
            [KeyboardButton("🗑️ Очистить историю")],
        ]
        await update.message.reply_text(
            "✅ Переключен в режим ИИ (GigaChat)",
            reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True),
        )
    else:
        MODE[chat_id] = "db"
        keyboard = [
            [KeyboardButton("📋 Список вопросов"), KeyboardButton("🤖 Режим ИИ")],
            [KeyboardButton("🗑️ Очистить историю")],
        ]
        await update.message.reply_text(
            "✅ Переключен в режим базы данных",
            reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True),
        )


async def list_qa(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [[KeyboardButton("⬅️ Назад")]]
    questions = list(QA.keys())
    for i in range(0, len(questions), 2):
        row = [KeyboardButton(questions[i])]
        if i + 1 < len(questions):
            row.append(KeyboardButton(questions[i + 1]))
        keyboard.append(row)
    keyboard.append([KeyboardButton("⬅️ Назад")])
    await update.message.reply_text(
        "Выберите вопрос:",
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True),
    )


def get_gigachat_token():
    global GIGACHAT_TOKEN
    if not GIGACHAT_AUTH_KEY:
        return None

    url = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
    payload = {"scope": "GIGACHAT_API_PERS"}
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
        "RqUID": str(uuid.uuid4()),
        "Authorization": f"Basic {GIGACHAT_AUTH_KEY}",
    }

    try:
        response = requests.post(url, headers=headers, data=payload, verify=False)
        response.raise_for_status()
        data = response.json()
        GIGACHAT_TOKEN = data.get("access_token")
        return GIGACHAT_TOKEN
    except Exception:
        return None


async def ask_gigachat(question: str) -> str:
    global GIGACHAT_TOKEN

    if not GIGACHAT_TOKEN:
        token = get_gigachat_token()
        if not token:
            return "❌ Ошибка авторизации GigaChat"

    url = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {GIGACHAT_TOKEN}",
    }

    data = {
        "model": "GigaChat",
        "messages": [
            {
                "role": "system",
                "content": "Ты помощник по вопросам железной дороги (ЖД). Отвечай только на вопросы, связанные с железной дорогой: СЦБ, пути, локомотивы, сигнализация, ПТЭ, ИДП, ТРА. Если вопрос не связан с железной дорогой, вежливо откажись отвечать.",
            },
            {"role": "user", "content": question},
        ],
        "temperature": 0.7,
        "max_tokens": 500,
    }

    try:
        response = requests.post(url, headers=headers, json=data, verify=False)
        if response.status_code == 401:
            get_gigachat_token()
            headers["Authorization"] = f"Bearer {GIGACHAT_TOKEN}"
            response = requests.post(url, headers=headers, json=data, verify=False)

        response.raise_for_status()
        result = response.json()
        return result["choices"][0]["message"]["content"]
    except Exception as e:
        return f"❌ Ошибка GigaChat: {str(e)}"


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    chat_id = update.effective_chat.id

    if text == "📋 Список вопросов":
        await list_qa(update, context)
    elif text == "🗑️ Очистить историю":
        await update.message.reply_text(
            "ℹ️ Для очистки истории:\n1. Откройте меню ⋮\n2. Выберите 'Очистить историю'\n3. Подтвердите удаление"
        )
    elif text == "⬅️ Назад":
        await start(update, context)
    elif text == "🤖 Режим ИИ" or text == "📋 Режим БД":
        await toggle_mode(update, context)
    else:
        current_mode = MODE.get(chat_id, "db")

        if current_mode == "db":
            answer = None
            user_text = text.rstrip("?").strip().lower()
            for question in QA:
                normalized_q = question.rstrip("?").strip().lower()
                if user_text == normalized_q:
                    answer = QA[question]
                    break

            if answer:
                formatted_answer = f"{answer}\n\n🔹 *Источник:* База знаний ЖД"
                await update.message.reply_text(formatted_answer, parse_mode="Markdown")
            else:
                for question in QA:
                    if text == question:
                        formatted_answer = (
                            f"{QA[question]}\n\n🔹 *Источник:* База знаний ЖД"
                        )
                        await update.message.reply_text(
                            formatted_answer, parse_mode="Markdown"
                        )
                        return
                await update.message.reply_text(
                    "❌ *Ответ не найден*\n\nПопробуйте задать вопрос точнее или посмотрите список вопросов.",
                    parse_mode="Markdown",
                )
        else:
            thinking_msg = await update.message.reply_text(
                "🤔 *ИИ думает...*", parse_mode="Markdown"
            )
            response = await ask_gigachat(text)
            await thinking_msg.edit_text(
                f"🤖 *GigaChat:*\n\n{response}", parse_mode="Markdown"
            )


def main():
    global QA
    TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
    DB_PATH = os.environ.get("DB_BOT_PATH", "db.json")
    QA = json.load(open(DB_PATH, "r", encoding="utf-8"))
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("list", list_qa))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.run_polling()


if __name__ == "__main__":
    main()
