import customtkinter as ctk
from tkinter import messagebox
from tkcalendar import DateEntry
import sqlite3
import pandas as pd
import os
from pathlib import Path
from datetime import datetime, timedelta
import sys
import subprocess

# Настройка внешнего вида
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


class ReportGeneratorApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Генератор отчетов")
        self.minsize(500, 600)  # Минимальный размер окна

        # --- 1. Определение путей ---
        self.script_path = Path(__file__).resolve()
        self.report_path = self.script_path.parent / "report"
        self.db_path = self.script_path.parent.parent / "tender_data.sqlite3"
        self.report_path.mkdir(exist_ok=True)

        # --- 2. Проверка БД ---
        try:
            self.table_name, self.columns = self._get_db_info()
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось инициализировать приложение: {e}")
            self.destroy()
            return

        # --- 3. Настройка сетки ---
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)  # Строка со списком столбцов будет растягиваться

        # --- 4. Создание виджетов ---
        self.create_widgets()

    def _get_db_info(self):
        if not self.db_path.exists():
            raise FileNotFoundError(f"Файл БД не найден: {self.db_path}")
        con = sqlite3.connect(self.db_path)
        cursor = con.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        if not tables: raise Exception("В базе данных не найдено таблиц.")
        table_name = tables[0][0]
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns = [info[1] for info in cursor.fetchall()]
        con.close()
        return table_name, columns

    def create_widgets(self):
        # --- 1. Выбор столбцов (с чекбоксами) ---
        ctk.CTkLabel(self, text="1. Выберите столбцы для отчета", font=ctk.CTkFont(weight="bold")).grid(row=0, column=0,
                                                                                                        padx=20,
                                                                                                        pady=(20, 5),
                                                                                                        sticky="w")

        # Создаем прокручиваемую область для чекбоксов
        scrollable_frame = ctk.CTkScrollableFrame(self, label_text="Столбцы")
        scrollable_frame.grid(row=1, column=0, padx=20, pady=5, sticky="nsew")

        self.column_checkboxes = []
        for col in self.columns:
            checkbox = ctk.CTkCheckBox(scrollable_frame, text=col)
            checkbox.pack(anchor="w", padx=10, pady=5)
            self.column_checkboxes.append((checkbox, col))

        # --- 2. Выбор даты ---
        ctk.CTkLabel(self, text="2. Выберите диапазон дат", font=ctk.CTkFont(weight="bold")).grid(row=2, column=0,
                                                                                                  padx=20, pady=(20, 5),
                                                                                                  sticky="w")
        date_frame = ctk.CTkFrame(self)
        date_frame.grid(row=3, column=0, padx=20, pady=5, sticky="ew")
        date_frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(date_frame, text="Начальная дата:").grid(row=0, column=0, padx=10, pady=10, sticky="w")
        self.start_date_entry = DateEntry(date_frame, date_pattern='yyyy-mm-dd', width=15)
        self.start_date_entry.grid(row=0, column=1, padx=10, pady=10, sticky="e")

        ctk.CTkLabel(date_frame, text="Конечная дата:").grid(row=1, column=0, padx=10, pady=10, sticky="w")
        self.end_date_entry = DateEntry(date_frame, date_pattern='yyyy-mm-dd', width=15)
        self.end_date_entry.grid(row=1, column=1, padx=10, pady=10, sticky="e")

        # --- 3. Кнопки действий ---
        ctk.CTkButton(self, text="Сформировать отчет по датам", command=self.generate_report_from_selection).grid(row=4,
                                                                                                                  column=0,
                                                                                                                  padx=20,
                                                                                                                  pady=10,
                                                                                                                  sticky="ew",
                                                                                                                  ipady=5)

        quick_report_frame = ctk.CTkFrame(self, fg_color="transparent")
        quick_report_frame.grid(row=5, column=0, padx=20, pady=5, sticky="ew")
        quick_report_frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(quick_report_frame, text="Отчет за 24 часа", command=self.generate_daily_report).grid(row=0,
                                                                                                            column=0,
                                                                                                            padx=(0, 5),
                                                                                                            sticky="ew",
                                                                                                            ipady=5)
        ctk.CTkButton(quick_report_frame, text="Отчет за неделю", command=self.generate_weekly_report).grid(row=0,
                                                                                                            column=1,
                                                                                                            padx=(5, 0),
                                                                                                            sticky="ew",
                                                                                                            ipady=5)

    def generate_daily_report(self):
        self.generate_report(datetime.now() - timedelta(days=1), datetime.now(), "daily")

    def generate_weekly_report(self):
        self.generate_report(datetime.now() - timedelta(days=7), datetime.now(), "weekly")

    def generate_report_from_selection(self):
        start_date = self.start_date_entry.get_date()
        end_date = self.end_date_entry.get_date()
        if start_date > end_date:
            messagebox.showwarning("Внимание", "Начальная дата не может быть позже конечной.")
            return
        self.generate_report(start_date, end_date)

    def generate_report(self, start_date, end_date, report_type="custom"):
        # Получаем выбранные столбцы из чекбоксов
        selected_cols = [col_name for checkbox, col_name in self.column_checkboxes if checkbox.get() == 1]

        if not selected_cols:
            messagebox.showwarning("Внимание", "Не выбрано ни одного столбца!")
            return

        if 'parsed_at' not in self.columns:
            messagebox.showerror("Ошибка", "В таблице отсутствует столбец 'parsed_at'.")
            return

        start_date_str = start_date.strftime('%Y-%m-%d %H:%M:%S')
        end_date_str = end_date.strftime('%Y-%m-%d %H:%M:%S')

        try:
            con = sqlite3.connect(self.db_path)
            cols_for_query = ", ".join([f'"{col}"' for col in selected_cols])
            query = f"SELECT {cols_for_query} FROM {self.table_name} WHERE parsed_at BETWEEN ? AND ?"
            df = pd.read_sql_query(query, con, params=(start_date_str, end_date_str))
            con.close()

            if df.empty:
                messagebox.showinfo("Результат", "За выбранный период данные не найдены.")
                return

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            file_name = f"report_{report_type}_{timestamp}.xlsx"
            output_path = self.report_path / file_name

            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='Report')
                worksheet = writer.sheets['Report']
                for column in worksheet.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass

                    # Рассчитываем ширину, но ограничиваем ее сверху
                    adjusted_width = (max_length + 2) * 1.2
                    final_width = min(adjusted_width, 50)  # Ограничение в 50 единиц
                    worksheet.column_dimensions[column_letter].width = final_width

            messagebox.showinfo("Успех!", f"Отчет успешно создан:\n{output_path}")
            self._open_file(output_path)

        except Exception as e:
            messagebox.showerror("Ошибка при создании отчета", f"Произошла ошибка:\n{e}")

    def _open_file(self, filepath):
        try:
            if sys.platform == "win32":
                os.startfile(filepath)
            elif sys.platform == "darwin":
                subprocess.run(["open", filepath], check=True)
            else:
                subprocess.run(["xdg-open", filepath], check=True)
        except Exception as e:
            messagebox.showwarning("Не удалось открыть файл", f"Не удалось автоматически открыть файл.\nОшибка: {e}")


