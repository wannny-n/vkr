import asyncio
from playwright.async_api import async_playwright
import json
import pandas as pd
from datetime import datetime
import os
import re
import time
import logging
import sys
from openpyxl.utils import get_column_letter
from dotenv import load_dotenv
from typing import Dict, List, Optional

# --- Настройка импорта и логирования ---
try:
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from db_manager import get_existing_urls_for_source, insert_tender_data
except ImportError:
    print("Не удалось импортировать db_manager. Убедитесь, что он находится в родительской директории.")


    def get_existing_urls_for_source(source_name):
        return []


    def insert_tender_data(data, source_name):
        return 0, 0, len(data)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger('b2b_tender_parser')

def load_keywords():
    try:
        with open(os.path.join(SCRIPT_DIR, '..', 'config', 'keywords.json'), 'r', encoding='utf-8') as f:
            return json.load(f).get('b2b', [])
    except Exception as e:
        logger.error(f"Ошибка загрузки ключевых слов: {e}")
        return []

HARDCODED_KEYWORDS = load_keywords()


# --- Вспомогательные функции ---

def load_and_prepare_cookies(cookie_file_path: str) -> List[Dict]:
    try:
        with open(cookie_file_path, 'r', encoding='utf-8') as f:
            cookies = json.load(f)

        required_fields = ["name", "value", "domain", "path", "expires", "httpOnly", "secure", "sameSite"]
        prepared_cookies = []

        for cookie in cookies:
            if "expirationDate" in cookie:
                cookie["expires"] = cookie.pop("expirationDate")
            if cookie.get("session", False):
                cookie.pop("expires", None)
            filtered_cookie = {k: v for k, v in cookie.items() if k in required_fields}
            prepared_cookies.append(filtered_cookie)
        return prepared_cookies
    except Exception as e:
        logger.error(f"Ошибка при загрузке или обработке куки: {e}")
        return []



def normalize_url(url: str) -> str:
    return url.split('#')[0] if url else url


def is_url_duplicate(url: str, existing_urls: set, processed_tenders: list) -> bool:
    if not url: return True
    normalized_url = normalize_url(url)
    if normalized_url in existing_urls: return True
    for tender in processed_tenders:
        if normalize_url(tender.get('url', '')) == normalized_url:
            return True
    return False


def load_config():
    config = {
        'SOURCE_NAME': 'B2B', 'MAX_PAGES': 5, 'COOKIES': [],
        'BASE_URL': 'https://www.b2b-energo.ru/market/?order_by=1&order_dir=0',
        'LOGIN_URL': 'https://www.b2b-energo.ru/', 'WAIT_TIME': 5, 'HEADLESS': True,
        'B2B_LOGIN': '', 'B2B_PASSWORD': '',
    }
    try:
        config_path = os.path.join(SCRIPT_DIR, '..', 'config', 'parsers_env.json')
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                all_envs = json.load(f)
                source_env = all_envs.get('b2b', {})
                # Обновляем дефолты значениями из JSON
                for k, v in source_env.items():
                    if k in config:
                        if isinstance(config[k], bool):
                            config[k] = str(v).lower() == 'true'
                        elif isinstance(config[k], int):
                            config[k] = int(v)
                        else:
                            config[k] = v
                    else:
                        # Для кастомных ключей типа B2B_LOGIN
                        config[k] = v
    except Exception as e:
        logger.error(f"Ошибка при загрузке JSON конфига: {e}")

    cookie_file_path = os.path.join(SCRIPT_DIR, 'cookie.json')
    if os.path.exists(cookie_file_path):
        config['COOKIES'] = load_and_prepare_cookies(cookie_file_path)
        logger.info(f"Загружено {len(config['COOKIES'])} куки из файла.")

    logger.info(
        f"Конфигурация загружена из JSON: MAX_PAGES={config.get('MAX_PAGES')}, WAIT_TIME={config.get('WAIT_TIME')}, HEADLESS={config.get('HEADLESS')}")
    return config


