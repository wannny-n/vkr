
import os
import sys
import time
import logging
import json
import pandas as pd
from datetime import datetime
import re # Импортируем модуль для регулярных выражений
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from dotenv import load_dotenv
from openpyxl.utils import get_column_letter

try:
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from db_manager import get_existing_urls_for_source, insert_tender_data
    logging.info("Модуль db_manager успешно импортирован.")
except ImportError:
    logging.warning("Не удалось импортировать db_manager. Убедитесь, что он находится в родительской директории.")
    logging.warning("Парсер будет работать без сохранения в БД и без проверки на дубликаты из БД.")
    def get_existing_urls_for_source(source_name): return []
    def insert_tender_data(data, source_name): return 0, 0, len(data)

# --- Настройка ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

def load_parser_config():
    config = {
        'TENDERPRO_LOGIN': 'info@krus-zapad.ru',
        'TENDERPRO_PASSWORD': '',
        'HEADLESS': True
    }
    try:
        config_path = os.path.join(SCRIPT_DIR, '..', 'config', 'parsers_env.json')
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                all_envs = json.load(f)
                source_env = all_envs.get('tenderpro', {})
                for k, v in source_env.items():
                    if k in config:
                        if isinstance(config[k], bool):
                            config[k] = str(v).lower() == 'true'
                        else:
                            config[k] = v
                    else:
                        config[k] = v
    except Exception as e:
        print(f"Ошибка при загрузке JSON конфига: {e}")
    return config

PARSER_CONFIG = load_parser_config()
URL = "https://www2.tender.pro/"
USERNAME = PARSER_CONFIG.get("TENDERPRO_LOGIN")
PASSWORD = PARSER_CONFIG.get("TENDERPRO_PASSWORD")
HEADLESS = PARSER_CONFIG.get('HEADLESS', True)

if not USERNAME or not PASSWORD:
    logging.warning("Логин (TENDERPRO_LOGIN) или пароль (TENDERPRO_PASSWORD) не заданы в конфиге!")

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def load_keywords(key):
    try:
        import os, json
        script_dir = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(script_dir, '..', 'config', 'keywords.json'), 'r', encoding='utf-8') as f:
            return json.load(f).get(key, [])
    except Exception as e:
        logging.error(f"Ошибка загрузки ключевых слов: {e}")
        return []

KEYWORDS_FOR_TENDER_NAME = load_keywords('tenderpro_name')
KEYWORDS_FOR_GOODS_NAME = load_keywords('tenderpro_goods')

def normalize_url(url: str) -> str:
    """(НОВАЯ ФУНКЦИЯ) Очищает URL от сессионных параметров типа sid."""
    if not url:
        return ""
    match = re.search(r'(tenderid=\d+)', url)
    if match:
        base_url = "https://www2.tender.pro/view_tender.shtml"
        tender_id_part = match.group(1)
        return f"{base_url}?{tender_id_part}"
    return url

def format_tender_for_db(tender_data):
    start_date_db = tender_data.get('start_date')[:10] if tender_data.get('start_date') else None
    end_date_db = tender_data.get('end_date')[:10] if tender_data.get('end_date') else None
    region = tender_data.get('detailed_info', {}).get('Заказчик-регион', None)
    if region: region = region.split(' ', 1)[-1].strip() if ' ' in region else region
    category = tender_data.get('detailed_info', {}).get('Раздел', None)
    return {
        'tender_id': tender_data.get('id'),
        'id': tender_data.get('id'), 'source': tender_data.get('source'),
        'tender_name': tender_data.get('tender_name'),
        'tender_url': normalize_url(tender_data.get('tender_url')),
        'end_date': end_date_db, 'start_date': start_date_db, 'customer': tender_data.get('customer'),
        'region': region, 'category': category, 'tender_price': None,
        'price_currency': tender_data.get('detailed_info', {}).get('Валюта', None),
        'ai_comment': None, 'found_keywords': tender_data.get('found_keywords'),
        'parsed_at': tender_data.get('parsed_at')
    }

def parse_tender_date(date_str):
    if not date_str: return None
    try: return datetime.strptime(date_str.strip(), '%d.%m.%Y %H:%M').isoformat()
    except ValueError:
        try: return datetime.strptime(date_str.strip(), '%d.%m.%Y').isoformat()
        except ValueError: return None

