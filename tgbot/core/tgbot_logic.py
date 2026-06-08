# tgbot/core/tgbot_logic.py
# Файл с основной логикой работы ботов

import os
import logging
import asyncio
import pandas as pd
from datetime import datetime, timedelta
import json
import traceback
import sqlite3
import time
import sys

from collections import defaultdict
from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from dotenv import load_dotenv


# Добавляем путь к корневой директории проекта для импорта db_manager
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(BASE_DIR)
# Определяем пути
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
TGBOT_DIR = os.path.dirname(CURRENT_DIR)
CONFIG_DIR = os.path.join(TGBOT_DIR, 'config')
LOGS_DIR = os.path.join(TGBOT_DIR, 'logs')

# Создаем директории если их нет
os.makedirs(CONFIG_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

# Пути к файлам
DB_FILE = os.path.join(CONFIG_DIR, 'bot_database.db')
CONFIG_FILE = os.path.join(CONFIG_DIR, 'config.json')
ENV_FILE = os.path.join(CONFIG_DIR, '.env')

# Загружаем переменные окружения из нашего .env файла
load_dotenv(ENV_FILE)


# Импортируем db_manager
try:
    from db_manager import (
        get_unsent_relevant_tenders,
        mark_tenders_as_sent,
        get_relevant_tenders_last_24h,
        get_relevant_tenders_last_week,
        get_all_tenders_last_24h
    )

    logger = logging.getLogger("TELEGRAM_BOT")
    logger.info("Успешно импортирован db_manager")
except ImportError as e:
    logger = logging.getLogger("TELEGRAM_BOT")
    logger.error(f"Ошибка импорта db_manager: {e}")


    # Создаем заглушки для функций
    def get_unsent_relevant_tenders():
        return []


    def mark_tenders_as_sent(ids):
        pass


    def get_relevant_tenders_last_24h():
        return []


    def get_relevant_tenders_last_week():
        return []


    def get_all_tenders_last_24h():
        return []

# Определяем пути
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
TGBOT_DIR = os.path.dirname(os.path.dirname(CURRENT_DIR))
CONFIG_DIR = os.path.join(TGBOT_DIR, 'config')
LOGS_DIR = os.path.join(TGBOT_DIR, 'logs')

os.makedirs(CONFIG_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

DB_FILE = os.path.join(CONFIG_DIR, 'bot_database.db')
CONFIG_FILE = os.path.join(CONFIG_DIR, 'config.json')

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(LOGS_DIR, 'telegram_bot.log'), encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("TELEGRAM_BOT")


# Функция для инициализации базы данных
def init_database():
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        # Создаем таблицу для авторизованных чатов
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS authorized_chats (
            chat_id INTEGER PRIMARY KEY,
            chat_type TEXT,
            chat_title TEXT,
            authorized_by INTEGER,
            authorized_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')

        cursor.execute("PRAGMA table_info(authorized_chats)")
        columns = [column[1] for column in cursor.fetchall()]
        if 'notify_on_prompt' not in columns:
            # Добавляем колонку. По умолчанию уведомления ВКЛЮЧЕНЫ (значение 1)
            cursor.execute('ALTER TABLE authorized_chats ADD COLUMN notify_on_prompt BOOLEAN DEFAULT 1')
            logger.info("Добавлена колонка 'notify_on_prompt' в таблицу 'authorized_chats'")
        # Добавляем таблицу для хранения пароля редактирования промптов
        cursor.execute('''
                CREATE TABLE IF NOT EXISTS edit_prompts_password (
                    id INTEGER PRIMARY KEY,
                    password TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                ''')

        # Создаем таблицу для авторизованных пользователей
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS authorized_users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            authorized_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            can_edit_prompts BOOLEAN DEFAULT FALSE
        )
        ''')

        # Создаем таблицу для сообщений обратной связи
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS feedback_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            message_text TEXT,
            message_type TEXT,
            file_id TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            replied INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES authorized_users (user_id)
        )
        ''')

        conn.commit()
        conn.close()
        logger.info("База данных инициализирована")
    except Exception as e:
        logger.error(f"Ошибка при инициализации базы данных: {e}")
        logger.error(traceback.format_exc())


# Функции авторизации остаются без изменений
def is_chat_authorized(chat_id):
    try:
        if not chat_id:
            logger.warning("is_chat_authorized: chat_id is None or empty")
            return False

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT chat_id FROM authorized_chats WHERE chat_id = ?", (chat_id,))
        result = cursor.fetchone()
        conn.close()
        return result is not None
    except Exception as e:
        logger.error(f"Ошибка при проверке авторизации чата: {e}")
        logger.error(traceback.format_exc())
        return False


def is_user_authorized(user_id):
    try:
        if not user_id:
            logger.warning("is_user_authorized: user_id is None or empty")
            return False

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM authorized_users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        conn.close()
        return result is not None
    except Exception as e:
        logger.error(f"Ошибка при проверке авторизации пользователя: {e}")
        logger.error(traceback.format_exc())
        return False


def authorize_chat(chat_id, chat_type, chat_title, authorized_by):
    try:
        if not chat_id:
            logger.warning("authorize_chat: chat_id is None or empty")
            return False

        if not chat_type:
            chat_type = "unknown"
        if not chat_title:
            chat_title = f"Chat {chat_id}"
        if not authorized_by:
            logger.warning("authorize_chat: authorized_by is None or empty")
            return False

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO authorized_chats (chat_id, chat_type, chat_title, authorized_by) VALUES (?, ?, ?, ?)",
            (chat_id, chat_type, chat_title, authorized_by)
        )
        conn.commit()
        conn.close()
        logger.info(f"Чат {chat_id} ({chat_title}) авторизован пользователем {authorized_by}")
        return True
    except Exception as e:
        logger.error(f"Ошибка при авторизации чата: {e}")
        logger.error(traceback.format_exc())
        return False


def authorize_user(user_id, username, first_name, last_name):
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO authorized_users (user_id, username, first_name, last_name) VALUES (?, ?, ?, ?)",
            (user_id, username, first_name, last_name)
        )
        conn.commit()
        conn.close()
        logger.info(f"Пользователь {user_id} ({username}) авторизован")
        return True
    except Exception as e:
        logger.error(f"Ошибка при авторизации пользователя: {e}")
        return False


def get_all_authorized_chats():
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT chat_id FROM authorized_chats")
        chats = [row[0] for row in cursor.fetchall()]
        conn.close()

        # ДОБАВЬТЕ ЭТО ЛОГИРОВАНИЕ
        logger.info(f"=== ОТЛАДКА get_all_authorized_chats ===")
        logger.info(f"Получено {len(chats)} авторизованных чатов: {chats}")

        # Проверяем на дубликаты
        unique_chats = set(chats)
        if len(chats) != len(unique_chats):
            logger.error(f"НАЙДЕНЫ ДУБЛИРУЮЩИЕСЯ ЧАТЫ! Всего: {len(chats)}, уникальных: {len(unique_chats)}")
            duplicate_chats = [cid for cid in chats if chats.count(cid) > 1]
            logger.error(f"Дублирующиеся чаты: {set(duplicate_chats)}")
        else:
            logger.info(f"✅ Дубликатов чатов не найдено")

        logger.info(f"=== КОНЕЦ ОТЛАДКИ get_all_authorized_chats ===")

        return chats
    except Exception as e:
        logger.error(f"Ошибка при получении списка авторизованных чатов: {e}")
        return []


