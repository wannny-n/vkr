import json
import os

import httpx
import pandas as pd
from datetime import datetime
import glob
import time
import logging
import sys
import re
from openai import OpenAI
from dotenv import load_dotenv

# --- Настройка импорта и логирования ---
try:
    # Добавляем путь к родительской директории для импорта db_manager
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from db_manager import update_tender_relevance_with_comment

    print("Модуль db_manager успешно импортирован.")
except ImportError:
    print("Не удалось импортировать db_manager. Убедитесь, что он находится в родительской директории.")
    print("Анализатор будет работать без обновления данных в БД.")


    def update_tender_relevance_with_comment(tender_url, source_name, is_relevant, ai_comment):
        print(f"[ЗАГЛУШКА] Обновление БД: URL={tender_url}, Релевантность={is_relevant}")
        return True

# Определение директории, в которой находится сам скрипт
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Загрузка переменных из .env файла
load_dotenv(os.path.join(SCRIPT_DIR, '.env'))


# Настройка логирования
def setup_logging():
    log_dir = os.path.join(SCRIPT_DIR, "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_filename = os.path.join(log_dir, f"ai_analyzer_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")

    logger = logging.getLogger('ai_analyzer')
    if logger.hasHandlers(): logger.handlers.clear()
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

    file_handler = logging.FileHandler(log_filename, encoding='utf-8')
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger


logger = setup_logging()

# --- Константы и настройки ---

def load_ai_config():
    try:
        import json
        config_path = os.path.join(SCRIPT_DIR, '..', 'config', 'parsers_env.json')
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f).get('tenderpro', {})
    except: pass
    return {}

AI_CONFIG = load_ai_config()
DEEPSEEK_API_URL = AI_CONFIG.get("DEEPSEEK_API_URL", "https://api.deepseek.com")
DEEPSEEK_API_KEY = AI_CONFIG.get("DEEPSEEK_API_KEY", "")
AI_MODEL = AI_CONFIG.get("AI_MODEL", "deepseek-chat")


RELEVANT_TENDERS_DIR = os.path.join(SCRIPT_DIR, "relevant_tenders")
PARSED_TENDERS_DIR = os.path.join(SCRIPT_DIR, "parsed_tenders")

# Используем точные промпты из вашего примера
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

# --- Функции ---

def normalize_url(url: str) -> str:
    """Очищает URL от сессионных параметров типа sid, оставляя только tenderid."""
    if not url: return ""
    match = re.search(r'(tenderid=\d+)', url)
    if match:
        base_url = "https://www2.tender.pro/view_tender.shtml"
        tender_id_part = match.group(1)
        return f"{base_url}?{tender_id_part}"
    return url


def load_prompt_templates():
    title_prompt = os.getenv('TITLE_PROMPT', DEFAULT_TITLE_PROMPT)
    full_prompt = os.getenv('FULL_PROMPT', DEFAULT_FULL_PROMPT)
    return {"title": title_prompt, "full": full_prompt}


def create_prompt_for_tender_title(tender_title):
    prompts = load_prompt_templates()
    return prompts["title"].format(title=tender_title)


def create_prompt_for_full_tender(tender):
    """Формирует промпт точно по вашему запросу."""
    prompts = load_prompt_templates()
    tender_data_str = json.dumps(tender, ensure_ascii=False, indent=2)
    goods_list = tender.get('goods', [])
    additional_data_str = "\n".join(
        [f"- {item}" for item in goods_list]) if goods_list else "Список товаров отсутствует."
    return prompts["full"].format(tender_data=tender_data_str, additional_data=additional_data_str)


def find_newest_json_file(directory=PARSED_TENDERS_DIR):
    json_files = glob.glob(os.path.join(directory, "tenders_*.json"))
    if not json_files: raise FileNotFoundError(f"Не найдены JSON файлы в директории {directory}.")
    return max(json_files, key=os.path.getmtime)


def read_json_data(file_path):
    with open(file_path, 'r', encoding='utf-8') as file: return json.load(file)


def ask_openai(prompt):
    try:
        response = client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,  # Низкая температура для более детерминированных ответов
            max_completion_tokens=800,
            stream=False
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Исключение при вызове DeepSeek API: {str(e)}")
        return None


