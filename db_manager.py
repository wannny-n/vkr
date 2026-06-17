import sqlite3
import logging
import pandas as pd
from typing import Set, List, Dict, Any
from datetime import datetime, timedelta
import traceback
import os
from dotenv import load_dotenv

load_dotenv()

# Путь к файлу базы данных SQLite
# Получаем путь к папке KRUZ, даже если запускаем из tgbot
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "tender_data.sqlite3")

# Создаем директорию для логов если её нет
LOGS_DIR = 'logs'
os.makedirs(LOGS_DIR, exist_ok=True)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(LOGS_DIR, 'db_manager.log'), encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("DB_MANAGER")

def connect_db():
    """Устанавливает соединение с базой данных SQLite."""
    try:
        # Увеличиваем timeout до 20 секунд для предотвращения ошибок блокировки при параллельном доступе
        conn = sqlite3.connect(DB_PATH, timeout=20, detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES)
        conn.row_factory = sqlite3.Row
        return conn
    except Exception as e:
        logger.error(f"Ошибка подключения к базе данных: {e}")
        return None

def create_table_if_not_exists():
    """Создает таблицу tenders с новой структурой."""
    conn = None
    try:
        conn = connect_db()
        if conn:
            cur = conn.cursor()
            # Создаем таблицу
            cur.execute("""
            CREATE TABLE IF NOT EXISTS tenders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                tender_id TEXT,
                tender_name TEXT NOT NULL,
                tender_url TEXT NOT NULL,
                end_date DATE,
                start_date DATE,
                customer TEXT,
                region TEXT,
                category TEXT,
                tender_price TEXT,
                price_currency TEXT,
                is_relevant BOOLEAN DEFAULT 0,
                ai_comment TEXT,
                found_keywords TEXT,
                parsed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                sent_to_telegram BOOLEAN DEFAULT 0,
                UNIQUE(tender_url, source)
            );
            """)
            # Создаем индексы для оптимизации
            cur.execute("CREATE INDEX IF NOT EXISTS idx_tenders_tender_id ON tenders (tender_id);")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_tenders_url_source ON tenders (tender_url, source);")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_tenders_parsed_at ON tenders (parsed_at);")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_tenders_is_relevant ON tenders (is_relevant);")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_tenders_source ON tenders (source);")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_tenders_sent_to_telegram ON tenders (sent_to_telegram);")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_tenders_found_keywords ON tenders (found_keywords);")
            
            # Создаем таблицу товаров для КП
            cur.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                unit TEXT NOT NULL,
                price REAL NOT NULL
            );
            """)
            
            conn.commit()
            logger.info("Таблица 'tenders' и 'products' созданы/обновлены успешно.")
    except Exception as e:
        logger.error(f"Ошибка при создании/обновлении таблицы: {e}")
        logger.error(traceback.format_exc())
    finally:
        if conn:
            conn.close()

def add_tender_id_column_if_not_exists():
    """Добавляет колонку tender_id, если она еще не существует."""
    conn = None
    try:
        conn = connect_db()
        if conn:
            cur = conn.cursor()
            cur.execute("PRAGMA table_info(tenders);")
            columns = [row[1] for row in cur.fetchall()]
            if 'tender_id' not in columns:
                cur.execute("ALTER TABLE tenders ADD COLUMN tender_id TEXT;")
                cur.execute("CREATE INDEX IF NOT EXISTS idx_tenders_tender_id ON tenders (tender_id);")
                conn.commit()
                logger.info("Колонка 'tender_id' успешно добавлена в существующую таблицу.")
            else:
                logger.info("Колонка 'tender_id' уже существует.")
    except Exception as e:
        logger.error(f"Ошибка при добавлении колонки tender_id: {e}")
    finally:
        if conn:
            conn.close()
def get_existing_urls_for_source(source: str) -> Set[str]:
    """Возвращает набор всех URL-ов для данного источника."""
    conn = None
    existing_urls = set()
    try:
        conn = connect_db()
        if conn:
            cur = conn.cursor()
            cur.execute("SELECT tender_url FROM tenders WHERE source = ?;", (source,))
            for row in cur.fetchall():
                existing_urls.add(row[0])
            logger.info(f"Получено {len(existing_urls)} существующих URL для источника '{source}'.")
    except Exception as e:
        logger.error(f"Ошибка при получении существующих URL для источника '{source}': {e}")
    finally:
        if conn:
            conn.close()
    return existing_urls

def insert_tender_data(tenders_list: List[Dict], source: str):
    """
    Вставляет новые тендеры в базу данных.
    tenders_list: список словарей с данными тендеров
    """
    conn = None
    try:
        conn = connect_db()
        if conn:
            cur = conn.cursor()
            inserted_count = 0
            updated_count = 0
            skipped_count = 0

            for tender in tenders_list:
                tender_id = tender.get('tender_id')
                tender_name = tender.get('tender_name', '')
                tender_url = tender.get('tender_url', '')
                end_date = tender.get('end_date')
                start_date = tender.get('start_date')
                customer = tender.get('customer', '')
                region = tender.get('region', '')
                category = tender.get('category', '')
                tender_price = tender.get('tender_price')
                price_currency = tender.get('price_currency', 'RUB')
                is_relevant = int(tender.get('is_relevant', False))
                ai_comment = tender.get('ai_comment', '')
                found_keywords = tender.get('found_keywords', '')

                if not tender_url or not tender_name:
                    logger.warning(f"Пропущен тендер без URL или названия: {tender_name}")
                    skipped_count += 1
                    continue

                # Преобразуем даты
                if isinstance(end_date, str) and end_date:
                    try:
                        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
                    except:
                        end_date = None

                if isinstance(start_date, str) and start_date:
                    try:
                        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
                    except:
                        start_date = None

                try:
                    cur.execute("""
                                            INSERT INTO tenders (
                                                source, tender_id, tender_name, tender_url, end_date, start_date, 
                                                customer, region, category, tender_price, price_currency,
                                                is_relevant, ai_comment, found_keywords
                                            )
                                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                            ON CONFLICT(tender_url, source) DO UPDATE SET
                                                tender_id=excluded.tender_id,
                                                tender_name=excluded.tender_name,
                                                end_date=excluded.end_date,
                                                start_date=excluded.start_date,
                                                customer=excluded.customer,
                                                region=excluded.region,
                                                category=excluded.category,
                                                tender_price=excluded.tender_price,
                                                price_currency=excluded.price_currency,
                                                is_relevant=excluded.is_relevant,
                                                ai_comment=excluded.ai_comment,
                                                found_keywords=excluded.found_keywords,
                                                parsed_at=CURRENT_TIMESTAMP
                                        """, (source, tender_id, tender_name, tender_url, end_date, start_date,
                                              customer, region, category, tender_price, price_currency,
                                              is_relevant, ai_comment, found_keywords))
                    if cur.rowcount > 0:
                        inserted_count += 1  # SQLite не различает insert/update по statusmessage
                except Exception as db_err:
                    logger.error(f"Ошибка БД при вставке тендера '{tender_name}': {db_err}")
                    conn.rollback()

            conn.commit()
            logger.info(f"Завершено сохранение тендеров из {source}. "
                        f"Добавлено/Обновлено: {inserted_count}, Пропущено: {skipped_count}.")
            return inserted_count, 0, skipped_count

    except Exception as e:
        logger.error(f"Общая ошибка при работе с БД для источника {source}: {e}")
        return 0, 0, 0
    finally:
        if conn:
            conn.close()

def get_daily_tenders(date: datetime = None) -> pd.DataFrame:
    """Получает все тендеры за указанную дату (по умолчанию - сегодня)."""
    if date is None:
        date = datetime.now().date()
    elif isinstance(date, datetime):
        date = date.date()

    conn = None
    df = pd.DataFrame()
    try:
        conn = connect_db()
        if conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT 
                    id as номер,
                    source as источник,
                    tender_id as номер процедуры,
                    tender_name as название_тендера,
                    tender_url as ссылка_на_тендер,
                    end_date as дата_окончания_тендера,
                    start_date as дата_начала_тендера,
                    customer as заказчик,
                    region as регион,
                    category as категория,
                    is_relevant as релевантен,
                    ai_comment as комментарий_нейросети,
                    found_keywords as ключевое_слово,
                    parsed_at as дата_парсинга
                FROM tenders 
                WHERE DATE(parsed_at) = ?
                ORDER BY parsed_at DESC;
            """, (str(date),))
            tenders_data = cur.fetchall()
            df = pd.DataFrame([dict(row) for row in tenders_data])
            logger.info(f"Получено {len(df)} тендеров за {date}")

    except Exception as e:
        logger.error(f"Ошибка при получении тендеров за {date}: {e}")
    finally:
        if conn:
            conn.close()
    return df