def load_config():
    """Загружает конфигурацию из .env файла в папке config"""
    try:
        # Проверяем существование .env файла
        if not os.path.exists(ENV_FILE):
            logger.warning(f".env файл не найден: {ENV_FILE}")

            # Создаем пример .env файла
            env_example_content = """# Токены Telegram ботов (получить у @BotFather)
USER_BOT_TOKEN=
ADMIN_BOT_TOKEN=

# Настройки авторизации
BOT_PASSWORD=kruszapad
ADMIN_ID=5795069802

# Настройки базы данных (опционально)
DB_HOST=localhost
DB_PORT=5432
DB_NAME=kruz_db
DB_USER=postgres
DB_PASSWORD=
"""

            with open(ENV_FILE, 'w', encoding='utf-8') as f:
                f.write(env_example_content)

            logger.info(f"Создан файл {ENV_FILE}")
            logger.error("Пожалуйста, отредактируйте .env файл и укажите реальные токены ботов")
            raise ValueError("Токены ботов не указаны в .env файле")

        # Перезагружаем переменные окружения после создания файла
        load_dotenv(ENV_FILE, override=True)

        # Загружаем конфигурацию из переменных окружения
        config = {
            "user_bot_token": os.getenv("USER_BOT_TOKEN"),
            "admin_bot_token": os.getenv("ADMIN_BOT_TOKEN"),
            "password": os.getenv("BOT_PASSWORD", "kruszapad"),
            "admin_id": int(os.getenv("ADMIN_ID", "5795069802"))
        }

        # Проверяем, что обязательные токены указаны
        if not config["user_bot_token"] or not config["admin_bot_token"]:
            logger.error("Токены ботов не указаны в .env файле!")
            logger.error(f"Проверьте файл: {ENV_FILE}")
            logger.error("Убедитесь, что указаны USER_BOT_TOKEN и ADMIN_BOT_TOKEN")

            # Fallback на config.json если есть
            if os.path.exists(CONFIG_FILE):
                logger.info("Пытаемся загрузить токены из config.json как fallback")
                try:
                    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                        json_config = json.load(f)

                    # Используем токены из JSON если они есть и не пустые
                    if not config["user_bot_token"] and json_config.get("user_bot_token"):
                        config["user_bot_token"] = json_config["user_bot_token"]
                    if not config["admin_bot_token"] and json_config.get("admin_bot_token"):
                        config["admin_bot_token"] = json_config["admin_bot_token"]

                except Exception as e:
                    logger.error(f"Ошибка при чтении config.json: {e}")

            # Если всё ещё нет токенов
            if not config["user_bot_token"] or not config["admin_bot_token"]:
                raise ValueError("Токены ботов не указаны ни в .env, ни в config.json")

        # Проверяем формат токенов
        for token_name, token_value in [("USER_BOT_TOKEN", config["user_bot_token"]),
                                        ("ADMIN_BOT_TOKEN", config["admin_bot_token"])]:
            if token_value and ":" not in token_value:
                logger.error(f"Неверный формат токена {token_name}. Токен должен содержать ':'")
                logger.error("Правильный формат: 123456789:AABBccDDeeFFggHHiiJJkkLLmmNNooP")
                raise ValueError(f"Неверный формат токена {token_name}")

        logger.info(f"Конфигурация успешно загружена из {ENV_FILE}")
        logger.info(f"USER_BOT_TOKEN: {config['user_bot_token'][:10]}..." if config[
            'user_bot_token'] else "USER_BOT_TOKEN: не указан")
        logger.info(f"ADMIN_BOT_TOKEN: {config['admin_bot_token'][:10]}..." if config[
            'admin_bot_token'] else "ADMIN_BOT_TOKEN: не указан")
        logger.info(f"ADMIN_ID: {config['admin_id']}")

        return config

    except Exception as e:
        logger.error(f"Ошибка при загрузке конфигурации: {e}")
        logger.error(traceback.format_exc())
        raise e


# Функции для работы с обратной связью остаются без изменений
def save_feedback(user_id, message_text, message_type, file_id=None):
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO feedback_messages (user_id, message_text, message_type, file_id) VALUES (?, ?, ?, ?)",
            (user_id, message_text, message_type, file_id)
        )
        feedback_id = cursor.lastrowid
        conn.commit()
        conn.close()
        logger.info(f"Сообщение обратной связи от пользователя {user_id} сохранено с ID {feedback_id}")
        return feedback_id
    except Exception as e:
        logger.error(f"Ошибка при сохранении сообщения обратной связи: {e}")
        logger.error(traceback.format_exc())
        return None


def get_all_feedback(only_unreplied=False):
    try:
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        query = """
        SELECT f.id, f.user_id, f.message_text, f.message_type, f.file_id, f.created_at, f.replied,
               u.username, u.first_name, u.last_name
        FROM feedback_messages f
        JOIN authorized_users u ON f.user_id = u.user_id
        """

        if only_unreplied:
            query += " WHERE f.replied = 0"

        query += " ORDER BY f.created_at DESC"

        cursor.execute(query)
        feedback = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return feedback
    except Exception as e:
        logger.error(f"Ошибка при получении сообщений обратной связи: {e}")
        logger.error(traceback.format_exc())
        return []


def mark_feedback_as_replied(feedback_id):
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("UPDATE feedback_messages SET replied = 1 WHERE id = ?", (feedback_id,))
        conn.commit()
        conn.close()
        logger.info(f"Сообщение обратной связи с ID {feedback_id} отмечено как отвеченное")
        return True
    except Exception as e:
        logger.error(f"Ошибка при отметке сообщения обратной связи как отвеченного: {e}")
        logger.error(traceback.format_exc())
        return False


# НОВЫЕ ФУНКЦИИ ДЛЯ РАБОТЫ С БАЗОЙ ДАННЫХ


def format_tender_message(tender):
    """(ИСПРАВЛЕНО) Форматирует сообщение о тендере, добавляя номер процедуры."""
    try:
        message = f"🔔 <b>Новый релевантный тендер</b>\n\n"

        # 1. Название тендера
        tender_name = tender.get('tender_name', 'Н/Д')
        if len(tender_name) > 200:
            tender_name = tender_name[:200] + "..."
        message += f"📝 <b>Название:</b> {tender_name}\n"

        # --- НОВЫЙ БЛОК: Номер процедуры (ID) ---
        tender_id = tender.get('tender_id')
        if tender_id:
            message += f"🆔 <b>Номер процедуры:</b> {tender_id}\n"
        # --- КОНЕЦ НОВОГО БЛОКА ---

        # 2. Цена тендера
        tender_price = tender.get('tender_price')
        if tender_price is not None:
            try:
                # Форматируем число для лучшей читаемости
                price_str = f"{float(tender_price):,.2f}".replace(',', ' ').replace('.00', '')
                message += f"💰 <b>Цена:</b> {price_str} RUB\n"
            except (ValueError, TypeError):
                message += f"💰 <b>Цена:</b> {tender_price}\n"
        else:
            message += f"💰 <b>Цена:</b> Не указана\n"

        # 3. Заказчик
        customer = tender.get('customer', 'Н/Д')
        if customer and customer != 'Н/Д':
            if len(customer) > 100:
                customer = customer[:100] + "..."
            message += f"🏢 <b>Заказчик:</b> {customer}\n"

        # 4. Источник
        source = tender.get('source', 'Н/Д')
        message += f"📊 <b>Источник:</b> {source}\n"

        # 5. Группа ключевых слов
        found_keywords = tender.get('found_keywords', '')
        if found_keywords and found_keywords.strip():
            if len(found_keywords) > 150:
                found_keywords_display = found_keywords[:150] + "..."
            else:
                found_keywords_display = found_keywords
            message += f"🔍 <b>Ключевые слова:</b> {found_keywords_display}\n"

        # 6. Решение нейросети
        ai_comment = tender.get('ai_comment', '')
        if ai_comment and ai_comment.strip():
            if len(ai_comment) > 200:
                ai_comment_display = ai_comment[:200] + "..."
            else:
                ai_comment_display = ai_comment
            message += f"🤖 <b>Решение ИИ:</b> {ai_comment_display}\n"

        # 7. Ссылка (всегда в конце)
        tender_url = tender.get('tender_url', 'Н/Д')
        message += f"\n🔗 <b>Ссылка:</b> {tender_url}"

        return message
    except Exception as e:
        logger.error(f"Ошибка при форматировании сообщения о тендере: {e}")
        logger.error(traceback.format_exc())
        return f"Ошибка при форматировании тендера: {str(e)}"


