import os
import sqlite3
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
from jinja2 import Template
from datetime import datetime

# Загрузка переменных окружения
load_dotenv()

# Настройки базы данных
DB_PATH = "tender_data.sqlite3"
TEMPLATE_PATH = "tender_email_template.html"

def get_real_data(limit=5):
    """Получает реальные данные о тендерах из БД."""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        
        # Сначала пробуем найти релевантные
        cur.execute("""
            SELECT * FROM tenders 
            WHERE is_relevant = 1 
            ORDER BY parsed_at DESC 
            LIMIT ?
        """, (limit,))
        rows = cur.fetchall()
        
        # Если релевантных нет, берем просто последние
        if not rows:
            cur.execute("""
                SELECT * FROM tenders 
                ORDER BY parsed_at DESC 
                LIMIT ?
            """, (limit,))
            rows = cur.fetchall()
            
        conn.close()
        return [dict(row) for row in rows]
    except Exception as e:
        print(f"Ошибка при получении данных из БД: {e}")
        return []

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

def send_manual_email(to_email=None):
    """Формирует и отправляет письмо вручную."""
    # Настройки SMTP из .env
    smtp_server = os.getenv("SMTP_SERVER")
    smtp_port = int(os.getenv("SMTP_PORT", 587))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_from = os.getenv("SMTP_FROM", smtp_user)
    
    if not to_email:
        to_email = smtp_user # По умолчанию отправляем сами себе для теста
        
    print(f"Подготовка письма для {to_email}...")
    
    # Получаем данные
    tenders = get_real_data(limit=10)
    if not tenders:
        print("Данные для отправки не найдены.")
        return

    # Формируем контент тендеров
    tenders_html = "".join([format_tender_html(t) for t in tenders])
    
    # Загружаем шаблон
    try:
        with open(TEMPLATE_PATH, 'r', encoding='utf-8') as f:
            template_str = f.read()
            
        # Используем Jinja2 для замены
        template = Template(template_str)
        final_html = template.render(tenders_content=tenders_html)
        
        # Создаем сообщение
        msg = MIMEMultipart()
        msg['From'] = smtp_from
        msg['To'] = to_email
        msg['Subject'] = f"Отчет KRUZ: {len(tenders)} новых тендеров ({datetime.now().strftime('%d.%m.%Y')})"
        
        msg.attach(MIMEText(final_html, 'html'))
        
        # Отправка
        print(f"Подключение к {smtp_server}:{smtp_port}...")
        
        if smtp_port == 465:
            # Для порта 465 используем SMTP_SSL
            server = smtplib.SMTP_SSL(smtp_server, smtp_port)
        else:
            # Для порта 587 используем обычный SMTP + starttls
            server = smtplib.SMTP(smtp_server, smtp_port)
            server.starttls()
            
        with server:
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
            
        print("✅ Письмо успешно отправлено!")
        
    except Exception as e:
        print(f"❌ Ошибка при отправке: {e}")

if __name__ == "__main__":
    import sys
    target = sys.argv[1] if len(sys.argv) > 1 else None
    send_manual_email(target)