if __name__ == "__main__":
    def create_dummy_db_if_not_exists():
        db_file = Path(__file__).resolve().parent.parent / "tender_data.sqlite3"
        if not db_file.exists():
            print("Создается тестовая база данных tender_data.sqlite3...")
            # ... (код для создания тестовой БД остался без изменений)
            con = sqlite3.connect(db_file)
            cursor = con.cursor()
            cursor.execute("""
                CREATE TABLE tenders (
                    id INTEGER PRIMARY KEY,
                    tender_name TEXT,
                    customer TEXT,
                    price REAL,
                    parsed_at DATETIME,
                    very_long_description TEXT
                )
            """)
            now = datetime.now()
            sample_data = [
                (1, 'Поставка 20 ноутбуков для офиса', 'ООО "Рога и копыта"', 1500000.50,
                 (now - timedelta(hours=5)).strftime('%Y-%m-%d %H:%M:%S'),
                 'Это очень длинное описание, которое должно было бы растянуть столбец в Excel до невероятных размеров, но мы это предотвратим.'),
                (2, 'Ремонт кровли', 'ИП Иванов', 500000.00, (now - timedelta(hours=25)).strftime('%Y-%m-%d %H:%M:%S'),
                 'Краткое описание.'),
            ]
            cursor.executemany("INSERT INTO tenders VALUES (?, ?, ?, ?, ?, ?)", sample_data)
            con.commit()
            con.close()
            print("Тестовая база данных создана.")


    create_dummy_db_if_not_exists()

    app = ReportGeneratorApp()
    app.mainloop()