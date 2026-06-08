# krus.py
# Главный файл с планировщиком задач

import os
import logging
import subprocess
import threading
import schedule
import time
import pandas as pd
from datetime import datetime, timedelta
import traceback
import json
import sqlite3
import argparse
import sys
from typing import List, Dict, Optional
from db_manager import (
    create_table_if_not_exists,
    get_daily_tenders,
    get_daily_relevant_tenders
)
from prompt_improver import improve_prompts

# Путь к файлу промптов относительно корневой директории
DB_PATH = os.path.join(os.path.dirname(__file__), 'config', 'bot_database.db')
CONFIG_PATH = os.path.join(os.path.dirname(__file__), 'config', 'sources_config.json')

# Инициализация глобальных переменных
PROMPT_TEMPLATES = None

# Устанавливаем переменные окружения для кодировки
env = os.environ.copy()
os.environ['PYTHONIOENCODING'] = 'utf-8'
os.environ['PYTHONUTF8'] = '1'

# Определение путей к директориям
B2B_PATH = 'b2b'
ROSTENDER_PATH = 'rostender'
TENDERPRO_PATH = 'tenderpro'

# Конфигурация источников
DEFAULT_SOURCE_CONFIGS = {
    ROSTENDER_PATH: {
        'name': 'RosTender',
        'enabled': True,
        'parser': 'rostender_parse.py',
        'content_manager': 'content_manager.py',
        'analyzer': 'ai_analyzer_rostender.py',
        'prompts': 'default',
        'priority': 1
    },
    B2B_PATH: {
        'name': 'B2B-Energo',
        'enabled': True,
        'parser': 'b2b_parse.py',
        'content_manager': None,
        'analyzer': 'ai_analyzer.py',
        'prompts': 'default',
        'priority': 2
    },
    TENDERPRO_PATH: {
        'name': 'TenderPro',
        'enabled': True,
        'parser': 'tenderpro_parser.py',
        'content_manager': None,
        'analyzer': 'ai_analyzer.py',
        'prompts': 'default',
        'priority': 3
    },
}

# Глобальная переменная для текущей конфигурации
CURRENT_SOURCE_CONFIGS = {}

def log_stream(stream, logger_func):
    """Читает строки из потока и логирует их."""
    try:
        # Используем итератор, чтобы читать строки по мере их появления
        for line in iter(stream.readline, ''):
            # Убираем лишние пробелы и символы новой строки
            cleaned_line = line.strip()
            if cleaned_line:  # Логируем только непустые строки
                logger_func(cleaned_line)
    except Exception as e:
        # Логируем ошибку, если что-то пошло не так при чтении потока
        logging.error(f"Ошибка при чтении потока вывода: {e}")
    finally:
        stream.close()
def load_source_config() -> Dict:
    """Загружает конфигурацию источников из файла или создает по умолчанию."""
    global CURRENT_SOURCE_CONFIGS

    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                config = json.load(f)
            logger.info(f"Конфигурация загружена из {CONFIG_PATH}")
            CURRENT_SOURCE_CONFIGS = config
            return config
        else:
            # Создаем конфигурацию по умолчанию
            logger.info("Конфигурационный файл не найден, создаем по умолчанию")
            save_source_config(DEFAULT_SOURCE_CONFIGS)
            CURRENT_SOURCE_CONFIGS = DEFAULT_SOURCE_CONFIGS.copy()
            return DEFAULT_SOURCE_CONFIGS
    except Exception as e:
        logger.error(f"Ошибка при загрузке конфигурации: {e}")
        logger.info("Используем конфигурацию по умолчанию")
        CURRENT_SOURCE_CONFIGS = DEFAULT_SOURCE_CONFIGS.copy()
        return DEFAULT_SOURCE_CONFIGS


def save_source_config(config: Dict):
    """Сохраняет конфигурацию источников в файл."""
    try:
        os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
        with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=4)
        logger.info(f"Конфигурация сохранена в {CONFIG_PATH}")
    except Exception as e:
        logger.error(f"Ошибка при сохранении конфигурации: {e}")


