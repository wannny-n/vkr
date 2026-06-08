import os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import configparser
from pathlib import Path


class EnvFileEditor:
    def __init__(self, root):
        self.root = root
        self.root.title("Настройка .env файлов")
        self.root.geometry("750x650")

        # Настройка путей к .env файлам
        self.b2b_env_path = os.path.join("b2b", ".env")
        self.bidzaar_env_path = os.path.join("bidzaar", ".env")
        self.bicotender_env_path = os.path.join("bicotender", ".env")
        self.rostender_env_path = os.path.join("rostender", ".env")
        self.onlinecontract_env_path = os.path.join("onlinecontract", ".env")
        self.etp_metal_env_path = os.path.join("etp-metal", ".env")

        # Словари для хранения параметров
        self.b2b_params = {}
        self.bidzaar_params = {}
        self.bicotender_params = {}
        self.rostender_params = {}
        self.onlinecontract_params = {}
        self.etp_metal_params = {}

        # Создаем основные фреймы
        self.create_ui()

        # Загружаем параметры из файлов
        self.load_env_files()

        # Заполняем поля значениями из файлов
        self.populate_fields()

    def create_ui(self):

        # Создаем вкладки для разных настроек
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=5)

        # Вкладка для общих настроек
        common_frame = ttk.Frame(self.notebook)
        self.notebook.add(common_frame, text="Общие настройки")

        # Вкладка для настроек B2B
        self.b2b_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.b2b_frame, text="B2B-Energo")

        # Вкладка для настроек Bidzaar
        self.bidzaar_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.bidzaar_frame, text="Bidzaar")

        # Вкладка для настроек Bicotender
        self.bicotender_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.bicotender_frame, text="Bicotender")

        # Вкладка для настроек Rostender
        self.rostender_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.rostender_frame, text="Rostender")

        # Вкладка для настроек OnlineContract
        self.onlinecontract_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.onlinecontract_frame, text="OnlineContract")

        # Создаем поля для общих настроек
        common_settings = ttk.LabelFrame(common_frame, text="API и директории")
        common_settings.pack(fill="both", expand=True, padx=10, pady=10)

        # API Key
        ttk.Label(common_settings, text="DEEPSEEK_API_KEY:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.api_key_var = tk.StringVar()
        ttk.Entry(common_settings, textvariable=self.api_key_var, width=60).grid(row=0, column=1, padx=5, pady=5)

        # API URL
        ttk.Label(common_settings, text="DEEPSEEK_API_URL:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.api_url_var = tk.StringVar(value="https://api.deepseek.com")
        ttk.Entry(common_settings, textvariable=self.api_url_var, width=60).grid(row=1, column=1, padx=5, pady=5)

        # Директории
        ttk.Label(common_settings, text="RELEVANT_TENDERS_DIR:").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        self.relevant_dir_var = tk.StringVar(value="relevant_tenders")
        ttk.Entry(common_settings, textvariable=self.relevant_dir_var, width=60).grid(row=2, column=1, padx=5, pady=5)

        ttk.Label(common_settings, text="PARSED_TENDERS_DIR:").grid(row=3, column=0, padx=5, pady=5, sticky="w")
        self.parsed_dir_var = tk.StringVar(value="parsed_tenders")
        ttk.Entry(common_settings, textvariable=self.parsed_dir_var, width=60).grid(row=3, column=1, padx=5, pady=5)

        # Настройки для B2B
        # В методе create_ui() перед созданием b2b_settings
        b2b_path_frame = ttk.LabelFrame(self.b2b_frame, text="Путь к .env файлу")
        b2b_path_frame.pack(fill="x", padx=10, pady=5)

        ttk.Label(b2b_path_frame, text="B2B .env:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.b2b_path_var = tk.StringVar(value=self.b2b_env_path)
        ttk.Entry(b2b_path_frame, textvariable=self.b2b_path_var, width=50).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(b2b_path_frame, text="Обзор...", command=lambda: self.browse_file("b2b")).grid(row=0, column=2,
                                                                                                  padx=5, pady=5)

        b2b_settings = ttk.LabelFrame(self.b2b_frame, text="Настройки парсера B2B-Energo")
        b2b_settings.pack(fill="both", expand=True, padx=10, pady=10)

        ttk.Label(b2b_settings, text="MAX_PAGES:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.b2b_max_pages_var = tk.StringVar(value="1")
        ttk.Entry(b2b_settings, textvariable=self.b2b_max_pages_var, width=10).grid(row=0, column=1, padx=5, pady=5, sticky="w")

        ttk.Label(b2b_settings, text="WAIT_TIME (сек):").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.b2b_wait_time_var = tk.StringVar(value="5")
        ttk.Entry(b2b_settings, textvariable=self.b2b_wait_time_var, width=10).grid(row=1, column=1, padx=5, pady=5, sticky="w")

        ttk.Label(b2b_settings, text="BASE_URL:").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        self.b2b_base_url_var = tk.StringVar(value="https://www.b2b-energo.ru/market/?order_by=1&order_dir=0")
        ttk.Entry(b2b_settings, textvariable=self.b2b_base_url_var, width=60).grid(row=2, column=1, columnspan=3, padx=5, pady=5)

        ttk.Label(b2b_settings, text="HEADLESS:").grid(row=3, column=0, padx=5, pady=5, sticky="w")
        self.b2b_headless_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(b2b_settings, variable=self.b2b_headless_var).grid(row=3, column=1, padx=5, pady=5, sticky="w")
        # В методе create_ui() после создания b2b_settings
        b2b_buttons = ttk.Frame(self.b2b_frame)
        b2b_buttons.pack(fill="x", padx=10, pady=5)
        ttk.Button(b2b_buttons, text="Применить настройки", command=self.save_b2b).pack(side="right", padx=5)

        # Настройки для Bidzaar
        # В методе create_ui() перед созданием bidzaar_settings
        bidzaar_path_frame = ttk.LabelFrame(self.bidzaar_frame, text="Путь к .env файлу")
        bidzaar_path_frame.pack(fill="x", padx=10, pady=5)

        ttk.Label(bidzaar_path_frame, text="Bidzaar .env:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.bidzaar_path_var = tk.StringVar(value=self.bidzaar_env_path)
        ttk.Entry(bidzaar_path_frame, textvariable=self.bidzaar_path_var, width=50).grid(row=0, column=1, padx=5,
                                                                                         pady=5)
        ttk.Button(bidzaar_path_frame, text="Обзор...", command=lambda: self.browse_file("bidzaar")).grid(row=0,
                                                                                                          column=2,
                                                                                                          padx=5,
                                                                                                          pady=5)

        bidzaar_settings = ttk.LabelFrame(self.bidzaar_frame, text="Настройки парсера Bidzaar")
        bidzaar_settings.pack(fill="both", expand=True, padx=10, pady=10)

        ttk.Label(bidzaar_settings, text="MAX_TENDERS:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.bidzaar_max_tenders_var = tk.StringVar(value="20")
        ttk.Entry(bidzaar_settings, textvariable=self.bidzaar_max_tenders_var, width=10).grid(row=0, column=1, padx=5, pady=5, sticky="w")

        ttk.Label(bidzaar_settings, text="HEADLESS:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.bidzaar_headless_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(bidzaar_settings, variable=self.bidzaar_headless_var).grid(row=1, column=1, padx=5, pady=5, sticky="w")
        # В методе create_ui() после создания bidzaar_settings
        bidzaar_buttons = ttk.Frame(self.bidzaar_frame)
        bidzaar_buttons.pack(fill="x", padx=10, pady=5)
        ttk.Button(bidzaar_buttons, text="Применить настройки", command=self.save_bidzaar).pack(side="right", padx=5)

        # Настройки для Bicotender
        # В методе create_ui() перед созданием bicotender_settings
        bicotender_path_frame = ttk.LabelFrame(self.bicotender_frame, text="Путь к .env файлу")
        bicotender_path_frame.pack(fill="x", padx=10, pady=5)

        ttk.Label(bicotender_path_frame, text="Bicotender .env:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.bicotender_path_var = tk.StringVar(value=self.bicotender_env_path)
        ttk.Entry(bicotender_path_frame, textvariable=self.bicotender_path_var, width=50).grid(row=0, column=1, padx=5,
                                                                                               pady=5)
        ttk.Button(bicotender_path_frame, text="Обзор...", command=lambda: self.browse_file("bicotender")).grid(row=0,
                                                                                                                column=2,
                                                                                                                padx=5,
                                                                                                                pady=5)

        bicotender_settings = ttk.LabelFrame(self.bicotender_frame, text="Настройки парсера Bicotender")
        bicotender_settings.pack(fill="both", expand=True, padx=10, pady=10)

        ttk.Label(bicotender_settings, text="BICO_URL:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.bicotender_url_var = tk.StringVar(value="https://www.bicotender.ru/tc/search/advanced/?forgotten=&keywords=&search_by%5B%5D=name&search_by%5B%5D=search_by_lots&search_by%5B%5D=keywordsInSrcNoticeNumber&multiregions=0&multiregions=1&status_id%5B%5D=3&status_id%5B%5D=4&status_id%5B%5D=5&nokeywords=&no_exclude_by_positions=1&costRub%5Bfrom%5D=&costRub%5Bto%5D=&costRub%5Bcurrency%5D=1&costRub%5BwithZero%5D=0&costRub%5BonlyInSelectedCurrency%5D=0&prepaymentPercent%5Bfrom%5D=&prepaymentPercent%5Bto%5D=&submit=%D0%9D%D0%B0%D0%B9%D1%82%D0%B8+%D1%82%D0%B5%D0%BD%D0%B4%D0%B5%D1%80%D1%8B&order=bcNewness+DESC&on_page=100")
        ttk.Entry(bicotender_settings, textvariable=self.bicotender_url_var, width=80).grid(row=0, column=1, padx=5, pady=5, sticky="w")

        ttk.Label(bicotender_settings, text="MAX_PAGES:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.bicotender_max_pages_var = tk.StringVar(value="5")
        ttk.Entry(bicotender_settings, textvariable=self.bicotender_max_pages_var, width=10).grid(row=1, column=1, padx=5, pady=5, sticky="w")

        ttk.Label(bicotender_settings, text="HEADLESS:").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        self.bicotender_headless_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(bicotender_settings, variable=self.bicotender_headless_var).grid(row=2, column=1, padx=5, pady=5, sticky="w")

        ttk.Label(bicotender_settings, text="MAX_DOWNLOAD_TENDERS:").grid(row=3, column=0, padx=5, pady=5, sticky="w")
        self.bicotender_max_download_tenders_var = tk.StringVar(value="10")
        ttk.Entry(bicotender_settings, textvariable=self.bicotender_max_download_tenders_var, width=10).grid(row=3, column=1, padx=5, pady=5, sticky="w")

        self.bicotender_api_url_var = self.api_url_var
        self.bicotender_api_key_var = self.api_key_var
        # В методе create_ui() после создания bicotender_settings
        bicotender_buttons = ttk.Frame(self.bicotender_frame)
        bicotender_buttons.pack(fill="x", padx=10, pady=5)
        ttk.Button(bicotender_buttons, text="Применить настройки", command=self.save_bicotender).pack(side="right",
                                                                                                      padx=5)

        # Настройки rostender
        # В методе create_ui() перед созданием rostender_settings
        rostender_path_frame = ttk.LabelFrame(self.rostender_frame, text="Путь к .env файлу")
        rostender_path_frame.pack(fill="x", padx=10, pady=5)

        ttk.Label(rostender_path_frame, text="Rostender .env:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.rostender_path_var = tk.StringVar(value=self.rostender_env_path)
        ttk.Entry(rostender_path_frame, textvariable=self.rostender_path_var, width=50).grid(row=0, column=1, padx=5,
                                                                                             pady=5)
        ttk.Button(rostender_path_frame, text="Обзор...", command=lambda: self.browse_file("rostender")).grid(row=0,
                                                                                                              column=2,
                                                                                                              padx=5,
                                                                                                              pady=5)

        rostender_settings = ttk.LabelFrame(self.rostender_frame, text="Настройки парсера Rostender")
        rostender_settings.pack(fill="both", expand=True, padx=10, pady=10)

        ttk.Label(rostender_settings, text="BASE_URL:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.rostender_base_url_var = tk.StringVar(value="https://rostender.info/extsearch")
        ttk.Entry(rostender_settings, textvariable=self.rostender_base_url_var, width=60).grid(row=0, column=1, padx=5,
                                                                                               pady=5)

        ttk.Label(rostender_settings, text="MAX_PAGES:").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        self.rostender_max_pages_var = tk.StringVar(value="5")
        ttk.Entry(rostender_settings, textvariable=self.rostender_max_pages_var, width=10).grid(row=2, column=1, padx=5,
                                                                                                pady=5, sticky="w")

        ttk.Label(rostender_settings, text="USER_AGENT:").grid(row=3, column=0, padx=5, pady=5, sticky="w")
        self.rostender_user_agent_var = tk.StringVar(value="Mozilla/5.0 (Windows NT 10.0; Win64; x64)")
        ttk.Entry(rostender_settings, textvariable=self.rostender_user_agent_var, width=60).grid(row=3, column=1,
                                                                                                 padx=5, pady=5)

        ttk.Label(rostender_settings, text="HEADLESS:").grid(row=4, column=0, padx=5, pady=5, sticky="w")
        self.rostender_headless_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(rostender_settings, variable=self.rostender_headless_var).grid(row=4, column=1, padx=5, pady=5,
                                                                                       sticky="w")

        ttk.Label(rostender_settings, text="LIMIT:").grid(row=5, column=0, padx=5, pady=5, sticky="w")
        self.rostender_limit_var = tk.StringVar(value="None")
        ttk.Entry(rostender_settings, textvariable=self.rostender_limit_var, width=10).grid(row=5, column=1, padx=5,
                                                                                            pady=5, sticky="w")

        # Используем общие API настройки
        self.rostender_api_url_var = self.api_url_var
        self.rostender_api_key_var = self.api_key_var

        # В методе create_ui() после создания rostender_settings
        rostender_buttons = ttk.Frame(self.rostender_frame)
        rostender_buttons.pack(fill="x", padx=10, pady=5)
        ttk.Button(rostender_buttons, text="Применить настройки", command=self.save_rostender).pack(side="right",
                                                                                                    padx=5)

        # Новые поля для LOGIN_USERNAME и LOGIN_PASSWORD
        ttk.Label(bicotender_settings, text="LOGIN_USERNAME:").grid(row=6, column=0, padx=5, pady=5, sticky="w")
        self.bicotender_username_var = tk.StringVar(value="client4889413")
        ttk.Entry(bicotender_settings, textvariable=self.bicotender_username_var, width=40).grid(row=6, column=1, padx=5, pady=5, sticky="w")

        ttk.Label(bicotender_settings, text="LOGIN_PASSWORD:").grid(row=7, column=0, padx=5, pady=5, sticky="w")
        self.bicotender_password_var = tk.StringVar(value="Prorh68513")
        ttk.Entry(bicotender_settings, textvariable=self.bicotender_password_var, width=40).grid(row=7, column=1, padx=5, pady=5, sticky="w")
        # Кнопки для сохранения
        buttons_frame = ttk.Frame(self.root)
        buttons_frame.pack(fill="x", padx=10, pady=10)

        ttk.Button(buttons_frame, text="Применить ко всем", command=self.save_all).pack(side="left", padx=5)

        ttk.Button(buttons_frame, text="Обновить", command=self.load_env_files).pack(side="right", padx=5)

        # Настройки для OnlineContract
        onlinecontract_path_frame = ttk.LabelFrame(self.onlinecontract_frame, text="Путь к .env файлу")
        onlinecontract_path_frame.pack(fill="x", padx=10, pady=5)

        ttk.Label(onlinecontract_path_frame, text="OnlineContract .env:").grid(row=0, column=0, padx=5, pady=5,
                                                                               sticky="w")
        self.onlinecontract_path_var = tk.StringVar(value=self.onlinecontract_env_path)
        ttk.Entry(onlinecontract_path_frame, textvariable=self.onlinecontract_path_var, width=50).grid(row=0, column=1,
                                                                                                       padx=5, pady=5)
        ttk.Button(onlinecontract_path_frame, text="Обзор...", command=lambda: self.browse_file("onlinecontract")).grid(
            row=0, column=2, padx=5, pady=5)

        onlinecontract_settings = ttk.LabelFrame(self.onlinecontract_frame, text="Настройки парсера OnlineContract")
        onlinecontract_settings.pack(fill="both", expand=True, padx=10, pady=10)

        ttk.Label(onlinecontract_settings, text="MAX_PAGES:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.onlinecontract_max_pages_var = tk.StringVar(value="0")
        ttk.Entry(onlinecontract_settings, textvariable=self.onlinecontract_max_pages_var, width=10).grid(row=0,
                                                                                                            column=1,
                                                                                                            padx=5,
                                                                                                            pady=5,
                                                                                                            sticky="w")

        ttk.Label(onlinecontract_settings, text="HEADLESS:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.onlinecontract_headless_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(onlinecontract_settings, variable=self.onlinecontract_headless_var).grid(row=1, column=1,
                                                                                                 padx=5, pady=5,
                                                                                                 sticky="w")
        ttk.Label(onlinecontract_settings, text="LOGIN_USERNAME:").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        self.onlinecontract_username_var = tk.StringVar(value="gmx470910612")
        ttk.Entry(onlinecontract_settings, textvariable=self.onlinecontract_username_var, width=40).grid(row=2,
                                                                                                         column=1,
                                                                                                         padx=5, pady=5,
                                                                                                         sticky="w")

        ttk.Label(onlinecontract_settings, text="LOGIN_PASSWORD:").grid(row=3, column=0, padx=5, pady=5, sticky="w")
        self.onlinecontract_password_var = tk.StringVar(value="d97fee22bc40")
        ttk.Entry(onlinecontract_settings, textvariable=self.onlinecontract_password_var, width=40).grid(row=3,
                                                                                                         column=1,
                                                                                                         padx=5, pady=5,
                                                                                                         sticky="w")
        # Используем общие API настройки
        self.onlinecontract_api_url_var = self.api_url_var
        self.onlinecontract_api_key_var = self.api_key_var

        onlinecontract_buttons = ttk.Frame(self.onlinecontract_frame)
        onlinecontract_buttons.pack(fill="x", padx=10, pady=5)
        ttk.Button(onlinecontract_buttons, text="Применить настройки", command=self.save_onlinecontract).pack(
            side="right", padx=5)

        # Вкладка для настроек etp-metal
        self.etp_metal_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.etp_metal_frame, text="ETP-Metal")

        etp_metal_path_frame = ttk.LabelFrame(self.etp_metal_frame, text="Путь к .env файлу")
        etp_metal_path_frame.pack(fill="x", padx=10, pady=5)

        ttk.Label(etp_metal_path_frame, text="ETP-Metal .env:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.etp_metal_path_var = tk.StringVar(value="etp-metal/.env")
        ttk.Entry(etp_metal_path_frame, textvariable=self.etp_metal_path_var, width=50).grid(row=0, column=1, padx=5,
                                                                                             pady=5)
        ttk.Button(etp_metal_path_frame, text="Обзор...", command=lambda: self.browse_file("etp-metal")).grid(row=0,
                                                                                                              column=2,
                                                                                                              padx=5,
                                                                                                              pady=5)

        etp_metal_settings = ttk.LabelFrame(self.etp_metal_frame, text="Настройки парсера ETP-Metal")
        etp_metal_settings.pack(fill="both", expand=True, padx=10, pady=10)

        # Поля настроек
        ttk.Label(etp_metal_settings, text="MAX_PAGES:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.etp_metal_max_pages_var = tk.StringVar(value="2")
        ttk.Entry(etp_metal_settings, textvariable=self.etp_metal_max_pages_var, width=10).grid(row=0, column=1, padx=5,
                                                                                                pady=5, sticky="w")

        ttk.Label(etp_metal_settings, text="HEADLESS:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.etp_metal_headless_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(etp_metal_settings, variable=self.etp_metal_headless_var).grid(row=1, column=1, padx=5, pady=5,
                                                                                       sticky="w")

        ttk.Label(etp_metal_settings, text="LOGIN:").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        self.etp_metal_login_var = tk.StringVar(value="d.kuzhabaev@krus-zapad.ru")
        ttk.Entry(etp_metal_settings, textvariable=self.etp_metal_login_var, width=40).grid(row=2, column=1, padx=5,
                                                                                            pady=5, sticky="w")

        ttk.Label(etp_metal_settings, text="PASSWORD:").grid(row=3, column=0, padx=5, pady=5, sticky="w")
        self.etp_metal_password_var = tk.StringVar(value="Agruik9379@")
        ttk.Entry(etp_metal_settings, textvariable=self.etp_metal_password_var, width=40).grid(row=3, column=1, padx=5,
                                                                                               pady=5, sticky="w")

        etp_metal_buttons = ttk.Frame(self.etp_metal_frame)
        etp_metal_buttons.pack(fill="x", padx=10, pady=5)
        ttk.Button(etp_metal_buttons, text="Применить настройки", command=self.save_etp_metal).pack(side="right",
                                                                                                    padx=5)

    def browse_file(self, file_type):
        filetypes = [("Env файлы", "*.env"), ("Все файлы", "*.*")]
        filename = filedialog.askopenfilename(
            title=f"Выберите {file_type} .env файл",
            filetypes=filetypes
        )

        if filename:
            if file_type == "b2b":
                self.b2b_path_var.set(filename)
                self.b2b_env_path = filename
            elif file_type == "bidzaar":
                self.bidzaar_path_var.set(filename)
                self.bidzaar_env_path = filename
            elif file_type == "bicotender":
                self.bicotender_path_var.set(filename)
                self.bicotender_env_path = filename
            elif file_type == "rostender":
                self.rostender_path_var.set(filename)
                self.rostender_env_path = filename
            elif file_type == "onlinecontract":
                self.onlinecontract_path_var.set(filename)
                self.onlinecontract_env_path = filename
            elif file_type == "etp-metal":
                self.etp_metal_path_var.set(filename)
                self.etp_metal_env_path = filename

            # Перезагрузить файлы
            self.load_env_files()

    def load_env_files(self):
        # Загружаем B2B .env
        self.b2b_params = self.parse_env_file(self.b2b_path_var.get())

        # Загружаем Bidzaar .env
        self.bidzaar_params = self.parse_env_file(self.bidzaar_path_var.get())

        # Загружаем Bicotender .env
        self.bicotender_params = self.parse_env_file(self.bicotender_path_var.get())

        # rostender
        self.rostender_params = self.parse_env_file(self.rostender_path_var.get())
        # Загружаем OnlineContract .env
        self.onlinecontract_params = self.parse_env_file(self.onlinecontract_path_var.get())
        # Загружаем ETP-Metal .env
        self.etp_metal_params = self.parse_env_file(self.etp_metal_path_var.get())

        # Заполняем поля значениями
        self.populate_fields()

    def parse_env_file(self, file_path):
        params = {}
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    if '=' in line:
                        key, value = line.split('=', 1)
                        params[key.strip()] = value.strip()
        except Exception as e:
            messagebox.showerror("Ошибка чтения файла", f"Не удалось прочитать файл {file_path}: {str(e)}")
        return params

    def populate_fields(self):
        # Общие настройки (используем значения из B2B или Bidzaar)
        self.api_key_var.set(self.b2b_params.get('DEEPSEEK_API_KEY', self.bidzaar_params.get('DEEPSEEK_API_KEY', '')))
        self.api_url_var.set(self.b2b_params.get('DEEPSEEK_API_URL', self.bidzaar_params.get('DEEPSEEK_API_URL', 'https://api.deepseek.com')))
        self.relevant_dir_var.set(self.b2b_params.get('RELEVANT_TENDERS_DIR', self.bidzaar_params.get('RELEVANT_TENDERS_DIR', 'relevant_tenders')))
        self.parsed_dir_var.set(self.b2b_params.get('PARSED_TENDERS_DIR', self.bidzaar_params.get('PARSED_TENDERS_DIR', 'parsed_tenders')))

        # B2B настройки
        self.b2b_max_pages_var.set(self.b2b_params.get('MAX_PAGES', '1'))
        self.b2b_wait_time_var.set(self.b2b_params.get('WAIT_TIME', '5'))
        self.b2b_base_url_var.set(self.b2b_params.get('BASE_URL', 'https://www.b2b-energo.ru/market/?order_by=1&order_dir=0'))
        self.b2b_headless_var.set(self.b2b_params.get('HEADLESS', 'False').lower() in ['true', '1', 't'])

        # Bidzaar настройки
        self.bidzaar_max_tenders_var.set(self.bidzaar_params.get('MAX_TENDERS', '20'))
        self.bidzaar_headless_var.set(self.bidzaar_params.get('HEADLESS', 'False').lower() in ['true', '1', 't'])

        # Bicotender настройки
        self.bicotender_url_var.set(self.bicotender_params.get('BICO_URL', "https://www.bicotender.ru/tc/search/advanced/?forgotten=&keywords=&search_by%5B%5D=name&search_by%5B%5D=search_by_lots&search_by%5B%5D=keywordsInSrcNoticeNumber&multiregions=0&multiregions=1&status_id%5B%5D=3&status_id%5B%5D=4&status_id%5B%5D=5&nokeywords=&no_exclude_by_positions=1&costRub%5Bfrom%5D=&costRub%5Bto%5D=&costRub%5Bcurrency%5D=1&costRub%5BwithZero%5D=0&costRub%5BonlyInSelectedCurrency%5D=0&prepaymentPercent%5Bfrom%5D=&prepaymentPercent%5Bto%5D=&submit=%D0%9D%D0%B0%D0%B9%D1%82%D0%B8+%D1%82%D0%B5%D0%BD%D0%B4%D0%B5%D1%80%D1%8B&order=bcNewness+DESC&on_page=100"))
        self.bicotender_max_pages_var.set(self.bicotender_params.get('MAX_PAGES', '5'))
        self.bicotender_headless_var.set(self.bicotender_params.get('HEADLESS', 'False').lower() in ['true', '1', 't'])
        self.bicotender_max_download_tenders_var.set(self.bicotender_params.get('MAX_DOWNLOAD_TENDERS', '10'))

        # Если для bicotender заданы DEEPSEEK настройки - можно их использовать
        # При необходимости можно разнести их от общих настроек
        self.bicotender_api_url_var.set(self.bicotender_params.get('DEEPSEEK_API_URL', self.api_url_var.get()))
        self.bicotender_api_key_var.set(self.bicotender_params.get('DEEPSEEK_API_KEY', self.api_key_var.get()))

        # Добавьте после заполнения других полей
        self.rostender_base_url_var.set(self.rostender_params.get('BASE_URL', 'https://rostender.info/extsearch'))
        self.rostender_max_pages_var.set(self.rostender_params.get('MAX_PAGES', '5'))
        self.rostender_user_agent_var.set(
            self.rostender_params.get('USER_AGENT', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'))
        self.rostender_headless_var.set(self.rostender_params.get('HEADLESS', 'False').lower() in ['true', '1', 't'])
        self.rostender_limit_var.set(self.rostender_params.get('LIMIT', 'None'))

        # OnlineContract настройки
        self.onlinecontract_max_pages_var.set(self.onlinecontract_params.get('MAX_PAGES', '20'))
        self.onlinecontract_headless_var.set(
            self.onlinecontract_params.get('HEADLESS', 'True').lower() in ['true', '1', 't'])
        self.onlinecontract_username_var.set(self.onlinecontract_params.get('LOGIN_USERNAME', 'gmx470910612'))
        self.onlinecontract_password_var.set(self.onlinecontract_params.get('LOGIN_PASSWORD', 'd97fee22bc40'))

        # ETP-Metal настройки
        self.etp_metal_max_pages_var.set(self.etp_metal_params.get('MAX_PAGES', '2'))
        self.etp_metal_headless_var.set(self.etp_metal_params.get('HEADLESS', 'False').lower() in ['true', '1', 't'])
        self.etp_metal_login_var.set(self.etp_metal_params.get('LOGIN', 'd.kuzhabaev@krus-zapad.ru'))
        self.etp_metal_password_var.set(self.etp_metal_params.get('PASSWORD', 'Agruik9379@'))

    def save_b2b(self):
        try:
            env_content = self.generate_b2b_env()
            with open(self.b2b_path_var.get(), 'w', encoding='utf-8') as f:
                f.write(env_content)
            messagebox.showinfo("Сохранено", "Настройки B2B-Energo успешно сохранены!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить настройки: {str(e)}")

    def save_bidzaar(self):
        try:
            env_content = self.generate_bidzaar_env()
            with open(self.bidzaar_path_var.get(), 'w', encoding='utf-8') as f:
                f.write(env_content)
            messagebox.showinfo("Сохранено", "Настройки Bidzaar успешно сохранены!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить настройки: {str(e)}")

    def save_bicotender(self):
        try:
            env_content = self.generate_bicotender_env()
            with open(self.bicotender_path_var.get(), 'w', encoding='utf-8') as f:
                f.write(env_content)
            messagebox.showinfo("Сохранено", "Настройки Bicotender успешно сохранены!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить настройки: {str(e)}")

    def save_rostender(self):
        try:
            env_content = self.generate_rostender_env()
            with open(self.rostender_path_var.get(), 'w', encoding='utf-8') as f:
                f.write(env_content)
            messagebox.showinfo("Сохранено", "Настройки Rostender успешно сохранены!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить настройки: {str(e)}")

    def save_onlinecontract(self):
        try:
            env_content = self.generate_onlinecontract_env()
            with open(self.onlinecontract_path_var.get(), 'w', encoding='utf-8') as f:
                f.write(env_content)
            messagebox.showinfo("Сохранено", "Настройки OnlineContract успешно сохранены!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить настройки: {str(e)}")

    def save_etp_metal(self):
        """Сохраняет настройки ETP-Metal"""
        try:
            env_content = self.generate_etp_metal_env()
            with open(self.etp_metal_path_var.get(), 'w', encoding='utf-8') as f:
                f.write(env_content)
            messagebox.showinfo("Сохранено", "Настройки ETP-Metal успешно сохранены!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить настройки: {str(e)}")
    def save_all(self):
        try:
            # Сохраняем B2B
            b2b_content = self.generate_b2b_env()
            with open(self.b2b_path_var.get(), 'w', encoding='utf-8') as f:
                f.write(b2b_content)

            # Сохраняем Bidzaar
            bidzaar_content = self.generate_bidzaar_env()
            with open(self.bidzaar_path_var.get(), 'w', encoding='utf-8') as f:
                f.write(bidzaar_content)

            # Сохраняем Bicotender
            bicotender_content = self.generate_bicotender_env()
            with open(self.bicotender_path_var.get(), 'w', encoding='utf-8') as f:
                f.write(bicotender_content)

            # Сохраняем Rostender
            rostender_content = self.generate_rostender_env()
            with open(self.rostender_path_var.get(), 'w', encoding='utf-8') as f:
                f.write(rostender_content)

            # Сохраняем OnlineContract
            onlinecontract_content = self.generate_onlinecontract_env()
            with open(self.onlinecontract_path_var.get(), 'w', encoding='utf-8') as f:
                f.write(onlinecontract_content)

            # Сохраняем ETP-Metal
            etp_metal_content = self.generate_etp_metal_env()
            with open(self.etp_metal_path_var.get(), 'w', encoding='utf-8') as f:
                f.write(etp_metal_content)

            messagebox.showinfo("Сохранено", "Все настройки успешно сохранены!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить настройки: {str(e)}")

    def generate_b2b_env(self):
        # Формируем содержимое .env файла для B2B
        content = "# Конфигурация для парсера B2B-Energo\n"
        content += "# Количество страниц для парсинга\n"
        content += f"MAX_PAGES={self.b2b_max_pages_var.get()}\n\n"
        content += "# Время ожидания между страницами (в секундах)\n"
        content += f"WAIT_TIME={self.b2b_wait_time_var.get()}\n\n"
        content += "# Базовый URL для парсинга\n"
        content += f"BASE_URL={self.b2b_base_url_var.get()}\n\n"
        content += "# Запускать браузер в headless режиме (True/False)\n"
        content += f"HEADLESS={'True' if self.b2b_headless_var.get() else 'False'}\n\n"
        content += "# DeepSeek API конфигурация\n"
        content += f"DEEPSEEK_API_URL={self.api_url_var.get()}\n"
        content += f"DEEPSEEK_API_KEY={self.api_key_var.get()}\n\n"
        content += "# Директории для обработки тендеров\n"
        content += f"RELEVANT_TENDERS_DIR={self.relevant_dir_var.get()}\n"
        content += f"PARSED_TENDERS_DIR={self.parsed_dir_var.get()}\n"
        return content

    def generate_bidzaar_env(self):
        # Формируем содержимое .env файла для Bidzaar
        content = f"MAX_TENDERS={self.bidzaar_max_tenders_var.get()}\n\n"
        content += f"HEADLESS={'True' if self.bidzaar_headless_var.get() else 'False'}\n\n"
        content += "# DeepSeek API конфигурация\n"
        content += f"DEEPSEEK_API_URL={self.api_url_var.get()}\n"
        content += f"DEEPSEEK_API_KEY={self.api_key_var.get()}\n\n"
        content += "# Директории для обработки тендеров\n"
        content += f"RELEVANT_TENDERS_DIR={self.relevant_dir_var.get()}\n"
        content += f"PARSED_TENDERS_DIR={self.parsed_dir_var.get()}\n"
        return content

    def generate_bicotender_env(self):
        # Формируем содержимое .env файла для Bicotender с новыми параметрами
        content = "# Параметры для парсера Bicotender\n"
        content += f"BICO_URL={self.bicotender_url_var.get()}\n"
        content += f"MAX_PAGES={self.bicotender_max_pages_var.get()}\n"
        content += f"HEADLESS={'True' if self.bicotender_headless_var.get() else 'False'}\n\n"
        content += "# Параметры для менеджера контента\n"
        content += f"MAX_DOWNLOAD_TENDERS={self.bicotender_max_download_tenders_var.get()}\n\n"
        content += "# DeepSeek API Конфигурация\n"
        content += f"DEEPSEEK_API_URL={self.bicotender_api_url_var.get()}\n"
        content += f"DEEPSEEK_API_KEY={self.bicotender_api_key_var.get()}\n\n"
        content += "# Аутентификация Bicotender\n"
        content += f"LOGIN_USERNAME={self.bicotender_username_var.get()}\n"
        content += f"LOGIN_PASSWORD={self.bicotender_password_var.get()}\n"
        return content

    def generate_rostender_env(self):
        # Формируем содержимое .env файла для Rostender
        content = "BASE_URL={}\n".format(self.rostender_base_url_var.get())
        content += "MAX_PAGES={}\n".format(self.rostender_max_pages_var.get())
        content += "USER_AGENT={}\n".format(self.rostender_user_agent_var.get())
        content += "HEADLESS={}\n".format('True' if self.rostender_headless_var.get() else 'False')
        content += "LIMIT={}\n\n".format(self.rostender_limit_var.get())
        content += "# DeepSeek API конфигурация\n"
        content += "DEEPSEEK_API_URL={}\n".format(self.api_url_var.get())
        content += "DEEPSEEK_API_KEY={}\n".format(self.api_key_var.get())
        return content

    def generate_onlinecontract_env(self):
        # Формируем содержимое .env файла для OnlineContract
        content = "# Конфигурация для парсера OnlineContract\n"
        content += f"MAX_PAGES={self.onlinecontract_max_pages_var.get()}\n"
        content += f"HEADLESS={'True' if self.onlinecontract_headless_var.get() else 'False'}\n\n"
        content += f"LOGIN_USERNAME={self.onlinecontract_username_var.get()}\n"
        content += f"LOGIN_PASSWORD={self.onlinecontract_password_var.get()}\n"
        content += "# DeepSeek API конфигурация\n"
        content += f"DEEPSEEK_API_URL={self.api_url_var.get()}\n"
        content += f"DEEPSEEK_API_KEY={self.api_key_var.get()}\n"
        return content

    def generate_etp_metal_env(self):
        """Формируем содержимое .env файла для ETP-Metal"""
        content = f"HEADLESS={'True' if self.etp_metal_headless_var.get() else 'False'}\n"
        content += f"MAX_PAGES={self.etp_metal_max_pages_var.get()}\n"
        content += f"LOGIN={self.etp_metal_login_var.get()}\n"
        content += f"PASSWORD={self.etp_metal_password_var.get()}\n"
        content += f"RELEVANT_TENDERS_DIR={self.relevant_dir_var.get()}\n"
        content += f"PARSED_TENDERS_DIR={self.parsed_dir_var.get()}\n\n"
        content += "# DeepSeek API конфигурация\n"
        content += f"DEEPSEEK_API_URL={self.api_url_var.get()}\n"
        content += f"DEEPSEEK_API_KEY={self.api_key_var.get()}\n"
        return content


if __name__ == "__main__":
    root = tk.Tk()
    app = EnvFileEditor(root)
    root.mainloop()
