# tgbot/core/tgbot_keys.py
# Файл с кнопками для интерфейса ботов
from tgbot.core.tgbot_logic import get_tenders_for_check_paginated, get_tenders_for_week_paginated
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton


# Клавиатура для пользовательского бота
def get_user_main_keyboard():
    keyboard = [
        [KeyboardButton(text="📋 Проверить тендеры")],
        [KeyboardButton(text="📝 Обратная связь"), KeyboardButton(text="ℹ️ Помощь")],
        [KeyboardButton(text="📊 Статус"), KeyboardButton(text="📚 О боте")],
        # Заменяем старую кнопку на новую, ведущую в подменю
        [KeyboardButton(text="⚙️ Настройки")]
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)

def get_settings_keyboard():
    keyboard = [
        [KeyboardButton(text="⚙️ Настройка промптов")],
        [KeyboardButton(text="📊 Статистика по ключевым словам")],
        # Добавляем новую кнопку для управления уведомлениями
        [KeyboardButton(text="🔔 Управление уведомлениями")],
        [KeyboardButton(text="🔙 Главное меню")]
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)
def get_stats_keywords_period_keyboard() -> ReplyKeyboardMarkup:
    """Создает клавиатуру для выбора периода статистики."""
    kb = [
        [KeyboardButton(text="📊 Статистика за день")],
        [KeyboardButton(text="📅 Статистика за неделю")],
        [KeyboardButton(text="↩️ Отмена")]
    ]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True, one_time_keyboard=True)


def get_user_cancel_keyboard():
    keyboard = [[KeyboardButton(text="❌ Отмена")]]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


