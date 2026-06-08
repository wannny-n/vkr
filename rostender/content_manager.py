import os
import json
import logging
import zipfile
import time
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, Page, Playwright, TimeoutError as PlaywrightTimeoutError
import glob

# --- Настройка директорий и логирования ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PARSED_DIR = os.path.join(SCRIPT_DIR, 'parsed_tenders')
DOWNLOAD_DIR = os.path.join(SCRIPT_DIR, 'downloaded_files')
LOGS_DIR = os.path.join(SCRIPT_DIR, 'logs')
os.makedirs(DOWNLOAD_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

# --- Настройка ---
load_dotenv()
USER_AGENT = os.getenv('USER_AGENT',
                       'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
HEADLESS = os.getenv('HEADLESS', 'false').lower() == 'true'
ROSTENDER_LOGIN = os.getenv("ROSTENDER_LOGIN")
ROSTENDER_PASSWORD = os.getenv("ROSTENDER_PASSWORD")

# --- Логирование ---
log_file = os.path.join(LOGS_DIR, f'content_manager_{time.strftime("%Y%m%d_%H%M%S")}.log')
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s',
                    handlers=[logging.FileHandler(log_file, encoding='utf-8'), logging.StreamHandler()])
logger = logging.getLogger('content_manager')


class ContentManager:
    def __init__(self, playwright: Playwright):
        self.playwright = playwright
        self.browser = None
        self.context = None
        self.page = None
        self.tenders = []

    def login(self):
        if not ROSTENDER_LOGIN or not ROSTENDER_PASSWORD:
            logger.info("Пропускаем авторизацию, так как данные не указаны.")
            return
        logger.info("--- Этап: Авторизация на RosTender ---")
        try:
            self.page.goto("https://rostender.info/login", wait_until="domcontentloaded", timeout=60000)
            self.page.get_by_role("textbox", name="Логин или E-mail").fill(ROSTENDER_LOGIN)
            self.page.get_by_role("textbox", name="Пароль").fill(ROSTENDER_PASSWORD)
            self.page.get_by_role("button", name="Войти").click()
            logger.info("✅ Авторизация прошла успешно!")
        except Exception as e:
            logger.error(f"❌ Ошибка при авторизации: {e}")

    def setup(self):
        self.browser = self.playwright.chromium.launch(headless=HEADLESS)
        self.context = self.browser.new_context(user_agent=USER_AGENT, accept_downloads=True)
        self.page = self.context.new_page()
        self.login()

    def teardown(self):
        if self.browser:
            self.browser.close()

    def load_tenders(self):
        """Загружает данные из самого свежего JSON-файла."""
        try:
            json_files = glob.glob(os.path.join(PARSED_DIR, "tenders_*.json"))
            if not json_files:
                logger.error(f"Не найдены JSON-файлы в директории {PARSED_DIR}.")
                return False

            latest_file = max(json_files, key=os.path.getmtime)
            logger.info(f"Используется последний файл: {latest_file}")

            with open(latest_file, 'r', encoding='utf-8') as f:
                self.tenders = json.load(f)
            logger.info(f"Загружено {len(self.tenders)} тендеров.")
            return True
        except Exception as e:
            logger.error(f"Ошибка при загрузке данных тендеров: {e}")
            return False

    def download_files_for_tender(self, tender: dict):
        """Скачивает все файлы для одного тендера."""
        tender_id = tender.get('id') or tender.get('title', 'unknown_tender')[:20].replace(" ", "_")
        url = tender.get('url')
        if not url:
            logger.warning(f"Пропуск тендера {tender_id}: отсутствует URL")
            return

        tender_dir = os.path.join(DOWNLOAD_DIR, f"tender_{tender_id}")
        os.makedirs(tender_dir, exist_ok=True)

        page = self.context.new_page()
        try:
            logger.info(f"  -> Переход на страницу тендера: {url}")
            page.goto(url, wait_until="networkidle", timeout=60000)

            archive_button = page.get_by_role("button", name="Скачать одним архивом")

            if archive_button.is_visible(timeout=5000):
                # --- Сценарий 1: Скачивание архива ---
                logger.info("  Найдена кнопка 'Скачать одним архивом'.")
                with page.expect_download() as download_info:
                    archive_button.click()
                download = download_info.value

                archive_path = os.path.join(tender_dir, download.suggested_filename)
                download.save_as(archive_path)
                logger.info(f"  Архив скачан: {archive_path}")

                try:
                    with zipfile.ZipFile(archive_path, 'r') as zip_ref:
                        zip_ref.extractall(tender_dir)
                    logger.info(f"  Архив успешно распакован в {tender_dir}")
                    os.remove(archive_path)  # Удаляем zip после распаковки
                except Exception as e:
                    logger.error(f"  Ошибка при распаковке архива: {e}")
            else:
                # --- Сценарий 2: Скачивание отдельных файлов ---
                logger.info("  Кнопка архива не найдена, ищем отдельные файлы.")
                file_elements = page.locator(".tender-files__item").all()
                if not file_elements:
                    logger.warning("  На странице не найдено файлов для скачивания.")
                    return

                logger.info(f"  Найдено {len(file_elements)} файлов для скачивания.")
                for file_element in file_elements:
                    try:
                        file_title = file_element.locator(".title").inner_text()
                        download_link = file_element.locator("a.tender-files__download")

                        if download_link.count() > 0:
                            with page.expect_download() as download_info:
                                download_link.click()
                            download = download_info.value

                            file_path = os.path.join(tender_dir, download.suggested_filename or file_title)
                            download.save_as(file_path)
                            logger.info(f"    - Скачан файл: {file_path}")
                            time.sleep(1)  # Пауза между скачиваниями
                        else:
                            logger.warning(f"    - Не найдена кнопка скачивания для файла: {file_title}")
                    except Exception as e:
                        logger.error(f"    - Ошибка при скачивании отдельного файла: {e}")

        except Exception as e:
            logger.error(f"Ошибка при обработке страницы тендера {tender_id}: {e}")
        finally:
            page.close()

    def run(self):
        """Основной цикл работы менеджера контента."""
        if not self.load_tenders():
            return

        self.setup()
        try:
            logger.info(f"\n--- Начинаем обработку и скачивание файлов для {len(self.tenders)} тендеров ---")
            for i, tender in enumerate(self.tenders, 1):
                logger.info(
                    f"\nОбработка тендера {i}/{len(self.tenders)}: {tender.get('title', 'Без названия')[:50]}...")
                self.download_files_for_tender(tender)
                time.sleep(2)  # Пауза между тендерами
        finally:
            self.teardown()


def main():
    logger.info("Запуск Content Manager для rostender.info")
    with sync_playwright() as playwright:
        manager = ContentManager(playwright)
        manager.run()
    logger.info("Content Manager для rostender.info завершил работу")


if __name__ == "__main__":
    main()