async def send_unsent_tenders(bot):
    """Отправляет неотправленные релевантные тендеры во все авторизованные чаты."""
    try:
        logger.info("=== НАЧАЛО send_unsent_tenders ===")

        # Получаем неотправленные тендеры
        unsent_tenders = get_unsent_relevant_tenders()

        if not unsent_tenders:
            logger.info("Нет неотправленных релевантных тендеров")
            return 0, "Нет новых тендеров для отправки"

        # Получаем список авторизованных чатов
        chats = get_all_authorized_chats()

        if not chats:
            logger.warning("Нет авторизованных чатов для отправки тендеров")
            return 0, "Нет авторизованных чатов"

        sent_count = 0
        sent_tender_ids = []

        logger.info(f"Начинаем отправку {len(unsent_tenders)} тендеров в {len(chats)} чатов")

        # Отправляем каждый тендер во все чаты
        for tender in unsent_tenders:
            tender_id = tender.get('id')
            logger.info(f"Обрабатываем тендер ID: {tender_id}")

            message = format_tender_message(tender)

            # Отправляем в каждый авторизованный чат
            for chat_id in chats:
                try:
                    logger.info(f"Отправляем тендер {tender_id} в чат {chat_id}")
                    await bot.send_message(
                        chat_id=chat_id,
                        text=message,
                        parse_mode="HTML",
                        disable_web_page_preview=True
                    )
                    sent_count += 1
                    await asyncio.sleep(0.5)  # Пауза между сообщениями
                except Exception as e:
                    logger.error(f"Ошибка при отправке тендера {tender_id} в чат {chat_id}: {e}")

            # Добавляем ID тендера в список отправленных
            if tender_id:
                sent_tender_ids.append(tender_id)

        # Помечаем тендеры как отправленные
        if sent_tender_ids:
            logger.info(f"Помечаем как отправленные тендеры: {sent_tender_ids}")
            mark_tenders_as_sent(sent_tender_ids)
            logger.info(f"Помечено как отправленные {len(sent_tender_ids)} тендеров")

        logger.info(f"Отправлено {sent_count} сообщений о {len(unsent_tenders)} тендерах")
        logger.info("=== КОНЕЦ send_unsent_tenders ===")
        return sent_count, f"Отправлено {len(unsent_tenders)} тендеров в {len(chats)} чатов"

    except Exception as e:
        logger.error(f"Ошибка при отправке неотправленных тендеров: {e}")
        logger.error(traceback.format_exc())
        return 0, f"Ошибка: {str(e)}"


async def get_tenders_for_check():
    """Получает релевантные тендеры за последние 24 часа для команды /check."""
    try:
        tenders = get_relevant_tenders_last_24h()

        if not tenders:
            return "За последние 24 часа релевантных тендеров не найдено."

        # Формируем сообщение со списком тендеров
        message = f"📋 <b>Релевантные тендеры за последние 24 часа</b>\n"
        message += f"Найдено: {len(tenders)} тендеров\n\n"

        for i, tender in enumerate(tenders[:10], 1):  # Показываем максимум 10 тендеров
            tender_name = tender.get('tender_name', 'Н/Д')
            if len(tender_name) > 80:
                tender_name = tender_name[:80] + "..."

            source = tender.get('source', 'Н/Д')
            customer = tender.get('customer', 'Н/Д')
            if customer and len(customer) > 50:
                customer = customer[:50] + "..."

            message += f"{i}. <b>{tender_name}</b>\n"
            message += f"   📊 {source} | 🏢 {customer}\n"
            message += f"   🔗 {tender.get('tender_url', 'Н/Д')}\n\n"

        if len(tenders) > 10:
            message += f"... и еще {len(tenders) - 10} тендеров\n\n"

        message += "Используйте кнопки ниже для получения полного списка."

        return message

    except Exception as e:
        logger.error(f"Ошибка при получении тендеров для /check: {e}")
        return f"Ошибка при получении тендеров: {str(e)}"


async def get_tenders_for_week():
    """Получает релевантные тендеры за последнюю неделю и форматирует их в список."""
    try:
        tenders = get_relevant_tenders_last_week()

        if not tenders:
            return "За последнюю неделю релевантных тендеров не найдено."

        # Формируем сообщение со списком тендеров, аналогично get_tenders_for_check()
        message = f"📅 <b>Релевантные тендеры за последнюю неделю</b>\n"
        message += f"Найдено: {len(tenders)} тендеров\n\n"

        # Лимит для отображения, чтобы сообщение не было слишком длинным
        # Можно увеличить, если недельный список ожидается большим
        display_limit = 20 # Покажем больше, чем за 24 часа, но не все

        for i, tender in enumerate(tenders[:display_limit], 1):
            tender_name = tender.get('tender_name', 'Н/Д')
            if len(tender_name) > 80:
                tender_name = tender_name[:80] + "..."

            source = tender.get('source', 'Н/Д')
            customer = tender.get('customer', 'Н/Д')
            if customer and len(customer) > 50:
                customer = customer[:50] + "..."

            message += f"{i}. <b>{tender_name}</b>\n"
            message += f"   📊 {source} | 🏢 {customer}\n"
            message += f"   🔗 {tender.get('tender_url', 'Н/Д')}\n\n"

        if len(tenders) > display_limit:
            message += f"... и еще {len(tenders) - display_limit} тендеров\n\n"

        message += "Используйте кнопки ниже для получения полного списка." # Или "Для просмотра полного списка скачайте Excel."

        return message

    except Exception as e:
        logger.error(f"Ошибка при получении тендеров за неделю: {e}")
        logger.error(traceback.format_exc()) # Добавлено для лучшего логирования ошибок
        return f"❌ Произошла ошибка при получении тендеров за неделю: {str(e)}"


async def get_all_tenders_24h():
    """Получает все тендеры за последние 24 часа."""
    try:
        tenders = get_all_tenders_last_24h()

        if not tenders:
            return "За последние 24 часа тендеров не найдено."

        # Разделяем на релевантные и нерелевантные
        relevant_tenders = [t for t in tenders if t.get('is_relevant')]
        non_relevant_tenders = [t for t in tenders if not t.get('is_relevant')]

        message = f"📊 <b>Все тендеры за последние 24 часа</b>\n\n"
        message += f"Всего тендеров: {len(tenders)}\n"
        message += f"✅ Релевантных: {len(relevant_tenders)}\n"
        message += f"❌ Нерелевантных: {len(non_relevant_tenders)}\n\n"

        # Группируем по источникам
        sources = {}
        for tender in tenders:
            source = tender.get('source', 'Неизвестно')
            if source not in sources:
                sources[source] = {'total': 0, 'relevant': 0}
            sources[source]['total'] += 1
            if tender.get('is_relevant'):
                sources[source]['relevant'] += 1

        message += "<b>По источникам:</b>\n"
        for source, stats in sources.items():
            message += f"📊 {source}: {stats['total']} (релевантных: {stats['relevant']})\n"

        message += "\nИспользуйте другие команды для просмотра конкретных тендеров."

        return message

    except Exception as e:
        logger.error(f"Ошибка при получении всех тендеров за 24ч: {e}")
        return f"Ошибка при получении тендеров: {str(e)}"