# ИЗМЕНЕНО: Inline клавиатура для работы с тендерами с поддержкой пагинации
def get_tenders_keyboard(has_prev=False, has_next=False, current_page=0, list_type="24h"):
    """
    Создает клавиатуру для тендеров с возможностью пагинации.

    Args:
        has_prev: есть ли предыдущая страница
        has_next: есть ли следующая страница
        current_page: текущая страница
        list_type: тип списка ("24h" или "week")
    """
    keyboard = [
        [
            InlineKeyboardButton(text="📋 Актуальное за 24ч", callback_data="tenders_24h"),
        ],
        [
            InlineKeyboardButton(text="📅 Актуальное за неделю", callback_data="tenders_week")
        ],
        [
            InlineKeyboardButton(text="📊 Все за 24ч", callback_data="all_tenders_24h"),
            InlineKeyboardButton(text="🔍 Поиск", callback_data="search_tenders")
        ]
    ]

    # НОВОЕ: Добавляем кнопки пагинации, если они нужны
    if has_prev or has_next:
        pagination_row = []

        if has_prev:
            pagination_row.append(InlineKeyboardButton(
                text="◀️ Назад",
                callback_data=f"page_prev_{list_type}_{current_page}"
            ))

        if has_next:
            pagination_row.append(InlineKeyboardButton(
                text="▶️ Дальше",
                callback_data=f"page_next_{list_type}_{current_page}"
            ))

        # Добавляем ряд с кнопками пагинации
        keyboard.append(pagination_row)

    # Добавляем кнопку скачивания в конце
    keyboard.append([
        InlineKeyboardButton(text="📥 Скачать Excel", callback_data="download_excel")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)

def get_prompt_edit_keyboard():
    """Клавиатура для редактирования промптов"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📝 Изменить Title промпт",
                               callback_data="edit_title_prompt")
        ],
        [
            InlineKeyboardButton(text="📝 Изменить Full промпт",
                               callback_data="edit_full_prompt")
        ],
        [
            InlineKeyboardButton(text="👀 Просмотреть промпты",
                               callback_data="view_prompts")
        ],
        [
            InlineKeyboardButton(text="🔙 Вернуться в меню",
                               callback_data="back_to_main")
        ]
    ])

# НОВОЕ: Специальная функция для создания клавиатуры только с пагинацией
def get_pagination_keyboard_only(has_prev=False, has_next=False, current_page=0, list_type="24h", total_pages=1):
    """
    Создает клавиатуру только с кнопками пагинации и закрытия.
    """
    keyboard = []

    # Ряд с навигацией
    if has_prev or has_next:
        nav_row = []

        if has_prev:
            nav_row.append(InlineKeyboardButton(
                text="◀️ Назад",
                callback_data=f"page_prev_{list_type}_{current_page}"
            ))

        # Показываем текущую страницу
        nav_row.append(InlineKeyboardButton(
            text=f"{current_page + 1}/{total_pages}",
            callback_data="current_page_info"
        ))

        if has_next:
            nav_row.append(InlineKeyboardButton(
                text="▶️ Дальше",
                callback_data=f"page_next_{list_type}_{current_page}"
            ))

        keyboard.append(nav_row)

    # Кнопка закрытия
    keyboard.append([
        InlineKeyboardButton(text="❌ Закрыть", callback_data="close_pagination")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# Остальные функции остаются без изменений...

# Inline клавиатура для выбора периода статистики
def get_stats_period_keyboard():
    keyboard = [
        [
            InlineKeyboardButton(text="📅 За день", callback_data="stats_1day"),
            InlineKeyboardButton(text="📅 За 3 дня", callback_data="stats_3days")
        ],
        [
            InlineKeyboardButton(text="📅 За неделю", callback_data="stats_7days"),
            InlineKeyboardButton(text="📅 За месяц", callback_data="stats_30days")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# Inline клавиатура для выбора типа экспорта
def get_export_keyboard():
    keyboard = [
        [
            InlineKeyboardButton(text="📥 Релевантные за 24ч", callback_data="export_relevant_24h"),
            InlineKeyboardButton(text="📥 Релевантные за неделю", callback_data="export_relevant_week")
        ],
        [
            InlineKeyboardButton(text="📥 Все за 24ч", callback_data="export_all_24h"),
            InlineKeyboardButton(text="📥 Все за неделю", callback_data="export_all_week")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# Клавиатура для админского бота
def get_admin_main_keyboard():
    """Возвращает основную клавиатуру для админа"""
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="📨 Непрочитанные сообщения"),
                KeyboardButton(text="📊 Статистика")
            ],
            [
                KeyboardButton(text="👥 Список пользователей"),
                KeyboardButton(text="💬 Список чатов")
            ],
            [
                KeyboardButton(text="📈 Статистика тендеров"),
                KeyboardButton(text="🔍 Принудительная проверка")
            ],
            [
                KeyboardButton(text="🔑 Управление доступом"),
                KeyboardButton(text="⚙️ Настройки")
            ]
        ],
        resize_keyboard=True
    )
    return keyboard


def get_text_input_keyboard():
    """Клавиатура при вводе текста"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="❌ Отмена")],
            [KeyboardButton(text="🔙 Вернуться в меню промптов")]
        ],
        resize_keyboard=True
    )