def get_daily_relevant_tenders(date: datetime = None) -> pd.DataFrame:
    """Получает релевантные тендеры за указанную дату."""
    if date is None:
        date = datetime.now().date()
    elif isinstance(date, datetime):
        date = date.date()

    conn = None
    df = pd.DataFrame()
    try:
        conn = connect_db()
        if conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT 
                    id as номер,
                    source as источник,
                    tender_id as номер процедуры,
                    tender_name as название_тендера,
                    tender_url as ссылка_на_тендер,
                    end_date as дата_окончания_тендера,
                    start_date as дата_начала_тендера,
                    customer as заказчик,
                    region as регион,
                    category as категория,
                    is_relevant as релевантен,
                    ai_comment as комментарий_нейросети,
                    found_keywords as ключевое_слово,
                    parsed_at as дата_парсинга
                FROM tenders 
                WHERE DATE(parsed_at) = ? AND is_relevant = 1
                ORDER BY parsed_at DESC;
            """, (str(date),))
            tenders_data = cur.fetchall()
            df = pd.DataFrame([dict(row) for row in tenders_data])
            logger.info(f"Получено {len(df)} релевантных тендеров за {date}")

    except Exception as e:
        logger.error(f"Ошибка при получении релевантных тендеров за {date}: {e}")
    finally:
        if conn:
            conn.close()
    return df

def update_tender_relevance_with_comment(tender_url: str, source: str, is_relevant: bool, ai_comment: str = ''):
    """Обновляет статус релевантности тендера и комментарий ИИ."""
    conn = None
    try:
        conn = connect_db()
        if conn:
            cur = conn.cursor()
            cur.execute("""
            UPDATE tenders
            SET is_relevant = ?, ai_comment = ?
            WHERE tender_url = ? AND source = ?;
            """, (int(is_relevant), ai_comment, tender_url, source))
            conn.commit()
            if cur.rowcount > 0:
                logger.info(f"Обновлен статус релевантности для тендера: {tender_url}")
                return True
            else:
                logger.warning(f"Тендер не найден для обновления: {tender_url}")
                return False
    except Exception as e:
        logger.error(f"Ошибка при обновлении релевантности тендера: {e}")
        return False
    finally:
        if conn:
            conn.close()

def add_sent_flag_column():
    """Добавляет колонку sent_to_telegram для отслеживания отправленных тендеров."""
    conn = None
    try:
        conn = connect_db()
        if conn:
            cur = conn.cursor()
            # Проверяем, существует ли колонка
            cur.execute("PRAGMA table_info(tenders);")
            columns = [row[1] for row in cur.fetchall()]
            if 'sent_to_telegram' not in columns:
                cur.execute("ALTER TABLE tenders ADD COLUMN sent_to_telegram BOOLEAN DEFAULT 0;")
                cur.execute("CREATE INDEX IF NOT EXISTS idx_tenders_sent_to_telegram ON tenders (sent_to_telegram);")
                conn.commit()
                logger.info("Колонка 'sent_to_telegram' добавлена успешно.")
            else:
                logger.info("Колонка 'sent_to_telegram' уже существует.")
    except Exception as e:
        logger.error(f"Ошибка при добавлении колонки sent_to_telegram: {e}")
    finally:
        if conn:
            conn.close()

def get_unsent_relevant_tenders() -> List[Dict[str, Any]]:
    """Получает релевантные тендеры, которые еще не были отправлены в телеграм."""
    conn = None
    tenders = []
    try:
        conn = connect_db()
        if conn:
            cur = conn.cursor()
            cur.execute("""
            SELECT
                id,
                source,
                tender_id,
                tender_name,
                tender_url,
                end_date,
                start_date,
                customer,
                region,
                category,
                tender_price,
                price_currency,
                ai_comment,
                found_keywords,
                parsed_at
            FROM tenders
            WHERE is_relevant = 1 AND (sent_to_telegram = 0 OR sent_to_telegram IS NULL)
            ORDER BY parsed_at DESC;
            """)
            tenders_data = cur.fetchall()
            tenders = [dict(row) for row in tenders_data]
            logger.info(f"Найдено {len(tenders)} неотправленных релевантных тендеров")
    except Exception as e:
        logger.error(f"Ошибка при получении неотправленных тендеров: {e}")
        logger.error(traceback.format_exc())
    finally:
        if conn:
            conn.close()
    return tenders

def mark_tenders_as_sent(tender_ids: List[int]):
    """Помечает тендеры как отправленные в телеграм."""
    if not tender_ids:
        logger.warning("Список ID тендеров пуст")
        return

    conn = None
    try:
        conn = connect_db()
        if conn:
            cur = conn.cursor()
            # SQLite не поддерживает WHERE id = ANY(?), используем IN
            placeholders = ','.join('?' for _ in tender_ids)
            cur.execute(f"""
                UPDATE tenders 
                SET sent_to_telegram = 1 
                WHERE id IN ({placeholders});
            """, tender_ids)
            conn.commit()
            updated_count = cur.rowcount
            logger.info(f"Помечено как отправленные {updated_count} тендеров")
    except Exception as e:
        logger.error(f"Ошибка при пометке тендеров как отправленных: {e}")
        logger.error(traceback.format_exc())
    finally:
        if conn:
            conn.close()

def get_relevant_tenders_last_24h() -> List[Dict[str, Any]]:
    """Получает релевантные тендеры за последние 24 часа (для команды /check)."""
    conn = None
    tenders = []
    try:
        conn = connect_db()
        if conn:
            cur = conn.cursor()
            twenty_four_hours_ago = datetime.now() - timedelta(hours=24)
            cur.execute("""
            SELECT
                id,
                source,
                tender_id,
                tender_name,
                tender_url,
                end_date,
                start_date,
                customer,
                region,
                category,
                tender_price,
                price_currency,
                ai_comment,
                found_keywords,
                parsed_at
            FROM tenders
            WHERE is_relevant = 1
            AND parsed_at >= ?
            ORDER BY parsed_at DESC;
            """, (twenty_four_hours_ago,))
            tenders_data = cur.fetchall()
            tenders = [dict(row) for row in tenders_data]
            logger.info(f"Найдено {len(tenders)} релевантных тендеров за последние 24 часа")
    except Exception as e:
        logger.error(f"Ошибка при получении тендеров за 24 часа: {e}")
    finally:
        if conn:
            conn.close()
    return tenders

def get_relevant_tenders_last_week() -> List[Dict[str, Any]]:
    """Получает релевантные тендеры за последнюю неделю."""
    conn = None
    tenders = []
    try:
        conn = connect_db()
        if conn:
            cur = conn.cursor()
            week_ago = datetime.now() - timedelta(days=7)
            cur.execute("""
            SELECT
                id,
                source,
                tender_id,
                tender_name,
                tender_url,
                end_date,
                start_date,
                customer,
                region,
                category,
                tender_price,
                price_currency,
                ai_comment,
                parsed_at
            FROM tenders
            WHERE is_relevant = 1
            AND parsed_at >= ?
            ORDER BY parsed_at DESC;
            """, (week_ago,))
            tenders_data = cur.fetchall()
            tenders = [dict(row) for row in tenders_data]
            logger.info(f"Найдено {len(tenders)} релевантных тендеров за последнюю неделю")
    except Exception as e:
        logger.error(f"Ошибка при получении тендеров за неделю: {e}")
    finally:
        if conn:
            conn.close()
    return tenders

def get_all_tenders_last_24h() -> List[Dict[str, Any]]:
    """Получает все тендеры за последние 24 часа."""
    conn = None
    tenders = []
    try:
        conn = connect_db()
        if conn:
            cur = conn.cursor()
            twenty_four_hours_ago = datetime.now() - timedelta(hours=24)
            cur.execute("""
            SELECT
                id,
                source,
                tender_id,
                tender_name,
                tender_url,
                end_date,
                start_date,
                customer,
                region,
                category,
                is_relevant,
                ai_comment,
                parsed_at
            FROM tenders
            WHERE parsed_at >= ?
            ORDER BY parsed_at DESC;
            """, (twenty_four_hours_ago,))
            tenders_data = cur.fetchall()
            tenders = [dict(row) for row in tenders_data]
            logger.info(f"Найдено {len(tenders)} тендеров за последние 24 часа")
    except Exception as e:
        logger.error(f"Ошибка при получении всех тендеров за 24 часа: {e}")
    finally:
        if conn:
            conn.close()
    return tenders

def get_latest_10_relevant_tenders() -> pd.DataFrame:
    """Получает последние 10 релевантных тендеров."""
    conn = None
    df = pd.DataFrame()
    try:
        conn = connect_db()
        if conn:
            query = """
                SELECT id, source, tender_id, tender_name, tender_url, customer, parsed_at
                FROM tenders
                WHERE is_relevant = 1
                ORDER BY parsed_at DESC
                LIMIT 10;
            """
            df = pd.read_sql_query(query, conn)
    except Exception as e:
        logger.error(f"Ошибка при получении последних 10 тендеров: {e}")
    finally:
        if conn:
            conn.close()
    return df

def get_tenders_by_custom_range(start_date: str, end_date: str) -> pd.DataFrame:
    """Получает тендеры за произвольный диапазон дат."""
    conn = None
    df = pd.DataFrame()
    try:
        conn = connect_db()
        if conn:
            query = """
                SELECT id, source, tender_id, tender_name, tender_url, tender_price, is_relevant, customer, parsed_at, ai_comment
                FROM tenders
                WHERE DATE(parsed_at) BETWEEN ? AND ?
                ORDER BY parsed_at DESC;
            """
            df = pd.read_sql_query(query, conn, params=(start_date, end_date))
    except Exception as e:
        logger.error(f"Ошибка при получении тендеров за диапазон {start_date} - {end_date}: {e}")
    finally:
        if conn:
            conn.close()
    return df

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from jinja2 import Template

def format_tender_html(tender):
    """Форматирует один тендер в HTML блок."""
    badge_class = "badge-relevant" if tender.get('is_relevant') else ""
    badge_text = "РЕКОМЕНДОВАНО" if tender.get('is_relevant') else "НОВЫЙ"
    
    price = f"{tender.get('tender_price')} {tender.get('price_currency')}" if tender.get('tender_price') else "Не указана"
    
    html = f"""
    <div class="tender-card">
        <span class="badge {badge_class}">{badge_text}</span>
        <a href="{tender.get('tender_url')}" class="tender-title">{tender.get('tender_name')}</a>
        <div class="tender-details">
            <div class="detail-item"><b>ID:</b> {tender.get('tender_id', 'Н/Д')}</div>
            <div class="detail-item"><b>Источник:</b> {tender.get('source', 'Н/Д')}</div>
            <div class="detail-item"><b>Цена:</b> {price}</div>
            <div class="detail-item"><b>Заказчик:</b> {tender.get('customer', 'Н/Д')}</div>
            <div class="detail-item"><b>Регион:</b> {tender.get('region', 'Н/Д')}</div>
            <div class="detail-item"><b>Ключевые слова:</b> {tender.get('found_keywords', 'Н/Д')}</div>
        </div>
    """
    
    if tender.get('ai_comment'):
        html += f"""
        <div class="ai-comment">
            <b>Анализ ИИ:</b> {tender.get('ai_comment')}
        </div>
        """
        
    html += "</div>"
    return html

def send_email_notifications():
    """Рассылает email-уведомления о новых релевантных тендерах."""
    try:
        tenders = get_unsent_relevant_tenders()
        if not tenders:
            logger.info("Нет новых тендеров для email-рассылки.")
            return

        conn = connect_db()
        cur = conn.cursor()
        cur.execute("SELECT name, contact_email FROM users WHERE email_notifications = 1 AND contact_email IS NOT NULL AND contact_email != ''")
        users = cur.fetchall()
        conn.close()

        if not users:
            logger.info("Нет пользователей с включенными email-уведомлениями.")
            return

        smtp_server = os.getenv("SMTP_SERVER")
        smtp_port = int(os.getenv("SMTP_PORT", 587))
        smtp_user = os.getenv("SMTP_USER")
        smtp_password = os.getenv("SMTP_PASSWORD")
        smtp_from = os.getenv("SMTP_FROM")

        if not all([smtp_server, smtp_user, smtp_password]):
            logger.error("Email SMTP настройки не заданы в .env")
            return
            
        tenders_html = "".join([format_tender_html(t) for t in tenders])
        
        template_path = os.path.join(BASE_DIR, "tender_email_template.html")
        try:
            with open(template_path, 'r', encoding='utf-8') as f:
                template_str = f.read()
            template = Template(template_str)
            final_html = template.render(tenders_content=tenders_html)
        except Exception as e:
            logger.error(f"Ошибка при загрузке шаблона письма: {e}")
            return

        if smtp_port == 465:
            server = smtplib.SMTP_SSL(smtp_server, smtp_port)
        else:
            server = smtplib.SMTP(smtp_server, smtp_port)
            server.starttls()
            
        with server:
            server.login(smtp_user, smtp_password)

            subject = f"Отчет KRUZ: {len(tenders)} новых тендеров ({datetime.now().strftime('%d.%m.%Y')})"

            for user_name, user_email in users:
                msg = MIMEMultipart()
                msg['From'] = smtp_from
                msg['To'] = user_email
                msg['Subject'] = subject
                msg.attach(MIMEText(final_html, 'html'))
                
                try:
                    server.send_message(msg)
                    logger.info(f"Email отправлен {user_email} (в письме {len(tenders)} тендеров)")
                except Exception as e:
                    logger.error(f"Ошибка отправки email для {user_email}: {e}")

        # Помечаем тендеры как отправленные (в БД используется sent_to_telegram, 
        # но мы переиспользуем это поле для общих уведомлений)
        mark_tenders_as_sent([t['id'] for t in tenders])
        logger.info(f"Рассылка завершена для {len(tenders)} тендеров.")

    except Exception as e:
        logger.error(f"Критическая ошибка email-рассылки: {e}")
        logger.error(traceback.format_exc())

def init_web_tables():
    """Создает таблицы для веб-интерфейса (пользователи, промпты)."""
    conn = None
    try:
        conn = connect_db()
        if conn:
            cur = conn.cursor()
            
            # Таблица пользователей
            cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                contact_email TEXT,
                is_admin BOOLEAN DEFAULT 0,
                can_change_prompts BOOLEAN DEFAULT 0,
                email_notifications BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """)
            
            # Таблица промптов
            cur.execute("""
            CREATE TABLE IF NOT EXISTS prompts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title_prompt TEXT NOT NULL,
                full_prompt TEXT NOT NULL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """)
            
            # Проверяем, есть ли промпты. Если нет - вставляем дефолтные
            cur.execute("SELECT COUNT(*) FROM prompts")
            if cur.fetchone()[0] == 0:
                cur.execute("""
                INSERT INTO prompts (title_prompt, full_prompt) 
                VALUES (?, ?)
                """, ("Ты — эксперт по анализу тендеров. Проанализируй заголовок.", 
                      "Проведи глубокий технический анализ тендерной документации."))
            
            conn.commit()
            logger.info("Веб-таблицы (users, prompts) инициализированы успешно.")

            # Добавление колонки avatar
            cur.execute("PRAGMA table_info(users);")
            columns = [row[1] for row in cur.fetchall()]
            if 'avatar' not in columns:
                cur.execute("ALTER TABLE users ADD COLUMN avatar TEXT DEFAULT '';")
                conn.commit()
                logger.info("Колонка 'avatar' успешно добавлена в таблицу users.")
                
            # Добавление колонки contact_email_verified
            if 'contact_email_verified' not in columns:
                cur.execute("ALTER TABLE users ADD COLUMN contact_email_verified BOOLEAN DEFAULT 0;")
                conn.commit()
                logger.info("Колонка 'contact_email_verified' добавлена в таблицу users.")
    except Exception as e:
        logger.error(f"Ошибка при инициализации веб-таблиц: {e}")
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    # Создаем таблицу
    create_table_if_not_exists()
    # Добавляем колонку sent_to_telegram если её нет
    add_sent_flag_column()
    # Тестируем подключение
    conn = connect_db()
    if conn:
        logger.info("Успешное подключение к БД.")
        conn.close()
    else:
        logger.error("Не удалось подключиться к БД.")