def get_latest_prompt():
    """Получает последний промпт из БД"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT title_prompt, full_prompt, timestamp 
            FROM prompts 
            ORDER BY timestamp DESC 
            LIMIT 1
        ''')
        result = cursor.fetchone()
        conn.close()

        if result:
            return {
                'title': result[0],
                'full': result[1],
                'timestamp': result[2]
            }
        return None
    except Exception as e:
        logger.error(f"Ошибка при получении последнего промпта: {e}")
        return None
async def get_tenders_for_check_paginated(page=0, page_size=7):
    """Получает релевантные тендеры за последние 24 часа с пагинацией."""
    try:
        tenders = get_relevant_tenders_last_24h()

        if not tenders:
            return {
                'message': "За последние 24 часа релевантных тендеров не найдено.",
                'has_prev': False,
                'has_next': False,
                'current_page': 0,
                'total_pages': 0,
                'total_tenders': 0
            }

        total_tenders = len(tenders)
        total_pages = (total_tenders + page_size - 1) // page_size  # Округление вверх

        # Проверяем границы страницы
        if page < 0:
            page = 0
        elif page >= total_pages:
            page = total_pages - 1

        start_index = page * page_size
        end_index = min(start_index + page_size, total_tenders)
        page_tenders = tenders[start_index:end_index]

        # Формируем сообщение
        message = f"📋 <b>Релевантные тендеры за последние 24 часа</b>\n"
        message += f"Найдено: {total_tenders} тендеров\n"

        if total_pages > 1:
            message += f"Страница {page + 1} из {total_pages}\n"

        message += "\n"

        for i, tender in enumerate(page_tenders, start=start_index + 1):
            tender_name = tender.get('tender_name', 'Н/Д')
            if len(tender_name) > 80:
                tender_name = tender_name[:80] + "..."

            source = tender.get('source', 'Н/Д')
            customer = tender.get('customer', 'Н/Д')
            if customer and len(customer) > 50:
                customer = customer[:50] + "..."

            message += f"{i}. <b>{tender_name}</b>\n"
            message += f"   📊 {source} | 🏢 {customer}\n"
            message += f"   🔗 {tender.get('tender_url', 'Н/Д')}\n\n"

        return {
            'message': message,
            'has_prev': page > 0,
            'has_next': page < total_pages - 1,
            'current_page': page,
            'total_pages': total_pages,
            'total_tenders': total_tenders
        }

    except Exception as e:
        logger.error(f"Ошибка при получении тендеров для /check с пагинацией: {e}")
        logger.error(traceback.format_exc())
        return {
            'message': f"❌ Произошла ошибка при получении тендеров: {str(e)}",
            'has_prev': False,
            'has_next': False,
            'current_page': 0,
            'total_pages': 0,
            'total_tenders': 0
        }


async def get_tenders_for_week_paginated(page=0, page_size=7):
    """Получает релевантные тендеры за последнюю неделю с пагинацией."""
    try:
        tenders = get_relevant_tenders_last_week()

        if not tenders:
            return {
                'message': "За последнюю неделю релевантных тендеров не найдено.",
                'has_prev': False,
                'has_next': False,
                'current_page': 0,
                'total_pages': 0,
                'total_tenders': 0
            }

        total_tenders = len(tenders)
        total_pages = (total_tenders + page_size - 1) // page_size

        if page < 0:
            page = 0
        elif page >= total_pages:
            page = total_pages - 1

        start_index = page * page_size
        end_index = min(start_index + page_size, total_tenders)
        page_tenders = tenders[start_index:end_index]

        # Формируем сообщение
        message = f"📅 <b>Релевантные тендеры за последнюю неделю</b>\n"
        message += f"Найдено: {total_tenders} тендеров\n"

        if total_pages > 1:
            message += f"Страница {page + 1} из {total_pages}\n"

        message += "\n"

        for i, tender in enumerate(page_tenders, start=start_index + 1):
            tender_name = tender.get('tender_name', 'Н/Д')
            if len(tender_name) > 80:
                tender_name = tender_name[:80] + "..."

            source = tender.get('source', 'Н/Д')
            customer = tender.get('customer', 'Н/Д')
            if customer and len(customer) > 50:
                customer = customer[:50] + "..."

            message += f"{i}. <b>{tender_name}</b>\n"
            message += f"   📊 {source} | 🏢 {customer}\n"
            message += f"   🔗 {tender.get('tender_url', 'Н/Д')}\n\n"

        return {
            'message': message,
            'has_prev': page > 0,
            'has_next': page < total_pages - 1,
            'current_page': page,
            'total_pages': total_pages,
            'total_tenders': total_tenders
        }

    except Exception as e:
        logger.error(f"Ошибка при получении тендеров за неделю с пагинацией: {e}")
        logger.error(traceback.format_exc())
        return {
            'message': f"❌ Произошла ошибка при получении тендеров за неделю: {str(e)}",
            'has_prev': False,
            'has_next': False,
            'current_page': 0,
            'total_pages': 0,
            'total_tenders': 0
        }


async def scheduled_tender_check(bot):
    """Периодическая проверка новых тендеров (каждый час)."""
    while True:
        try:
            logger.info("Запуск периодической проверки новых тендеров")
            sent_count, message = await send_unsent_tenders(bot)

            if sent_count > 0:
                logger.info(f"Периодическая проверка: {message}")
            else:
                logger.info("Периодическая проверка: новых тендеров нет")

        except Exception as e:
            logger.error(f"Ошибка при периодической проверке тендеров: {e}")
            logger.error(traceback.format_exc())

        # Проверка каждый час (3600 секунд)
        await asyncio.sleep(3600)


# Функции статистики остаются без изменений
def get_statistics():
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM authorized_users")
        users_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM authorized_chats")
        chats_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM feedback_messages")
        feedback_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM feedback_messages WHERE replied = 0")
        unreplied_count = cursor.fetchone()[0]

        conn.close()

        return {
            "users_count": users_count,
            "chats_count": chats_count,
            "feedback_count": feedback_count,
            "unreplied_count": unreplied_count
        }
    except Exception as e:
        logger.error(f"Ошибка при получении статистики: {e}")
        logger.error(traceback.format_exc())
        return {
            "users_count": 0,
            "chats_count": 0,
            "feedback_count": 0,
            "unreplied_count": 0
        }


def get_authorized_users():
    try:
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("""
                SELECT user_id, username, first_name, last_name, authorized_at
                FROM authorized_users
                ORDER BY authorized_at DESC
            """)
        users = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return users
    except Exception as e:
        logger.error(f"Ошибка при получении списка авторизованных пользователей: {e}")
        logger.error(traceback.format_exc())
        return []


def get_authorized_chats_info():
    try:
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("""
                SELECT c.chat_id, c.chat_type, c.chat_title, c.authorized_by, c.authorized_at,
                       u.username, u.first_name, u.last_name
                FROM authorized_chats c
                LEFT JOIN authorized_users u ON c.authorized_by = u.user_id
                ORDER BY c.authorized_at DESC
            """)
        chats = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return chats
    except Exception as e:
        logger.error(f"Ошибка при получении списка авторизованных чатов: {e}")
        logger.error(traceback.format_exc())
        return []


def get_user_info(user_id):
    try:
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("""
                SELECT user_id, username, first_name, last_name, authorized_at
                FROM authorized_users
                WHERE user_id = ?
            """, (user_id,))
        user = cursor.fetchone()

        if user:
            user_dict = dict(user)

            cursor.execute("""
                    SELECT COUNT(*) as feedback_count
                    FROM feedback_messages
                    WHERE user_id = ?
                """, (user_id,))
            feedback_count = cursor.fetchone()["feedback_count"]
            user_dict["feedback_count"] = feedback_count

            cursor.execute("""
                    SELECT chat_id, chat_type, chat_title, authorized_at
                    FROM authorized_chats
                    WHERE authorized_by = ?
                    ORDER BY authorized_at DESC
                """, (user_id,))
            authorized_chats = [dict(row) for row in cursor.fetchall()]
            user_dict["authorized_chats"] = authorized_chats

            conn.close()
            return user_dict
        else:
            conn.close()
            return None
    except Exception as e:
        logger.error(f"Ошибка при получении информации о пользователе: {e}")
        logger.error(traceback.format_exc())
        return None


def get_chat_info(chat_id):
    try:
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("""
                SELECT c.chat_id, c.chat_type, c.chat_title, c.authorized_by, c.authorized_at,
                       u.username, u.first_name, u.last_name
                FROM authorized_chats c
                LEFT JOIN authorized_users u ON c.authorized_by = u.user_id
                WHERE c.chat_id = ?
            """, (chat_id,))
        chat = cursor.fetchone()

        if chat:
            conn.close()
            return dict(chat)
        else:
            conn.close()
            return None
    except Exception as e:
        logger.error(f"Ошибка при получении информации о чате: {e}")
        logger.error(traceback.format_exc())
        return None


# Функция для создания Excel файла с тендерами (для отправки пользователям)
async def create_tenders_excel(tenders, filename_prefix="tenders"):
    """Создает Excel файл с тендерами и возвращает путь к файлу."""
    try:
        if not tenders:
            return None

        # Создаем DataFrame
        df_data = []
        for tender in tenders:
            df_data.append({
                'ID': tender.get('id', ''),
                'Источник': tender.get('source', ''),
                'Название тендера': tender.get('tender_name', ''),
                'Ссылка': tender.get('tender_url', ''),
                'Дата окончания': tender.get('end_date', ''),
                'Дата начала': tender.get('start_date', ''),
                'Заказчик': tender.get('customer', ''),
                'Регион': tender.get('region', ''),
                'Категория': tender.get('category', ''),
                'Цена': tender.get('tender_price', ''),  # ДОБАВЛЕНО
                'Валюта': tender.get('price_currency', ''),  # ДОБАВЛЕНО
                'Релевантен': 'Да' if tender.get('is_relevant') else 'Нет',
                'Ключевые слова': tender.get('found_keywords', ''),  # ДОБАВЛЕНО
                'Комментарий ИИ': tender.get('ai_comment', ''),
                'Дата парсинга': tender.get('parsed_at', '')
            })

        df = pd.DataFrame(df_data)

        # Создаем временный файл
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{filename_prefix}_{timestamp}.xlsx"
        filepath = os.path.join(LOGS_DIR, filename)

        # Сохраняем в Excel
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            for col in df.columns:
                if df[col].dtype == 'datetime64[ns, UTC]' or 'datetime' in str(df[col].dtype):
                    df[col] = pd.to_datetime(df[col]).dt.tz_localize(None)

            df.to_excel(writer, sheet_name='Тендеры', index=False)

            # Настраиваем ширину колонок
            worksheet = writer.sheets['Тендеры']

            # ОБНОВЛЕННЫЕ ширины колонок с учетом новых полей
            column_widths = {
                'A': 8,   # ID
                'B': 15,  # Источник
                'C': 50,  # Название тендера
                'D': 30,  # Ссылка
                'E': 15,  # Дата окончания
                'F': 15,  # Дата начала
                'G': 30,  # Заказчик
                'H': 20,  # Регион
                'I': 20,  # Категория
                'J': 20,  # Цена
                'K': 10,  # Валюта
                'L': 12,  # Релевантен
                'M': 30,  # Ключевые слова
                'N': 40,  # Комментарий ИИ
                'O': 20   # Дата парсинга
            }

            for column, width in column_widths.items():
                worksheet.column_dimensions[column].width = width

            # Применяем стили
            from openpyxl.styles import Font, PatternFill, Alignment

            # Стиль для заголовков
            header_font = Font(bold=True, color="FFFFFF")
            header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")

            # Применяем стиль к заголовкам
            for cell in worksheet[1]:
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = Alignment(horizontal="center", vertical="center")

            # Выделяем релевантные тендеры
            relevant_fill = PatternFill(start_color="E8F5E8", end_color="E8F5E8", fill_type="solid")

            for row_num, row in enumerate(worksheet.iter_rows(min_row=2), start=2):
                # Проверяем колонку "Релевантен" (L)
                if row[11].value == "Да":  # Колонка L (индекс 11)
                    for cell in row:
                        cell.fill = relevant_fill

        logger.info(f"Создан Excel файл: {filepath}")
        return filepath

    except Exception as e:
        logger.error(f"Ошибка при создании Excel файла: {e}")
        logger.error(traceback.format_exc())
        return None



# Функция для очистки старых временных файлов
def cleanup_temp_files():
    """Удаляет старые временные Excel файлы."""
    try:
        if not os.path.exists(LOGS_DIR):
            return

        current_time = time.time()
        for filename in os.listdir(LOGS_DIR):
            if filename.endswith('.xlsx') and ('tenders_' in filename):
                filepath = os.path.join(LOGS_DIR, filename)
                file_time = os.path.getmtime(filepath)

                # Удаляем файлы старше 24 часов
                if current_time - file_time > 86400:  # 24 часа в секундах
                    try:
                        os.remove(filepath)
                        logger.info(f"Удален старый временный файл: {filename}")
                    except Exception as e:
                        logger.error(f"Ошибка при удалении файла {filename}: {e}")

    except Exception as e:
        logger.error(f"Ошибка при очистке временных файлов: {e}")


# Функция для получения детальной информации о тендере
def get_tender_details(tender_id):
    """Получает детальную информацию о конкретном тендере."""
    try:
        from db_manager import connect_db
        import psycopg2.extras

        conn = connect_db()
        if conn:
            cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
            cur.execute("""
                SELECT 
                    id,
                    source,
                    tender_name,
                    tender_url,
                    end_date,
                    start_date,
                    customer,
                    region,
                    category,
                    is_relevant,
                    ai_comment,
                    sent_to_telegram,
                    parsed_at
                FROM tenders 
                WHERE id = %s;
            """, (tender_id,))

            tender = cur.fetchone()
            conn.close()

            if tender:
                return dict(tender)
            else:
                return None
    except Exception as e:
        logger.error(f"Ошибка при получении деталей тендера {tender_id}: {e}")
        return None


# Функция для поиска тендеров по ключевым словам
def search_tenders(keywords, days=7):
    """Ищет тендеры по ключевым словам за указанное количество дней."""
    try:
        from db_manager import connect_db
        import psycopg2.extras

        conn = connect_db()
        if conn:
            cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

            # Создаем условие поиска
            search_condition = " OR ".join([
                                               "LOWER(tender_name) LIKE %s",
                                               "LOWER(customer) LIKE %s",
                                               "LOWER(category) LIKE %s",
                                               "LOWER(ai_comment) LIKE %s"
                                           ] * len(keywords.split()))

            # Параметры для поиска
            search_params = []
            for keyword in keywords.split():
                keyword_lower = f"%{keyword.lower()}%"
                search_params.extend([keyword_lower] * 4)

            # Добавляем условие по дате
            days_ago = datetime.now() - timedelta(days=days)
            search_params.append(days_ago)

            query = f"""
                SELECT 
                    id, source, tender_name, tender_url, end_date, start_date,
                    customer, region, category, is_relevant, ai_comment, parsed_at
                FROM tenders 
                WHERE ({search_condition}) AND parsed_at >= %s
                ORDER BY parsed_at DESC
                LIMIT 50;
            """

            cur.execute(query, search_params)
            tenders = cur.fetchall()
            conn.close()

            return [dict(tender) for tender in tenders]
    except Exception as e:
        logger.error(f"Ошибка при поиске тендеров: {e}")
        return []


# Функция для получения статистики по тендерам
def get_tender_statistics(days=7):
    """Получает статистику по тендерам за указанное количество дней."""
    try:
        from db_manager import connect_db

        conn = connect_db()
        if conn:
            cur = conn.cursor()
            days_ago = datetime.now() - timedelta(days=days)

            # Общая статистика
            cur.execute("""
                SELECT 
                    COUNT(*) as total,
                    COUNT(CASE WHEN is_relevant = TRUE THEN 1 END) as relevant,
                    COUNT(CASE WHEN sent_to_telegram = TRUE THEN 1 END) as sent
                FROM tenders 
                WHERE parsed_at >= %s;
            """, (days_ago,))

            total_stats = cur.fetchone()

            # Статистика по источникам
            cur.execute("""
                SELECT 
                    source,
                    COUNT(*) as total,
                    COUNT(CASE WHEN is_relevant = TRUE THEN 1 END) as relevant
                FROM tenders 
                WHERE parsed_at >= %s
                GROUP BY source
                ORDER BY total DESC;
            """, (days_ago,))

            source_stats = cur.fetchall()

            # Статистика по дням
            cur.execute("""
                SELECT 
                    DATE(parsed_at) as date,
                    COUNT(*) as total,
                    COUNT(CASE WHEN is_relevant = TRUE THEN 1 END) as relevant
                FROM tenders 
                WHERE parsed_at >= %s
                GROUP BY DATE(parsed_at)
                ORDER BY date DESC;
            """, (days_ago,))

            daily_stats = cur.fetchall()

            conn.close()

            return {
                'total': total_stats,
                'by_source': source_stats,
                'by_day': daily_stats,
                'period_days': days
            }
    except Exception as e:
        logger.error(f"Ошибка при получении статистики тендеров: {e}")
        return None


# Добавьте эти функции в tgbot_logic.py

async def get_keywords_statistics():
    """Получает статистику по группам ключевых слов за последние 24 часа из SQLite"""
    try:
        from db_manager import connect_db
        from collections import defaultdict

        conn = connect_db()
        if conn:
            cur = conn.cursor()

            # Получаем тендеры за последние 24 часа с ключевыми словами
            yesterday = datetime.now() - timedelta(days=1)

            # SQLite использует ? вместо %s для параметров
            # И вместо TRUE используем 1
            cur.execute("""
                SELECT found_keywords
                FROM tenders 
                WHERE parsed_at >= ? 
                AND found_keywords IS NOT NULL 
                AND found_keywords != ''
                AND is_relevant = 1
            """, (yesterday,))

            results = cur.fetchall()
            conn.close()

            # Подсчитываем количество тендеров по группам ключевых слов
            keyword_counts = defaultdict(int)
            total_count = 0

            for row in results:
                keywords = row[0]  # В обычном курсоре это будет первый элемент кортежа
                total_count += 1

                # Предполагаем, что группа ключевых слов - это вся строка found_keywords
                keyword_counts[keywords] += 1

            # Сортируем по количеству
            sorted_keywords = sorted(
                keyword_counts.items(),
                key=lambda x: x[1],
                reverse=True
            )

            return total_count, sorted_keywords

    except Exception as e:
        logger.error(f"Ошибка при получении статистики по ключевым словам: {e}")
        logger.error(traceback.format_exc())
        return 0, []


async def get_weekly_keywords_statistics_by_day():
    """
    Получает статистику по группам ключевых слов за последние 7 дней из SQLite,
    сгруппированную по дням недели.
    """
    try:
        from db_manager import connect_db  # Импортируем вашу функцию подключения

        conn = connect_db()
        if not conn:
            return {}

        cur = conn.cursor()

        # 1. Устанавливаем временной диапазон в 7 дней
        seven_days_ago = datetime.now() - timedelta(days=7)

        # 2. Модифицируем SQL-запрос для получения дня недели
        # strftime('%w', parsed_at) вернет число: 0 для Воскресенья, 1 для Понедельника и т.д.
        cur.execute("""
            SELECT 
                strftime('%w', parsed_at) as day_of_week, 
                found_keywords
            FROM tenders 
            WHERE parsed_at >= ? 
            AND found_keywords IS NOT NULL 
            AND found_keywords != ''
            AND is_relevant = 1
        """, (seven_days_ago,))

        results = cur.fetchall()
        conn.close()

        # 3. Готовим структуру для хранения данных по дням недели
        # Названия дней недели для удобного вывода. Порядок важен.
        days_of_week_ru = [
            "Понедельник", "Вторник", "Среда", "Четверг",
            "Пятница", "Суббота", "Воскресенье"
        ]

        # В этом словаре будем хранить счетчики для каждого дня
        # Структура: {'Понедельник': {'ключевая_группа_1': 5, 'ключевая_группа_2': 3}}
        weekly_counts = defaultdict(lambda: defaultdict(int))

        # В этом словаре будем хранить общее количество тендеров для каждого дня
        weekly_totals = defaultdict(int)

        # 4. Обрабатываем результаты из базы данных
        for row in results:
            day_index_sql = int(row[0])  # 0=Вс, 1=Пн, ...
            keywords = row[1]

            # Преобразуем SQL-индекс дня (где 0=Вс) в наш индекс (где 0=Пн)
            # Если day_index_sql = 1 (Пн), python_day_index = 0
            # Если day_index_sql = 0 (Вс), python_day_index = 6
            python_day_index = (day_index_sql - 1 + 7) % 7
            day_name = days_of_week_ru[python_day_index]

            weekly_counts[day_name][keywords] += 1
            weekly_totals[day_name] += 1

        # 5. Формируем итоговый результат
        final_stats = {}
        # Проходим по нашему списку дней, чтобы сохранить правильный порядок
        for day_name in days_of_week_ru:
            total_for_day = weekly_totals[day_name]
            keyword_counts_for_day = weekly_counts[day_name]

            # Сортируем ключевые слова по убыванию количества для текущего дня
            sorted_keywords = sorted(
                keyword_counts_for_day.items(),
                key=lambda item: item[1],
                reverse=True
            )

            final_stats[day_name] = {
                "total_count": total_for_day,
                "keywords": sorted_keywords
            }

        return final_stats

    except Exception as e:

        logger.error(f"Ошибка при получении недельной статистики по ключевым словам: {e}")
        logger.error(traceback.format_exc())
        return {}
async def send_daily_keywords_statistics(bot):
    """Отправляет ежедневную статистику по ключевым словам"""
    try:
        logger.info("Начинаем отправку ежедневной статистики по ключевым словам")

        # Получаем статистику
        total_count, keyword_stats = await get_keywords_statistics()

        if total_count == 0:
            message = "📊 <b>Статистика по ключевым словам за последние 24 часа</b>\n\n"
            message += "За последние сутки релевантных тендеров не найдено."
        else:
            message = "📊 <b>Статистика по ключевым словам за последние 24 часа</b>\n\n"
            message += f"🔍 Всего найдено релевантных тендеров: {total_count}\n\n"
            message += "<b>По группам ключевых слов:</b>\n\n"

            # Показываем все группы ключевых слов
            for keyword_group, count in keyword_stats:
                # Ограничиваем длину группы ключевых слов для читаемости
                if len(keyword_group) > 100:
                    keyword_display = keyword_group[:100] + "..."
                else:
                    keyword_display = keyword_group

                message += f"• {keyword_display}: {count}\n"

        # Добавляем время формирования отчета
        message += f"\n⏰ <i>Отчет сформирован: {datetime.now().strftime('%d.%m.%Y %H:%M')}</i>"

        # Получаем список авторизованных чатов
        chats = get_all_authorized_chats()

        if not chats:
            logger.warning("Нет авторизованных чатов для отправки статистики")
            return

        # Отправляем статистику во все авторизованные чаты
        sent_count = 0
        for chat_id in chats:
            try:
                await bot.send_message(
                    chat_id=chat_id,
                    text=message,
                    parse_mode="HTML"
                )
                sent_count += 1
                await asyncio.sleep(0.5)  # Небольшая пауза между отправками
            except Exception as e:
                logger.error(f"Ошибка при отправке статистики в чат {chat_id}: {e}")

        logger.info(f"Статистика по ключевым словам отправлена в {sent_count} чатов")

    except Exception as e:
        logger.error(f"Ошибка при отправке ежедневной статистики: {e}")
        logger.error(traceback.format_exc())


async def daily_statistics_scheduler(bot):
    """Планировщик для отправки ежедневной статистики в 9:00"""
    while True:
        try:
            now = datetime.now()
            # Вычисляем время до следующего запуска в 9:00
            next_run = now.replace(hour=9, minute=0, second=0, microsecond=0)

            # Если уже прошло 9:00 сегодня, планируем на завтра
            if now >= next_run:
                next_run += timedelta(days=1)

            # Вычисляем время ожидания в секундах
            wait_seconds = (next_run - now).total_seconds()

            logger.info(f"Следующая отправка статистики запланирована на {next_run.strftime('%d.%m.%Y %H:%M')}")
            logger.info(f"Ожидание: {wait_seconds / 3600:.1f} часов")

            # Ждем до времени отправки
            await asyncio.sleep(wait_seconds)

            # Отправляем статистику
            await send_daily_keywords_statistics(bot)

            # Небольшая пауза перед следующей итерацией
            await asyncio.sleep(60)

        except Exception as e:
            logger.error(f"Ошибка в планировщике ежедневной статистики: {e}")
            logger.error(traceback.format_exc())
            # При ошибке ждем 5 минут перед повторной попыткой
            await asyncio.sleep(300)
# Новые функции для работы с промптами
async def get_current_prompts():
    """Получает текущие промпты из БД"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT title_prompt, full_prompt 
            FROM prompts 
            ORDER BY timestamp DESC 
            LIMIT 1
        ''')
        result = cursor.fetchone()
        conn.close()

        if result:
            return {
                'title': result[0],
                'full': result[1]
            }
        logger.error("Промпты не найдены в БД")
        return None
    except Exception as e:
        logger.error(f"Ошибка при получении промптов: {e}")
        return None

def backup_prompts(old_prompts):
    """Сохраняет старую версию промптов"""
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = os.path.join(BASE_DIR, 'prompt_backup')
        os.makedirs(backup_dir, exist_ok=True)

        backup_file = os.path.join(backup_dir, f'prompts_backup_{timestamp}.json')

        with open(backup_file, 'w', encoding='utf-8') as f:
            json.dump(old_prompts, f, ensure_ascii=False, indent=2)

        logger.info(f"Создана резервная копия промптов: {backup_file}")
        return True
    except Exception as e:
        logger.error(f"Ошибка при создании резервной копии промптов: {e}")
        return False

def save_new_prompt(title_prompt, full_prompt, is_ai=False):
    """Сохраняет новый промпт в БД"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO prompts (title_prompt, full_prompt, ai) 
            VALUES (?, ?, ?)
        ''', (title_prompt, full_prompt, is_ai))
        conn.commit()
        prompt_id = cursor.lastrowid
        conn.close()
        return prompt_id
    except Exception as e:
        logger.error(f"Ошибка при сохранении нового промпта: {e}")
        return None


