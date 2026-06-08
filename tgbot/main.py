# tgbot/main.py
# Основной файл для запуска ботов

import asyncio
import logging
import os
import sqlite3
import sys
import traceback
from aiogram import Bot

# Добавляем путь к корневой директории проекта
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)

from core.tgbot_logic import init_database, load_config, start_prompt_check_scheduler, scheduled_tender_check, daily_statistics_scheduler

from core.tgbot_handlers import start_user_bot, start_admin_bot, start_both_bots

# Настройка логирования
LOGS_DIR = 'logs'
os.makedirs(LOGS_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(LOGS_DIR, 'telegram_bot.log'), encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("TELEGRAM_BOT_MAIN")


def check_database_connection():
    """Проверяет подключение к базе данных PostgreSQL."""
    try:
        # Импортируем функцию подключения к БД
        from db_manager import connect_db

        conn = connect_db()
        if conn:
            conn.close()
            logger.info("✅ Подключение к базе данных PostgreSQL успешно")
            return True
        else:
            logger.error("❌ Не удалось подключиться к базе данных PostgreSQL")
            return False
    except ImportError:
        logger.error(
            "❌ Не удалось импортировать db_manager. Проверьте, что файл db_manager.py находится в корневой директории проекта")
        return False
    except Exception as e:
        logger.error(f"❌ Ошибка при проверке подключения к БД: {e}")
        return False


def validate_config(config):
    """Проверяет корректность конфигурации."""
    errors = []

    # Проверяем токены
    if not config.get("user_bot_token") or config.get("user_bot_token") == "YOUR_USER_BOT_TOKEN":
        errors.append("Токен пользовательского бота не настроен")

    if not config.get("admin_bot_token") or config.get("admin_bot_token") == "YOUR_ADMIN_BOT_TOKEN":
        errors.append("Токен админского бота не настроен")

    # Проверяем пароль
    if not config.get("password"):
        errors.append("Пароль для авторизации не настроен")

    # Проверяем ID администратора
    if not config.get("admin_id") or config.get("admin_id") == 123456789:
        errors.append("ID администратора не настроен")

    return errors


async def test_bot_tokens(config):
    """Тестирует валидность токенов ботов."""
    try:
        # Тестируем пользовательский бот
        user_bot = Bot(token=config["user_bot_token"])
        try:
            user_info = await user_bot.get_me()
            logger.info(f"✅ Пользовательский бот: @{user_info.username} ({user_info.first_name})")
        except Exception as e:
            logger.error(f"❌ Ошибка пользовательского бота: {e}")
            return False
        finally:
            await user_bot.session.close()

        # Тестируем админский бот
        admin_bot = Bot(token=config["admin_bot_token"])
        try:
            admin_info = await admin_bot.get_me()
            logger.info(f"✅ Админский бот: @{admin_info.username} ({admin_info.first_name})")
        except Exception as e:
            logger.error(f"❌ Ошибка админского бота: {e}")
            return False
        finally:
            await admin_bot.session.close()

        return True

    except Exception as e:
        logger.error(f"❌ Ошибка при тестировании токенов: {e}")
        return False


def print_startup_info():
    """Выводит информацию о запуске."""
    print("=" * 60)
    print("🤖 TELEGRAM BOT для отслеживания тендеров")
    print("=" * 60)
    print("📋 Функции:")
    print("  • Автоматическое отслеживание новых релевантных тендеров")
    print("  • Уведомления в авторизованные чаты")
    print("  • Поиск и фильтрация тендеров")
    print("  • Экспорт данных в Excel")
    print("  • Статистика и аналитика")
    print("  • Административная панель")
    print("=" * 60)


async def main():
    """Основная функция запуска."""
    try:
        print_startup_info()

        logger.info("🚀 Запуск системы Telegram-ботов для отслеживания тендеров")

        # 1. Проверяем подключение к базе данных
        logger.info("🔍 Проверка подключения к базе данных...")
        if not check_database_connection():
            logger.error("❌ Не удалось подключиться к базе данных")
            return

        # 2. Инициализируем локальную базу данных бота
        logger.info("🔧 Инициализация локальной базы данных бота...")
        init_database()

        # 3. Инициализируем таблицу промптов
        logger.info("🔧 Инициализация таблицы промптов...")
        if not init_prompts_table():
            logger.error("❌ Ошибка при инициализации таблицы промптов")
            return

        # 4. Загружаем и проверяем конфигурацию
        logger.info("📋 Загрузка конфигурации...")
        config = load_config()

        config_errors = validate_config(config)
        if config_errors:
            logger.error("❌ Ошибки в конфигурации:")
            for error in config_errors:
                logger.error(f"  • {error}")
            return

        # 5. Тестируем токены ботов
        logger.info("🔑 Проверка токенов ботов...")
        if not await test_bot_tokens(config):
            logger.error("❌ Ошибка при проверке токенов ботов")
            return

        # 6. Выводим информацию о настройках
        logger.info("⚙️ Текущие настройки:")
        logger.info(f"  • Пароль для авторизации: {config['password']}")
        logger.info(f"  • ID администратора: {config['admin_id']}")

        # 7. Создаем и запускаем задачи
        logger.info("🚀 Запуск ботов и планировщиков...")

        # Создаем бота для планировщика
        user_bot = Bot(token=config["user_bot_token"])

        # Создаем все задачи
        tasks = [
            asyncio.create_task(start_both_bots()),
            asyncio.create_task(start_prompt_check_scheduler(user_bot)),
            asyncio.create_task(scheduled_tender_check(user_bot)),  # Добавлено: проверка новых тендеров
            asyncio.create_task(daily_statistics_scheduler(user_bot))  # Добавлено: ежедневная статистика
        ]

        logger.info("✅ Запущены планировщики:")
        logger.info("  • Проверка новых тендеров (каждый час)")
        logger.info("  • Ежедневная статистика по ключевым словам (9:00)")
        logger.info("  • Проверка новых промптов")

        # Ждем завершения всех задач
        await asyncio.gather(*tasks)

    except KeyboardInterrupt:
        logger.info("⏹️ Получен сигнал остановки (Ctrl+C)")
    except Exception as e:
        logger.error(f"❌ Критическая ошибка при запуске: {e}")
        logger.error(traceback.format_exc())
    finally:
        logger.info("🔚 Завершение работы ботов")


async def run_user_bot_only():
    """Запуск только пользовательского бота."""
    try:
        logger.info("🚀 Запуск только пользовательского бота")

        if not check_database_connection():
            logger.error("❌ Не удалось подключиться к базе данных")
            return

        init_database()
        if not init_prompts_table():
            logger.error("❌ Ошибка при инициализации таблицы промптов")
            return

        config = load_config()
        config_errors = validate_config(config)
        if config_errors:
            logger.error("❌ Ошибки в конфигурации:")
            for error in config_errors:
                logger.error(f"  • {error}")
            return

        # Создаем бота для планировщика
        user_bot = Bot(token=config["user_bot_token"])

        # Создаем и запускаем задачи
        tasks = [
            asyncio.create_task(start_user_bot()),
            asyncio.create_task(start_prompt_check_scheduler(user_bot)),
            asyncio.create_task(scheduled_tender_check(user_bot)),  # Добавлено
            asyncio.create_task(daily_statistics_scheduler(user_bot))  # Добавлено
        ]

        logger.info("✅ Запущены планировщики:")
        logger.info("  • Проверка новых тендеров (каждый час)")
        logger.info("  • Ежедневная статистика по ключевым словам (9:00)")
        logger.info("  • Проверка новых промптов")

        await asyncio.gather(*tasks)

    except Exception as e:
        logger.error(f"❌ Ошибка при запуске пользовательского бота: {e}")


async def run_admin_bot_only():
    """Запуск только админского бота."""
    try:
        logger.info("🚀 Запуск только админского бота")

        init_database()
        if not init_prompts_table():
            logger.error("❌ Ошибка при инициализации таблицы промптов")
            return

        config = load_config()
        config_errors = validate_config(config)
        if config_errors:
            logger.error("❌ Ошибки в конфигурации:")
            for error in config_errors:
                logger.error(f"  • {error}")
            return

        await start_admin_bot()

    except Exception as e:
        logger.error(f"❌ Ошибка при запуске админского бота: {e}")


def init_prompts_table():
    """Инициализация таблицы промптов."""
    try:
        db_path = os.path.join(BASE_DIR, 'config', 'bot_database.db')

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS prompts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title_prompt TEXT NOT NULL,
                full_prompt TEXT NOT NULL,
                ai BOOLEAN DEFAULT 1,
                sent_to_telegram BOOLEAN DEFAULT 0,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Проверяем наличие столбца sent_to_telegram (для обратной совместимости)
        cursor.execute("PRAGMA table_info(prompts)")
        columns = [column[1] for column in cursor.fetchall()]
        if 'sent_to_telegram' not in columns:
            cursor.execute('ALTER TABLE prompts ADD COLUMN sent_to_telegram BOOLEAN DEFAULT 0')

        cursor.execute("SELECT COUNT(*) FROM prompts")
        count = cursor.fetchone()[0]

        if count == 0:
            default_title_prompt = "Ваш начальный title промпт"
            default_full_prompt = "Ваш начальный full промпт"

            cursor.execute('''
                INSERT INTO prompts (title_prompt, full_prompt, ai, sent_to_telegram) 
                VALUES (?, ?, 0, 1)
            ''', (default_title_prompt, default_full_prompt))

            logger.info("Добавлены начальные промпты в базу данных")

        conn.commit()
        conn.close()
        logger.info("✅ Таблица промптов успешно инициализирована")
        return True

    except Exception as e:
        logger.error(f"❌ Ошибка при инициализации таблицы промптов: {e}")
        return False


if __name__ == '__main__':
    import argparse

    # Парсер аргументов командной строки
    parser = argparse.ArgumentParser(description='Telegram боты для отслеживания тендеров')
    parser.add_argument('--mode', choices=['both', 'user', 'admin'], default='both',
                        help='Режим запуска: both (оба бота), user (только пользовательский), admin (только админский)')
    parser.add_argument('--debug', action='store_true', help='Включить отладочный режим')

    args = parser.parse_args()

    # Устанавливаем уровень логирования
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.info("🐛 Включен отладочный режим")

    # Запускаем в зависимости от режима
    try:
        if args.mode == 'both':
            asyncio.run(main())
        elif args.mode == 'user':
            asyncio.run(run_user_bot_only())
        elif args.mode == 'admin':
            asyncio.run(run_admin_bot_only())
    except KeyboardInterrupt:
        logger.info("⏹️ Программа остановлена пользователем")
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}")
