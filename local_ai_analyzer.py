import os
import sqlite3
import torch
import pandas as pd
from transformers import AutoTokenizer, AutoModelForSequenceClassification, pipeline
import shap
from datetime import datetime
import logging

# Настройка логирования
log_dir = "logs"
os.makedirs(log_dir, exist_ok=True)
log_file = os.path.join(log_dir, "local_ai.log")

logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("LOCAL_AI")

class LocalTenderAnalyzer:
    def __init__(self, model_path="./model_v4/my_tender_model_v4"):
        logger.info(f"Загрузка локальной модели из {model_path}...")
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_path)
        self.classifier = pipeline("text-classification", model=self.model, tokenizer=self.tokenizer, return_all_scores=True)
        self.explainer = shap.Explainer(self.classifier)
        logger.info("✅ Локальный ИИ готов к работе.")

    def analyze_text(self, name, category=""):
        full_text = f"{name} {category}"
        
        # 1. Получаем предсказание
        with torch.no_grad():
            inputs = self.tokenizer(full_text, return_tensors="pt", truncation=True, max_length=128)
            outputs = self.model(**inputs)
            prob = torch.nn.functional.softmax(outputs.logits, dim=-1)
            is_relevant = outputs.logits.argmax().item()
            confidence = prob[0][is_relevant].item()

        # 2. Генерируем объяснение через SHAP
        explanation = self.generate_explanation(full_text, is_relevant)
        
        return is_relevant, explanation, confidence

    def generate_explanation(self, text, is_relevant):
        try:
            shap_values = self.explainer([text])
            # Индекс 1 - это релевантность (ДА)
            weights = shap_values.values[0, :, 1]
            words = shap_values.data[0]
            
            # Сортируем слова по влиянию
            word_weights = list(zip(words, weights))
            
            if is_relevant == 1:
                # Берем топ-5 "зеленых" слов
                top_words = sorted([w.strip() for w, weight in word_weights if weight > 0.03], key=lambda x: len(x), reverse=True)[:5]
                status = "✅ РЕЛЕВАНТНО (Локальная модель V4)"
                reason = "Модель обнаружила ключевые триггеры: " + ", ".join([f"'{w}'" for w in top_words])
            else:
                # Берем топ-3 "красных" слов (которые мешали релевантности)
                top_words = sorted([w.strip() for w, weight in word_weights if weight < -0.03], key=lambda x: len(x), reverse=True)[:3]
                status = "❌ НЕ РЕЛЕВАНТНО (Локальная модель V4)"
                if top_words:
                    reason = "Факторы отклонения: " + ", ".join([f"'{w}'" for w in top_words])
                else:
                    reason = "В тексте не найдено признаков электрообогрева или отопления."
            
            return f"{status}\n\nОбоснование:\n{reason}"
        except Exception as e:
            logger.error(f"Ошибка SHAP: {e}")
            return "Анализ проведен локальной моделью V4."

def run_local_analysis():
    analyzer = LocalTenderAnalyzer()
    
    conn = sqlite3.connect("tender_data.sqlite3")
    cur = conn.cursor()
    
    # Берем тендеры, где еще нет комментария или которые нужно перепроверить
    cur.execute("SELECT id, tender_name, category FROM tenders WHERE ai_comment IS NULL OR ai_comment = '' LIMIT 500")
    rows = cur.fetchall()
    
    if not rows:
        logger.info("Нет новых тендеров для анализа.")
        return

    logger.info(f"Начинаем анализ {len(rows)} тендеров...")
    
    total = len(rows)
    for index, (tid, name, category) in enumerate(rows, 1):
        is_relevant, explanation, conf = analyzer.analyze_text(name, category)
        
        cur.execute("""
            UPDATE tenders 
            SET is_relevant = ?, ai_comment = ?
            WHERE id = ?
        """, (is_relevant, explanation, tid))
        
        # Логируем прогресс в процентах
        percent = (index / total) * 100
        if index % 10 == 0 or index == total:
            logger.info(f"Прогресс: {percent:.1f}% ({index}/{total})")
            conn.commit()

    conn.commit()
    conn.close()
    logger.info("🎉 Анализ завершен, данные в БД обновлены.")

if __name__ == "__main__":
    run_local_analysis()