async def get_prompt_by_id(prompt_id):
    """Получает промпт по ID"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, title_prompt, full_prompt, ai, timestamp 
            FROM prompts 
            WHERE id = ?
        ''', (prompt_id,))
        result = cursor.fetchone()
        conn.close()

        if result:
            return {
                'id': result[0],
                'title': result[1],
                'full': result[2],
                'ai': bool(result[3]),
                'timestamp': result[4]
            }
        return None
    except Exception as e:
        logger.error(f"Ошибка при получении промпта по ID: {e}")
        return None


async def revert_to_previous_prompt(current_prompt_id):
    """Возвращает к предыдущему промпту"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        # Получаем предыдущий промпт
        cursor.execute('''
            SELECT id, title_prompt, full_prompt 
            FROM prompts 
            WHERE id < ? 
            ORDER BY id DESC 
            LIMIT 1
        ''', (current_prompt_id,))
        prev_prompt = cursor.fetchone()

        if not prev_prompt:
            conn.close()
            return False, "Предыдущий промпт не найден"

        # Удаляем текущий промпт
        cursor.execute('DELETE FROM prompts WHERE id = ?', (current_prompt_id,))

        conn.commit()
        conn.close()

        return True, {
            'id': prev_prompt[0],
            'title': prev_prompt[1],
            'full': prev_prompt[2]
        }
    except Exception as e:
        logger.error(f"Ошибка при возврате к предыдущему промпту: {e}")
        return False, str(e)