async def setup_browser(playwright, config):
    browser = await playwright.chromium.launch(headless=config['HEADLESS'])
    context = await browser.new_context(
        user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
    )
    if config['COOKIES']:
        await context.add_cookies(config['COOKIES'])
    page = await context.new_page()
    return browser, page, context


async def save_cookies_to_file(context, cookie_file_path):
    try:
        cookies = await context.cookies()
        with open(cookie_file_path, 'w', encoding='utf-8') as f:
            json.dump(cookies, f, ensure_ascii=False, indent=4)
        logger.info(f"Куки сохранены в файл: {cookie_file_path}")
    except Exception as e:
        logger.error(f"Ошибка при сохранении куки: {e}")


async def perform_login(page, context, config):
    if not config['B2B_LOGIN'] or not config['B2B_PASSWORD']:
        logger.warning("Логин/пароль не указаны. Пропускаем авторизацию.")
        return False
    try:
        logger.info("Начинаем процесс авторизации...")
        await page.goto(config['LOGIN_URL'], wait_until="domcontentloaded")
        await page.click('a#auth_ajax_modal_trigger', timeout=10000)
        await asyncio.sleep(3)
        await page.fill('input[name="login_form[login]"]', config['B2B_LOGIN'], timeout=10000)
        await page.fill('input[name="login_form[password]"]', config['B2B_PASSWORD'], timeout=5000)
        await page.click('button#enter_button', timeout=5000)
        await page.wait_for_function(
            "() => !document.querySelector('.modal') || document.querySelector('.modal').style.display === 'none' || document.querySelector('[data-user-menu]')",
            timeout=10000
        )
        logger.info("Авторизация прошла успешно!")
        await save_cookies_to_file(context, os.path.join(SCRIPT_DIR, 'cookie.json'))
        return True
    except Exception as e:
        logger.error(f"Ошибка при авторизации: {e}")
        return False


async def force_close_modal(page, max_attempts: int = 3):
    """Принудительно закрывает любые модальные окна ТОЛЬКО клавишей Escape."""
    for attempt in range(1, max_attempts + 1):
        try:
            # <<<--- Логирование изменено для ясности
            logger.info(f"Попытка {attempt} закрыть модальное окно клавишей Escape...")

            # Проверяем, есть ли видимое модальное окно
            modal_selector = '.modal, [class*="modal"]'
            modal_handle = await page.query_selector(
                f'{modal_selector}[style*="display: block"], {modal_selector}.show')

            if not modal_handle or not await modal_handle.is_visible():
                logger.info("Видимые модальные окна не найдены.")
                return True

            logger.info(f"Найдено видимое модальное окно. Нажимаем Escape.")

            # <<<--- Удален блок с поиском и кликами по кнопкам.
            # <<<--- Остался только один метод - нажатие клавиши Escape.
            await page.keyboard.press('Escape')
            await asyncio.sleep(1.5)  # Даем время окну закрыться

            # Проверяем, исчезло ли окно
            if not await page.is_visible(modal_selector, timeout=1000):
                logger.info("Модальное окно успешно закрыто через Escape!")
                return True

        except Exception as e:
            logger.debug(f"Ошибка в попытке {attempt} закрыть модальное окно: {e}")
            await asyncio.sleep(1)

    # <<<--- Логирование изменено
    logger.warning(f"Не удалось закрыть модальное окно за {max_attempts} попытки клавишей Escape.")
    return False

async def check_and_close_modals(page, context_name: str = ""):
    """Проверяет и закрывает модальные окна с контекстным логированием."""
    try:
        await asyncio.sleep(1.5)  # Даем время на появление окна
        modal_selector = '.modal, [class*="modal"]'
        if await page.is_visible(modal_selector, timeout=1000):
            context_msg = f" ({context_name})" if context_name else ""
            logger.info(f"Обнаружено модальное окно{context_msg}.")

            try:
                modal_content = await page.locator(modal_selector).text_content(timeout=2000)
                modal_preview = modal_content.replace('\n', ' ').replace('\t', ' ').strip()
                logger.info(f"Содержимое модального окна: {modal_preview[:150]}...")
            except Exception:
                logger.warning("Не удалось прочитать содержимое модального окна.")

            await force_close_modal(page)
    except Exception:
        pass  # Игнорируем ошибку, если модального окна нет