def get_enabled_sources() -> Dict:
    """Возвращает только включенные источники."""
    return {path: config for path, config in CURRENT_SOURCE_CONFIGS.items()
            if config.get('enabled', True)}


def get_sources_by_priority() -> List[tuple]:
    """Возвращает источники, отсортированные по приоритету."""
    enabled_sources = get_enabled_sources()
    return sorted(enabled_sources.items(), key=lambda x: x[1].get('priority', 999))


def enable_source(source_path: str):
    """Включает источник."""
    if source_path in CURRENT_SOURCE_CONFIGS:
        CURRENT_SOURCE_CONFIGS[source_path]['enabled'] = True
        save_source_config(CURRENT_SOURCE_CONFIGS)
        logger.info(f"Источник {CURRENT_SOURCE_CONFIGS[source_path]['name']} включен")
    else:
        logger.error(f"Источник {source_path} не найден в конфигурации")


def disable_source(source_path: str):
    """Отключает источник."""
    if source_path in CURRENT_SOURCE_CONFIGS:
        CURRENT_SOURCE_CONFIGS[source_path]['enabled'] = False
        save_source_config(CURRENT_SOURCE_CONFIGS)
        logger.info(f"Источник {CURRENT_SOURCE_CONFIGS[source_path]['name']} отключен")
    else:
        logger.error(f"Источник {source_path} не найден в конфигурации")


def list_sources():
    """Выводит список всех источников с их статусом."""
    logger.info("=== Список источников ===")
    for path, config in CURRENT_SOURCE_CONFIGS.items():
        status = "✅ Включен" if config.get('enabled', True) else "❌ Отключен"
        priority = config.get('priority', 'N/A')
        logger.info(f"{config['name']} ({path}): {status}, Приоритет: {priority}")


def filter_sources_by_names(source_names: List[str]) -> Dict:
    """Фильтрует источники по именам или путям."""
    if not source_names:
        return get_enabled_sources()

    filtered = {}
    for source_name in source_names:
        # Ищем по пути
        if source_name in CURRENT_SOURCE_CONFIGS:
            if CURRENT_SOURCE_CONFIGS[source_name].get('enabled', True):
                filtered[source_name] = CURRENT_SOURCE_CONFIGS[source_name]
            else:
                logger.warning(f"Источник {source_name} отключен в конфигурации")
        else:
            # Ищем по имени
            found = False
            for path, config in CURRENT_SOURCE_CONFIGS.items():
                if config['name'].lower() == source_name.lower():
                    if config.get('enabled', True):
                        filtered[path] = config
                        found = True
                        break
                    else:
                        logger.warning(f"Источник {config['name']} отключен в конфигурации")
                        found = True
                        break
            if not found:
                logger.error(f"Источник {source_name} не найден")

    return filtered
def setup_directories():
    """Создает необходимые директории."""
    os.makedirs('logs', exist_ok=True)
    for path in CURRENT_SOURCE_CONFIGS.keys():
        os.makedirs(os.path.join(path, 'logs'), exist_ok=True)
    os.makedirs('daily_reports', exist_ok=True)
    os.makedirs('daily_relevant_reports', exist_ok=True)
    os.makedirs('config', exist_ok=True)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join('logs', 'krus_scheduler.log'), encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("KRUS_SCHEDULER")

def load_prompts():
    """Загружает последние промпты из БД."""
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
        logger.error("Промпты не найдены в БД")
        return None
    except Exception as e:
        logger.error(f"Ошибка при загрузке промптов из БД: {e}")
        return None