async def check_new_prompts():
    """Проверяет наличие неотправленных промптов"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        cursor.execute('''
            SELECT id, title_prompt, full_prompt, ai, timestamp 
            FROM prompts 
            WHERE sent_to_telegram = 0
            ORDER BY timestamp DESC
        ''')

        new_prompts = cursor.fetchall()
        conn.close()

        if new_prompts:
            # Получаем список авторизованных чатов
            chats = get_all_authorized_chats()

            # Создаем клавиатуру
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="👀 Просмотреть", callback_data="view_prompts")]
            ])

            # Отправляем уведомления
            bot = Bot(token=os.getenv("USER_BOT_TOKEN"))
            for chat_id in chats:
                try:
                    await bot.send_message(
                        chat_id=chat_id,
                        text="🔄 Обнаружено обновление промптов!",
                        reply_markup=keyboard
                    )
                except Exception as e:
                    logger.error(f"Ошибка при отправке уведомления в чат {chat_id}: {e}")

            await bot.session.close()

            # Отмечаем промпты как отправленные
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            for prompt in new_prompts:
                cursor.execute('''
                    UPDATE prompts 
                    SET sent_to_telegram = 1 
                    WHERE id = ?
                ''', (prompt[0],))
            conn.commit()
            conn.close()

            logger.info(f"Отправлены уведомления о {len(new_prompts)} новых промптах")

        return bool(new_prompts)
    except Exception as e:
        logger.error(f"Ошибка при проверке новых промптов: {e}")
        return False


async def start_prompt_check_scheduler(bot):
    """Запускает периодическую проверку новых предложенных промптов"""
    while True:
        try:
            await check_new_proposed_prompts()
        except Exception as e:
            logger.error(f"Ошибка в планировщике проверки промптов: {e}")

        await asyncio.sleep(30)  # 5 минут


async def save_prompts(title_prompt=None, full_prompt=None):
    """Сохраняет промпты в БД"""
    try:
        current_prompts = await get_current_prompts()
        if not current_prompts:
            return False

        new_title = title_prompt if title_prompt is not None else current_prompts['title']
        new_full = full_prompt if full_prompt is not None else current_prompts['full']

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO prompts (title_prompt, full_prompt, ai, sent_to_telegram) 
            VALUES (?, ?, 0, 0)
        ''', (new_title, new_full))

        conn.commit()
        conn.close()

        return True
    except Exception as e:
        logger.error(f"Ошибка при сохранении промптов: {e}")
        return False


async def notify_users_about_prompt_change(bot: Bot, old_prompts, new_prompts):
    """Оповещает всех пользователей об изменении промптов"""
    try:
        # Получаем список всех авторизованных чатов
        chats = get_all_authorized_chats()

        # Создаем клавиатуру с кнопкой просмотра
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="👀 Просмотреть изменения", callback_data="view_prompt_changes")]
        ])

        # Сохраняем старые промпты в бэкап
        backup_file = backup_prompts(old_prompts)

        # Сохраняем информацию о текущем изменении в базу
        change_id = save_prompt_change_info(backup_file)

        message_text = (
            "🔄 <b>Промпты были изменены!</b>\n\n"
            "Нажмите кнопку ниже, чтобы просмотреть изменения."
        )

        # Отправляем уведомление во все чаты
        for chat_id in chats:
            try:
                await bot.send_message(
                    chat_id=chat_id,
                    text=message_text,
                    reply_markup=keyboard,
                    parse_mode=ParseMode.HTML
                )
            except Exception as e:
                logger.error(f"Ошибка при отправке уведомления в чат {chat_id}: {e}")

        return change_id
    except Exception as e:
        logger.error(f"Ошибка при отправке уведомлений об изменении промптов: {e}")
        return None


def save_prompt_change_info(backup_file):
    """Сохраняет информацию об изменении промптов в БД"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS prompt_changes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                backup_file TEXT NOT NULL,
                changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute(
            "INSERT INTO prompt_changes (backup_file) VALUES (?)",
            (backup_file,)
        )

        change_id = cursor.lastrowid
        conn.commit()
        conn.close()

        return change_id
    except Exception as e:
        logger.error(f"Ошибка при сохранении информации об изменении промптов: {e}")
        return None