def parse_tender_row(row, keyword):
    try:
        name_wrapper = row.locator("div.tender__name-wrapper")
        name_element = name_wrapper.locator("a.link._black2")
        tender_id_text = row.locator("td.tender__id").inner_text(timeout=5000).strip()
        return {
            'id': tender_id_text, 'source': "TenderPro", 'tender_name': name_element.inner_text().strip(),
            'tender_url': "https://www2.tender.pro" + name_element.get_attribute("href"),
            'end_date': parse_tender_date(row.locator("td.tender__untill").inner_text()),
            'start_date': parse_tender_date(row.locator("td").nth(2).inner_text()),
            'customer': row.locator("td.tender__company a").inner_text().strip(),
            'region': None, 'category': None, 'tender_price': None, 'price_currency': None,
            'ai_comment': None, 'found_keywords': keyword, 'parsed_at': datetime.now().isoformat(),
            'detailed_info': {}, 'goods': []
        }
    except Exception as e:
        logging.error(f"  Ошибка при парсинге строки тендера: {e}.")
        return None

def save_results(tenders, json_file, excel_file):
    try:
        for tender in tenders: tender['goods_str'] = "\n".join(tender.get('goods', []))
        with open(json_file, 'w', encoding='utf-8') as f: json.dump(tenders, f, ensure_ascii=False, indent=4)
        logging.info(f"Данные сохранены в JSON: {json_file}")
        df_data = [{k: v for k, v in t.items() if k != 'goods'} for t in tenders]
        df = pd.DataFrame(df_data).rename(columns={"goods_str": "Товары"})
        with pd.ExcelWriter(excel_file, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Тендеры')
            ws = writer.sheets['Тендеры']
            for i, col in enumerate(df.columns):
                max_len = max(df[col].astype(str).map(len).max(), len(str(col)))
                ws.column_dimensions[get_column_letter(i + 1)].width = min(max_len + 2, 70)
        logging.info(f"Данные сохранены в Excel: {excel_file}")
    except Exception as e: logging.error(f"Ошибка при сохранении результатов: {e}")


# tenderpro_parser.py

def get_tender_details(context, tender_url):
    """(ИСПРАВЛЕНО) Открывает новую вкладку, собирает детали и ОГРАНИЧИВАЕТ сбор товаров до 20 позиций. Поддерживает старый и новый дизайн TenderPro."""
    logging.info(f"    -> Сбор деталей для: {tender_url}")
    details, goods = {}, []
    detail_page = None
    try:
        detail_page = context.new_page()
        detail_page.goto(tender_url, wait_until="load", timeout=45000)

        # Ждем загрузки любого из возможных вариантов: старая форма, форма логина, или новый заголовок
        try:
            detail_page.wait_for_selector("#tenderForm, form#authorization, h2:has-text('Общая информация')", state="visible", timeout=20000)
        except PlaywrightTimeoutError:
            logging.warning("      Не удалось дождаться основного контента страницы деталей. Возможно, страница имеет неизвестный формат.")

        login_form = detail_page.locator("form#authorization")
        if login_form.is_visible():
            logging.warning("      Сессия истекла. Выполняю повторную авторизацию во вкладке...")
            login_form.locator("#login").fill(USERNAME)
            login_form.locator("#psw").fill(PASSWORD)
            login_form.get_by_role("button", name="Войти").click()
            detail_page.wait_for_selector("#tenderForm, h2:has-text('Общая информация')", state="visible", timeout=20000)
            logging.info("      Контент успешно загружен.")

        # --- СТАРЫЙ ДИЗАЙН ---
        if detail_page.locator("#tenderForm").count() > 0:
            info_table = detail_page.locator("#tenderForm table").first
            for row in info_table.locator("tr").all():
                cells = row.locator("td").all()
                if len(cells) >= 2:
                    header_element = cells[0].locator("b nobr")
                    if header_element.count() == 1:
                        header = header_element.inner_text().replace(':', '').strip()
                        value = cells[1].inner_text().strip()
                        if header: details[header] = value

            goods_tab = detail_page.locator('a:has-text("Товары")')
            if goods_tab.count() > 0:
                goods_tab.click()
                goods_table = detail_page.locator("#PositionsTable")
                goods_table.wait_for(state="visible", timeout=15000)

                goods_rows = goods_table.locator("tbody tr[id]").all()
                total_goods_found = len(goods_rows)

                for grow in goods_rows:
                    good_name = grow.locator("td").nth(1).inner_text().strip()
                    if good_name:
                        goods.append(good_name)

                    # Проверяем, не достигли ли мы лимита в 20 товаров
                    if len(goods) >= 20:
                        break  # <-- Прерываем цикл

                logging.info(f"      Собрано {len(goods)}/{total_goods_found} товарных позиций (старый дизайн).")
            else:
                logging.warning("      Вкладка 'Товары' не найдена.")

        # --- НОВЫЙ ДИЗАЙН ---
        else:
            # Извлечение деталей через JS
            extract_details_js = """() => {
                let d = {};
                document.querySelectorAll("div, p, span, li").forEach(el => {
                    let t = el.innerText || "";
                    if (t.includes("Дата создания:") && t.length < 50) d["Дата создания"] = t.replace("Дата создания:", "").trim();
                    if (t.includes("Валюта конкурса:") && t.length < 50) d["Валюта"] = t.replace("Валюта конкурса:", "").trim();
                    if (t.includes("Организатор конкурса:") && t.length < 100) d["Организатор"] = el.nextElementSibling ? el.nextElementSibling.innerText.trim() : "";
                    if (t.includes("Заказчик:") && t.length < 100) d["Заказчик"] = el.nextElementSibling ? el.nextElementSibling.innerText.trim() : "";
                    if (t.includes("Заказчик-регион:") && t.length < 100) d["Заказчик-регион"] = t.replace("Заказчик-регион:", "").trim();
                });
                return d;
            }"""
            details = detail_page.evaluate(extract_details_js)
            
            # Извлечение товаров через JS
            extract_goods_js = """() => {
                let g = [];
                let h2s = Array.from(document.querySelectorAll("h2"));
                let goodsH2 = h2s.find(el => el.innerText.trim() === "Товары");
                if (goodsH2) {
                    let parent = goodsH2.parentElement.parentElement;
                    if (parent) {
                        parent.querySelectorAll("div.table-history-row").forEach(row => {
                            // Пропускаем строки заголовков
                            if (row.classList.contains("_header") || row.classList.contains("_caption")) return;
                            let cols = row.querySelectorAll("div.table-history-col");
                            if (cols.length >= 2) {
                                g.push(cols[1].innerText.trim());
                            }
                        });
                    }
                }
                return g;
            }"""
            goods_list = detail_page.evaluate(extract_goods_js)
            goods = goods_list[:20] # Ограничение 20 товаров
            logging.info(f"      Собрано {len(goods)}/{len(goods_list)} товарных позиций (новый дизайн).")

    except Exception as e:
        logging.error(f"      Ошибка при сборе деталей/товаров: {e}")
    finally:
        if detail_page:
            detail_page.close()
    return details, goods


def search_and_collect(page, all_collected_tenders, seen_urls, keyword):
    page_num = 1
    while True:
        logging.info(f"-> Обработка страницы {page_num} результатов...")

        no_results_text = page.get_by_text("По вашему запросу ничего не найдено")
        no_data_row = page.locator('tr:has-text("Нет данных")')
        if no_results_text.is_visible(timeout=5000) or no_data_row.is_visible(timeout=1000):
            logging.info("  Результатов не найдено. Завершаю поиск по этому ключу.")
            break

        tender_rows_locator = page.locator("tr.table-stat__row:has(td)")
        try:
            tender_rows_locator.first.wait_for(state="visible", timeout=15000)
        except PlaywrightTimeoutError:
            logging.warning("  На странице не найдено ни одной строки с тендерами.")
            break

        # === НОВЫЙ БЛОК: СЧЕТЧИК И ЛОГИКА ОСТАНОВКИ ===
        new_tenders_on_this_page = 0

        for row in tender_rows_locator.all():
            tender_data = parse_tender_row(row, keyword)
            if tender_data:
                normalized_url = normalize_url(tender_data['tender_url'])
                if normalized_url not in seen_urls:
                    logging.info(f"  ++ Найден новый: {tender_data['tender_name'][:50]}...")
                    all_collected_tenders.append(tender_data)
                    seen_urls.add(normalized_url)
                    new_tenders_on_this_page += 1  # Увеличиваем счетчик

        # Проверяем, были ли на этой странице новые тендеры
        if new_tenders_on_this_page == 0:
            logging.info("  На этой странице не найдено новых тендеров. Прекращаю пагинацию для этого ключевого слова.")
            break  # <-- ВЫХОДИМ ИЗ ЦИКЛА while True

        # === КОНЕЦ НОВОГО БЛОКА ===

        next_page_button = page.get_by_role("main").get_by_role("link").filter(has_text=re.compile(r"^$")).first
        if next_page_button.is_visible():
            logging.info("  Переход на следующую страницу...")
            next_page_button.click()
            page.wait_for_load_state("networkidle", timeout=45000)
            page_num += 1
        else:
            logging.info("  Кнопка 'следующая страница' не найдена. Это последняя страница.")
            break

def run_automated_search():
    SOURCE_NAME = "TenderPro"
    try:
        db_urls = get_existing_urls_for_source(SOURCE_NAME)
        seen_urls = {normalize_url(url) for url in db_urls} # <-- ИЗМЕНЕНИЕ
        logging.info(f"Найдено {len(seen_urls)} уникальных (нормализованных) URL в БД для источника '{SOURCE_NAME}'.")
    except Exception as e:
        logging.error(f"Не удалось получить URL из БД: {e}. Проверка на дубли из БД отключена.")
        seen_urls = set()
    all_collected_tenders = []
    results_folder, dt_str = os.path.join(SCRIPT_DIR, "parsed_tenders"), datetime.now().strftime("%Y_%m_%d_%H_%M")
    os.makedirs(results_folder, exist_ok=True)
    json_file, excel_file = os.path.join(results_folder, f"tenders_{dt_str}.json"), os.path.join(results_folder, f"tenders_{dt_str}.xlsx")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS, slow_mo=100)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        try:
            logging.info("--- Этап 1: Авторизация ---")
            page.goto(URL, wait_until="load", timeout=60000)
            page.locator("footer").wait_for(state="visible", timeout=30000)
            desktop_button = page.get_by_role("link", name="Войти").first
            mobile_icon = page.locator("div:nth-child(4) > .link")
            any_login_button = desktop_button.or_(mobile_icon)
            any_login_button.wait_for(state="attached", timeout=10000)
            any_login_button.evaluate("element => element.click()")
            login_field = page.get_by_role("textbox", name="Логин:")
            login_field.wait_for(state="visible", timeout=10000)
            login_field.fill(USERNAME)
            page.locator('input[name="usetenderpassword"]').fill(PASSWORD)
            page.get_by_role("button", name="Войти").click()
            try:
                page.wait_for_url(lambda url: url != URL and "forgot" not in url, timeout=15000)
                logging.info("Вход выполнен успешно!")
            except PlaywrightTimeoutError:
                error_locator = page.locator(".error-text").first
                if error_locator.is_visible(timeout=3000) and "Неверный логин или пароль" in error_locator.inner_text():
                    raise Exception("АВТОРИЗАЦИЯ НЕ УДАЛАСЬ: Неверный логин или пароль.")
                else: raise
            
            # Переходим напрямую на страницу поиска тендеров, так как селекторы меню часто меняются
            page.goto(f"{URL.rstrip('/')}/api/tenders/list")
            page.locator("#tender_name_id").wait_for(state="visible", timeout=45000)
            search_types = {
                "НАЗВАНИЮ ТЕНДЕРА": (KEYWORDS_FOR_TENDER_NAME, "#tender_name_id"),
                "НАЗВАНИЮ ТОВАРА": (KEYWORDS_FOR_GOODS_NAME, "#good_name_id")
            }
            clear_all_button = page.locator('button.cleanFilterBtn:has-text("Очистить")')
            for search_name, (keywords_list, input_selector) in search_types.items():
                logging.info(f"\n--- Этап: Поиск по {search_name} ---")
                
                # Если список слов пуст, пропускаем этот тип поиска (так как он требует ввода в инпут)
                if not keywords_list:
                    logging.info(f"Список ключевых слов для '{search_name}' пуст.")
                    continue

                for keyword in keywords_list:
                    logging.info(f"\n[ Поиск: '{keyword}' ]")
                    page.locator(input_selector).click()
                    page.locator(input_selector).fill(keyword)
                    page.locator(input_selector).press("Enter")
                    page.wait_for_load_state("networkidle", timeout=45000)
                    search_and_collect(page, all_collected_tenders, seen_urls, keyword)
                    if clear_all_button.is_visible(timeout=5000):
                        clear_all_button.click()
                        page.wait_for_load_state("networkidle", timeout=45000)
            if all_collected_tenders:
                logging.info(f"\n--- Этап 4: Сбор деталей для {len(all_collected_tenders)} новых тендеров ---")
                for i, tender in enumerate(all_collected_tenders, 1):
                    logging.info(f"Обработка {i}/{len(all_collected_tenders)}: {tender['tender_name'][:40]}...")
                    details, goods = get_tender_details(context, tender['tender_url'])
                    tender['detailed_info'] = details
                    tender['goods'] = goods
                    time.sleep(1)
            if all_collected_tenders:
                logging.info(f"\n--- Этап 5: Сохранение в Базу Данных ---")
                tenders_for_db = [format_tender_for_db(t) for t in all_collected_tenders]
                try:
                    inserted, updated, skipped = insert_tender_data(tenders_for_db, SOURCE_NAME)
                    logging.info(f"Сохранено в БД: добавлено {inserted}, обновлено {updated}, пропущено {skipped}.")
                except Exception as e:
                    logging.error(f"Ошибка при сохранении в БД: {e}")
            logging.info(f"\n--- СБОР ДАННЫХ ЗАВЕРШЕН ---")
            if all_collected_tenders:
                logging.info(f"Всего собрано новых уникальных тендеров: {len(all_collected_tenders)}")
                save_results(all_collected_tenders, json_file, excel_file)
            else: logging.warning("Новых уникальных тендеров не найдено.")
            time.sleep(5)
        except Exception as e:
            logging.error(f"Произошла непредвиденная ошибка: {e}", exc_info=True)
            page.screenshot(path="error_screenshot_final.png")
            return False
        finally:
            if 'browser' in locals() and browser.is_connected():
                browser.close()
    return True

if __name__ == "__main__":
    run_automated_search()