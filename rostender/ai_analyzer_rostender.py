import json
import os

import httpx
import pandas as pd
from datetime import datetime
import glob
import time
import logging
import sys
import traceback
import re
import shutil
import subprocess
import tempfile
from openai import OpenAI
from dotenv import load_dotenv
import docx2txt  # Для чтения .docx файлов
import PyPDF2  # Для чтения .pdf файлов

# Добавляем путь к корневой директории для импорта db_manager
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db_manager import update_tender_relevance_with_comment

# Определение директории, в которой находится сам скрипт
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Загрузка переменных из .env файла
load_dotenv(os.path.join(SCRIPT_DIR, '.env'))


# Настройка логирования
# В самом начале файла

def setup_logging():
    log_dir = os.path.join(SCRIPT_DIR, "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_filename = os.path.join(log_dir, f"rostender_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")

    logger = logging.getLogger('rostender_analyzer')

    # === ИЗМЕНЕНИЕ: Проверяем, есть ли уже обработчики ===
    if logger.hasHandlers():
        logger.handlers.clear()  # Очищаем старые, если они есть

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

    file_handler = logging.FileHandler(log_filename, encoding='utf-8')
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger

logger = setup_logging()
# Конфигурация из .env файла
SOURCE_NAME = os.getenv("SOURCE_NAME", "RosTender")

def load_ai_config():
    try:
        import json
        config_path = os.path.join(SCRIPT_DIR, '..', 'config', 'parsers_env.json')
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f).get('rostender', {})
    except: pass
    return {}

AI_CONFIG = load_ai_config()
DEEPSEEK_API_URL = AI_CONFIG.get("DEEPSEEK_API_URL", "https://api.deepseek.com")
DEEPSEEK_API_KEY = AI_CONFIG.get("DEEPSEEK_API_KEY", "")
AI_MODEL = AI_CONFIG.get("AI_MODEL", "deepseek-chat")


RELEVANT_TENDERS_DIR = os.path.join(SCRIPT_DIR, os.getenv("RELEVANT_TENDERS_DIR", "relevant_tenders"))
PARSED_TENDERS_DIR = os.path.join(SCRIPT_DIR, os.getenv("PARSED_TENDERS_DIR", "parsed_tenders"))
DOWNLOADED_FILES_DIR = os.path.join(SCRIPT_DIR, os.getenv("DOWNLOADED_FILES_DIR", "downloaded_files"))


def extract_ai_comment(response: str) -> str:
    """Извлекает комментарий ИИ из ответа, убирая первое слово (ДА/НЕТ/ЗАПРОС)"""
    if not response:
        return ""

    try:
        # Разделяем ответ на части
        parts = response.strip().split(maxsplit=1)
        if len(parts) > 1:
            # Возвращаем все после первого слова
            return parts[1].strip()
        else:
            # Если только одно слово, возвращаем пустую строку
            return ""
    except Exception as e:
        try:
            logger.error(f"Ошибка при извлечении комментария ИИ: {e}")
        except: pass
        return response  # Возвращаем весь ответ в случае ошибки



DEFAULT_TITLE_PROMPT = """Вы - эксперт по анализу тендеров в области электрообогрева и электрического отопления.

Ваша задача: определить, связан ли данный тендер с электрообогревом, электрическим отоплением или сопутствующими системами.

КЛЮЧЕВЫЕ ТЕРМИНЫ для поиска:
- Электрообогрев, электрический обогрев
- Электрическое отопление, электроотопление
- Нагревательные кабели, греющие кабели
- Электрические теплые полы
- Электрические конвекторы, радиаторы
- Инфракрасные обогреватели
- Тепловые завесы электрические
- Электрические котлы отопления
- Терморегуляторы для электрообогрева
- Системы антиобледенения
- Обогрев трубопроводов
- Электрические нагревательные элементы

НАЗВАНИЕ ТЕНДЕРА: {title}

ИНСТРУКЦИИ:
1. Внимательно проанализируйте название тендера
2. Ищите прямые упоминания электрообогрева или связанных терминов
3. Учитывайте контекст - если упоминается "электро" + "отопление/обогрев/тепло"
4. НЕ считайте релевантными: общие электромонтажные работы, освещение, силовое электрооборудование

ОТВЕТЬТЕ СТРОГО в одном из форматов:
- "ДА" - если тендер точно связан с электрообогревом
- "НЕТ" - если тендер точно НЕ связан с электрообогревом  
- "ЗАПРОС" - если нужна дополнительная информация для точного определения

После ответа ОБЯЗАТЕЛЬНО объясните причину решения, указав:
- Какие ключевые слова найдены или отсутствуют
- Почему тендер релевантен или нет
- Какие сомнения возникли (для ЗАПРОС)"""

