# prompt_improver.py
import os
import logging
import sqlite3
import sys
from datetime import datetime

import httpx
from openai import OpenAI
from dotenv import load_dotenv

# Настройка путей и БД
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'config', 'bot_database.db')

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join('logs', 'prompt_improver.log'), encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("PROMPT_IMPROVER")

# Загрузка переменных окружения
load_dotenv()

# Инициализация клиента DeepSeek
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")


def get_proxy_url_from_parent_dir(logger):
    """
    Находит файл proxy.txt в родительской директории, читает из него URL прокси.
    """
    try:
        script_dir = os.path.dirname(os.path.abspath(__file__))

        proxy_file_path = os.path.join( "proxy.txt")

        if not os.path.exists(proxy_file_path):
            logger.warning("Файл proxy.txt не найден. Попытка подключения без прокси.")
            return None

        with open(proxy_file_path, 'r') as f:
            proxy_url = f.read().strip()

        if not proxy_url:
            logger.warning("Файл proxy.txt пуст. Попытка подключения без прокси.")
            return None

        logger.info("✅ Успешно загружен URL прокси из файла.")
        return proxy_url

    except Exception as e:
        logger.error(f"❌ Ошибка при чтении файла proxy.txt: {e}")
        return None


# ... (ваш код)

# --- Блок инициализации клиента OpenAI ---

# Получаем URL прокси из файла
proxy_url = get_proxy_url_from_parent_dir(logger)

# Создаем httpx клиент с прокси, если URL был найден
http_client = None
if proxy_url:
    http_client = httpx.Client(proxy=proxy_url)
    logger.info("Клиент OpenAI будет использовать прокси.")
else:
    logger.info("Клиент OpenAI будет работать без прокси.")

# Инициализируем клиент OpenAI
client = OpenAI(
    api_key=OPENAI_API_KEY,
    http_client=http_client
)