# --- КОНЕЦ ВОЗВРАЩЕННОГО БЛОКА ---

async def perform_single_search(page, keyword: str, wait_time: int): # <<<--- Принимает одно слово (keyword: str)
    try:
        search_query = keyword # <<<--- Запрос теперь - это само слово
        logger.info(f"Поиск по ключевому слову: {search_query}") # <<<--- Логирование изменено

        await page.wait_for_selector('#f_keyword', timeout=10000)
        await page.fill('#f_keyword', search_query)
        await asyncio.sleep(1)
        await page.click('#search_button')
        await page.wait_for_load_state('domcontentloaded')
        await asyncio.sleep(wait_time)

        # Используем обновленную функцию закрытия модальных окон
        await check_and_close_modals(page, "после поиска")

        if await check_no_results_message(page):
            return "no_results"

        return "success"
    except Exception as e:
        logger.error(f"Ошибка при выполнении поиска: {e}")
        return "error"

async def check_no_results_message(page) -> bool:
    try:
        selectors = ['text="нет актуальных торговых процедур"', ':has-text("не найдено результатов")']
        for selector in selectors:
            if await page.is_visible(selector, timeout=1500):
                logger.info("Найдено сообщение об отсутствии результатов.")
                return True
        return not await page.query_selector("tbody tr")
    except:
        return True


# ... Остальные функции (пагинация, парсинг, сохранение) остаются такими же ...

async def get_current_page_number(page) -> int:
    try:
        el = await page.query_selector('.pagi .pagi-list .pagi-item-current')
        return int((await el.inner_text()).strip()) if el else 1
    except:
        return 1


async def get_total_pages_from_pagination(page) -> int:
    try:
        links = await page.query_selector_all('.pagi .pagi-list .pagi-item a')
        nums = [int(await l.inner_text()) for l in links if (await l.inner_text()).isdigit()]
        return max(nums) if nums else 1
    except:
        return 1


async def get_next_page_link(page, current_page: int) -> Optional[str]:
    try:
        next_num = current_page + 1
        links = await page.query_selector_all('.pagi .pagi-list .pagi-item a')
        for link in links:
            if (await link.inner_text()).strip() == str(next_num):
                href = await link.get_attribute('href')
                if href: return f"https://www.b2b-energo.ru{href}" if href.startswith('/') else href
        return None
    except:
        return None


def parse_date(date_str: str) -> Optional[str]:
    if not date_str or not date_str.strip(): return None
    try:
        return datetime.strptime(date_str.strip(), '%d.%m.%Y').strftime('%Y-%m-%d')
    except:
        return None


def extract_tender_info_for_db(tender_data: Dict) -> Dict:
    region = ""
    organizer = tender_data.get('organizer', '')
    if organizer:
        if 'Москва' in organizer or 'московск' in organizer.lower():
            region = 'Москва'
        elif 'СПб' in organizer or 'петербург' in organizer.lower():
            region = 'Санкт-Петербург'
    category = tender_data.get('type', '') or 'Прочее'
    return {
        'tender_id': tender_data.get('id'),

        'tender_name': tender_data.get('title', ''), 'tender_url': tender_data.get('url', ''),
        'end_date': parse_date(tender_data.get('valid_until', '')),
        'start_date': parse_date(tender_data.get('published_date', '')),
        'customer': tender_data.get('organizer', ''), 'region': region, 'category': category,
        'is_relevant': False,
        'found_keywords': tender_data.get('found_keywords', '')
    }


