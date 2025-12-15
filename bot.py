#! /usr/bin/env python

import os
import logging
import json
import re
import sqlite3
from datetime import datetime, timedelta
from typing import Optional, Dict, Tuple, List
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters, ConversationHandler
import requests

# ==================== НАСТРОЙКА ====================
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Получаем токены из переменных окружения
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
GIGACHAT_TOKEN = os.getenv("GIGACHAT_TOKEN")  # Опциональный ключ из env

# Константы для ConversationHandler
GETTING_KEY, MAIN_CHAT = range(2)

# Константы для режимов работы
MODE_AI = "ai"
MODE_LOCAL = "local"
MODE_AUTO = "auto"

# Получаем пути из переменных окружения
DATA_DIR = os.getenv("BOT_DATA_DIR", os.path.expanduser("~/.bot"))
os.makedirs(DATA_DIR, exist_ok=True)

DB_FILE = os.path.join(DATA_DIR, os.getenv("BOT_DB_FILE", "knowledge.db"))
JSON_FILE = os.path.join(DATA_DIR, os.getenv("BOT_JSON_FILE", "knowledge.json"))

# Тексты (только русский) - БЕЗ Markdown форматирования или с корректным форматированием
TEXTS = {
    "welcome": "👋 Привет! Я бот с локальной базой знаний.\n"
              "• Для AI режима нужен GIGACHAT_TOKEN в переменных окружения\n"
              "• Сейчас работает в локальном режиме",
    "key_received": "✅ AI режим активирован! Ключ из переменных окружения.\n"
                   "Используйте /mode_ai или /mode_local",
    "key_received": "✅ Ключ получен! Теперь доступны все режимы.\n\n"
                   "*Режимы работы:*\n"
                   "/mode_ai - только AI\n"
                   "/mode_local - только локальная БД\n"
                   "/mode_auto - авто (сначала БД)\n\n"
                   "Используйте /help для справки",
    "local_mode": "📁 Работаю в локальном режиме.\n"
                 "Используйте команды:\n"
                 "/mode_ai - переключиться на AI\n"
                 "/add_answer - добавить ответ в БД\n"
                 "/list_answers - список вопросов",
    "skip_key": "📁 Ок, работаю только с локальной БД.\n"
               "Используйте /mode_ai для переключения.",
    "invalid_key": "❌ Неверный формат ключа.\n"
                  "Ключ должен быть длинной строкой (обычно >30 символов).\n"
                  "Попробуйте снова или /skip:",
    "key_error": "❌ Ошибка проверки ключа.\n"
                "Проверьте:\n"
                "1. Ключ действителен\n"
                "2. Есть доступ к GigaChat API\n"
                "3. Попробуйте новый ключ\n\n"
                "Отправьте ключ или /skip:",
    "need_key": "🔑 Для AI режима нужен ключ GigaChat.\n"
               "Отправьте ключ или используйте /mode_local",
    "help": "🤖 *Команды:*\n"
           "/start - перезапуск\n"
           "/help - справка\n"
           "/mode_ai - режим AI\n"
           "/mode_local - локальный режим\n"
           "/mode_auto - авто режим\n"
           "/clear - очистить историю\n"
           "/key - ввести новый ключ\n\n"
           "*Как добавить ответ:*\n"
           "1. /add_answer\n"
           "2. Вопрос\n"
           "3. Ответ",
    "processing": "⌛ Обрабатываю запрос...",
    "error": "⚠️ Ошибка. Возможно, ключ устарел.\nИспользуйте /key для нового ключа.",
    "history_cleared": "✅ История очищена.",
    "key_cleared": "🗑️ Ключ удален.",
    "mode_changed": "✅ Режим изменен: {mode}",
    "answer_added": "✅ Ответ добавлен в БД.",
    "list_answers": "📋 *Вопросы в БД:*\n{questions}",
    "no_answers": "📭 В БД пока нет вопросов.",
    "local_answer": "📁 *Из локальной БД:*\n\n{answer}",
    "ai_answer": "🤖 *Ответ от GigaChat:*\n\n{answer}",
    "add_question": "📝 Введите вопрос:",
    "add_answer": "📝 Введите ответ:",
    "cancel": "❌ Отменено."
}

