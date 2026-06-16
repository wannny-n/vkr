import os
import json
import logging
import datetime
import sys
import pandas as pd
import re
import time
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, Playwright, TimeoutError as PlaywrightTimeoutError
import tempfile

# --- Настройка импорта и директорий ---
try:
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from db_manager import get_existing_urls_for_source, insert_tender_data

    print("Модуль db_manager успешно импортирован.")
except ImportError:
    print("Не удалось импортировать db_manager. Убедитесь, что он находится в родительской директории.")


    def get_existing_urls_for_source(source_name):
        return []


    def insert_tender_data(data, source_name):
        return 0, 0, len(data)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(SCRIPT_DIR, 'parsed_tenders')
LOGS_DIR = os.path.join(SCRIPT_DIR, 'logs')
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

# --- Настройка ---
def load_config():
    config = {
        'SOURCE_NAME': 'RosTender',
        'BASE_URL': 'https://rostender.info/extsearch',
        'MAX_PAGES': 5,
        'USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'HEADLESS': True,
        'ROSTENDER_LOGIN': '',
        'ROSTENDER_PASSWORD': ''
    }
    try:
        config_path = os.path.join(SCRIPT_DIR, '..', 'config', 'parsers_env.json')
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                all_envs = json.load(f)
                source_env = all_envs.get('rostender', {})
                for k, v in source_env.items():
                    if k in config:
                        if isinstance(config[k], bool):
                            config[k] = str(v).lower() == 'true'
                        elif isinstance(config[k], int):
                            config[k] = int(v)
                        else:
                            config[k] = v
                    else:
                        config[k] = v
    except Exception as e:
        print(f"Ошибка при загрузке JSON конфига: {e}")
    return config

CONFIG = load_config()
SOURCE_NAME = CONFIG['SOURCE_NAME']
BASE_URL = CONFIG['BASE_URL']
MAX_PAGES_PER_KEYWORD = int(CONFIG['MAX_PAGES'])
USER_AGENT = CONFIG['USER_AGENT']
HEADLESS = CONFIG['HEADLESS']
ROSTENDER_LOGIN = CONFIG['ROSTENDER_LOGIN']
ROSTENDER_PASSWORD = CONFIG['ROSTENDER_PASSWORD']

if not ROSTENDER_LOGIN or not ROSTENDER_PASSWORD:
    logging.warning("Логин/пароль для RosTender не найдены. Парсинг будет в гостевом режиме.")

# --- Логирование ---
log_file = os.path.join(LOGS_DIR, f'rostender_parser_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s',
                    handlers=[logging.FileHandler(log_file, encoding='utf-8'), logging.StreamHandler()])
logger = logging.getLogger('rostender_parser')

# --- КЛЮЧЕВЫЕ СЛОВА ---
def load_keywords():
    try:
        import json
        with open(os.path.join(SCRIPT_DIR, '..', 'config', 'keywords.json'), 'r', encoding='utf-8') as f:
            return json.load(f).get('rostender', [])
    except Exception as e:
        logger.error(f"Ошибка загрузки ключевых слов: {e}")
        return []

KEYWORDS = load_keywords()


# --- Функции-помощники ---

def normalize_url(url: str) -> str:
    if not url: return ""
    return url.split('?')[0]


def parse_date(date_str: str):
    if not date_str or 'нет' in date_str.lower(): return None
    try:
        return datetime.datetime.strptime(date_str.strip(), '%d.%m.%Y').strftime('%Y-%m-%d')
    except ValueError:
        return None


def format_tender_for_db(tender_data):
    price_str = tender_data.get('price', '').replace(' ', '').replace('₽', '')
    try:
        price = float(price_str) if price_str else None
    except ValueError:
        price = None

    deadline = parse_date(tender_data.get('deadline'))
    submission_date = parse_date(tender_data.get('submission_date'))

    return {
        'tender_id': tender_data.get('id','ID_NOT_FOUND'),
        'tender_name': tender_data.get('title', ''),
        'tender_url': normalize_url(tender_data.get('url', '')),
        'end_date': deadline,
        'start_date': submission_date,
        'customer': tender_data.get('customer', ''),
        'tender_price': price,
        'region': tender_data.get('region', ''),
        'category': tender_data.get('branch', ''),
        'is_relevant': False,
        'found_keywords': tender_data.get('found_keywords', '')
    }