def get_backup_prompts(change_id):
    """Получает промпты из бэкапа по ID изменения"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT backup_file FROM prompt_changes WHERE id = ?",
            (change_id,)
        )
        result = cursor.fetchone()
        conn.close()

        if result:
            backup_file = result[0]
            with open(backup_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None
    except Exception as e:
        logger.error(f"Ошибка при получении бэкапа промптов: {e}")
        return None

def get_prompt_notification_status(chat_id):
    """Проверяет, включены ли уведомления о промптах для данного чата."""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT notify_on_prompt FROM authorized_chats WHERE chat_id = ?", (chat_id,))
        result = cursor.fetchone()
        conn.close()
        return bool(result[0]) if result and result[0] is not None else True
    except Exception as e:
        logger.error(f"Ошибка при получении статуса уведомлений для чата {chat_id}: {e}")
        return True

def enable_prompt_notifications(chat_id):
    """Включает уведомления о промптах для чата."""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("UPDATE authorized_chats SET notify_on_prompt = 1 WHERE chat_id = ?", (chat_id,))
        conn.commit()
        conn.close()
        logger.info(f"Уведомления о промптах ВКЛЮЧЕНЫ для чата {chat_id}")
        return True
    except Exception as e:
        logger.error(f"Ошибка при включении уведомлений для чата {chat_id}: {e}")
        return False

def disable_prompt_notifications(chat_id):
    """Выключает уведомления о промптах для чата."""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("UPDATE authorized_chats SET notify_on_prompt = 0 WHERE chat_id = ?", (chat_id,))
        conn.commit()
        conn.close()
        logger.info(f"Уведомления о промптах ВЫКЛЮЧЕНЫ для чата {chat_id}")
        return True
    except Exception as e:
        logger.error(f"Ошибка при выключении уведомлений для чата {chat_id}: {e}")
        return False

# Новые функции для работы с правами редактирования
def check_edit_rights(user_id):
    """Проверяет права на редактирование промптов"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT can_edit_prompts FROM authorized_users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        conn.close()
        return bool(result[0]) if result else False
    except Exception as e:
        logger.error(f"Ошибка при проверке прав редактирования: {e}")
        return False