def reload_prompts():
    """Перезагружает промпты из БД."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute('''
            SELECT title_prompt, full_prompt, timestamp 
            FROM prompts 
            ORDER BY timestamp DESC 
            LIMIT 1
        ''')

        result = cursor.fetchone()
        conn.close()

        if not result:
            logger.error("Промпты не найдены в БД")
            return None

        new_prompts = {
            'default': {
                'title': result[0],
                'full': result[1]
            }
        }

        logger.info("=== Перезагрузка промптов ===")
        logger.info(f"Время последнего обновления: {result[2]}")

        logger.info("\nНовый промпт для заголовка (первые 100 символов):")
        logger.info(f"{new_prompts['default']['title'][:100]}...")
        logger.info("\nНовый промпт для полных данных (первые 100 символов):")
        logger.info(f"{new_prompts['default']['full'][:100]}...")

        return new_prompts
    except Exception as e:
        logger.error(f"❌ Ошибка при перезагрузке промптов из БД: {e}")
        return None

def run_subprocess_script(script_path, script_logger, step_name):
    """Запускает скрипт через subprocess и логирует его вывод в реальном времени."""
    script_logger.info(f"Запуск шага '{step_name}': {script_path}")
    try:
        # Используем Popen для асинхронного запуска и перенаправления вывода
        process = subprocess.Popen(
            [sys.executable, '-u', script_path],  # Флаг -u отключает буферизацию вывода
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding='utf-8',
            env=env,
            errors='replace',
            bufsize=1  # Построчная буферизация
        )

        # Создаем отдельные потоки для чтения stdout и stderr
        # Это позволяет не блокировать основной скрипт и выводить логи в реальном времени
        stdout_thread = threading.Thread(target=log_stream, args=(process.stdout, script_logger.info))
        stderr_thread = threading.Thread(target=log_stream, args=(process.stderr, script_logger.error))

        # Запускаем потоки
        stdout_thread.start()
        stderr_thread.start()

        # Ждем завершения дочернего процесса
        process.wait()

        # Ждем завершения потоков, которые читали вывод
        stdout_thread.join()
        stderr_thread.join()

        # Проверяем код возврата после завершения процесса
        if process.returncode != 0:
            raise subprocess.CalledProcessError(process.returncode, process.args)

        script_logger.info(f"Шаг '{step_name}' ({script_path}) успешно выполнен.")

    except FileNotFoundError:
        script_logger.error(f"Ошибка: Скрипт '{script_path}' не найден. Шаг '{step_name}' пропущен.")
        raise
    except subprocess.CalledProcessError as e:
        script_logger.error(f"Ошибка при выполнении шага '{step_name}' ({script_path}): Процесс завершился с кодом {e.returncode}")
        # Вывод уже был залогирован в реальном времени, так что здесь дополнительно ничего не нужно
        raise
    except Exception as e:
        script_logger.error(f"Неожиданная ошибка при запуске шага '{step_name}' ({script_path}): {e}")
        script_logger.error(traceback.format_exc())
        raise


def process_source(source_path, config):
    """Обрабатывает один источник: запускает парсер, content_manager (если есть), анализатор последовательно."""
    global PROMPT_TEMPLATES
    source_name = config.get('name', os.path.basename(source_path).upper())
    source_logger = logging.getLogger(f"{source_name}_PROCESS")
    source_logger.info(f"Текущая рабочая директория: {os.getcwd()}")

    source_logger.info(f"=== Начинаем обработку источника: {source_name} ===")

    try:
        # Проверяем промпты
        if PROMPT_TEMPLATES is None:
            PROMPT_TEMPLATES = load_prompts()
            if PROMPT_TEMPLATES is None:
                raise Exception("Не удалось загрузить промпты")
            source_logger.info("Загружены начальные промпты")
        else:
            source_logger.info("Используются текущие промпты")

        # Устанавливаем промпты в переменные окружения
        try:
            prompt_key = config.get('prompts')
            if prompt_key and prompt_key in PROMPT_TEMPLATES:
                os.environ['TITLE_PROMPT'] = PROMPT_TEMPLATES[prompt_key]['title']
                os.environ['FULL_PROMPT'] = PROMPT_TEMPLATES[prompt_key]['full']
                source_logger.info(f"Промпты успешно установлены для {source_name}")
            else:
                source_logger.warning(f"Промпты не найдены для ключа: {prompt_key}")
        except Exception as e:
            source_logger.error(f"Ошибка при установке промптов: {e}")
            raise

        # Запуск компонентов
        for component, script_name in [
            ("Парсер", config.get('parser')),
            ("Content Manager", config.get('content_manager')),
            ("ИИ Анализатор", config.get('analyzer'))
        ]:
            if script_name and (component != "Content Manager" or source_path != B2B_PATH):
                script_path = os.path.join(source_path, script_name)
                if os.path.exists(script_path):
                    run_subprocess_script(script_path, source_logger, component)
                else:
                    source_logger.warning(f"{component} '{script_path}' не найден. Шаг пропущен.")

    except Exception as e:
        source_logger.error(f"Ошибка при обработке источника {source_name}: {e}")
        source_logger.error(traceback.format_exc())
    finally:
        source_logger.info(f"=== Обработка источника: {source_name} завершена ===")


def hourly_processing_job(source_filter: List[str] = None):
    """Задача для ежечасной обработки источников."""
    global PROMPT_TEMPLATES

    # Определяем какие источники обрабатывать
    if source_filter:
        sources_to_process = filter_sources_by_names(source_filter)
        logger.info(
            f"=== Начинаем обработку указанных источников: {', '.join([config['name'] for config in sources_to_process.values()])} ===")
    else:
        sources_to_process = get_enabled_sources()
        logger.info("=== Начинаем ежечасную обработку всех включенных источников ===")

    if not sources_to_process:
        logger.warning("Нет доступных источников для обработки")
        return

    # Перезагружаем промпты перед обработкой
    new_prompts = reload_prompts()
    if new_prompts:
        PROMPT_TEMPLATES = new_prompts
        logger.info("✅ Промпты успешно обновлены")
    else:
        logger.warning("⚠️ Используются предыдущие промпты")

    # Получаем источники с учетом приоритета
    prioritized_sources = sorted(sources_to_process.items(), key=lambda x: x[1].get('priority', 999))

    # Параллельная обработка
    threads = []
    for source_path, config in prioritized_sources:
        thread = threading.Thread(target=process_source, args=(source_path, config))
        threads.append(thread)
        thread.start()

    for thread in threads:
        thread.join()

    logger.info("=== Обработка источников завершена ===")

    # Улучшение промптов только если обработаны все источники
    if not source_filter:
        try:
            logger.info("Запуск процесса улучшения промптов...")
            if improve_prompts():
                PROMPT_TEMPLATES = load_prompts()
                logger.info("Промпты обновлены после улучшения")
        except Exception as e:
            logger.error(f"Ошибка при улучшении промптов: {e}")


def sequential_processing_job(source_filter: List[str] = None):
    """Задача для последовательной обработки источников."""
    global PROMPT_TEMPLATES

    # Определяем какие источники обрабатывать
    if source_filter:
        sources_to_process = filter_sources_by_names(source_filter)
        logger.info(f"=== Начинаем последовательную обработку указанных источников ===")
    else:
        sources_to_process = get_enabled_sources()
        logger.info("=== Начинаем последовательную обработку всех включенных источников ===")

    if not sources_to_process:
        logger.warning("Нет доступных источников для обработки")
        return

    # Перезагружаем промпты перед обработкой
    new_prompts = reload_prompts()
    if new_prompts:
        PROMPT_TEMPLATES = new_prompts
        logger.info("✅ Промпты успешно обновлены")
    else:
        logger.warning("⚠️ Используются предыдущие промпты")

    # Получаем источники с учетом приоритета
    prioritized_sources = sorted(sources_to_process.items(), key=lambda x: x[1].get('priority', 999))

    # Последовательная обработка
    for source_path, config in prioritized_sources:
        logger.info(f"Обрабатываем источник: {config['name']}")
        process_source(source_path, config)

    logger.info("=== Последовательная обработка источников завершена ===")

    # Улучшение промптов только если обработаны все источники
    if not source_filter:
        try:
            logger.info("Запуск процесса улучшения промптов...")
            if improve_prompts():
                PROMPT_TEMPLATES = load_prompts()
                logger.info("Промпты обновлены после улучшения")
        except Exception as e:
            logger.error(f"Ошибка при улучшении промптов: {e}")


def create_daily_report(date: datetime = None):
    """Создает ежедневный отчет по всем тендерам."""
    if date is None:
        date = datetime.now()

    try:
        daily_tenders = get_daily_tenders(date)
        if daily_tenders.empty:
            logger.warning(f"Нет данных для создания отчета за {date.strftime('%Y-%m-%d')}")
            return None

        date_str = date.strftime('%Y_%m_%d')
        filename = f"daily_report_{date_str}.xlsx"
        filepath = os.path.join('daily_reports', filename)

        daily_tenders.to_excel(filepath, index=False)
        logger.info(f"Создан ежедневный отчет: {filepath} ({len(daily_tenders)} тендеров)")
        return filepath

    except Exception as e:
        logger.error(f"Ошибка при создании ежедневного отчета: {e}")
        logger.error(traceback.format_exc())
        return None


def create_daily_relevant_report(date: datetime = None):
    """Создает ежедневный отчет по релевантным тендерам."""
    if date is None:
        date = datetime.now()

    try:
        relevant_tenders = get_daily_relevant_tenders(date)
        if relevant_tenders.empty:
            logger.warning(f"Нет релевантных данных для создания отчета за {date.strftime('%Y-%m-%d')}")
            return None

        date_str = date.strftime('%Y_%m_%d')
        filename = f"daily_relevant_report_{date_str}.xlsx"
        filepath = os.path.join('daily_relevant_reports', filename)

        relevant_tenders.to_excel(filepath, index=False)
        logger.info(f"Создан отчет по релевантным тендерам: {filepath} ({len(relevant_tenders)} тендеров)")
        return filepath

    except Exception as e:
        logger.error(f"Ошибка при создании отчета по релевантным тендерам: {e}")
        logger.error(traceback.format_exc())
        return None


def daily_report_job():
    """Задача для создания ежедневных отчетов."""
    logger.info("=== Создаем ежедневные отчеты ===")
    try:
        yesterday = datetime.now() - timedelta(days=1)
        create_daily_report(yesterday)
        create_daily_relevant_report(yesterday)
        logger.info("=== Ежедневные отчеты созданы успешно ===")
    except Exception as e:
        logger.error(f"Ошибка при создании ежедневных отчетов: {e}")
        logger.error(traceback.format_exc())


def load_schedule_interval():
    try:
        if os.path.exists("config/schedule.json"):
            with open("config/schedule.json") as f:
                return json.load(f).get("interval_hours", 1)
    except:
        pass
    return 1

def setup_scheduler(interval_hours):
    """Настраивает расписание задач."""
    schedule.clear()
    logger.info("Настройка планировщика задач...")
    schedule.every(interval_hours).hours.do(hourly_processing_job)
    schedule.every().day.at("09:00").do(daily_report_job)
    logger.info(f"Планировщик настроен: каждые {interval_hours} ч.")

def run_scheduler():
    """Запускает планировщик."""
    logger.info("Запуск планировщика...")

    # Инициализация
    load_source_config()
    setup_directories()

    # Проверяем наличие промптов в БД
    initial_prompts = load_prompts()
    if not initial_prompts:
        logger.error("Промпты не найдены в БД. Убедитесь, что БД инициализирована и содержит промпты.")
        return

    create_table_if_not_exists()
    
    current_interval = load_schedule_interval()
    setup_scheduler(current_interval)

    logger.info("Запускаем первоначальную обработку источников...")
    hourly_processing_job()

    try:
        while True:
            new_interval = load_schedule_interval()
            if new_interval != current_interval:
                logger.info(f"Расписание изменено: было {current_interval}ч, стало {new_interval}ч.")
                current_interval = new_interval
                setup_scheduler(current_interval)
            
            schedule.run_pending()
            time.sleep(60)
    except KeyboardInterrupt:
        logger.info("Планировщик остановлен пользователем.")
    except Exception as e:
        logger.error(f"Ошибка в планировщике: {e}")
        logger.error(traceback.format_exc())


def manual_run(sources: List[str] = None, sequential: bool = False):
    """Ручной запуск обработки и создания отчетов."""
    logger.info("=== Ручной запуск ===")

    # Инициализация
    load_source_config()
    setup_directories()

    # Проверяем наличие промптов в БД
    initial_prompts = load_prompts()
    if not initial_prompts:
        logger.error("Промпты не найдены в БД. Убедитесь, что БД инициализирована и содержит промпты.")
        return

    create_table_if_not_exists()

    if sequential:
        sequential_processing_job(sources)
    else:
        hourly_processing_job(sources)

    today = datetime.now()
    create_daily_report(today)
    create_daily_relevant_report(today)

    logger.info("=== Ручной запуск завершен ===")


def run_single_source(source_name: str, loop_interval: int = 3600):
    """Запускает обработку одного источника в цикле."""
    logger.info(f"=== Запуск обработки источника в цикле: {source_name} ===")

    # Инициализация
    load_source_config()
    setup_directories()

    # Проверяем наличие промптов в БД
    initial_prompts = load_prompts()
    if not initial_prompts:
        logger.error("Промпты не найдены в БД. Убедитесь, что БД инициализирована и содержит промпты.")
        return

    create_table_if_not_exists()

    # Получаем конфигурацию источника
    sources_to_process = filter_sources_by_names([source_name])
    if not sources_to_process:
        logger.error(f"Источник {source_name} не найден или отключен")
        return

    source_path, config = list(sources_to_process.items())[0]
    logger.info(f"Источник {config['name']} будет обрабатываться каждые {loop_interval} секунд")
    logger.info("После каждой обработки будет запускаться улучшение промптов")
    logger.info("Для остановки нажмите Ctrl+C")

    try:
        while True:
            logger.info(f"=== Начинаем обработку источника: {config['name']} ===")

            # Перезагружаем промпты перед каждой обработкой
            global PROMPT_TEMPLATES
            new_prompts = reload_prompts()
            if new_prompts:
                PROMPT_TEMPLATES = new_prompts
                logger.info("✅ Промпты успешно обновлены")
            else:
                if PROMPT_TEMPLATES is None:
                    PROMPT_TEMPLATES = load_prompts()
                logger.warning("⚠️ Используются предыдущие промпты")

            # Обрабатываем источник
            process_source(source_path, config)
            logger.info(f"=== Обработка источника {config['name']} завершена ===")

            # ДОБАВЛЕНО: Запуск улучшения промптов после обработки источника
            try:
                logger.info("Запуск процесса улучшения промптов...")
                if improve_prompts():
                    # Перезагружаем промпты после улучшения
                    PROMPT_TEMPLATES = load_prompts()
                    logger.info("✅ Промпты обновлены после улучшения")
                else:
                    logger.info("Улучшение промптов не потребовалось")
            except Exception as e:
                logger.error(f"Ошибка при улучшении промптов: {e}")
                logger.error(traceback.format_exc())

            logger.info(f"Ожидание {loop_interval} секунд до следующей обработки...")
            time.sleep(loop_interval)

    except KeyboardInterrupt:
        logger.info(f"Обработка источника {source_name} остановлена пользователем")
    except Exception as e:
        logger.error(f"Ошибка в цикле обработки источника {source_name}: {e}")
        logger.error(traceback.format_exc())



def manage_sources_interactive():
    """Интерактивное управление источниками."""
    global CURRENT_SOURCE_CONFIGS  # Добавляем global в начало

    load_source_config()

    while True:
        print("\n=== Управление источниками ===")
        print("1. Показать список источников")
        print("2. Включить источник")
        print("3. Отключить источник")
        print("4. Изменить приоритет источника")
        print("5. Сбросить конфигурацию к умолчанию")
        print("0. Выход")

        choice = input("\nВыберите действие: ").strip()

        if choice == "0":
            break
        elif choice == "1":
            list_sources()
        elif choice == "2":
            source = input("Введите путь или имя источника для включения: ").strip()
            enable_source(source)
        elif choice == "3":
            source = input("Введите путь или имя источника для отключения: ").strip()
            disable_source(source)
        elif choice == "4":
            source = input("Введите путь источника: ").strip()
            if source in CURRENT_SOURCE_CONFIGS:
                try:
                    priority = int(input("Введите новый приоритет (число): ").strip())
                    CURRENT_SOURCE_CONFIGS[source]['priority'] = priority
                    save_source_config(CURRENT_SOURCE_CONFIGS)
                    logger.info(f"Приоритет источника {source} изменен на {priority}")
                except ValueError:
                    logger.error("Неверный формат приоритета")
            else:
                logger.error("Источник не найден")
        elif choice == "5":
            confirm = input("Вы уверены, что хотите сбросить конфигурацию? (y/N): ").strip().lower()
            if confirm == 'y':
                CURRENT_SOURCE_CONFIGS = DEFAULT_SOURCE_CONFIGS.copy()
                save_source_config(CURRENT_SOURCE_CONFIGS)
                logger.info("Конфигурация сброшена к умолчанию")
        else:
            print("Неверный выбор")


def create_argument_parser():
    """Создает парсер аргументов командной строки."""
    parser = argparse.ArgumentParser(
        description="KRUS - Система автоматизированного парсинга и анализа тендеров",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  python krus.py                                    # Запуск планировщика
  python krus.py --manual                          # Ручной запуск всех источников
  python krus.py --manual --sources bidzaar b2b   # Ручной запуск указанных источников
  python krus.py --single rostender              # Запуск одного источника
  python krus.py --list                           # Показать список источников
  python krus.py --enable bidzaar                 # Включить источник
  python krus.py --disable bicotender             # Отключить источник
  python krus.py --manage                         # Интерактивное управление
  python krus.py --sequential                     # Последовательная обработка
        """
    )

    parser.add_argument('--manual', action='store_true',
                        help='Ручной запуск обработки (без планировщика)')

    parser.add_argument('--sources', nargs='+', metavar='SOURCE',
                        help='Список источников для обработки (пути или имена)')

    parser.add_argument('--single', metavar='SOURCE',
                        help='Запустить обработку одного источника')

    parser.add_argument('--list', action='store_true',
                        help='Показать список всех источников и их статус')

    parser.add_argument('--enable', metavar='SOURCE',
                        help='Включить указанный источник')

    parser.add_argument('--disable', metavar='SOURCE',
                        help='Отключить указанный источник')

    parser.add_argument('--manage', action='store_true',
                        help='Интерактивное управление источниками')

    parser.add_argument('--sequential', action='store_true',
                        help='Последовательная обработка источников (не параллельная)')

    parser.add_argument('--report-only', action='store_true',
                        help='Создать только отчеты без обработки источников')

    parser.add_argument('--reset-config', action='store_true',
                        help='Сбросить конфигурацию источников к умолчанию')

    return parser