# ==================== ЛОКАЛЬНАЯ БАЗА ДАННЫХ ====================
class LocalKnowledgeDB:
    """Управление локальной базой знаний"""
    
    def __init__(self, db_file=DB_FILE, json_file=JSON_FILE):
        self.db_file = db_file
        self.json_file = json_file
        self._init_db()
        self._load_from_json()
    
    def _init_db(self):
        """Инициализация SQLite базы"""
        conn = sqlite3.connect(self.db_file)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS knowledge (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question TEXT UNIQUE,
                answer TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_question ON knowledge(question)')
        conn.commit()
        conn.close()
    
    def _load_from_json(self):
        """Загрузка данных из JSON файла"""
        if os.path.exists(self.json_file):
            try:
                with open(self.json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                conn = sqlite3.connect(self.db_file)
                cursor = conn.cursor()
                
                for item in data:
                    question = item.get("question", "").strip()
                    answer = item.get("answer", "").strip()
                    
                    if question and answer:
                        try:
                            cursor.execute(
                                "INSERT OR IGNORE INTO knowledge (question, answer) VALUES (?, ?)",
                                (question, answer)
                            )
                        except:
                            continue
                
                conn.commit()
                conn.close()
                logger.info(f"Загружено {len(data)} записей из JSON")
                
            except Exception as e:
                logger.error(f"Ошибка загрузки JSON: {e}")
    
    def save_to_json(self):
        """Сохранение данных в JSON файл"""
        conn = sqlite3.connect(self.db_file)
        cursor = conn.cursor()
        cursor.execute("SELECT question, answer FROM knowledge ORDER BY question")
        rows = cursor.fetchall()
        conn.close()
        
        data = []
        for question, answer in rows:
            data.append({
                "question": question,
                "answer": answer
            })
        
        with open(self.json_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        return len(data)
    
    def add_answer(self, question: str, answer: str) -> bool:
        """Добавление вопроса-ответа в БД"""
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR REPLACE INTO knowledge (question, answer) VALUES (?, ?)",
                (question.strip(), answer.strip())
            )
            conn.commit()
            conn.close()
            
            self.save_to_json()
            return True
        except Exception as e:
            logger.error(f"Ошибка добавления в БД: {e}")
            return False
    
    def get_answer(self, question: str) -> Optional[str]:
        """Поиск ответа в БД"""
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            
            cursor.execute("SELECT answer FROM knowledge WHERE question = ?", (question.strip(),))
            result = cursor.fetchone()
            
            if not result:
                cursor.execute("SELECT answer FROM knowledge WHERE LOWER(question) LIKE ?", 
                             (f"%{question.strip().lower()}%",))
                result = cursor.fetchone()
            
            conn.close()
            return result[0] if result else None
        except Exception as e:
            logger.error(f"Ошибка поиска в БД: {e}")
            return None
    
    def list_questions(self) -> List[str]:
        """Список всех вопросов"""
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            cursor.execute("SELECT question FROM knowledge ORDER BY question")
            rows = cursor.fetchall()
            conn.close()
            return [row[0] for row in rows]
        except Exception as e:
            logger.error(f"Ошибка получения списка: {e}")
            return []
    
    def get_stats(self) -> Dict:
        """Статистика БД"""
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM knowledge")
            count = cursor.fetchone()[0]
            conn.close()
            
            return {"total": count}
        except Exception as e:
            logger.error(f"Ошибка получения статистики: {e}")
            return {"total": 0}

# Инициализируем БД
knowledge_db = LocalKnowledgeDB()

# ==================== КЛАССЫ ДЛЯ ХРАНЕНИЯ ДАННЫХ ====================
class UserSession:
    """Хранит все данные пользовательской сессии"""
    def __init__(self, user_id: int):
        self.user_id = user_id
        self.auth_key: Optional[str] = None
        self.access_token: Optional[str] = None
        self.token_expires: Optional[datetime] = None
        self.mode: str = MODE_AUTO
        self.messages = []
        self.adding_answer = False
        self.current_question = ""
        
    def has_valid_token(self) -> bool:
        if not self.access_token or not self.token_expires:
            return False
        return datetime.now() < self.token_expires - timedelta(minutes=5)
    
    def clear_history(self):
        self.messages = []
    
    def clear_all(self):
        self.auth_key = None
        self.access_token = None
        self.token_expires = None
        self.messages = []
        self.adding_answer = False
        self.current_question = ""
    
    def get_mode_name(self) -> str:
        if self.mode == MODE_AI:
            return "AI режим 🤖"
        elif self.mode == MODE_LOCAL:
            return "Локальный режим 📁"
        else:
            return "Авто режим 🔄"

# Глобальное хранилище сессий
user_sessions: Dict[int, UserSession] = {}

def get_user_session(user_id: int) -> UserSession:
    if user_id not in user_sessions:
        user_sessions[user_id] = UserSession(user_id)
        
        if GIGACHAT_TOKEN and is_valid_key_format(GIGACHAT_TOKEN):
            user_sessions[user_id].auth_key = GIGACHAT_TOKEN
    
    return user_sessions[user_id]

def get_text(key: str, **kwargs) -> str:
    return TEXTS[key].format(**kwargs)

# ==================== РАБОТА С GIGACHAT API ====================
def is_valid_key_format(key: str) -> bool:
    if not key or len(key) < 30:
        return False
    
    clean_key = key.strip()
    if re.search(r'[\s\n\r\t]', clean_key):
        return False
    
    return True

async def get_access_token(auth_key: str) -> Optional[Tuple[str, datetime]]:
    """Получает access_token по Authorization Key"""
    try:
        # Используем ключ из аргумента (должен быть GIGACHAT_TOKEN из env)
        url = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
        payload = {'scope': 'GIGACHAT_API_PERS'}
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded',
            'Accept': 'application/json',
            'RqUID': '4c8d1b9b-2e95-4d72-8e79-e009cd95a174',
            'Authorization': f'Basic {auth_key}'
        }
        
        response = requests.post(
            url, 
            headers=headers, 
            data=payload,
            timeout=10,
            verify=False
        )
        
        if response.status_code == 200:
            data = response.json()
            access_token = data.get('access_token')
            expires_in = data.get('expires_in', 1800)
            
            if access_token:
                expiration_time = datetime.now() + timedelta(seconds=expires_in)
                return access_token, expiration_time
        
        return None
        
    except Exception:
        return None

async def send_to_gigachat(user_message: str, session: UserSession) -> Optional[str]:
    if not session.has_valid_token():
        if not session.auth_key:
            return None
        
        token_data = await get_access_token(session.auth_key)
        if not token_data:
            return None
        
        session.access_token, session.token_expires = token_data
    
    session.messages.append({"role": "user", "content": user_message})
    
    if len(session.messages) > 6:
        session.messages = session.messages[-6:]
    
    system_prompt = {
        "role": "system", 
        "content": "Отвечай кратко и по делу. Без лишних слов."
    }
    
    url = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
    
    payload = {
        "model": "GigaChat",
        "messages": [system_prompt] + session.messages,
        "max_tokens": 150,
        "temperature": 0.7,
        "stream": False
    }
    
    headers = {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'Authorization': f'Bearer {session.access_token}'
    }
    
    try:
        response = requests.post(
            url, 
            headers=headers, 
            json=payload,
            timeout=30,
            verify=False
        )
        
        if response.status_code == 401:
            session.access_token = None
            token_data = await get_access_token(session.auth_key)
            if token_data:
                session.access_token, session.token_expires = token_data
                headers['Authorization'] = f'Bearer {session.access_token}'
                response = requests.post(url, headers=headers, json=payload, timeout=30, verify=False)
        
        response.raise_for_status()
        data = response.json()
        
        assistant_reply = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
        
        if assistant_reply:
            session.messages.append({"role": "assistant", "content": assistant_reply})
            
            if len(assistant_reply) > 1000:
                assistant_reply = assistant_reply[:1000] + "..."
            
            return assistant_reply
            
    except Exception as e:
        logger.error(f"Ошибка запроса к GigaChat: {e}")
    
    return None

# ==================== ОБРАБОТЧИКИ ТЕЛЕГРАМ ====================
def get_main_keyboard(session: UserSession) -> ReplyKeyboardMarkup:
    buttons = [
        [KeyboardButton("/help"), KeyboardButton("/mode")],
        [KeyboardButton("/add"), KeyboardButton("/list")],
        [KeyboardButton("/clear"), KeyboardButton("/key")]
    ]
    return ReplyKeyboardMarkup(buttons, resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    user_id = update.effective_user.id
    session = get_user_session(user_id)
    
    # Всегда сбрасываем состояние
    session.adding_answer = False
    session.current_question = ""
    
    if GIGACHAT_TOKEN:
        # Проверяем ключ только если его еще нет
        if not session.access_token or not session.has_valid_token():
            await update.message.reply_text("🔍 Проверяю ключ GigaChat...")
            token_data = await get_access_token(GIGACHAT_TOKEN)
            
            if token_data:
                session.auth_key = GIGACHAT_TOKEN
                session.access_token, session.token_expires = token_data
                session.mode = MODE_AUTO
                await update.message.reply_text(
                    "✅ Ключ GigaChat работает! Доступны режимы:\n"
                    "• /mode_ai - только AI\n"
                    "• /mode_local - только БД\n"
                    "• /mode_auto - авто (рекомендуется)",
                    reply_markup=get_main_keyboard(session)
                )
            else:
                session.mode = MODE_LOCAL
                await update.message.reply_text(
                    "❌ Ключ GigaChat не работает.\n"
                    "Работаю в локальном режиме.",
                    reply_markup=get_main_keyboard(session)
                )
        else:
            # Ключ уже работает
            await update.message.reply_text(
                f"✅ Бот работает. Текущий режим: {session.get_mode_name()}\n"
                f"Записей в БД: {knowledge_db.get_stats()['total']}",
                reply_markup=get_main_keyboard(session)
            )
    else:
        session.mode = MODE_LOCAL
        await update.message.reply_text(
            "📁 Работаю в локальном режиме.\n"
            f"Записей в БД: {knowledge_db.get_stats()['total']}\n"
            "Для AI режима: export GIGACHAT_TOKEN=ваш_ключ",
            reply_markup=get_main_keyboard(session)
        )
    
    # ВСЕГДА возвращаем MAIN_CHAT, GETTING_KEY больше не существует
    return MAIN_CHAT

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Отправляем с правильным форматированием или без
    help_text = get_text("help")
    # Заменяем * на что-то безопасное или убираем
    safe_text = help_text.replace('*', '').replace('_', '')
    await update.message.reply_text(safe_text)

async def mode_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает текущий режим и кнопки для смены"""
    user_id = update.effective_user.id
    session = get_user_session(user_id)
    
    keyboard = [
        [
            InlineKeyboardButton("🤖 AI", callback_data="mode_ai"),
            InlineKeyboardButton("📁 Локальный", callback_data="mode_local"),
            InlineKeyboardButton("🔄 Авто", callback_data="mode_auto")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"Текущий режим: {session.get_mode_name()}\nВыберите новый режим:",
        reply_markup=reply_markup
    )

async def mode_ai_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Переключение в AI режим"""
    user_id = update.effective_user.id
    session = get_user_session(user_id)
    
    # Проверяем, есть ли ключ в переменных окружения
    if not GIGACHAT_TOKEN:
        await update.message.reply_text(
            "❌ AI режим недоступен.\n"
            "Установите переменную окружения:\n"
            "export GIGACHAT_TOKEN=ваш_ключ"
        )
        return
    
    # Проверяем, что ключ работает
    if not session.has_valid_token():
        token_data = await get_access_token(GIGACHAT_TOKEN)
        if not token_data:
            await update.message.reply_text(
                "❌ Ключ GigaChat не работает.\n"
                "Проверьте GIGACHAT_TOKEN в переменных окружения"
            )
            return
        session.access_token, session.token_expires = token_data
    
    session.mode = MODE_AI
    await update.message.reply_text(
        f"✅ Режим изменен на: {session.get_mode_name()}"
    )

async def mode_local_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Переключение в локальный режим"""
    user_id = update.effective_user.id
    session = get_user_session(user_id)
    
    session.mode = MODE_LOCAL
    await update.message.reply_text(
        f"✅ Режим изменен на: {session.get_mode_name()}"
    )

async def mode_auto_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Переключение в авто режим"""
    user_id = update.effective_user.id
    session = get_user_session(user_id)
    
    session.mode = MODE_AUTO
    await update.message.reply_text(
        f"✅ Режим изменен на: {session.get_mode_name()}"
    )

async def add_answer_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Добавление ответа"""
    user_id = update.effective_user.id
    session = get_user_session(user_id)
    
    session.adding_answer = True
    await update.message.reply_text(get_text("add_question"))

async def list_answers_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Список ответов"""
    questions = knowledge_db.list_questions()
    
    if questions:
        questions_text = "\n".join([f"• {q}" for q in questions[:10]])
        if len(questions) > 10:
            questions_text += f"\n\n... и еще {len(questions) - 10} вопросов"
        await update.message.reply_text(f"📋 Вопросы в БД:\n\n{questions_text}")
    else:
        await update.message.reply_text(get_text("no_answers"))

async def button_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик кнопок режимов"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    session = get_user_session(user_id)
    
    if query.data == "mode_ai":
        # Используем новую функцию проверки
        if not GIGACHAT_TOKEN:
            await query.edit_message_text(
                "❌ AI режим недоступен.\n"
                "Установите переменную окружения GIGACHAT_TOKEN"
            )
            return
        
        session.mode = MODE_AI
    elif query.data == "mode_local":
        session.mode = MODE_LOCAL
    elif query.data == "mode_auto":
        session.mode = MODE_AUTO
    
    await query.edit_message_text(
        text=f"✅ Режим изменен на: {session.get_mode_name()}"
    )

async def add_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    session = get_user_session(user_id)
    
    session.adding_answer = True
    await update.message.reply_text(get_text("add_question"))

async def list_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    questions = knowledge_db.list_questions()
    
    if questions:
        questions_text = "\n".join([f"• {q}" for q in questions[:10]])
        if len(questions) > 10:
            questions_text += f"\n\n... и еще {len(questions) - 10} вопросов"
        await update.message.reply_text(f"📋 Вопросы в БД:\n\n{questions_text}")
    else:
        await update.message.reply_text(get_text("no_answers"))

async def clear_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    session = get_user_session(user_id)
    
    session.clear_history()
    await update.message.reply_text(get_text("history_cleared"))

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    session = get_user_session(user_id)
    user_message = update.message.text.strip()
    
    if session.adding_answer:
        if not session.current_question:
            session.current_question = user_message
            await update.message.reply_text(get_text("add_answer"))
            return
        
        if knowledge_db.add_answer(session.current_question, user_message):
            await update.message.reply_text(get_text("answer_added"))
        else:
            await update.message.reply_text("❌ Ошибка добавления")
        
        session.adding_answer = False
        session.current_question = ""
        return
    
    await update.message.chat.send_action(action="typing")
    
    local_answer = knowledge_db.get_answer(user_message)
    
    if session.mode == MODE_LOCAL:
        if local_answer:
            await update.message.reply_text(f"📁 Ответ из БД:\n\n{local_answer}")
        else:
            await update.message.reply_text("❌ Ответ не найден в локальной БД.")
    
    elif session.mode == MODE_AI:
        if not GIGACHAT_TOKEN or not session.access_token:
            await update.message.reply_text(
                "❌ AI режим недоступен.\n"
                "Установите GIGACHAT_TOKEN в переменных окружения"
            )
            return

        ai_response = await send_to_gigachat(user_message, session)
        if ai_response:
            await update.message.reply_text(f"🤖 Ответ от GigaChat:\n\n{ai_response}")
        else:
            await update.message.reply_text("❌ Ошибка при запросе к GigaChat")

    elif session.mode == MODE_AUTO:
        if local_answer:
            await update.message.reply_text(f"📁 Ответ из БД:\n\n{local_answer}")
        elif GIGACHAT_TOKEN and session.access_token:
            ai_response = await send_to_gigachat(user_message, session)
            if ai_response:
                await update.message.reply_text(f"🤖 Ответ от GigaChat:\n\n{ai_response}")
            else:
                await update.message.reply_text("❌ Не могу ответить.")
        else:
            await update.message.reply_text("❌ Ответ не найден. Нет ключа GigaChat.")

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    session = get_user_session(user_id)
    session.adding_answer = False
    session.current_question = ""
    
    await update.message.reply_text(
        get_text("cancel"),
        reply_markup=get_main_keyboard(session)
    )
    return ConversationHandler.END

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Ошибка: {context.error}", exc_info=context.error)

# ==================== ЗАПУСК БОТА ====================
def main():
    if not TELEGRAM_TOKEN:
        print("=" * 60)
        print("❌ ОШИБКА: Укажите Telegram токен!")
        print("1. Экспорт: export TELEGRAM_TOKEN=ваш_токен")
        print("2. Или создайте .env файл")
        print("=" * 60)
        return
    
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            MAIN_CHAT: [
                CommandHandler('help', help_command),
                CommandHandler('mode', mode_command),
                CommandHandler('add', add_command),  # Уже есть
                CommandHandler('list', list_command),  # Уже есть
                CommandHandler('clear', clear_command),
                # ДОБАВЬТЕ ЭТИ ТРИ СТРОЧКИ:
                CommandHandler('mode_ai', mode_ai_command),
                CommandHandler('mode_local', mode_local_command),
                CommandHandler('mode_auto', mode_auto_command),
                CommandHandler('start', start),
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message)
            ],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
        allow_reentry=True
    )
    
    application.add_handler(conv_handler)
    application.add_handler(CallbackQueryHandler(button_callback_handler))
    application.add_error_handler(error_handler)
    
    print("=" * 60)
    print("🤖 Бот запущен!")
    print(f"• Локальная БД: {DB_FILE}")
    print(f"• JSON для редактирования: {JSON_FILE}")
    print(f"• Записей в БД: {knowledge_db.get_stats()['total']}")
    
    if GIGACHAT_TOKEN:
        print("• Ключ GigaChat: загружен из env")
    else:
        print("• Ключ GigaChat: будет запрошен у пользователя")
    
    print("=" * 60)
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