DEFAULT_FULL_PROMPT = """Вы - эксперт по анализу тендеров в области электрообогрева и электрического отопления.

Проанализируйте ПОЛНЫЕ данные тендера и определите его релевантность для компании, специализирующейся на электрообогреве.

КЛЮЧЕВЫЕ КРИТЕРИИ РЕЛЕВАНТНОСТИ:
1. ПРЯМАЯ СВЯЗЬ с электрообогревом:
   - Электрические системы отопления
   - Нагревательные/греющие кабели
   - Электрические теплые полы
   - Инфракрасные обогреватели
   - Электрические конвекторы/радиаторы
   - Тепловые завесы
   - Системы антиобледенения
   - Обогрев трубопроводов

2. СОПУТСТВУЮЩИЕ СИСТЕМЫ:
   - Терморегуляторы и автоматика для электрообогрева
   - Датчики температуры для систем отопления
   - Электрические котлы и бойлеры
   - Комплектующие для электрообогрева

3. НЕ РЕЛЕВАНТНО:
   - Общие электромонтажные работы
   - Освещение и осветительное оборудование
   - Силовое электрооборудование
   - ИТ-оборудование и связь
   - Строительные работы без упоминания отопления

ДАННЫЕ ТЕНДЕРА:
{tender_data}
ДОПОЛНИТЕЛЬНЫЕ ДАННЫЕ:
{additional_data}

ИНСТРУКЦИИ:
1. Изучите ВСЕ поля тендера: название, описание, позиции, требования
2. Обратите особое внимание на позиции и детали
3. Ищите ключевые слова и их комбинации
4. Учитывайте контекст использования

ОТВЕТЬТЕ СТРОГО:
- "ДА" - если тендер релевантен для электрообогрева
- "НЕТ" - если тендер НЕ релевантен

После ответа ОБЯЗАТЕЛЬНО дайте детальное объяснение:
- Какие конкретные термины или позиции найдены
- В каких полях тендера обнаружена релевантная информация
- Почему принято именно такое решение"""


# Чтение шаблонов промптов из файла
def load_prompt_templates():
    """Загружает шаблоны промптов из переменных окружения."""
    try:
        title_prompt = os.getenv('TITLE_PROMPT')
        full_prompt = os.getenv('FULL_PROMPT')

        if title_prompt and full_prompt:
            return {
                "title": title_prompt,
                "full": full_prompt
            }
        else:

            logger.warning("Промпты не найдены в переменных окружения, используются значения по умолчанию")
            return {
                "title": DEFAULT_TITLE_PROMPT,
                "full": DEFAULT_FULL_PROMPT
            }
    except Exception as e:

        logger.error(f"Ошибка при загрузке промптов: {e}")
        return {
            "title": DEFAULT_TITLE_PROMPT,
            "full": DEFAULT_FULL_PROMPT
        }

def create_prompt_for_tender_title(tender_title):
    """Создает промпт для анализа названия тендера."""
    try:
        prompts = load_prompt_templates()
        return prompts["title"].format(title=tender_title)
    except Exception as e:

        logger.error(f"Ошибка при создании промпта для названия: {e}")
        return DEFAULT_TITLE_PROMPT.format(title=tender_title)