def save_all_relevant_tenders(relevant_tenders):
    os.makedirs(RELEVANT_TENDERS_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = os.path.join(RELEVANT_TENDERS_DIR, f"relevant_tenders_{timestamp}.json")
    excel_path = os.path.join(RELEVANT_TENDERS_DIR, f"relevant_tenders_{timestamp}.xlsx")
    with open(json_path, 'w', encoding='utf-8') as f: json.dump(relevant_tenders, f, ensure_ascii=False, indent=4)
    pd.DataFrame(relevant_tenders).to_excel(excel_path, index=False)
    return json_path, excel_path


def extract_ai_comment(response: str):
    if not response: return ""
    parts = response.strip().split(maxsplit=1)
    return parts[1].strip() if len(parts) > 1 else ""


def process_tenders(source_name="TenderPro"):
    relevant_tenders, db_update_data = [], []
    try:
        newest_json = find_newest_json_file()
        logger.info(f"Обработка файла: {newest_json}")
        tenders = read_json_data(newest_json)
        logger.info(f"Найдено {len(tenders)} тендеров в файле")
        stats = {'processed': 0, 'relevant': 0, 'errors': 0, 'skipped': 0}

        for i, tender in enumerate(tenders, 1):
            tender_url = tender.get('tender_url', '')
            tender_name = tender.get('tender_name', '')
            logger.info(f"\n[{i}/{len(tenders)}] Обработка: {tender_name[:60]}...")
            if not tender_name:
                logger.warning("Тендер не имеет названия, пропускаем")
                stats['skipped'] += 1
                continue
            try:
                ai_comment, is_relevant = "", False
                prompt = create_prompt_for_tender_title(tender_name)
                logger.info("Отправка названия в DeepSeek...")
                response = ask_openai(prompt)
                if response is None:
                    ai_comment = "Ошибка: не удалось получить ответ от ИИ"
                    stats['errors'] += 1
                else:
                    logger.info(f"Ответ DeepSeek: {response}")
                    ai_comment = extract_ai_comment(response)
                    first_word = response.strip().split(maxsplit=1)[0].upper().strip('.,!"')
                    if first_word == "ДА":
                        is_relevant = True
                    elif first_word == "ЗАПРОС":
                        primary_comment = ai_comment
                        full_prompt = create_prompt_for_full_tender(tender)
                        detailed_response = ask_openai(full_prompt)
                        if detailed_response:
                            detailed_comment = extract_ai_comment(detailed_response)
                            ai_comment = f"Анализ названия: {primary_comment}. Полный анализ: {detailed_comment}"
                            detailed_first_word = detailed_response.strip().split(maxsplit=1)[0].upper().strip('.,!"')
                            if detailed_first_word == "ДА": is_relevant = True
                        else:
                            ai_comment += " Ошибка детального анализа."
                if is_relevant:
                    tender['ai_comment'] = ai_comment
                    relevant_tenders.append(tender)
                    stats['relevant'] += 1
                db_update_data.append({'url': tender_url, 'is_relevant': is_relevant, 'comment': ai_comment})
                stats['processed'] += 1
                time.sleep(1.5)
            except Exception as e:
                logger.error(f"Ошибка при обработке тендера: {e}", exc_info=True)
                stats['errors'] += 1
                db_update_data.append(
                    {'url': tender_url, 'is_relevant': False, 'comment': f"Ошибка обработки: {str(e)}"})

        logger.info(
            f"\n📊 Финальная статистика: Обработано {stats['processed']}, Релевантных {stats['relevant']}, Ошибок {stats['errors']}, Пропущено {stats['skipped']}")
        if db_update_data:
            logger.info(f"\n🔄 Обновление {len(db_update_data)} записей в БД...")
            success_count = 0
            for data in db_update_data:
                normalized_url_for_db = normalize_url(data['url'])
                if update_tender_relevance_with_comment(normalized_url_for_db, source_name, data['is_relevant'],
                                                        data['comment']):
                    success_count += 1
                else:
                    logger.warning(
                        f"⚠️ Не удалось обновить статус для URL: {data['url']} (нормализованный: {normalized_url_for_db})")
            logger.info(f"Успешно обновлено в БД: {success_count}/{len(db_update_data)}")
        if relevant_tenders:
            logger.info(f"\n💾 Сохранение {len(relevant_tenders)} релевантных тендеров...")
            json_path, excel_path = save_all_relevant_tenders(relevant_tenders)
            logger.info(f"✅ Результаты сохранены в {json_path} и {excel_path}")
        else:
            logger.info("\n❌ Релевантных тендеров не найдено.")
    except FileNotFoundError as e:
        logger.error(f"❌ Ошибка: {str(e)}")
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}", exc_info=True)


def main():
    source_name = "TenderPro"
    logger.info(f"Запуск ИИ анализатора для источника: {source_name}")
    process_tenders(source_name)


if __name__ == "__main__":
    main()