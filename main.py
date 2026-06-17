# main.py
import os
import io
import json
from fastapi import FastAPI, Depends, HTTPException, status, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr
from datetime import datetime, timedelta
import pandas as pd
import sqlite3
from typing import Dict, Any
from dotenv import load_dotenv
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

load_dotenv()

# Хеширование паролей и JWT
from passlib.context import CryptContext
import jwt

# Импорт твоих модулей
import db_manager as db
import krus

# Конфигурация безопасности
SECRET_KEY = "SUPER_SECRET_KEY_FOR_JWT_SECURITY_CHANGE_ME"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 600

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

app = FastAPI(title="KRUZ Enterprise System API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Инициализация БД при старте
@app.on_event("startup")
async def startup_event():
    db.create_table_if_not_exists()
    db.init_web_tables()

# --- СХЕМЫ ДАННЫХ (PYDANTIC) ---
class UserRegister(BaseModel):
    name: str
    email: str # Используется как Логин
    password: str

class UserUpdate(BaseModel):
    name: str = None
    email: str = None # Используется как Логин
    contact_email: str = None # Реальная почта для уведомлений
    password: str = None
    email_notifications: bool = None
    avatar: str = None

class RoleUpdate(BaseModel):
    is_admin: bool
    can_change_prompts: bool

class PromptSchema(BaseModel):
    title_prompt: str
    full_prompt: str

class EmailVerification(BaseModel):
    code: str
    email: str

class EmailRequest(BaseModel):
    email: str

verification_codes = {}
import random

# --- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ AUTH ---
def get_user_by_email(email: str):
    conn = db.connect_db()
    if conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        conn.close()
        return dict(row) if row else None

def get_current_user(token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    
    user = get_user_by_email(email)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user

def require_admin(current_user: dict = Depends(get_current_user)):
    if not current_user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Действие доступно только администраторам")
    return current_user

# --- ЭНДПОИНТЫ AUTH ---
@app.post("/api/auth/register")
async def register(user_data: UserRegister):
    if get_user_by_email(user_data.email):
        raise HTTPException(status_code=400, detail="Пользователь с таким Логином уже зарегистрирован")
    
    conn = db.connect_db()
    hashed_pw = pwd_context.hash(user_data.password)
    # Если это первый юзер, делаем админом. Все остальные получают права через админку.
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    is_admin = 1 if count == 0 else 0
    can_change_prompts = 1 if count == 0 else 0
    
    conn.execute("""
        INSERT INTO users (name, email, password_hash, is_admin, can_change_prompts) 
        VALUES (?, ?, ?, ?, ?)
    """, (user_data.name, user_data.email, hashed_pw, is_admin, can_change_prompts))
    conn.commit()
    conn.close()
    return {"message": "Регистрация успешна"}

@app.post("/api/auth/login")
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    user = get_user_by_email(form_data.username)
    if not user or not pwd_context.verify(form_data.password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="Неверный логин или пароль")
    
    access_token = jwt.encode(
        {"sub": user["email"], "exp": datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)},
        SECRET_KEY, algorithm=ALGORITHM
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/api/auth/me")
async def read_users_me(current_user: dict = Depends(get_current_user)):
    return current_user

@app.put("/api/auth/me")
async def update_me(data: UserUpdate, current_user: dict = Depends(get_current_user)):
    conn = db.connect_db()
    updates = []
    params = []
    
    if data.name:
        updates.append("name = ?")
        params.append(data.name)
    if data.email:
        updates.append("email = ?")
        params.append(data.email)
    if data.contact_email:
        if current_user.get("contact_email") != data.contact_email:
            updates.append("contact_email_verified = 0")
        updates.append("contact_email = ?")
        params.append(data.contact_email)
    if data.password:
        updates.append("password_hash = ?")
        params.append(pwd_context.hash(data.password))
    if data.email_notifications is not None:
        updates.append("email_notifications = ?")
        params.append(int(data.email_notifications))
    if data.avatar is not None:
        updates.append("avatar = ?")
        params.append(data.avatar)
        
    if not updates:
        return {"message": "Нет данных для обновления"}
        
    params.append(current_user["id"])
    query = f"UPDATE users SET {', '.join(updates)} WHERE id = ?"
    conn.execute(query, params)
    conn.commit()
    conn.close()
    return {"message": "Профиль успешно обновлен"}

@app.post("/api/auth/send-code")
async def send_verification_code(data: EmailRequest, current_user: dict = Depends(get_current_user)):
    email = data.email
    if not email:
        raise HTTPException(status_code=400, detail="Email не указан")
    
    code = str(random.randint(100000, 999999))
    verification_codes[email] = code
    
    try:
        smtp_server = os.getenv("SMTP_SERVER")
        smtp_port = int(os.getenv("SMTP_PORT", 587))
        smtp_user = os.getenv("SMTP_USER")
        smtp_password = os.getenv("SMTP_PASSWORD")
        smtp_from = os.getenv("SMTP_FROM", smtp_user)
        
        msg = MIMEMultipart()
        msg['From'] = smtp_from
        msg['To'] = email
        msg['Subject'] = "Код подтверждения KRUZ"
        
        html = f"<h3>Ваш код подтверждения: <b>{code}</b></h3><p>Введите его в системе, чтобы подтвердить Email.</p>"
        msg.attach(MIMEText(html, 'html'))
        
        if smtp_port == 465:
            server = smtplib.SMTP_SSL(smtp_server, smtp_port)
        else:
            server = smtplib.SMTP(smtp_server, smtp_port)
            server.starttls()
            
        with server:
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
            
        print(f"[{datetime.now()}] SUCCESS EMAIL: Код подтверждения отправлен на {email}")
    except Exception as e:
        print(f"[{datetime.now()}] ERROR EMAIL: Ошибка при отправке на {email} - {e}")
        raise HTTPException(status_code=500, detail="Ошибка при отправке почты. Проверьте настройки SMTP в .env")

    return {"message": "Код отправлен на вашу почту"}

@app.post("/api/auth/verify-code")
async def verify_email_code(data: EmailVerification, current_user: dict = Depends(get_current_user)):
    email = data.email
    saved_code = verification_codes.get(email)
    if not saved_code or saved_code != data.code:
        raise HTTPException(status_code=400, detail="Неверный код")
        
    conn = db.connect_db()
    conn.execute("UPDATE users SET contact_email = ?, contact_email_verified = 1 WHERE id = ?", (email, current_user["id"]))
    conn.commit()
    conn.close()
    del verification_codes[email]
    return {"message": "Email успешно подтвержден"}

# --- ЭНДПОИНТЫ ТЕНДЕРОВ ---
@app.get("/api/tenders/latest-10")
async def latest_10(current_user: dict = Depends(get_current_user)):
    df = db.get_latest_10_relevant_tenders()
    return df.to_dict(orient="records") if not df.empty else []

@app.get("/api/tenders/check")
async def check_tenders(period: str, start: str = None, end: str = None, current_user: dict = Depends(get_current_user)):
    today = datetime.now().strftime("%Y-%m-%d")
    if period == "24h":
        df = db.get_tenders_by_custom_range(today, today)
    elif period == "week":
        week_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
        df = db.get_tenders_by_custom_range(week_ago, today)
    elif period == "custom" and start and end:
        df = db.get_tenders_by_custom_range(start, end)
    else:
        raise HTTPException(status_code=400, detail="Неверные параметры")
    
    return df.to_dict(orient="records") if not df.empty else []

@app.get("/api/tenders/export-excel")
async def export_excel(start: str, end: str, current_user: dict = Depends(get_current_user)):
    df = db.get_tenders_by_custom_range(start, end)
    if df.empty:
        raise HTTPException(status_code=404, detail="Нет данных")
        
    rename_cols = {
        'tender_name': 'Название', 'tender_id': 'ID', 'source': 'Площадка',
        'is_relevant': 'Релевантность', 'ai_comment': 'Комментарий ИИ', 'tender_url': 'URL ссылка'
    }
    df = df.rename(columns=rename_cols)
    cols = ['Название', 'ID', 'Площадка', 'Релевантность', 'Комментарий ИИ', 'URL ссылка']
    df = df[[c for c in cols if c in df.columns]]
    
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    output.seek(0)
    
    return StreamingResponse(output, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f"attachment; filename=tenders.xlsx"})

# --- ЭНДПОИНТЫ АДМИНКИ ---
@app.get("/api/admin/users", dependencies=[Depends(require_admin)])
async def list_users():
    conn = db.connect_db()
    rows = conn.execute("SELECT id, name, email, is_admin, can_change_prompts FROM users").fetchall()
    conn.close()
    return [dict(row) for row in rows]

@app.put("/api/admin/users/{user_id}/role", dependencies=[Depends(require_admin)])
async def update_user_role(user_id: int, role_data: RoleUpdate):
    conn = db.connect_db()
    conn.execute("UPDATE users SET is_admin = ?, can_change_prompts = ? WHERE id = ?", 
                 (int(role_data.is_admin), int(role_data.can_change_prompts), user_id))
    conn.commit()
    conn.close()
    return {"message": "Роли обновлены"}

@app.post("/api/admin/users", dependencies=[Depends(require_admin)])
async def create_user_admin(user_data: UserRegister):
    if get_user_by_email(user_data.email):
        raise HTTPException(status_code=400, detail="Уже есть")
    conn = db.connect_db()
    conn.execute("INSERT INTO users (name, email, password_hash, is_admin, can_change_prompts) VALUES (?, ?, ?, 0, 0)", 
                 (user_data.name, user_data.email, pwd_context.hash(user_data.password)))
    conn.commit()
    conn.close()
    return {"message": "ОК"}

@app.get("/api/admin/prompts")
async def get_prompts(current_user: dict = Depends(get_current_user)):
    conn = db.connect_db()
    row = conn.execute("SELECT title_prompt, full_prompt FROM prompts ORDER BY timestamp DESC LIMIT 1").fetchone()
    conn.close()
    return dict(row) if row else {"title_prompt": "", "full_prompt": ""}

@app.post("/api/admin/prompts")
async def save_prompts(prompt: PromptSchema, current_user: dict = Depends(get_current_user)):
    if not current_user["is_admin"] and not current_user["can_change_prompts"]:
        raise HTTPException(status_code=403, detail="Нет прав")
    conn = db.connect_db()
    conn.execute("INSERT INTO prompts (title_prompt, full_prompt) VALUES (?, ?)", (prompt.title_prompt, prompt.full_prompt))
    conn.commit()
    conn.close()
    return {"message": "ОК"}

@app.get("/api/admin/schedule", dependencies=[Depends(require_admin)])
async def get_schedule():
    try:
        with open("config/schedule.json", "r") as f: return json.load(f)
    except: return {"interval_hours": 1}

class ScheduleUpdate(BaseModel):
    interval_hours: int

@app.post("/api/admin/schedule", dependencies=[Depends(require_admin)])
async def update_schedule(data: ScheduleUpdate):
    with open("config/schedule.json", "w") as f: json.dump({"interval_hours": data.interval_hours}, f)
    return {"message": "ОК (перезапуск не нужен)"}

@app.get("/api/admin/sources", dependencies=[Depends(require_admin)])
async def get_sources():
    try:
        with open("config/sources_config.json", "r", encoding="utf-8") as f: return json.load(f)
    except: return {}

@app.post("/api/admin/sources", dependencies=[Depends(require_admin)])
async def update_sources(data: Dict[str, Any]):
    with open("config/sources_config.json", "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=4)
    return {"message": "ОК"}

@app.get("/api/admin/logs/{source}", dependencies=[Depends(require_admin)])
async def get_source_logs(source: str):
    log_map = {
        "rostender": "logs/krus_scheduler.log", # Основной лог содержит вывод подпроцессов
        "b2b": "logs/krus_scheduler.log",
        "tenderpro": "logs/krus_scheduler.log",
        "local_ai": "logs/local_ai.log",
        "system": "logs/krus_scheduler.log"
    }
    
    log_file = log_map.get(source)
    if not log_file or not os.path.exists(log_file):
        return {"logs": "Лог-файл еще не создан или пуст."}
    
    try:
        # Читаем последние 200 строк
        with open(log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
            # Если это b2b/rostender/tenderpro, фильтруем по тегу в krus_scheduler.log
            if source in ["rostender", "b2b", "tenderpro"]:
                tag = source.upper() + "_PROCESS"
                filtered = [line for line in lines if tag in line]
                return {"logs": "".join(filtered[-150:])}
            
            return {"logs": "".join(lines[-150:])}
    except Exception as e:
        return {"logs": f"Ошибка чтения логов: {e}"}

@app.get("/api/admin/parsers-env", dependencies=[Depends(require_admin)])
async def get_parsers_env():
    try:
        if os.path.exists("config/parsers_env.json"):
            with open("config/parsers_env.json", "r", encoding="utf-8") as f:
                c = f.read().strip()
                return json.loads(c) if c else {}
    except: pass
    return {}

@app.post("/api/admin/parsers-env", dependencies=[Depends(require_admin)])
async def update_parsers_env(data: Dict[str, Any]):
    with open("config/parsers_env.json", "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=4)
    return {"message": "ОК"}

@app.get("/api/admin/keywords", dependencies=[Depends(require_admin)])
async def get_keywords():
    try:
        if os.path.exists("config/keywords.json"):
            with open("config/keywords.json", "r", encoding="utf-8") as f:
                c = f.read().strip()
                return json.loads(c) if c else {}
    except: pass
    return {}

@app.post("/api/admin/keywords", dependencies=[Depends(require_admin)])
async def update_keywords(data: Dict[str, Any]):
    with open("config/keywords.json", "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=4)
    return {"message": "ОК"}

def bg_parsing_task():
    try:
        krus.manual_run()
        db.send_email_notifications()
    except Exception as e:
        print(f"Error: {e}")

@app.post("/api/admin/force-parse", dependencies=[Depends(require_admin)])
async def force_parse(background_tasks: BackgroundTasks):
    background_tasks.add_task(bg_parsing_task)
    return {"message": "Запущен"}

@app.post("/api/admin/run-scheduler", dependencies=[Depends(require_admin)])
async def run_scheduler_manually(background_tasks: BackgroundTasks):
    background_tasks.add_task(bg_parsing_task)
    return {"message": "Запущен"}

@app.get("/api/tenders/paginate")
async def paginate_tenders(
    limit: int = 25, 
    offset: int = 0, 
    name: str = "",
    price: str = "",
    relevant: str = "",
    source: str = "",
    start_date: str = "",
    end_date: str = "",
    current_user: dict = Depends(get_current_user)
):
    conn = db.connect_db()
    query = "SELECT * FROM tenders WHERE 1=1"
    params = []
    
    if name:
        query += " AND tender_name LIKE ?"
        params.append(f"%{name}%")
    if price:
        query += " AND tender_price LIKE ?"
        params.append(f"%{price}%")
    if relevant:
        if relevant.lower() == 'true' or relevant == '1':
            query += " AND is_relevant = 1"
        elif relevant.lower() == 'false' or relevant == '0':
            query += " AND is_relevant = 0"
    if source:
        query += " AND source = ?"
        params.append(source)
    if start_date:
        query += " AND parsed_at >= ?"
        params.append(start_date + " 00:00:00")
    if end_date:
        query += " AND parsed_at <= ?"
        params.append(end_date + " 23:59:59")
            
    count_query = query.replace("SELECT *", "SELECT COUNT(*)")
    
    query += " ORDER BY parsed_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    
    rows = conn.execute(query, params).fetchall()
    total = conn.execute(count_query, params[:-2]).fetchone()[0]
    conn.close()
    return {"data": [dict(r) for r in rows], "total": total}

import re

@app.get("/api/tenders/dashboard/calendar")
async def dashboard_calendar(current_user: dict = Depends(get_current_user)):
    conn = db.connect_db()
    rows = conn.execute("SELECT id, tender_name, end_date, tender_price, tender_url, source FROM tenders WHERE end_date IS NOT NULL AND end_date != '' AND is_relevant = 1").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.get("/api/tenders/dashboard/prices")
async def dashboard_prices(current_user: dict = Depends(get_current_user)):
    conn = db.connect_db()
    rows = conn.execute("SELECT tender_name, tender_price, tender_url, found_keywords, source FROM tenders WHERE tender_price IS NOT NULL AND tender_price != '' AND tender_price != 'По запросу' AND tender_price != 'Цена не указана' AND is_relevant = 1").fetchall()
    conn.close()
    
    products = {}
    
    def get_canonical_category(kw):
        kw_lower = kw.lower().replace('*', '').strip()
        if 'греющ' in kw_lower:
            return 'Греющий кабель'
        elif 'обогрев' in kw_lower:
            return 'Системы обогрева / Электрообогрев'
        elif 'нагреват' in kw_lower:
            return 'Нагревательные элементы'
        elif 'скин' in kw_lower or 'ирк' in kw_lower or 'mi' in kw_lower or 'rmo' in kw_lower:
            return 'Специализированный кабель (Скин, ИРК, MI)'
        else:
            return 'Прочее'

    for r in rows:
        price_str = str(r['tender_price']).replace(' ', '').replace(',', '.')
        match = re.search(r'(\d+(\.\d+)?)', price_str)
        if not match: continue
        try:
            price = float(match.group(1))
        except ValueError:
            continue
            
        kws = str(r['found_keywords'] or '').split(',')
        categories = set()
        for kw in kws:
            if kw.strip():
                categories.add(get_canonical_category(kw))
            
        if not categories:
            categories.add('Прочее')
            
        for cat in categories:
            if cat not in products:
                products[cat] = []
            products[cat].append({
                'tender_name': r['tender_name'],
                'tender_url': r['tender_url'],
                'price': price,
                'source': r['source']
            })
            
    result = []
    for cat, items in products.items():
        if len(items) > 0:
            items.sort(key=lambda x: x['price'], reverse=True)
            result.append({
                'keyword': cat,
                'items': items
            })
            
    result.sort(key=lambda x: x['keyword'])
    return result

@app.get("/api/tenders/dashboard/efficiency")
async def dashboard_efficiency(current_user: dict = Depends(get_current_user)):
    conn = db.connect_db()
    rows = conn.execute("SELECT source, COUNT(*) as total, SUM(is_relevant) as relevant FROM tenders GROUP BY source").fetchall()
    conn.close()
    
    res = []
    for r in rows:
        total = r['total']
        relevant = r['relevant'] or 0
        res.append({
            'source': r['source'],
            'total': total,
            'relevant': relevant,
            'percent': round((relevant / total) * 100, 1) if total > 0 else 0
        })
    return res

@app.get("/api/tenders/dashboard/categories")
async def dashboard_categories(current_user: dict = Depends(get_current_user)):
    conn = db.connect_db()
    rows = conn.execute("SELECT category, COUNT(*) as count FROM tenders WHERE is_relevant = 1 GROUP BY category").fetchall()
    conn.close()
    
    res = []
    for r in rows:
        cat = r['category']
        if not cat or cat.strip() == '':
            cat = 'Не указано'
        res.append({
            'name': cat,
            'value': r['count']
        })
    
    # Sort and take top 5, group others if many
    res.sort(key=lambda x: x['value'], reverse=True)
    if len(res) > 5:
        top5 = res[:5]
        others = sum(x['value'] for x in res[5:])
        top5.append({'name': 'Другие', 'value': others})
        res = top5
        
    return res


@app.get("/api/tenders/dashboard/dynamics")
async def dashboard_dynamics(current_user: dict = Depends(get_current_user)):
    conn = db.connect_db()
    rows = conn.execute("SELECT date(parsed_at) as date, COUNT(*) as count FROM tenders WHERE is_relevant=1 AND parsed_at IS NOT NULL GROUP BY date(parsed_at) ORDER BY date(parsed_at)").fetchall()
    conn.close()
    return [{"date": r["date"], "count": r["count"]} for r in rows]

@app.get("/api/tenders/dashboard/price-segments")
async def dashboard_price_segments(current_user: dict = Depends(get_current_user)):
    conn = db.connect_db()
    rows = conn.execute("SELECT tender_price FROM tenders WHERE is_relevant=1 AND tender_price IS NOT NULL AND tender_price != '' AND tender_price != 'По запросу' AND tender_price != 'Цена не указана'").fetchall()
    conn.close()
    
    segments = {
        "До 500 тыс. ₽": 0,
        "500 тыс. - 3 млн. ₽": 0,
        "3 млн. - 10 млн. ₽": 0,
        "Свыше 10 млн. ₽": 0
    }
    
    import re
    for r in rows:
        price_str = str(r['tender_price']).replace(' ', '').replace(',', '.')
        match = re.search(r'(\d+(\.\d+)?)', price_str)
        if not match: continue
        try:
            price = float(match.group(1))
            if price < 500000:
                segments["До 500 тыс. ₽"] += 1
            elif price <= 3000000:
                segments["500 тыс. - 3 млн. ₽"] += 1
            elif price <= 10000000:
                segments["3 млн. - 10 млн. ₽"] += 1
            else:
                segments["Свыше 10 млн. ₽"] += 1
        except:
            pass
            
    return [{"name": k, "value": v} for k, v in segments.items() if v > 0]

@app.get("/api/tenders/dashboard/regions")
async def dashboard_regions(current_user: dict = Depends(get_current_user)):
    conn = db.connect_db()
    rows = conn.execute("SELECT region, COUNT(*) as count FROM tenders WHERE is_relevant=1 AND region IS NOT NULL AND region != '' GROUP BY region ORDER BY count DESC LIMIT 10").fetchall()
    conn.close()
    return [{"region": r["region"], "count": r["count"]} for r in rows]

@app.get("/api/tenders/dashboard/top-customers")
async def dashboard_top_customers(current_user: dict = Depends(get_current_user)):
    conn = db.connect_db()
    rows = conn.execute("SELECT customer, COUNT(*) as count FROM tenders WHERE is_relevant=1 AND customer IS NOT NULL AND customer != '' AND customer != 'Не указан' AND customer != 'Конфиденциально' GROUP BY customer ORDER BY count DESC LIMIT 10").fetchall()
    conn.close()
    return [{"customer": r["customer"], "count": r["count"]} for r in rows]


@app.get("/api/tenders/dashboard/preparation-time")
async def dashboard_preparation_time(current_user: dict = Depends(get_current_user)):
    conn = db.connect_db()
    rows = conn.execute("SELECT parsed_at, end_date FROM tenders WHERE is_relevant=1 AND end_date IS NOT NULL AND end_date != ''").fetchall()
    conn.close()
    
    from datetime import datetime
    windows = {
        "До 3 дней (Срочные)": 0,
        "4-7 дней": 0,
        "8-14 дней": 0,
        "Более 2 недель": 0
    }
    
    for row in rows:
        try:
            parsed = datetime.strptime(str(row[0]).split()[0], "%Y-%m-%d")
            end = datetime.strptime(str(row[1]).split()[0], "%Y-%m-%d")
            diff = (end - parsed).days
            if diff >= 0 and diff < 100:
                if diff <= 3: windows["До 3 дней (Срочные)"] += 1
                elif diff <= 7: windows["4-7 дней"] += 1
                elif diff <= 14: windows["8-14 дней"] += 1
                else: windows["Более 2 недель"] += 1
        except:
            pass
            
    return [{"name": k, "value": v} for k, v in windows.items() if v > 0]

@app.get("/api/tenders/dashboard/dow")
async def dashboard_dow(current_user: dict = Depends(get_current_user)):
    conn = db.connect_db()
    # strftime('%w', parsed_at) returns 0-6 where 0 is Sunday
    rows = conn.execute("SELECT strftime('%w', parsed_at) as dow, COUNT(*) as count FROM tenders WHERE is_relevant=1 GROUP BY dow").fetchall()
    conn.close()
    
    days_map = {"1": "Понедельник", "2": "Вторник", "3": "Среда", "4": "Четверг", "5": "Пятница", "6": "Суббота", "0": "Воскресенье"}
    res = []
    # To keep Mon-Sun order:
    for dow_num in ["1", "2", "3", "4", "5", "6", "0"]:
        found = False
        for r in rows:
            if str(r['dow']) == dow_num:
                res.append({"day": days_map[dow_num], "count": r['count']})
                found = True
                break
        if not found:
            res.append({"day": days_map[dow_num], "count": 0})
            
    return res

@app.get("/api/tenders/dashboard/top-keywords")
async def dashboard_top_keywords(current_user: dict = Depends(get_current_user)):
    conn = db.connect_db()
    rows = conn.execute("SELECT found_keywords FROM tenders WHERE is_relevant=1 AND found_keywords IS NOT NULL").fetchall()
    conn.close()
    
    from collections import Counter
    kw_counter = Counter()
    for row in rows:
        kws = str(row[0]).split(',')
        for kw in kws:
            clean = kw.strip().replace('*', '').capitalize()
            if clean and len(clean) > 2:
                kw_counter[clean] += 1
                
    return [{"keyword": k, "count": v} for k, v in kw_counter.most_common(10)]

# --- ЭНДПОИНТ ГЕНЕРАЦИИ КП ---
from fastapi.responses import FileResponse
from docxtpl import DocxTemplate
import random
import os

@app.get("/api/tenders/{tender_id}/generate-kp")
async def generate_kp(tender_id: int):
    conn = db.connect_db()
    if not conn:
        raise HTTPException(status_code=500, detail="Database connection failed")
        
    tender = conn.execute("SELECT * FROM tenders WHERE id = ?", (tender_id,)).fetchone()
    if not tender:
        conn.close()
        raise HTTPException(status_code=404, detail="Tender not found")
        
    products = conn.execute("SELECT * FROM products").fetchall()
    conn.close()
    
    if not products:
        raise HTTPException(status_code=500, detail="Products table is empty")

    tender_text = (tender['tender_name'] + " " + (tender['ai_comment'] or "")).lower()
    
    # Простейший поиск подходящих товаров:
    selected_products = []
    for p in products:
        p_words = set(p['name'].lower().split())
        # Если хотя бы одно значимое слово совпадает
        meaningful_words = {w for w in p_words if len(w) > 3}
        if any(w in tender_text for w in meaningful_words):
            selected_products.append(p)
            
    # Если ничего не нашли, берем 3 случайных для демонстрации
    if not selected_products:
        selected_products = random.sample(products, min(3, len(products)))
        
    items = []
    total_price = 0
    for idx, p in enumerate(selected_products):
        qty = random.randint(1, 10)
        total = qty * p['price']
        total_price += total
        items.append({
            'name': p['name'],
            'unit': p['unit'],
            'quantity': qty,
            'price': p['price'],
            'total': total
        })
        
    doc = DocxTemplate("template_kp.docx")
    context = {
        'date': datetime.now().strftime("%d.%m.%Y"),
        'customer_name': tender['customer'] or "Уважаемый Заказчик",
        'tender_name': tender['tender_name'],
        'items': items,
        'total_price': total_price,
        'valid_until': (datetime.now() + timedelta(days=30)).strftime("%d.%m.%Y"),
        'delivery_time': '30 дней'
    }
    
    doc.render(context)
    
    # Создаем папку для КП, если она не существует
    output_dir = "generated_kp"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    filename = f"KP_tender_{tender_id}.docx"
    output_path = os.path.join(output_dir, filename)
    doc.save(output_path)
    
    return FileResponse(
        output_path, 
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", 
        filename=filename
    )