def create_prompt_for_full_tender(tender, notice_text=""):
    """Создает промпт для анализа полных данных тендера."""
    try:
        prompts = load_prompt_templates()
        tender_data = json.dumps(tender, ensure_ascii=False, indent=2)
        additional_data = f"Текст извещения:\n{notice_text}" if notice_text else ""

        return prompts["full"].format(
            tender_data=tender_data,
            additional_data=additional_data
        )
    except Exception as e:

        logger.error(f"Ошибка при создании промпта для полных данных: {e}")
        return DEFAULT_FULL_PROMPT.format(
            tender_data=tender_data,
            additional_data=additional_data
        )



# Загрузка шаблонов промптов
PROMPT_TEMPLATES = load_prompt_templates()


def get_proxy_url_from_parent_dir(logger):
    """
    Находит файл proxy.txt в родительской директории, читает из него URL прокси.
    """
    try:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        parent_dir = os.path.dirname(script_dir)
        proxy_file_path = os.path.join(parent_dir, "proxy.txt")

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
# Временно отключаем прокси для DeepSeek, так как он не отвечает (таймаут)
# if proxy_url:
#     http_client = httpx.Client(proxy=proxy_url)
#     logger.info("Клиент OpenAI будет использовать прокси.")
# else:
logger.info("Клиент OpenAI будет работать без прокси (прокси отключен принудительно).")

# Инициализируем клиент OpenAI
client = OpenAI(
    api_key=DEEPSEEK_API_KEY,
    base_url=DEEPSEEK_API_URL,
    http_client=http_client
)





def find_newest_json_file(directory=None):
    """Находит самый новый JSON файл в указанной директории."""
    if directory is None:
        directory = PARSED_TENDERS_DIR

    json_files = glob.glob(os.path.join(directory, "tenders_*.json"))
    if not json_files:
        raise FileNotFoundError(f"Не найдены JSON файлы в директории {directory}.")

    newest_file = max(json_files, key=os.path.getmtime)
    return newest_file


def read_json_data(file_path):
    """Читает и парсит JSON данные из файла."""
    with open(file_path, 'r', encoding='utf-8') as file:
        data = json.load(file)
    return data


def ask_openai(prompt, logger):
    """Отправляет запрос к DeepSeek API."""
    try:
        response = client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {"role": "user", "content": prompt}
            ],
            max_completion_tokens=800,
            stream=False
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Исключение при вызове DeepSeek API: {str(e)}")
        return None