# --- Основной класс парсера ---
class TenderParser:
    def __init__(self, playwright: Playwright):
        self.playwright = playwright
        self.browser = None
        self.context = None
        self.page = None
        self.existing_urls = set()

    def login(self):
        if not ROSTENDER_LOGIN or not ROSTENDER_PASSWORD:
            logger.info("Пропускаем авторизацию, так как данные не указаны.")
            return
        logger.info("--- Этап: Авторизация на RosTender ---")
        page = self.page
        try:
            page.goto("https://rostender.info/login", wait_until="domcontentloaded", timeout=60000)
            page.get_by_role("textbox", name="Логин или E-mail").fill(ROSTENDER_LOGIN)
            page.get_by_role("textbox", name="Пароль").fill(ROSTENDER_PASSWORD)
            page.get_by_role("button", name="Войти").click()
            time.sleep(7)
            logger.info("✅ Авторизация прошла успешно!")
        except Exception as e:
            logger.error(f"❌ Ошибка при авторизации: {e}")
            logger.warning("Продолжаем работу в гостевом режиме.")

    def setup(self):
        self.existing_urls = {normalize_url(url) for url in get_existing_urls_for_source(SOURCE_NAME)}
        logger.info(f"Найдено {len(self.existing_urls)} уникальных URL в БД.")
        self.browser = self.playwright.chromium.launch(headless=HEADLESS)
        self.context = self.browser.new_context(user_agent=USER_AGENT)
        self.page = self.context.new_page()
        self.login()

    def teardown(self):
        if self.browser: self.browser.close()

    # rostender_parser.py -> class TenderParser

    def perform_search(self, keyword: str):
        """(ИСПРАВЛЕНО) Добавлена надежная проверка на клик по кнопке 'Искать'."""
        logger.info(f"--- Настройка поиска для ключевого слова: '{keyword}' ---")
        page = self.page

        # Запоминаем текущий URL, чтобы отследить его изменение
        current_url = page.url

        if not page.is_visible('.tag-editor__tags'):
            page.get_by_role("link", name="Расширенный").click()

        logger.info(f"Ввод ключевого слова: {keyword}")
        page.get_by_text("Предмет тендера, например, «насос, компрессор» или ОКПД2, КТРУ").click()
        keyword_input = page.locator(".tag-editor-tag > input")
        keyword_input.fill(keyword)
        keyword_input.press("Enter")
        time.sleep(1)

        logger.info("Настройка статусов тендеров...")
        page.locator("#states_chosen").click()
        page.locator('.chosen-results li:has-text("Работа комиссии")').click()
        page.locator('.chosen-results li:has-text("Отменён")').click()
        page.locator('.chosen-results li:has-text("Завершён")').click()
        time.sleep(1)

        # === НОВЫЙ БЛОК: Надежное нажатие на "Искать" ===
        logger.info("Применение фильтров...")
        try:
            # Начинаем ждать навигацию ДО клика
            with page.expect_navigation(wait_until="domcontentloaded", timeout=20000):
                page.get_by_role("button", name="Искать").click()
            logger.info("Результаты поиска успешно загружены (URL изменился).")
        except PlaywrightTimeoutError:
            logger.warning("URL не изменился после первого клика по кнопке 'Искать' за 20 сек. Пробую еще раз...")
            # Если URL не изменился, кликаем еще раз и просто ждем
            page.get_by_role("button", name="Искать").click()
            page.wait_for_load_state("networkidle", timeout=60000)
            logger.info("Результаты поиска загружены (после второго клика).")

    # rostender_parser.py

    def parse_page(self, keyword: str) -> list:
        """(ИСПРАВЛЕНО v5) Корректно обрабатывает множественные регионы и отрасли."""
        page_tenders = []
        # === НОВЫЙ БЛОК: Проверка на отсутствие результатов ===
        no_results_block = self.page.locator(".tender-no-results")
        if no_results_block.is_visible(timeout=5000):
            logger.info(
                "На странице найден блок 'К сожалению, по заданным параметрам мы не нашли подходящих тендеров'.")
            return []  # Возвращаем пустой список
        # === КОНЕЦ НОВОГО БЛОКА ===

        try:
            self.page.wait_for_selector("article.tender-row", timeout=10000)
        except PlaywrightTimeoutError:
            if self.page.get_by_text("По вашему запросу ничего не найдено").is_visible():
                logger.info("На странице найдено сообщение 'ничего не найдено'.")
            else:
                logger.warning("Не найдены тендеры на странице (контейнер article.tender-row).")
            return []

        tender_elements = self.page.locator("article.tender-row").all()

        for tender_element in tender_elements:
            try:
                title_element = tender_element.locator("a.description.tender-info__description")
                url = "https://rostender.info" + title_element.get_attribute("href")

                if normalize_url(url) in self.existing_urls:
                    continue

                # --- БЛОК С ИСПРАВЛЕНИЯМИ ---

                # Собираем ВСЕ регионы и объединяем их
                region_elements = tender_element.locator("a.tender__region-link").all()
                if region_elements:
                    regions = [region.inner_text().strip() for region in region_elements]
                    region_text = ", ".join(regions)
                else:
                    region_text = "Нет региона"

                # Собираем ВСЕ отрасли и объединяем их
                branch_elements = tender_element.locator(".list-branches__link").all()
                if branch_elements:
                    branches = [branch.inner_text().strip() for branch in branch_elements]
                    branch_text = ", ".join(branches)
                else:
                    branch_text = "Нет отрасли"

                # --- КОНЕЦ БЛОКА С ИСПРАВЛЕНИЯМИ ---

                tender_data = {
                    'title': title_element.inner_text().strip(),
                    'url': url,
                    'price': tender_element.locator(
                        ".starting-price__price").inner_text().strip() if tender_element.locator(
                        ".starting-price__price").count() > 0 else "Нет цены",
                    'customer': "Не указан",  # Берется со страницы деталей
                    'region': region_text,  # Используем объединенный текст
                    'deadline': tender_element.locator(
                        ".tender__countdown-text .black").first.inner_text().strip() if tender_element.locator(
                        ".tender__countdown-text .black").count() > 0 else "Нет даты",
                    'branch': branch_text,  # Используем объединенный текст
                    'published_date': tender_element.locator("span.tender__date-start").inner_text().replace('от',
                                                                                                             '').strip() if tender_element.locator(
                        "span.tender__date-start").count() > 0 else "Нет даты",
                    'found_keywords': keyword
                }
                logger.info(f"  ++ Найден новый: {tender_data['title'][:50]}...")
                page_tenders.append(tender_data)

            except Exception as e:
                logger.error(f"Ошибка при парсинге отдельного тендера: {e}")

        return page_tenders

    def parse_tender_details(self, tender_data: dict) -> dict:
        """
        (ВЕРСИЯ С ПРИОРИТЕТНЫМ ID) Собирает детали, в первую очередь ища ID
        в блоке "Ссылки на источники". Если не находит, использует ID из заголовка.
        """
        url = tender_data.get("url")
        if not url:
            logger.warning(f"Нет URL для парсинга деталей тендера.")
            return tender_data

        detail_page = None
        max_retries = 3
        for attempt in range(max_retries):
            try:
                logger.info(f"  -> Сбор деталей для: {url} (Попытка {attempt + 1}/{max_retries})")
                detail_page = self.context.new_page()

                detail_page.goto(url, wait_until="domcontentloaded", timeout=90000)
                detail_page.wait_for_selector(".tender-body", timeout=30000)

                # --- НАЧАЛО ВСТАВКИ: Проверка на источник "Закупай" ---
                # Ищем блок со ссылками на источники
                source_block = detail_page.locator('div.tender-body__block:has-text("Ссылки на источники")')
                if source_block.count() > 0:
                    # Ищем текст всех ссылок внутри этого блока
                    source_links_text = source_block.locator("a.tender-body__resources-item").all_inner_texts()
                    for text in source_links_text:
                        if 'Закупай' in text:
                            logger.info(f"      Найден источник 'Закупай'. Тендер будет пропущен.")
                            # Закрываем страницу и возвращаем None, чтобы сигнализировать о пропуске
                            if detail_page and not detail_page.is_closed():
                                detail_page.close()
                            return None  # <-- ВАЖНО: возвращаем None, чтобы пропустить тендер
                # --- КОНЕЦ ВСТАВКИ ---
                # --- КОНЕЦ ВСТАВКИ ---

                # === НОВЫЙ БЛОК: Приоритетный сбор ID из источника ===
                tender_id = None

                # Попытка 1: Найти ID в блоке "Ссылки на источники"
                source_block = detail_page.locator('div.tender-body__block:has-text("Ссылки на источники")')
                if source_block.count() > 0:
                    # Ищем именно span с номером и берем первый найденный
                    id_from_source_el = source_block.locator("span.tender-info-link__number").first
                    if id_from_source_el.count() > 0:
                        tender_id = id_from_source_el.inner_text().strip()
                        logger.info(f"      Найден приоритетный ID из источника: {tender_id}")
                        
                # Попытка 2: Если в источнике не нашли, ищем в заголовке (как запасной вариант)
                if not tender_id:
                    id_from_header_el = detail_page.locator(".tender-info-header-number")
                    if id_from_header_el.count() > 0:
                        tender_id = id_from_header_el.inner_text().replace('Тендер', '').replace('№', '').strip()
                        logger.info(f"      ID из источника не найден. Используется ID из заголовка: {tender_id}")

                # Сохраняем найденный ID в основной словарь
                if tender_id:
                    tender_data['id'] = tender_id
                else:
                    logger.warning("      Не удалось найти ID тендера ни в источнике, ни в заголовке.")
                    tender_data['id'] = "ID_NOT_FOUND"  # Заглушка, если ID совсем не нашелся

                # === КОНЕЦ НОВОГО БЛОКА ===

                def get_text(selector: str, default_val: str = "") -> str:
                    element = detail_page.locator(selector).first
                    return element.inner_text().strip() if element.count() > 0 else default_val

                details = {
                    "phone": get_text("span.tender-body__label:has-text('Телефон') + span"),
                    "email": get_text("span.tender-body__label:has-text('Электронная почта') + span a"),
                    "inn": get_text("span.tender-body__label:has-text('ИНН') + span"),
                    "kpp": get_text("span.tender-body__label:has-text('КПП') + span"),
                    "placement_method": get_text("span.tender-body__label:has-text('Способ размещения') + span"),
                    "submission_date": get_text("span.tender-body__label:has-text('Подача заявок') + span > div"),
                    "contract_date": get_text("span.tender-body__label:has-text('Заключение контракта') + span > div"),
                    "delivery_date": get_text("span.tender-body__label:has-text('Срок поставки') + span > div"),
                }

                # --- Сбор позиций (без изменений) ---
                positions = []
                # ... (остальной код для сбора позиций остается без изменений) ...
                try:
                    positions_header = detail_page.get_by_role("heading", name="Позиции")
                    positions_header.wait_for(state="visible", timeout=10000)
                    logger.info("      Раздел 'Позиции' найден. Начинаю сбор (ограничение по времени 20 сек)...")

                    position_elements_locator = detail_page.locator(
                        ".table-positions > .table-positions-raw > .cell-name > span")
                    total_positions = position_elements_locator.count()
                    start_time = time.time()
                    is_timed_out = False
                    for i in range(total_positions):
                        if time.time() - start_time > 20:
                            logger.warning("      Сбор позиций прерван по таймауту (>20 сек).")
                            positions = ["There are too many positions, check for yourself"]
                            is_timed_out = True
                            break
                        pos_element = position_elements_locator.nth(i)
                        pos_text = pos_element.inner_text().strip()
                        if pos_text:
                            positions.append(pos_text)
                    if not is_timed_out:
                        logger.info(f"      Успешно собрано {len(positions)}/{total_positions} товарных позиций.")
                except PlaywrightTimeoutError:
                    logger.info("      Раздел 'Позиции' на странице не найден.")
                except Exception as e:
                    logger.error(f"      Произошла непредвиденная ошибка при сборе позиций: {e}")
                    positions = ["error while parsing positions"]

                details["positions"] = positions
                tender_data.update(details)
                break

            except Exception as e:
                logger.error(f"      Ошибка при сборе деталей (попытка {attempt + 1}): {e}")
                if detail_page and not detail_page.is_closed():
                    detail_page.close()
                if attempt < max_retries - 1:
                    logger.info("      Пауза перед повторной попыткой...")
                    time.sleep(5)
                else:
                    logger.error(f"      Не удалось собрать детали для {url} после {max_retries} попыток.")

        if detail_page and not detail_page.is_closed():
            detail_page.close()

        return tender_data

    def run(self):
        """Основной цикл работы парсера с умным сбросом фильтров."""
        self.setup()
        all_new_tenders = []
        try:
            # Вводим флаг для отслеживания первого поиска
            is_first_search = True

            # Если слов нет, работаем без них (общий поиск)
            keywords_to_process = KEYWORDS if KEYWORDS else [""]

            for keyword in keywords_to_process:
                try:
                    if keyword:
                        logger.info(f"--- Настройка поиска для ключевого слова: '{keyword}' ---")
                    else:
                        logger.info("--- Работа без ключевых слов (общий поиск) ---")
                        self.page.goto(BASE_URL, wait_until="domcontentloaded", timeout=60000)

                    # Для всех поисков, кроме первого, сбрасываем фильтры
                    if not is_first_search and keyword:
                        logger.info(f"\n--- Сброс фильтров перед поиском по слову '{keyword}' ---")

                        # Ищем кнопку/ссылку сброса
                        reset_button = self.page.locator("a.extsearch-filters-reset-btn").first
                        if reset_button.is_visible(timeout=10000):
                            reset_button.click()
                            # Ждем, пока страница перезагрузится после сброса
                            self.page.wait_for_load_state("networkidle", timeout=60000)
                            logger.info("Фильтры успешно сброшены.")
                            time.sleep(1)
                        else:
                            # Если кнопка сброса не найдена (маловероятно),
                            # на всякий случай просто перезагружаем страницу
                            logger.warning("Кнопка сброса не найдена, перезагружаем страницу поиска.")
                            self.page.goto(BASE_URL, wait_until="domcontentloaded", timeout=60000)
                            time.sleep(1)

                    # Выполняем поиск (функция perform_search больше не содержит page.goto)
                    self.perform_search(keyword)
                    # После первого успешного поиска меняем флаг
                    is_first_search = False

                    # Цикл пагинации
                    page_num = 1
                    while page_num <= MAX_PAGES_PER_KEYWORD:
                        logger.info(f"Обработка страницы {page_num} для ключа '{keyword}'")

                        new_tenders_on_page = self.parse_page(keyword)

                        if not new_tenders_on_page:
                            logger.info("На странице нет новых тендеров, переход к следующему слову.")
                            break

                        all_new_tenders.extend(new_tenders_on_page)
                        for t in new_tenders_on_page:
                            self.existing_urls.add(normalize_url(t['url']))

                        next_button = self.page.get_by_role("link", name="Следующая").first
                        if next_button.is_visible():
                            # === НОВЫЙ БЛОК: Надежный клик с повторной попыткой ===
                            logger.info("Переход на следующую страницу...")
                            navigation_successful = False
                            for attempt in range(2):  # Делаем 2 попытки
                                try:
                                    with self.page.expect_navigation(wait_until="domcontentloaded", timeout=5000):
                                        next_button.click()
                                    navigation_successful = True
                                    logger.info(f"  Переход на страницу {page_num + 1} успешен.")
                                    break  # Если успешно, выходим из цикла попыток
                                except PlaywrightTimeoutError:
                                    logger.warning(
                                        f"  Попытка {attempt + 1}: URL не изменился за 5 сек. Пробую еще раз...")
                                    time.sleep(1)  # Короткая пауза перед повторным кликом

                            if not navigation_successful:
                                logger.error(
                                    "  Не удалось перейти на следующую страницу после 2 попыток. Завершаю пагинацию.")
                                break  # Выходим из цикла while, если обе попытки не удались
                            # === КОНЕЦ НОВОГО БЛОКА ===
                            page_num += 1
                        else:
                            logger.info("Кнопка 'Следующая' не найдена. Завершение для этого ключа.")
                            break
                except Exception as e:
                    logger.error(f"Критическая ошибка при поиске по ключу '{keyword}': {e}")
                    # Устанавливаем флаг в False, чтобы на следующей итерации попытаться сбросить фильтры
                    is_first_search = False
                    continue

            # --- Этап сбора деталей ---
            if all_new_tenders:
                logger.info(f"\n--- Этап 2: Сбор деталей для {len(all_new_tenders)} новых тендеров ---")
                detailed_tenders = []
                for i, tender in enumerate(all_new_tenders, 1):
                    logger.info(f"Обработка {i}/{len(all_new_tenders)}: {tender['title'][:40]}...")
                    updated_tender = self.parse_tender_details(tender)

                    # --- ИЗМЕНЕНИЕ ЗДЕСЬ ---
                    # Добавляем тендер в список, только если он не был пропущен (не None)
                    if updated_tender is not None:
                        detailed_tenders.append(updated_tender)
                    # --- КОНЕЦ ИЗМЕНЕНИЯ ---
                    time.sleep(1)
                all_new_tenders = detailed_tenders

            # --- Этап сохранения ---
            if all_new_tenders:
                logger.info(f"\nСбор завершен. Всего найдено {len(all_new_tenders)} новых тендеров.")
                tenders_for_db = [format_tender_for_db(t) for t in all_new_tenders]
                inserted, _, _ = insert_tender_data(tenders_for_db, SOURCE_NAME)
                logger.info(f"Сохранено в БД: {inserted} новых тендеров.")

                timestamp = datetime.datetime.now().strftime("%y_%m_%d_%H_%M")
                json_file = os.path.join(OUTPUT_DIR, f"tenders_{timestamp}.json")
                excel_file = os.path.join(OUTPUT_DIR, f"tenders_{timestamp}.xlsx")

                with open(json_file, 'w', encoding='utf-8') as f:
                    json.dump(all_new_tenders, f, ensure_ascii=False, indent=4)
                logger.info(f"Результаты сохранены в {json_file}")

                excel_data = []
                for t in all_new_tenders:
                    t_copy = t.copy()
                    t_copy['positions'] = "\n".join(t_copy.get('positions', []))
                    excel_data.append(t_copy)
                pd.DataFrame(excel_data).to_excel(excel_file, index=False)
                logger.info(f"Результаты сохранены в {excel_file}")
            else:
                logger.info("Новых тендеров не найдено.")

        finally:
            self.teardown()


def main():
    logger.info("Запуск парсера rostender.info")
    with sync_playwright() as playwright:
        parser = TenderParser(playwright)
        parser.run()
    logger.info("Парсер rostender.info завершил работу")


if __name__ == "__main__":
    main()