async def parse_tenders_from_page(page, page_num: int) -> List[Dict]:
    tenders = []
    logger.info(f"Обрабатываем страницу {page_num}...")
    try:
        if await check_no_results_message(page): return tenders
        await page.wait_for_selector("tbody tr", timeout=10000)
        rows = await page.query_selector_all("tbody tr")
        logger.info(f"На странице {page_num} найдено {len(rows)} строк.")
        for row in rows:
            try:
                title_el = await row.query_selector("td:nth-child(1) a")
                full_title = await title_el.inner_text() if title_el else ""
                href = await title_el.get_attribute("href") if title_el else ""
                tender_url = f"https://www.b2b-energo.ru{href}" if href and href.startswith("/") else href
                tender_number, tender_type = "", ""
                match = re.search(r'^(.*?)\s*№\s*(\d+)', full_title)
                if match: tender_type, tender_number = match.groups()
                organizer = await (await row.query_selector("td:nth-child(2) a")).inner_text()
                published_date = await (await row.query_selector("td:nth-child(3)")).inner_text()
                valid_until = await (await row.query_selector("td:nth-child(4)")).inner_text()
                tenders.append({
                    "id": tender_number.strip(), "type": tender_type.strip(), "title": full_title,
                    "url": tender_url, "organizer": organizer, "published_date": published_date,
                    "valid_until": valid_until, "page": page_num,
                })
            except Exception as e:
                logger.error(f"Ошибка при обработке строки тендера: {e}")
    except Exception as e:
        logger.error(f"Ошибка при обработке страницы {page_num}: {e}")
    return tenders


async def get_tender_details(page, tender: Dict, wait_time: int) -> Dict:
    try:
        logger.info(f"Получение деталей для тендера №{tender.get('id', '?')}")
        await page.goto(tender['url'], wait_until="domcontentloaded")
        await asyncio.sleep(wait_time)
        details = {}
        price, customer = "Не указана", "Не указан"
        await page.wait_for_selector("table tbody tr", timeout=10000)
        rows = await page.query_selector_all("table tbody tr")
        for row in rows:
            cells = await row.query_selector_all("td")
            if len(cells) >= 2:
                field_name = (await cells[0].inner_text()).replace(":", "").strip().lower()
                field_value = await cells[1].inner_text()
                if "стоимость" in field_name: price = field_value.strip()
                if "заказчик" in field_name: customer = field_value.strip()
                details[field_name.replace(" ", "_")] = field_value
        details.update({'price': price, 'customer': customer, 'purchasing_positions': []})
        return details
    except Exception as e:
        logger.error(f"Критическая ошибка при получении деталей тендера {tender['url']}: {e}")
        return {}