def grant_edit_rights(user_id):
    """Предоставляет права на редактирование промптов"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("UPDATE authorized_users SET can_edit_prompts = TRUE WHERE user_id = ?", (user_id,))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"Ошибка при предоставлении прав редактирования: {e}")
        return False


def get_edit_password():
    """Получает текущий пароль для редактирования промптов"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT password FROM edit_prompts_password ORDER BY created_at DESC LIMIT 1")
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else None
    except Exception as e:
        logger.error(f"Ошибка при получении пароля редактирования: {e}")
        return None


def set_edit_password(password):
    """Устанавливает новый пароль для редактирования промптов"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("INSERT INTO edit_prompts_password (password) VALUES (?)", (password,))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"Ошибка при установке пароля редактирования: {e}")
        return False


# НОВЫЕ ФУНКЦИИ ДЛЯ РАБОТЫ С ПРЕДЛОЖЕННЫМИ ПРОМПТАМИ

def get_pending_proposed_prompts():
    """Получает неуведомленные предложенные промпты"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, title_prompt, full_prompt, original_title_prompt, original_full_prompt, created_at
            FROM proposed_prompts 
            WHERE status = 'pending' AND notified = 0
            ORDER BY created_at DESC
        """)
        result = cursor.fetchall()
        conn.close()

        if result:
            return [{
                'id': row[0],
                'title_prompt': row[1],
                'full_prompt': row[2],
                'original_title_prompt': row[3],
                'original_full_prompt': row[4],
                'created_at': row[5]
            } for row in result]
        return []
    except Exception as e:
        logger.error(f"Ошибка при получении предложенных промптов: {e}")
        return []


def mark_proposed_prompt_as_notified(prompt_id):
    """Помечает предложенный промпт как уведомленный"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE proposed_prompts 
            SET notified = 1 
            WHERE id = ?
        """, (prompt_id,))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"Ошибка при пометке промпта как уведомленного: {e}")
        return False


def approve_proposed_prompt(prompt_id):
    """Подтверждает предложенный промпт и делает его активным"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        # Получаем предложенный промпт
        cursor.execute("""
            SELECT title_prompt, full_prompt 
            FROM proposed_prompts 
            WHERE id = ? AND status = 'pending'
        """, (prompt_id,))

        result = cursor.fetchone()
        if not result:
            conn.close()
            return False, "Предложенный промпт не найден"

        title_prompt, full_prompt = result

        # Добавляем новый активный промпт
        cursor.execute("""
            INSERT INTO prompts (title_prompt, full_prompt, ai, sent_to_telegram)
            VALUES (?, ?, 1, 0)
        """, (title_prompt, full_prompt))

        # Обновляем статус предложенного промпта
        cursor.execute("""
            UPDATE proposed_prompts 
            SET status = 'approved' 
            WHERE id = ?
        """, (prompt_id,))

        conn.commit()
        conn.close()

        logger.info(f"Предложенный промпт {prompt_id} подтвержден и активирован")
        return True, "Промпт успешно подтвержден и активирован"

    except Exception as e:
        logger.error(f"Ошибка при подтверждении промпта: {e}")
        return False, f"Ошибка при подтверждении: {str(e)}"


def reject_proposed_prompt(prompt_id):
    """Отклоняет предложенный промпт"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE proposed_prompts 
            SET status = 'rejected' 
            WHERE id = ? AND status = 'pending'
        """, (prompt_id,))

        if cursor.rowcount == 0:
            conn.close()
            return False, "Предложенный промпт не найден"

        conn.commit()
        conn.close()

        logger.info(f"Предложенный промпт {prompt_id} отклонен")
        return True, "Промпт отклонен"

    except Exception as e:
        logger.error(f"Ошибка при отклонении промпта: {e}")
        return False, f"Ошибка при отклонении: {str(e)}"


def get_proposed_prompt_by_id(prompt_id):
    """Получает предложенный промпт по ID"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, title_prompt, full_prompt, original_title_prompt, original_full_prompt, created_at, status
            FROM proposed_prompts 
            WHERE id = ?
        """, (prompt_id,))

        result = cursor.fetchone()
        conn.close()

        if result:
            return {
                'id': result[0],
                'title_prompt': result[1],
                'full_prompt': result[2],
                'original_title_prompt': result[3],
                'original_full_prompt': result[4],
                'created_at': result[5],
                'status': result[6]
            }
        return None
    except Exception as e:
        logger.error(f"Ошибка при получении предложенного промпта: {e}")
        return None


# tgbot/core/tgbot_logic.py

async def check_new_proposed_prompts():
    """Проверяет наличие новых предложенных промптов и отправляет уведомления."""
    try:
        pending_prompts = get_pending_proposed_prompts()
        if not pending_prompts: return False

        # --- ИЗМЕНЕННЫЙ БЛОК ---
        # Получаем список чатов, где включены уведомления
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT chat_id FROM authorized_chats WHERE notify_on_prompt = 1 OR notify_on_prompt IS NULL")
        chats_to_notify = [row[0] for row in cursor.fetchall()]
        conn.close()
        # --- КОНЕЦ ИЗМЕНЕННОГО БЛОКА ---

        if not chats_to_notify:
            logger.warning("Нет авторизованных чатов с включенными уведомлениями о промптах")
            for prompt in pending_prompts: mark_proposed_prompt_as_notified(prompt['id'])
            return False

        bot = Bot(token=os.getenv("USER_BOT_TOKEN"))
        for prompt in pending_prompts:
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="👀 Показать", callback_data=f"show_proposed_{prompt['id']}")]])
            message_text = "🤖 <b>Новый промпт от ИИ!</b>\n\nСистема предлагает улучшенную версию промптов."

            for chat_id in chats_to_notify:  # Отправляем только в отфильтрованный список
                try:
                    await bot.send_message(chat_id=chat_id, text=message_text, reply_markup=keyboard, parse_mode="HTML")
                except Exception as e:
                    logger.error(f"Ошибка при отправке уведомления о промпте в чат {chat_id}: {e}")

            mark_proposed_prompt_as_notified(prompt['id'])

        await bot.session.close()
        logger.info(f"Отправлены уведомления о {len(pending_prompts)} новых промптах в {len(chats_to_notify)} чатов")
        return True
    except Exception as e:
        logger.error(f"Ошибка при проверке новых предложенных промптов: {e}")
        return False