def init_database():
    """Инициализация базы данных"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        # Создаем таблицу для промптов с новой структурой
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

        # НОВАЯ ТАБЛИЦА: Создаем таблицу для предложенных промптов
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS proposed_prompts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title_prompt TEXT NOT NULL,
                full_prompt TEXT NOT NULL,
                original_title_prompt TEXT NOT NULL,
                original_full_prompt TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'pending',
                notified BOOLEAN DEFAULT 0
            )
        ''')

        # Проверяем наличие столбца sent_to_telegram (для обратной совместимости)
        cursor.execute("PRAGMA table_info(prompts)")
        columns = [column[1] for column in cursor.fetchall()]
        if 'sent_to_telegram' not in columns:
            cursor.execute('ALTER TABLE prompts ADD COLUMN sent_to_telegram BOOLEAN DEFAULT 0')

        conn.commit()
        conn.close()
        logger.info("База данных успешно инициализирована")
    except Exception as e:
        logger.error(f"Ошибка при инициализации БД: {e}")


def load_current_prompts():
    """Загружает последние промпты из БД"""
    try:
        conn = sqlite3.connect(DB_PATH)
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
                'default': {
                    'title': result[0],
                    'full': result[1]
                }
            }
        return None
    except Exception as e:
        logger.error(f"Ошибка при загрузке промптов: {e}")
        return None


def save_proposed_prompts(original_prompts, improved_prompts):
    """Сохраняет предложенные промпты в БД (не активирует их)"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO proposed_prompts (
                title_prompt, full_prompt, 
                original_title_prompt, original_full_prompt,
                status, notified
            )
            VALUES (?, ?, ?, ?, 'pending', 0)
        ''', (
            improved_prompts['default']['title'],
            improved_prompts['default']['full'],
            original_prompts['default']['title'],
            original_prompts['default']['full']
        ))

        prompt_id = cursor.lastrowid
        conn.commit()
        conn.close()

        logger.info(f"Предложенные промпты сохранены в БД с ID: {prompt_id}")
        return prompt_id
    except Exception as e:
        logger.error(f"Ошибка при сохранении предложенных промптов: {e}")
        return None


def ask_for_improvement(prompt_type, current_prompt):
    """Запрашивает у DeepSeek улучшения для промпта"""
    improvement_prompt = f"""Проанализируйте следующий промпт для анализа тендеров и предложите его улучшенную версию.

ТЕКУЩИЙ ПРОМПТ:
{current_prompt}

ЗАДАЧИ:
1. Проанализируйте сильные и слабые стороны текущего промпта
2. Предложите улучшения, сохраняя основную цель - поиск тендеров, связанных с электрообогревом
3. Напишите новую версию промпта, которая:
   - Сохраняет ключевую структуру и цель
   - Улучшает точность определения релевантности
   - Добавляет полезные уточнения и критерии
   - Оптимизирует формулировки

ВАЖНО: Верните ТОЛЬКО текст улучшенного промпта, без пояснений и анализа."""

    try:
        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "user", "content": improvement_prompt}
            ],
            temperature=0.7,
            max_tokens=2000
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Ошибка при запросе улучшений: {e}")
        return None


def validate_improved_prompt(original_prompt, improved_prompt):
    """Просит DeepSeek оценить улучшенный промпт"""
    validation_prompt = f"""Сравните оригинальный и улучшенный промпты для анализа тендеров и оцените, сохраняется ли основная суть и эффективность.

ОРИГИНАЛЬНЫЙ ПРОМПТ:
{original_prompt}

УЛУЧШЕННЫЙ ПРОМПТ:
{improved_prompt}

Верните ТОЛЬКО "APPROVED" если улучшенная версия сохраняет основную суть и действительно лучше, или "REJECTED" если улучшения не подходят."""

    try:
        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "user", "content": validation_prompt}
            ],
            temperature=0.3,
            max_tokens=100
        )
        result = response.choices[0].message.content.strip()
        return result == "APPROVED"
    except Exception as e:
        logger.error(f"Ошибка при валидации промпта: {e}")
        return False


def improve_prompts():
    """Основная функция улучшения промптов"""
    logger.info("=== Начало процесса улучшения промптов ===")

    # Инициализируем БД при необходимости
    init_database()

    # Загружаем текущие промпты
    current_prompts = load_current_prompts()
    if not current_prompts:
        logger.error("Не удалось загрузить текущие промпты")
        return False

    improved_prompts = current_prompts.copy()
    changes_made = False

    # Временный словарь для хранения улучшенных промптов
    new_prompts = {
        'title': None,
        'full': None
    }

    # Улучшаем каждый тип промпта
    for prompt_type in ['title', 'full']:
        logger.info(f"\nУлучшение промпта типа: {prompt_type}")

        # Запрашиваем улучшения
        improvement_result = ask_for_improvement(prompt_type, current_prompts['default'][prompt_type])
        if not improvement_result:
            logger.warning(f"Не удалось получить улучшения для {prompt_type}")
            new_prompts[prompt_type] = current_prompts['default'][prompt_type]
            continue

        logger.info("Получены предложения по улучшению")

        # Валидируем улучшения
        if validate_improved_prompt(current_prompts['default'][prompt_type], improvement_result):
            logger.info(f"Улучшенный промпт для {prompt_type} одобрен")
            new_prompts[prompt_type] = improvement_result
            changes_made = True
        else:
            logger.info(f"Улучшенный промпт для {prompt_type} отклонен")
            new_prompts[prompt_type] = current_prompts['default'][prompt_type]

    # ИЗМЕНЕНО: Сохраняем как предложенные промпты, а не активные
    if changes_made:
        improved_prompts['default'] = {
            'title': new_prompts['title'],
            'full': new_prompts['full']
        }

        prompt_id = save_proposed_prompts(current_prompts, improved_prompts)
        if prompt_id:
            logger.info(f"Предложенные промпты сохранены с ID: {prompt_id}. Ожидается подтверждение.")
        else:
            logger.error("Не удалось сохранить предложенные промпты")
            return False
    else:
        logger.info("Улучшения не потребовались или не были одобрены")

    logger.info("=== Процесс улучшения промптов завершен ===")
    return changes_made  # Возвращаем True только если были изменения


if __name__ == "__main__":
    improve_prompts()