async def save_results(tenders, json_file, excel_file):
    try:
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(tenders, f, ensure_ascii=False, indent=4)
        logger.info(f"Данные сохранены в JSON: {json_file}")
        df = pd.DataFrame(tenders)
        with pd.ExcelWriter(excel_file, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Тендеры')
            ws = writer.sheets['Тендеры']
            for i, col in enumerate(df.columns):
                max_len = max(df[col].astype(str).map(len).max(), len(str(col)))
                ws.column_dimensions[get_column_letter(i + 1)].width = min(max_len + 2, 50)
        logger.info(f"Данные сохранены в Excel: {excel_file}")
    except Exception as e:
        logger.error(f"Ошибка при сохранении результатов: {e}")


async def parse_b2b_energo_tenders(source_name: str = "B2B") -> Dict:
    config = load_config()
    results_folder = os.path.join(SCRIPT_DIR, "parsed_tenders")
    os.makedirs(results_folder, exist_ok=True)
    dt_str = datetime.now().strftime("%Y_%m_%d_%H_%M")
    json_file = os.path.join(results_folder, f"tenders_{dt_str}.json")
    excel_file = os.path.join(results_folder, f"tenders_{dt_str}.xlsx")
    all_tenders, new_tenders_for_db = [], []
    try:
        urls = get_existing_urls_for_source(source_name)
        existing_urls = set(normalize_url(u) for u in urls)
        logger.info(f"Найдено {len(existing_urls)} URL в БД.")
    except Exception as e:
        logger.error(f"Не удалось получить URL из БД: {e}. Проверка дублей из БД отключена.")
        existing_urls = set()

    async with async_playwright() as p:
        browser, page, context = await setup_browser(p, config)
        try:
            logger.info("ЭТАП 0: Авторизация")
            await perform_login(page, context, config)

            logger.info("ЭТАП 1: Поиск по ключевым словам")
            
            # Если слов нет, работаем без них (общий поиск)
            keywords_to_process = HARDCODED_KEYWORDS if HARDCODED_KEYWORDS else [""]
            
            for keyword_index, keyword in enumerate(keywords_to_process, 1):
                if keyword:
                    logger.info(f"--- Обрабатываем ключевое слово {keyword_index}/{len(keywords_to_process)}: '{keyword}' ---")
                else:
                    logger.info("--- Работа без ключевых слов (общий поиск) ---")
                
                await page.goto(config['BASE_URL'], wait_until="domcontentloaded")
                await check_and_close_modals(page, "на базовой странице")

                # <<<--- Вызов функции поиска с одним словом 'keyword'
                if await perform_single_search(page, keyword, config['WAIT_TIME']) != "success":
                    continue

                page_num = 1
                while page_num <= config['MAX_PAGES']:
                    try:
                        current_page = await get_current_page_number(page)
                        # <<<--- Логирование изменено
                        logger.info(f"Ключевое слово '{keyword}', страница {page_num} (факт: {current_page})")
                        page_tenders = await parse_tenders_from_page(page, current_page)
                        if not page_tenders: break

                        for tender in page_tenders:
                            if not is_url_duplicate(tender.get('url'), existing_urls, all_tenders):
                                # <<<--- Сохраняем конкретное ключевое слово, которое нашло тендер
                                tender['found_keywords'] = keyword
                                all_tenders.append(tender)
                                logger.info(f"Новый тендер: {tender.get('title', 'Без названия')}")

                        total_pages = await get_total_pages_from_pagination(page)
                        if page_num >= config['MAX_PAGES'] or current_page >= total_pages: break
                        next_page_url = await get_next_page_link(page, current_page)
                        if not next_page_url: break

                        page_num += 1
                        await page.goto(next_page_url, wait_until="domcontentloaded")
                        await asyncio.sleep(config['WAIT_TIME'])
                    except Exception as e:
                        logger.error(f"Ошибка при обработке страницы {page_num}: {e}")
                        break
                await asyncio.sleep(2)

            if all_tenders:
                logger.info(f"Собрано {len(all_tenders)} новых тендеров. Получаем детали...")
                for i, tender in enumerate(all_tenders, 1):
                    logger.info(f"Детали тендера {i}/{len(all_tenders)}")
                    details = await get_tender_details(page, tender, config['WAIT_TIME'])
                    tender.update(details)
                    new_tenders_for_db.append(extract_tender_info_for_db(tender))

                if new_tenders_for_db:
                    logger.info("Сохранение в БД...")
                    try:
                        inserted, updated, skipped = insert_tender_data(new_tenders_for_db, source_name)
                        logger.info(f"Сохранено: добавлено {inserted}, обновлено {updated}, пропущено {skipped}")
                    except Exception as e:
                        logger.error(f"Ошибка при сохранении в БД: {e}")

                logger.info("Сохранение в файлы...")
                await save_results(all_tenders, json_file, excel_file)
        except Exception as e:
            logger.critical(f"Критическая ошибка: {e}", exc_info=True)
        finally:
            await browser.close()
    return {
        "json_file": json_file if all_tenders else None, "excel_file": excel_file if all_tenders else None,
        "tenders_count": len(all_tenders), "new_tenders_count": len(new_tenders_for_db)
    }


def main():
    source_name = os.getenv('SOURCE_NAME', 'B2B')
    logger.info(f"Парсинг b2b-energo.ru для источника: {source_name}")
    result = asyncio.run(parse_b2b_energo_tenders(source_name))
    logger.info("Парсинг завершен.")
    logger.info(f"Всего новых тендеров: {result.get('tenders_count', 0)}")
    if result.get('json_file'):
        logger.info(f"Результаты: {result['json_file']} и {result['excel_file']}")
    else:
        logger.info("Новых тендеров не найдено.")


if __name__ == "__main__":
    main()