def save_all_relevant_tenders(relevant_tenders, logger, base_dir=None):
    """Сохраняет релевантные тендеры."""
    if base_dir is None:
        base_dir = RELEVANT_TENDERS_DIR

    os.makedirs(base_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    json_filename = f"relevant_tenders_{timestamp}.json"
    excel_filename = f"relevant_tenders_{timestamp}.xlsx"

    json_path = os.path.join(base_dir, json_filename)
    excel_path = os.path.join(base_dir, excel_filename)

    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(relevant_tenders, f, ensure_ascii=False, indent=4)

    # Преобразуем списки в строки для Excel
    excel_data = []
    for tender in relevant_tenders:
        tender_copy = tender.copy()
        if 'positions' in tender_copy and isinstance(tender_copy['positions'], list):
            tender_copy['positions'] = ', '.join(tender_copy['positions'])
        excel_data.append(tender_copy)

    df = pd.DataFrame(excel_data)
    df.to_excel(excel_path, index=False)

    return json_path, excel_path


def find_tender_folder(tender_id):
    """Находит папку с файлами тендера."""
    folder_pattern = os.path.join(DOWNLOADED_FILES_DIR, f"tender_{tender_id}")
    if os.path.exists(folder_pattern):
        return folder_pattern
    return None


def find_notice_files(folder_path):
    """Находит файлы извещений в папке тендера."""
    if not folder_path or not os.path.exists(folder_path):
        return []

    # Ищем все файлы в папке
    all_files = []
    for root, _, files in os.walk(folder_path):
        for file in files:
            file_path = os.path.join(root, file)
            # Проверяем, содержит ли имя файла слово "извещение" (без учета регистра)
            if "извещение" in file.lower() or "izvesch" in file.lower():
                all_files.append(file_path)

    return all_files


def extract_text_from_file(file_path, logger):
    """Извлекает текст из файла извещения."""
    if not file_path or not os.path.exists(file_path):
        return ""

    try:
        # Определяем тип файла по расширению
        if file_path.lower().endswith('.pdf'):
            with open(file_path, 'rb') as file:
                reader = PyPDF2.PdfReader(file)
                text = ""
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
                return text
        elif file_path.lower().endswith('.docx'):
            return docx2txt.process(file_path)
        elif file_path.lower().endswith('.doc'):
            return extract_text_from_doc(file_path, logger)
        elif file_path.lower().endswith('.txt'):
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
        else:
            logger.warning(f"Неподдерживаемый формат файла: {file_path}")
            return ""
    except Exception as e:
        logger.error(f"Ошибка при извлечении текста из файла {file_path}: {str(e)}")
        return ""


def extract_text_from_doc(doc_path, logger):
    """
    Извлекает текст из DOC файла.
    Пытается использовать различные методы:
    1. Конвертация в текст с помощью antiword (если установлен)
    2. Конвертация в текст с помощью catdoc (если установлен)
    3. Временная конвертация в docx и затем чтение с помощью docx2txt
    """
    text = ""

    # Метод 1: Попытка использовать antiword
    try:
        result = subprocess.run(['antiword', doc_path], capture_output=True, text=True, encoding='utf-8')
        if result.returncode == 0 and result.stdout:
            return result.stdout
    except (subprocess.SubprocessError, FileNotFoundError):
        logger.debug("Antiword не установлен или произошла ошибка при его использовании")

    # Метод 2: Попытка использовать catdoc
    try:
        result = subprocess.run(['catdoc', doc_path], capture_output=True, text=True, encoding='utf-8')
        if result.returncode == 0 and result.stdout:
            return result.stdout
    except (subprocess.SubprocessError, FileNotFoundError):
        logger.debug("Catdoc не установлен или произошла ошибка при его использовании")

    # Метод 3: Попытка использовать LibreOffice для конвертации в docx
    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_docx = os.path.join(temp_dir, "temp.docx")

            # Конвертация doc в docx с помощью LibreOffice
            convert_cmd = [
                'libreoffice', '--headless', '--convert-to', 'docx',
                '--outdir', temp_dir, doc_path
            ]

            result = subprocess.run(convert_cmd, capture_output=True, text=True)

            if result.returncode == 0 and os.path.exists(temp_docx):
                # Чтение docx файла
                return docx2txt.process(temp_docx)
    except (subprocess.SubprocessError, FileNotFoundError):
        logger.debug("LibreOffice не установлен или произошла ошибка при конвертации")

    # Если все методы не сработали, возвращаем пустую строку
    logger.warning(f"Не удалось извлечь текст из DOC файла: {doc_path}")
    return text


def process_tenders(source_name="RosTender"):
    """
    Основная функция обработки тендеров RosTender с сохранением комментариев ИИ.
    """
    # Настраиваем логирование


    # Проверяем источник промптов
    logger.info("\n=== Проверка источника промптов ===")
    title_prompt = os.getenv('TITLE_PROMPT')
    full_prompt = os.getenv('FULL_PROMPT')

    if title_prompt and full_prompt:
        logger.info("✅ Используются промпты из переменных окружения (установлены в krus.py)")
    else:
        logger.info("ℹ️ Используются промпты по умолчанию из ai_analyzer.py")

    # Выводим первые 100 символов каждого промпта для проверки
    prompts = load_prompt_templates()
    logger.info("\nПример промпта для заголовка (первые 100 символов):")
    logger.info(f"{prompts['title'][:100]}...")
    logger.info("\nПример промпта для полных данных (первые 100 символов):")
    logger.info(f"{prompts['full'][:100]}...")
    relevant_tenders = []
    relevant_data = []  # Для обновления БД с комментариями

    try:
        newest_json = find_newest_json_file()
        logger.info(f"Обработка файла: {newest_json}")

        tenders = read_json_data(newest_json)
        logger.info(f"Найдено {len(tenders)} тендеров в файле")

        # Статистика обработки
        processed_count = 0
        relevant_count = 0
        error_count = 0
        skipped_count = 0

        for i, tender in enumerate(tenders):
            tender_id = tender.get('id', f'unknown_{i}')
            tender_url = tender.get('url', '')
            tender_title = tender.get('title', '')

            logger.info(f"\n[{i + 1}/{len(tenders)}] Обработка тендера: {tender_id}")
            logger.info(f"Название: {tender_title}")

            if not tender_title or tender_title.strip() == '' or tender_title == 'Нет названия':
                logger.warning(f" Тендер {tender_id} не имеет названия, пропускаем")
                skipped_count += 1
                continue

            try:
                ai_comment = ""  # Комментарий ИИ
                is_relevant = False  # Статус релевантности

                # Сначала спрашиваем только о названии
                prompt = create_prompt_for_tender_title(tender_title)
                logger.info("Отправка названия в DeepSeek...")
                response = ask_openai(prompt, logger)

                if response is None:
                    logger.warning("⚠️ Не удалось получить ответ от DeepSeek. Пропускаем этот тендер.")
                    ai_comment = "Ошибка: не удалось получить ответ от ИИ"
                    error_count += 1
                    # Сохраняем информацию об ошибке в БД
                    if tender_url:
                        relevant_data.append({
                            'url': tender_url,
                            'is_relevant': False,
                            'comment': ai_comment
                        })
                    continue

                logger.info(f"Ответ DeepSeek: {response}")

                # Извлекаем комментарий ИИ
                ai_comment = extract_ai_comment(response)

                # Проверяем первое слово ответа для определения действия
                response_parts = response.strip().split(maxsplit=1)
                first_word = response_parts[0].replace('"', '') if response_parts else ""

                if first_word == "ДА":
                    logger.info("✅ Тендер связан с электрообогревом. Добавляем в список релевантных.")
                    relevant_tenders.append(tender)
                    relevant_count += 1
                    is_relevant = True
                    ai_comment = f"Релевантен: {ai_comment}" if ai_comment else "Релевантен: тендер связан с электрообогревом"

                elif first_word == "ЗАПРОС":
                    logger.info(" Требуется детальный анализ...")

                    # Сохраняем первичный комментарий
                    primary_comment = ai_comment if ai_comment else "Требуется дополнительный анализ"

                    # Находим папку с файлами тендера
                    tender_folder = find_tender_folder(tender_id)
                    notice_text = ""

                    # Если нашли папку, ищем в ней файлы извещений
                    if tender_folder:
                        notice_files = find_notice_files(tender_folder)
                        logger.info(f"Найдено {len(notice_files)} файлов извещений")

                        # Извлекаем текст из всех найденных файлов извещений
                        for notice_file in notice_files:
                            logger.info(f"Обработка файла: {notice_file}")
                            file_text = extract_text_from_file(notice_file, logger)
                            if file_text:
                                notice_text += file_text + "\n\n"

                    full_prompt = create_prompt_for_full_tender(tender, notice_text)
                    detailed_response = ask_openai(full_prompt, logger)

                    if detailed_response is None:
                        logger.warning(" Ошибка получения детального ответа")
                        ai_comment = f"Первичный анализ: {primary_comment}. Ошибка детального анализа: не удалось получить ответ от ИИ"
                        error_count += 1
                        # Сохраняем информацию об ошибке в БД
                        if tender_url:
                            relevant_data.append({
                                'url': tender_url,
                                'is_relevant': False,
                                'comment': ai_comment
                            })
                        continue

                    logger.info(f"Детальный ответ: {detailed_response}")

                    # Извлекаем детальный комментарий
                    detailed_comment = extract_ai_comment(detailed_response)

                    # Если комментарий пустой, используем весь ответ
                    if not detailed_comment or detailed_comment.strip() == "":
                        logger.warning("⚠️ Детальный комментарий пустой, используем весь ответ")
                        detailed_comment = detailed_response.strip()

                    # Объединяем комментарии
                    ai_comment = f"Первичный анализ: {primary_comment}. Детальный анализ: {detailed_comment}"

                    # Разбиваем детальный ответ
                    detailed_parts = detailed_response.strip().split(maxsplit=1)
                    detailed_first_word = detailed_parts[0].replace('"', '') if detailed_parts else ""

                    tender['ai_full_analysis'] = detailed_response

                    if detailed_first_word == "ДА":
                        logger.info(" Тендер релевантный после детального анализа")
                        relevant_tenders.append(tender)
                        relevant_count += 1
                        is_relevant = True
                        ai_comment = f"Релевантен после детального анализа: {ai_comment}"
                    else:
                        logger.info(" Тендер нерелевантный после детального анализа")
                        is_relevant = False
                        ai_comment = f"Не релевантен после детального анализа: {ai_comment}"
                else:
                    logger.info(" Тендер нерелевантный")
                    is_relevant = False
                    ai_comment = f"Не релевантен: {ai_comment}" if ai_comment else "Не релевантен: тендер не связан с электрообогревом"

                # Сохраняем данные для обновления БД
                if tender_url:
                    relevant_data.append({
                        'url': tender_url,
                        'is_relevant': is_relevant,
                        'comment': ai_comment
                    })

                processed_count += 1

            except Exception as e:
                logger.error(f" Ошибка при обработке тендера {tender_id}: {e}")
                logger.error(f"Стек трейс: {traceback.format_exc()}")
                error_count += 1

                # Сохраняем информацию об ошибке в БД
                if tender_url:
                    relevant_data.append({
                        'url': tender_url,
                        'is_relevant': False,
                        'comment': f"Ошибка обработки: {str(e)}"
                    })
                continue

            # Добавляем небольшую задержку, чтобы избежать ограничений API
            time.sleep(1)

            # Промежуточная статистика каждые 10 тендеров
            if (i + 1) % 10 == 0:
                logger.info(f" Промежуточная статистика: обработано {processed_count}/{len(tenders)}, "
                            f"релевантных {relevant_count}, ошибок {error_count}, пропущено {skipped_count}")

        # Финальная статистика
        logger.info(f"\n Финальная статистика обработки:")
        logger.info(f"  Всего тендеров в файле: {len(tenders)}")
        logger.info(f"  Успешно обработано: {processed_count}")
        logger.info(f"  Релевантных найдено: {relevant_count}")
        logger.info(f"  Ошибок при обработке: {error_count}")
        logger.info(f"  Пропущено (без названия): {skipped_count}")

        # Обновляем статус релевантности и комментарии в БД
        if relevant_data:
            logger.info(
                f"\n Обновление статуса релевантности и комментариев в БД для {len(relevant_data)} тендеров...")

            db_success_count = 0
            db_error_count = 0

            for i, data in enumerate(relevant_data):
                try:
                    success = update_tender_relevance_with_comment(
                        data['url'],
                        source_name,
                        data['is_relevant'],
                        data['comment']
                    )
                    if success:
                        logger.debug(f" Обновлен статус для: {data['url']}")
                        db_success_count += 1
                    else:
                        logger.warning(f" Не удалось обновить статус для: {data['url']}")
                        db_error_count += 1
                except Exception as e:
                    logger.error(f" Ошибка при обновлении статуса для {data['url']}: {e}")
                    db_error_count += 1

                # Промежуточная статистика обновления БД каждые 5 записей
                if (i + 1) % 5 == 0:
                    logger.info(f" Обновлено в БД: {db_success_count}/{len(relevant_data)}, ошибок: {db_error_count}")

            logger.info(f" Статистика обновления БД:")
            logger.info(f"  Успешно обновлено: {db_success_count}")
            logger.info(f"  Ошибок при обновлении: {db_error_count}")
        else:
            logger.info(" Нет данных для обновления в БД")

        # Сохраняем все релевантные тендеры в файлы
        if relevant_tenders:
            logger.info(f"\n Найдено {len(relevant_tenders)} релевантных тендеров. Сохраняем в файлы...")

            try:
                # Добавляем комментарии ИИ в тендеры для сохранения в файлы
                enhanced_relevant_tenders = []
                for tender in relevant_tenders:
                    tender_url = tender.get('url', '')
                    # Находим соответствующий комментарий
                    for data in relevant_data:
                        if data['url'] == tender_url and data['is_relevant']:
                            tender['ai_comment'] = data['comment']
                            break

                            # Добавляем дату анализа
                            tender['ai_analysis_date'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            enhanced_relevant_tenders.append(tender)

                        json_path, excel_path = save_all_relevant_tenders(enhanced_relevant_tenders, logger)
                        logger.info(f" Все релевантные тендеры сохранены в:")
                        logger.info(f"   JSON: {json_path}")
                        logger.info(f"   Excel: {excel_path}")

                        # Дополнительная информация о сохраненных файлах
                        try:
                            json_size = os.path.getsize(json_path) / 1024  # KB
                            excel_size = os.path.getsize(excel_path) / 1024  # KB
                            logger.info(f" Размеры файлов: JSON {json_size:.1f} KB, Excel {excel_size:.1f} KB")
                        except Exception as size_error:
                            logger.debug(f"Не удалось получить размеры файлов: {size_error}")

            except Exception as save_error:
                logger.error(f" Ошибка при сохранении релевантных тендеров: {save_error}")
                logger.error(f"Стек трейс: {traceback.format_exc()}")
        else:
            logger.info("\n Релевантных тендеров не найдено")

        # Итоговый отчет
        logger.info(f"\n ИТОГОВЫЙ ОТЧЕТ:")
        logger.info(f"  Источник: {source_name}")
        logger.info(f"  Файл: {os.path.basename(newest_json)}")
        logger.info(f"  Время обработки: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info(f"  Всего тендеров: {len(tenders)}")
        logger.info(f"  Обработано: {processed_count}")
        logger.info(f"  Релевантных: {relevant_count} ({relevant_count / len(tenders) * 100:.1f}%)")
        logger.info(f"  Ошибок: {error_count}")
        logger.info(f"  Пропущено: {skipped_count}")

        if relevant_data:
            logger.info(f"  Обновлено в БД: {db_success_count}/{len(relevant_data)}")

        logger.info("\n Обработка завершена!")

    except FileNotFoundError as e:
        logger.error(f" Ошибка: {str(e)}")
        logger.error("Убедитесь, что в папке parsed_tenders есть JSON файлы с тендерами")
    except json.JSONDecodeError as e:
        logger.error(f" Ошибка при чтении JSON файла: {str(e)}")
        logger.error("Проверьте корректность JSON файла")
    except Exception as e:
        logger.error(f" Произошла непредвиденная ошибка: {str(e)}")
        logger.error(f"Стек трейс: {traceback.format_exc()}")

                # Сохраняем частичные результаты при критической ошибке
        if relevant_tenders:
            try:
                logger.info(f" Попытка сохранить {len(relevant_tenders)} частичных результатов...")
                json_path, excel_path = save_all_relevant_tenders(relevant_tenders, logger)
                logger.info(f" Частичные результаты сохранены в: {json_path}, {excel_path}")
            except Exception as save_error:
                logger.error(f" Не удалось сохранить частичные результаты: {save_error}")

def main():
    """Главная функция с поддержкой переменных окружения"""
    # Определяем источник из переменной окружения
    source_name = os.getenv('SOURCE_NAME', 'RosTender')

    print(f"Запуск ИИ анализатора для источника: {source_name}")
    print(f" Время запуска: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    try:
        process_tenders(source_name)
        print(f" ИИ анализатор успешно завершен для источника: {source_name}")
    except KeyboardInterrupt:
        print(f"\n Обработка прервана пользователем")
    except Exception as e:
        print(f" Критическая ошибка в main(): {e}")
        logging.error(f"Критическая ошибка в main(): {e}")
        logging.error(traceback.format_exc())

if __name__ == "__main__":
    main()