def main():
    """Главная функция."""
    global CURRENT_SOURCE_CONFIGS  # Перемещаем global в начало функции

    parser = create_argument_parser()
    args = parser.parse_args()

    # Инициализация
    load_source_config()
    setup_directories()

    try:
        if args.reset_config:
            CURRENT_SOURCE_CONFIGS = DEFAULT_SOURCE_CONFIGS.copy()
            save_source_config(CURRENT_SOURCE_CONFIGS)
            logger.info("Конфигурация сброшена к умолчанию")
            return

        if args.list:
            list_sources()
            return

        if args.enable:
            enable_source(args.enable)
            return

        if args.disable:
            disable_source(args.disable)
            return

        if args.manage:
            manage_sources_interactive()
            return

        if args.single:
            run_single_source(args.single)
            return

        if args.report_only:
            logger.info("=== Создание отчетов ===")
            create_table_if_not_exists()
            today = datetime.now()
            create_daily_report(today)
            create_daily_relevant_report(today)
            logger.info("=== Отчеты созданы ===")
            return

        if args.manual:
            manual_run(args.sources, args.sequential)
            return

        # Запуск планировщика по умолчанию
        run_scheduler()

    except KeyboardInterrupt:
        logger.info("Программа остановлена пользователем")
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}")
        logger.error(traceback.format_exc())
        sys.exit(1)


if __name__ == "__main__":
    main()
