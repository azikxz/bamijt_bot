#!/usr/bin/env python3

import os
import json

from enum import Enum
from pathlib import Path
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
from telegram import Update

TG_TOKEN = os.environ.get("TG_TOKEN")
GIGACHAT_TOKEN = os.environ.get("GIGACHAT_TOKEN")
QA_PATH = "/etc/telegram-bot/qa.json"

class Mode(str, Enum):
  AI = "ai"
  DB = "db"

default_mode = Mode.DB

if not TG_TOKEN:
  raise RuntimeError("Не задан TG_TOKEN")


with open(QA_PATH, "r", encoding="utf-8") as f:
    QA_DB = json.load(f)

def ask_gigachat(prompt: str) -> str:
  if not GIGACHAT_TOKEN:
    return "GIGACHAT_TOKEN не задан"

  # Минимальный заглушечный клиент
  # Здесь предполагается, что ты позже заменишь на официальный SDK / REST
  return f"[GigaChat]: ответ на '{prompt}'"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
  await update.message.reply_text(
    "Привет!\n"
    "/mode_ai — режим ИИ (GigaChat)\n"
    "/mode_db — режим базы знаний"
  )

async def mode_ai(update: Update, context: ContextTypes.DEFAULT_TYPE):
  global current_mode
  current_mode = Mode.AI
  await update.message.reply_text("Режим: ИИ 🤖")

async def mode_db(update: Update, context: ContextTypes.DEFAULT_TYPE):
  global current_mode
  current_mode = Mode.DB
  await update.message.reply_text("Режим: база знаний 📚")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
  text = update.message.text.strip()

  if current_mode == Mode.DB:
    answer = QA_DB.get(text)
    if answer:
      await update.message.reply_text(answer)
    else:
      await update.message.reply_text("В базе нет ответа")
  else:
    reply = ask_gigachat(text)
    await update.message.reply_text(reply)

def main():
  app = ApplicationBuilder().token(TG_TOKEN).build()

  app.add_handler(CommandHandler("start", start))
  app.add_handler(CommandHandler("mode_ai", mode_ai))
  app.add_handler(CommandHandler("mode_db", mode_db))
  app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

  app.run_polling()

if __name__ == "__main__":
  main()