def get_prompt_edit_keyboard():
    """Клавиатура для редактирования промптов"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📝 Изменить Title промпт", callback_data="edit_title_prompt"),
            InlineKeyboardButton(text="📝 Изменить Full промпт", callback_data="edit_full_prompt")
        ],
        [
            InlineKeyboardButton(text="👀 Просмотреть текущие промпты", callback_data="view_prompts")
        ],
        [
            InlineKeyboardButton(text="↩️ Вернуть предыдущий промпт", callback_data="revert_to_previous")
        ],
        [
            InlineKeyboardButton(text="🔙 Вернуться в главное меню", callback_data="back_to_main")
        ]
    ])
def get_admin_feedback_keyboard(feedback_id):
    keyboard = [
        [
            InlineKeyboardButton(text="✅ Ответить", callback_data=f"reply_{feedback_id}"),
            InlineKeyboardButton(text="🔄 Отметить как отвеченное", callback_data=f"mark_replied_{feedback_id}")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# Inline клавиатура для управления тендерами (для админа)
def get_admin_tender_management_keyboard():
    keyboard = [
        [
            InlineKeyboardButton(text="🔍 Проверить новые", callback_data="admin_check_new"),
            InlineKeyboardButton(text="📊 Статистика БД", callback_data="admin_db_stats")
        ],
        [
            InlineKeyboardButton(text="📥 Экспорт всех", callback_data="admin_export_all"),
            InlineKeyboardButton(text="🗑️ Очистка старых", callback_data="admin_cleanup")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# Inline клавиатура для подтверждения действий
def get_confirmation_keyboard(action_data):
    keyboard = [
        [
            InlineKeyboardButton(text="✅ Да", callback_data=f"confirm_{action_data}"),
            InlineKeyboardButton(text="❌ Нет", callback_data=f"cancel_{action_data}")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# ИЗМЕНЕНО: Обновленная функция пагинации
def get_pagination_keyboard(current_page, total_pages, prefix="page", list_type="24h"):
    """
    Создает клавиатуру пагинации с улучшенной навигацией.
    """
    keyboard = []

    # Кнопки навигации
    nav_buttons = []

    if current_page > 0:
        nav_buttons.append(InlineKeyboardButton(
            text="◀️ Назад",
            callback_data=f"page_prev_{list_type}_{current_page}"
        ))

    # Показываем текущую страницу
    nav_buttons.append(InlineKeyboardButton(
        text=f"{current_page + 1}/{total_pages}",
        callback_data="current_page_info"
    ))

    if current_page < total_pages - 1:
        nav_buttons.append(InlineKeyboardButton(
            text="▶️ Дальше",
            callback_data=f"page_next_{list_type}_{current_page}"
        ))

    keyboard.append(nav_buttons)

    # Кнопки быстрого перехода (если страниц много)
    if total_pages > 5:
        quick_nav = []

        # Первая страница
        if current_page > 2:
            quick_nav.append(InlineKeyboardButton(
                text="1",
                callback_data=f"page_goto_{list_type}_0"
            ))

        # Последняя страница
        if current_page < total_pages - 3:
            quick_nav.append(InlineKeyboardButton(
                text=str(total_pages),
                callback_data=f"page_goto_{list_type}_{total_pages - 1}"
            ))

        if quick_nav:
            keyboard.append(quick_nav)

    # Кнопка закрытия
    keyboard.append([
        InlineKeyboardButton(text="❌ Закрыть", callback_data="close_pagination")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# Остальные функции остаются без изменений...

# Inline клавиатура для детального просмотра тендера
def get_tender_detail_keyboard(tender_id):
    keyboard = [
        [
            InlineKeyboardButton(text="🔗 Открыть ссылку", url=""),  # URL будет установлен динамически
            InlineKeyboardButton(text="📋 Копировать", callback_data=f"copy_tender_{tender_id}")
        ],
        [
            InlineKeyboardButton(text="📤 Поделиться", callback_data=f"share_tender_{tender_id}"),
            InlineKeyboardButton(text="⭐ В избранное", callback_data=f"favorite_tender_{tender_id}")
        ],
        [
            InlineKeyboardButton(text="🔙 Назад к списку", callback_data="back_to_list")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# Inline клавиатура для фильтров поиска
def get_search_filters_keyboard():
    keyboard = [
        [
            InlineKeyboardButton(text="📊 По источнику", callback_data="filter_source"),
            InlineKeyboardButton(text="📅 По дате", callback_data="filter_date")
        ],
        [
            InlineKeyboardButton(text="🏢 По заказчику", callback_data="filter_customer"),
            InlineKeyboardButton(text="📂 По категории", callback_data="filter_category")
        ],
        [
            InlineKeyboardButton(text="✅ Только релевантные", callback_data="filter_relevant"),
            InlineKeyboardButton(text="🔍 Расширенный поиск", callback_data="advanced_search")
        ],
        [
            InlineKeyboardButton(text="🗑️ Сбросить фильтры", callback_data="reset_filters")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# НОВОЕ: Константы для callback данных пагинации
class PaginationCallbacks:
    PAGE_PREV = "page_prev"
    PAGE_NEXT = "page_next"
    PAGE_GOTO = "page_goto"
    CLOSE_PAGINATION = "close_pagination"
    CURRENT_PAGE_INFO = "current_page_info"

# Константы для API и конфигурации
API_TOKENS = {
    "user": "7477059367:AAEiSScCxTnaFnJ_Sszev8p1LlXZmrtwMU4",
    "admin": "7693931870:AAEk3wpG8ZZVJBw0vzuJEFOIFESbynBlxA4"
}

AUTH_PASSWORD = "kruszapad"
ADMIN_ID = 5795069802  # Замените на ваш ID в Telegram


# Константы для callback данных
class CallbackData:
    # Тендеры
    TENDERS_24H = "tenders_24h"
    TENDERS_WEEK = "tenders_week"
    ALL_TENDERS_24H = "all_tenders_24h"
    SEARCH_TENDERS = "search_tenders"
    TENDER_STATS = "tender_stats"
    DOWNLOAD_EXCEL = "download_excel"

    # Статистика
    STATS_1DAY = "stats_1day"
    STATS_3DAYS = "stats_3days"
    STATS_7DAYS = "stats_7days"
    STATS_30DAYS = "stats_30days"

    # Экспорт
    EXPORT_RELEVANT_24H = "export_relevant_24h"
    EXPORT_RELEVANT_WEEK = "export_relevant_week"
    EXPORT_ALL_24H = "export_all_24h"
    EXPORT_ALL_WEEK = "export_all_week"

    # Админские функции
    ADMIN_CHECK_NEW = "admin_check_new"
    ADMIN_DB_STATS = "admin_db_stats"
    ADMIN_EXPORT_ALL = "admin_export_all"
    ADMIN_CLEANUP = "admin_cleanup"

    # Фильтры
    FILTER_SOURCE = "filter_source"
    FILTER_DATE = "filter_date"
    FILTER_CUSTOMER = "filter_customer"
    FILTER_CATEGORY = "filter_category"
    FILTER_RELEVANT = "filter_relevant"
    ADVANCED_SEARCH = "advanced_search"
    RESET_FILTERS = "reset_filters"


# Эмодзи для различных статусов
class Emoji:
    # Статусы
    SUCCESS = "✅"
    ERROR = "❌"
    WARNING = "⚠️"
    INFO = "ℹ️"
    LOADING = "⏳"

    # Тендеры
    TENDER = "📋"
    RELEVANT = "⭐"
    NEW = "🆕"
    URGENT = "🔥"

    # Действия
    SEARCH = "🔍"
    DOWNLOAD = "📥"
    UPLOAD = "📤"
    SHARE = "📤"
    COPY = "📋"

    # Навигация
    BACK = "🔙"
    FORWARD = "➡️"
    UP = "⬆️"
    DOWN = "⬇️"

    # Категории
    DOCUMENT = "📄"
    STATISTICS = "📈"
    SETTINGS = "⚙️"
    HELP = "❓"
    ABOUT = "📚"


# Функция для создания динамической клавиатуры на основе данных
def create_dynamic_keyboard(items, callback_prefix, columns=2):
    """
    Создает динамическую inline клавиатуру на основе списка элементов.

    Args:
        items: список кортежей (text, callback_data_suffix)
        callback_prefix: префикс для callback_data
        columns: количество колонок в клавиатуре
    """
    keyboard = []
    row = []

    for i, (text, suffix) in enumerate(items):
        button = InlineKeyboardButton(
            text=text,
            callback_data=f"{callback_prefix}_{suffix}"
        )
        row.append(button)

        if len(row) == columns or i == len(items) - 1:
            keyboard.append(row)
            row = []

    return InlineKeyboardMarkup(inline_keyboard=keyboard)
