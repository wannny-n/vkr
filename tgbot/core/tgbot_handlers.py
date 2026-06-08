# tgbot/core/tgbot_handlers.py
# Файл с обработчиками сообщений для ботов
import sqlite3
import sys
import aiohttp
import aiofiles
from aiogram import Bot, Dispatcher, types, F
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from aiogram.filters.command import Command
from aiogram.enums.parse_mode import ParseMode
from aiogram.fsm.state import State, StatesGroup
from aiogram.client.default import DefaultBotProperties
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.types import BotCommand

import asyncio
import logging
import os
import traceback

import tgbot.core.tgbot_keys
from tgbot.core.tgbot_logic import (
    init_database, is_chat_authorized, is_user_authorized, authorize_chat, authorize_user,
    get_all_authorized_chats, load_config, save_feedback, get_all_feedback, mark_feedback_as_replied,
    get_statistics, get_authorized_users, get_authorized_chats_info,
    get_user_info, get_chat_info, scheduled_tender_check,
    # Новые функции для работы с БД
    send_unsent_tenders, get_tenders_for_check, get_tenders_for_week,
    get_all_tenders_24h, create_tenders_excel, cleanup_temp_files,
    search_tenders, get_tender_statistics,get_tenders_for_check_paginated, get_tenders_for_week_paginated,
    get_edit_password, check_edit_rights, grant_edit_rights, save_prompts, get_current_prompts, set_edit_password,
notify_users_about_prompt_change, get_backup_prompts, get_latest_prompt,save_new_prompt, get_prompt_by_id,  get_pending_proposed_prompts, mark_proposed_prompt_as_notified,
    approve_proposed_prompt, reject_proposed_prompt, get_proposed_prompt_by_id,
    check_new_proposed_prompts, get_keywords_statistics, get_weekly_keywords_statistics_by_day, enable_prompt_notifications,
    disable_prompt_notifications,
    get_prompt_notification_status

)

from tgbot.core.tgbot_keys import (
    get_user_main_keyboard, get_user_cancel_keyboard, get_text_input_keyboard,
    get_admin_main_keyboard, get_admin_feedback_keyboard, get_prompt_edit_keyboard,get_stats_keywords_period_keyboard
)

# Получаем логгер
logger = logging.getLogger("TELEGRAM_BOT")

# Загружаем конфигурацию
config = load_config()
USER_BOT_TOKEN = config.get("user_bot_token")
ADMIN_BOT_TOKEN = config.get("admin_bot_token")
PASSWORD = config.get("password", "kruszapad")
ADMIN_ID = config.get("admin_id", 123456789)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(BASE_DIR)
# Определяем пути
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
TGBOT_DIR = os.path.dirname(CURRENT_DIR)
CONFIG_DIR = os.path.join(TGBOT_DIR, 'config')
LOGS_DIR = os.path.join(TGBOT_DIR, 'logs')
DB_FILE = os.path.join(BASE_DIR,'config', 'bot_database.db')

PROXY_FILE = os.path.join(BASE_DIR, 'proxy.txt')


print(f"USER_BOT_TOKEN: {USER_BOT_TOKEN[:10]}..." if USER_BOT_TOKEN else "USER_BOT_TOKEN: None")
print(f"ADMIN_BOT_TOKEN: {ADMIN_BOT_TOKEN[:10]}..." if ADMIN_BOT_TOKEN else "ADMIN_BOT_TOKEN: None")

# Создаем диспетчеры для ботов
user_dp = Dispatcher(storage=MemoryStorage())
admin_dp = Dispatcher(storage=MemoryStorage())


# Классы для состояний FSM
class AuthStates(StatesGroup):
    waiting_for_password = State()


class FeedbackStates(StatesGroup):
    waiting_for_feedback = State()


class AdminReplyStates(StatesGroup):
    waiting_for_reply = State()
    waiting_for_user_id = State()
    waiting_for_message = State()


class SearchStates(StatesGroup):
    waiting_for_keywords = State()

class PaginationStates(StatesGroup):
    viewing_tenders_24h = State()
    viewing_tenders_week = State()

class PromptEditStates(StatesGroup):
    waiting_for_password = State()
    editing_title_prompt = State()
    editing_full_prompt = State()

class StatsStates(StatesGroup):
    choosing_period = State()
# Функция для создания клавиатуры с кнопками тендеров



# ПОЛЬЗОВАТЕЛЬСКИЙ БОТ

@user_dp.message(Command("start"))
async def cmd_start(message: types.Message):
    try:
        user_id = message.from_user.id
        chat_id = message.chat.id

        logger.info(f"Команда /start от пользователя {user_id} в чате {chat_id}")

        chat_authorized = is_chat_authorized(chat_id)
        user_authorized = is_user_authorized(user_id)

        logger.info(f"Статус авторизации: чат - {chat_authorized}, пользователь - {user_authorized}")

        if chat_authorized:
            await message.answer(
                "👋 Этот чат уже авторизован! Я бот для отслеживания релевантных тендеров. "
                "Я буду автоматически отправлять уведомления о новых тендерах.",
                reply_markup=get_user_main_keyboard()
            )
        elif user_authorized:
            chat_type = message.chat.type
            chat_title = message.chat.title if chat_type != "private" else f"Личный чат с {message.from_user.first_name}"

            logger.info(f"Попытка авторизации чата {chat_id} ({chat_title}) пользователем {user_id}")

            if authorize_chat(chat_id, chat_type, chat_title, user_id):
                await message.answer(
                    "✅ Чат успешно авторизован! Я буду отправлять уведомления о новых тендерах в этот чат.",
                    reply_markup=get_user_main_keyboard()
                )
            else:
                await message.answer("❌ Произошла ошибка при авторизации чата. Пожалуйста, попробуйте позже.")
        else:
            await message.answer(
                "👋 Привет! Я бот для отслеживания релевантных тендеров.\n\n"
                "Для начала работы необходимо авторизоваться. Используйте команду:\n"
                "/auth ПАРОЛЬ\n\n"
                "Если вы не знаете пароль, обратитесь к администратору."
            )
    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /start: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды. Пожалуйста, попробуйте позже.")


@user_dp.message(F.text == "❌ Отмена")
async def button_cancel(message: types.Message, state: FSMContext):
    await cmd_cancel(message, state)


@user_dp.message(Command("cancel"))
async def cmd_cancel(message: types.Message, state: FSMContext):
    try:
        current_state = await state.get_state()
        if current_state:
            await state.clear()
            await message.answer(
                "❌ Действие отменено.",
                reply_markup=get_user_main_keyboard()
            )
        else:
            await message.answer(
                "Нет активных действий для отмены.",
                reply_markup=get_user_main_keyboard()
            )
    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /cancel: {e}")
        await message.answer("❌ Произошла ошибка.")

@user_dp.message(Command("auth"))
async def cmd_auth_with_password(message: types.Message):
    try:
        user_id = message.from_user.id
        chat_id = message.chat.id

        if is_chat_authorized(chat_id):
            await message.answer(
                "👋 Этот чат уже авторизован! Я буду отправлять уведомления о новых тендерах в этот чат.",
                reply_markup=get_user_main_keyboard()
            )
            return

        command_args = message.text.split(maxsplit=1)

        if len(command_args) < 2:
            await message.answer(
                "⚠️ Пароль не указан. Используйте команду:\n"
                "/auth ПАРОЛЬ\n\n"
                "Например: /auth password123\n\n"
                "Если вы не знаете пароль, обратитесь к администратору."
            )
            return

        entered_password = command_args[1].strip()

        try:
            await message.delete()
        except Exception as e:
            logger.warning(f"Не удалось удалить сообщение с паролем: {e}")

        if entered_password == PASSWORD:
            username = message.from_user.username
            first_name = message.from_user.first_name
            last_name = message.from_user.last_name

            if authorize_user(user_id, username, first_name, last_name):
                chat_type = message.chat.type
                chat_title = message.chat.title if chat_type != "private" else f"Личный чат с {first_name}"

                if authorize_chat(chat_id, chat_type, chat_title, user_id):
                    await message.answer(
                        "✅ Пароль верный! Вы и этот чат авторизованы.",
                        reply_markup=get_user_main_keyboard()
                    )
                    await message.answer(
                        "🤖 Я бот для отслеживания релевантных тендеров. "
                        "Я буду автоматически отправлять уведомления о новых тендерах в этот чат."
                    )
                else:
                    await message.answer("✅ Пароль верный! Вы авторизованы, но произошла ошибка при авторизации чата.")
            else:
                await message.answer("✅ Пароль верный! Но произошла ошибка при авторизации.")
        else:
            await message.answer("❌ Неверный пароль. Попробуйте еще раз с командой /auth ПАРОЛЬ")
    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /auth: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды. Пожалуйста, попробуйте позже.")


# Добавьте эту команду в user_bot.py или где у вас обработчики команд
@user_dp.message(Command("weekly_stats"))
async def cmd_weekly_stats(message: types.Message):
    """Команда для получения статистики по ключевым словам за неделю с разбивкой по дням."""
    if not is_user_authorized(message.from_user.id):
        await message.answer("❌ Вы не авторизованы. Используйте /start для авторизации.")
        return

    await message.answer("⏳ Формирую статистику за неделю по дням... Это может занять некоторое время.")

    try:
        # 1. Получаем статистику, вызвав новую функцию
        weekly_stats = await get_weekly_keywords_statistics_by_day()

        # 2. Проверяем, есть ли вообще какие-либо данные
        # any(...) проверяет, есть ли хоть в одном дне total_count > 0
        if not weekly_stats or not any(day_data['total_count'] for day_data in weekly_stats.values()):
            await message.answer("За последнюю неделю релевантных тендеров не найдено.")
            return

        # 3. Формируем красивое сообщение
        response = "📊 <b>Статистика по ключевым словам за неделю</b>\n\n"

        # Проходимся по словарю, где ключи - дни недели
        for day_name, day_data in weekly_stats.items():
            # Если в этот день не было тендеров, пропускаем его, чтобы не засорять отчет
            if day_data['total_count'] == 0:
                continue

            # Добавляем заголовок для дня
            response += f"<b><u>{day_name}</u></b> (Всего: {day_data['total_count']})\n"

            # Добавляем статистику по ключевым словам для этого дня
            for keyword_group, count in day_data['keywords']:
                # Обрезаем слишком длинные названия групп для лучшего отображения
                if len(keyword_group) > 60:
                    keyword_display = keyword_group[:60] + "..."
                else:
                    keyword_display = keyword_group

                response += f"  • {keyword_display}: <code>{count}</code>\n"

            # Добавляем пустую строку для разделения дней
            response += "\n"

        # 4. Отправляем сообщение
        # Важно: если данных очень много, сообщение может превысить лимит Telegram (4096 символов).
        # В этом случае потребуется логика для разбиения сообщения на части.
        # Для начала этого варианта будет достаточно.
        if len(response) > 4096:
            # Простой способ обойти ограничение - отправить как документ
            import io
            file = io.BytesIO(response.encode('utf-8'))
            await message.answer_document(
                types.BufferedInputFile(file.getvalue(), filename='weekly_stats.txt'),
                caption="📄 Отчет слишком большой, поэтому отправлен в виде файла."
            )
        else:
            await message.answer(response, parse_mode="HTML")

    except Exception as e:
        logger.error(f"Ошибка при получении недельной статистики: {e}")
        await message.answer(f"❌ Произошла ошибка при получении недельной статистики: {str(e)}")
@user_dp.message(Command("stats_keywords"))
async def cmd_stats_keywords(message: types.Message):
    """Команда для ручного получения статистики по ключевым словам"""
    if not is_user_authorized(message.from_user.id):
        await message.answer("❌ Вы не авторизованы. Используйте /start для авторизации.")
        return

    await message.answer("⏳ Формирую статистику по ключевым словам...")

    try:
        # Получаем статистику
        total_count, keyword_stats = await get_keywords_statistics()

        if total_count == 0:
            await message.answer("За последние 24 часа релевантных тендеров не найдено.")
            return

        # Формируем сообщение
        response = "📊 <b>Статистика по ключевым словам за последние 24 часа</b>\n\n"
        response += f"🔍 Всего найдено релевантных тендеров: {total_count}\n\n"
        response += "<b>По группам ключевых слов:</b>\n\n"

        for keyword_group, count in keyword_stats:
            if len(keyword_group) > 100:
                keyword_display = keyword_group[:100] + "..."
            else:
                keyword_display = keyword_group

            response += f"• {keyword_display}: {count}\n"

        await message.answer(response, parse_mode="HTML")

    except Exception as e:
        logger.error(f"Ошибка при получении статистики: {e}")
        await message.answer(f"❌ Произошла ошибка при получении статистики: {str(e)}")

@user_dp.message(Command("check"))
async def cmd_check(message: types.Message, state: FSMContext):
    try:
        chat_id = message.chat.id

        if not is_chat_authorized(chat_id):
            await message.answer("❌ Этот чат не авторизован. Используйте /auth ПАРОЛЬ для авторизации.")
            return

        await message.answer("🔍 Проверяю релевантные тендеры за последние 24 часа...")

        # Получаем первую страницу с пагинацией
        result = await get_tenders_for_check_paginated(page=0, page_size=7)

        # Сохраняем состояние пагинации
        await state.set_state(PaginationStates.viewing_tenders_24h)
        await state.update_data(current_page=result['current_page'])

        # Создаем клавиатуру с пагинацией
        keyboard = tgbot.core.tgbot_keys.get_tenders_keyboard(
            has_prev=result['has_prev'],
            has_next=result['has_next'],
            current_page=result['current_page'],
            list_type="24h"
        )

        await message.answer(
            result['message'],
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard,
            disable_web_page_preview=True
        )

    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /check: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды. Пожалуйста, попробуйте позже.")


@user_dp.message(Command("search"))
async def cmd_search(message: types.Message, state: FSMContext):
    try:
        chat_id = message.chat.id

        if not is_chat_authorized(chat_id):
            await message.answer("❌ Этот чат не авторизован. Используйте /auth ПАРОЛЬ для авторизации.")
            return

        await message.answer(
            "🔍 Введите ключевые слова для поиска тендеров:\n"
            "Можно указать несколько слов через пробел.\n\n"
            "Для отмены используйте /cancel",
            reply_markup=get_user_cancel_keyboard()
        )

        await state.set_state(SearchStates.waiting_for_keywords)

    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /search: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды.")


@user_dp.message(Command("edit_prompts"))
async def cmd_edit_prompts(message: types.Message, state: FSMContext):
    """Команда для получения доступа к редактированию промптов"""
    try:
        user_id = message.from_user.id

        # Проверяем, авторизован ли чат
        if not is_chat_authorized(message.chat.id):
            await message.answer("❌ Этот чат не авторизован. Используйте /auth ПАРОЛЬ для авторизации.")
            return

        # Проверяем, есть ли уже права
        if check_edit_rights(user_id):
            # Создаем клавиатуру напрямую здесь
            keyboard = get_prompt_edit_keyboard()

            await message.answer(
                "У вас есть права на редактирование промптов. Выберите действие:",
                reply_markup=keyboard
            )
            return

        # Если прав нет, запрашиваем пароль
        await message.answer(
            "Для получения доступа к редактированию промптов введите пароль.\n"
            "Для отмены используйте /cancel"
        )
        await state.set_state(PromptEditStates.waiting_for_password)

        # Пытаемся удалить сообщение с командой для безопасности
        try:
            await message.delete()
        except:
            pass

    except Exception as e:
        logger.error(f"Ошибка в команде edit_prompts: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка")


@user_dp.message(Command("check_proxy"))
async def cmd_check_proxy(message: types.Message):
    """Команда для проверки работоспособности текущего прокси."""
    try:
        user_id = message.from_user.id
        # Проверяем авторизацию, чтобы посторонние не могли проверять прокси
        if not is_user_authorized(user_id):
            await message.answer("❌ Вы не авторизованы. Используйте /auth ПАРОЛЬ.")
            return

        if not os.path.exists(PROXY_FILE):
            await message.answer(f"❌ Файл с прокси не найден: {PROXY_FILE}")
            return

        # Читаем прокси из файла
        async with aiofiles.open(PROXY_FILE, 'r') as f:
            proxy_url = (await f.read()).strip()

        if not proxy_url:
            await message.answer("❌ Файл с прокси пуст.")
            return

        await message.answer(f"🔄 Проверяю прокси...\n<code>{proxy_url}</code>", parse_mode="HTML")

        # Тестируем прокси через запрос к ipify или httpbin
        try:
            timeout = aiohttp.ClientTimeout(total=10)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                start_time = asyncio.get_running_loop().time()
                # Используем httpbin для получения IP, видимого через прокси
                async with session.get('http://httpbin.org/ip', proxy=proxy_url) as response:
                    duration = asyncio.get_running_loop().time() - start_time

                    if response.status == 200:
                        data = await response.json()
                        ip = data.get('origin', 'Неизвестно')
                        await message.answer(
                            f"✅ <b>Прокси работает!</b>\n"
                            f"🌍 IP адрес: <code>{ip}</code>\n"
                            f"⏱ Пинг: {duration:.2f} сек.",
                            parse_mode="HTML"
                        )
                    else:
                        await message.answer(f"⚠️ Прокси вернул статус: {response.status}")
        except Exception as e:
            await message.answer(f"❌ <b>Прокси не работает.</b>\nОшибка: {str(e)}", parse_mode="HTML")

    except Exception as e:
        logger.error(f"Ошибка в команде check_proxy: {e}")
        await message.answer("❌ Произошла ошибка при проверке.")


@user_dp.message(Command("change_proxy"))
async def cmd_change_proxy(message: types.Message):
    """Команда для смены прокси. Формат: /change_proxy user:pass@ip:port"""
    try:
        user_id = message.from_user.id
        if not is_user_authorized(user_id):
            await message.answer("❌ Вы не авторизованы.")
            return

        # Получаем аргументы команды
        args = message.text.split(maxsplit=1)
        if len(args) < 2:
            await message.answer(
                "⚠️ Укажите данные прокси.\n"
                "<b>Формат:</b> <code>/change_proxy user:pass@ip:port</code>",
                parse_mode="HTML"
            )
            return

        raw_proxy = args[1].strip()

        # Автоматически добавляем http:// если его нет
        if not raw_proxy.startswith("http"):
            new_proxy = f"http://{raw_proxy}"
        else:
            new_proxy = raw_proxy

        # Базовая валидация (наличие @ и :)
        if "@" not in new_proxy or ":" not in new_proxy.split("@")[1]:
            await message.answer(
                "⚠️ Подозрительный формат прокси. Убедитесь, что формат: <code>user:pass@ip:port</code>",
                parse_mode="HTML"
            )
            # Мы не прерываем выполнение, так как форматы могут быть разными, но предупреждаем

        # Записываем в файл (используем стандартный open, т.к. запись короткая)
        with open(PROXY_FILE, 'w', encoding='utf-8') as f:
            f.write(new_proxy)

        await message.answer(
            f"✅ <b>Прокси успешно обновлен!</b>\n"
            f"Новое значение: <code>{new_proxy}</code>\n\n"
            f"Рекомендую проверить его командой /check_proxy",
            parse_mode="HTML"
        )
        logger.info(f"Пользователь {user_id} изменил прокси.")

    except Exception as e:
        logger.error(f"Ошибка в команде change_proxy: {e}")
        await message.answer("❌ Ошибка при сохранении прокси.")
# Обработчики callback-кнопок
@user_dp.callback_query(lambda c: c.data == "view_prompts")
async def callback_view_prompts(callback_query: types.CallbackQuery):
    try:
        if not check_edit_rights(callback_query.from_user.id):
            await callback_query.answer("❌ Нет прав на просмотр промптов")
            return

        prompts = await get_current_prompts()
        if not prompts:
            await callback_query.message.answer("❌ Ошибка при чтении промптов")
            return

        await callback_query.message.answer(
            "📋 <b>Title промпт:</b>\n\n" + prompts['title'][:3000],
            parse_mode=ParseMode.HTML
        )

        keyboard = get_prompt_edit_keyboard()

        await callback_query.message.answer(
            "📋 <b>Full промпт:</b>\n\n" + prompts['full'][:3000],
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard
        )

        await callback_query.answer()

    except Exception as e:
        logger.error(f"Ошибка при просмотре промптов: {e}")
        await callback_query.answer("❌ Произошла ошибка")


@user_dp.message(F.text == "🔙 Вернуться в меню промптов")
async def button_back_to_prompts(message: types.Message, state: FSMContext):
    """Возврат в меню промптов"""
    await state.clear()
    await message.answer(
        "Выберите действие:",
        reply_markup=get_prompt_edit_keyboard()
    )

@user_dp.callback_query(lambda c: c.data == "edit_title_prompt")
async def callback_edit_title_prompt(callback_query: types.CallbackQuery, state: FSMContext):
    """Обработчик кнопки редактирования title промпта"""
    try:
        if not check_edit_rights(callback_query.from_user.id):
            await callback_query.answer("❌ Нет прав на редактирование")
            return

        await callback_query.message.answer(
            "📝 Отправьте новый текст для Title промпта.\n"
            "Для отмены используйте /cancel",
            reply_markup=get_text_input_keyboard()
        )
        await state.set_state(PromptEditStates.editing_title_prompt)
        await callback_query.answer()

    except Exception as e:
        logger.error(f"Ошибка при редактировании title промпта: {e}")
        await callback_query.answer("❌ Произошла ошибка")


@user_dp.callback_query(lambda c: c.data == "edit_full_prompt")
async def callback_edit_full_prompt(callback_query: types.CallbackQuery, state: FSMContext):
    """Обработчик кнопки редактирования full промпта"""
    try:
        if not check_edit_rights(callback_query.from_user.id):
            await callback_query.answer("❌ Нет прав на редактирование")
            return

        await callback_query.message.answer(
            "📝 Отправьте новый текст для Full промпта.\n"
            "Для отмены используйте /cancel",
            reply_markup=get_text_input_keyboard()

        )
        await state.set_state(PromptEditStates.editing_full_prompt)
        await callback_query.answer()

    except Exception as e:
        logger.error(f"Ошибка при редактировании full промпта: {e}")
        await callback_query.answer("❌ Произошла ошибка")


@user_dp.callback_query(lambda c: c.data == "view_prompt_changes")
async def callback_view_prompt_changes(callback_query: types.CallbackQuery):
    """Показывает изменения в промптах"""
    try:
        # Получаем текущие промпты
        current_prompts = await get_current_prompts()
        if not current_prompts:
            await callback_query.answer("❌ Ошибка при чтении промптов")
            return

        # Получаем последний бэкап
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM prompt_changes ORDER BY changed_at DESC LIMIT 1"
        )
        result = cursor.fetchone()
        conn.close()

        if not result:
            await callback_query.answer("❌ История изменений не найдена")
            return

        change_id = result[0]
        old_prompts = get_backup_prompts(change_id)

        if not old_prompts:
            await callback_query.answer("❌ Не удалось получить предыдущую версию")
            return

        # Создаем сообщение с изменениями
        message_text = "📋 <b>Изменения в промптах:</b>\n\n"
        message_text += "<b>Title промпт:</b>\n"
        message_text += f"Было: {old_prompts['default']['title'][:500]}...\n\n"
        message_text += f"Стало: {current_prompts['title'][:500]}...\n\n"
        message_text += "<b>Full промпт:</b>\n"
        message_text += f"Было: {old_prompts['default']['full'][:500]}...\n\n"
        message_text += f"Стало: {current_prompts['full'][:500]}..."

        # Создаем клавиатуру с кнопкой отката
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="↩️ Вернуть предыдущую версию",
                callback_data=f"restore_prompts_{change_id}"
            )]
        ])

        await callback_query.message.answer(
            message_text,
            reply_markup=keyboard,
            parse_mode=ParseMode.HTML
        )
        await callback_query.answer()

    except Exception as e:
        logger.error(f"Ошибка при просмотре изменений промптов: {e}")
        await callback_query.answer("❌ Произошла ошибка")


@user_dp.callback_query(lambda c: c.data.startswith("restore_prompts_"))
async def callback_restore_prompts(callback_query: types.CallbackQuery):
    """Восстанавливает предыдущую версию промптов"""
    try:
        if not check_edit_rights(callback_query.from_user.id):
            await callback_query.answer("❌ Нет прав на редактирование промптов")
            return

        change_id = int(callback_query.data.split("_")[2])
        old_prompts = get_backup_prompts(change_id)

        if not old_prompts:
            await callback_query.answer("❌ Не удалось получить предыдущую версию")
            return

        # Сохраняем текущие промпты как бэкап
        current_prompts = await get_current_prompts()
        await save_prompts(
            title_prompt=old_prompts['default']['title'],
            full_prompt=old_prompts['default']['full']
        )

        # Оповещаем пользователей
        await notify_users_about_prompt_change(
            callback_query.bot,
            current_prompts,
            old_prompts['default']
        )

        await callback_query.answer("✅ Промпты восстановлены")

    except Exception as e:
        logger.error(f"Ошибка при восстановлении промптов: {e}")
        await callback_query.answer("❌ Произошла ошибка")


@user_dp.callback_query(lambda c: c.data.startswith("view_prompt_"))
async def callback_view_specific_prompt(callback_query: types.CallbackQuery):
    """Обработчик кнопки просмотра конкретного промпта"""
    try:
        prompt_id = int(callback_query.data.split('_')[2])
        prompt = await get_prompt_by_id(prompt_id)

        if not prompt:
            await callback_query.answer("❌ Промпт не найден")
            return

        # Создаем клавиатуру с кнопкой возврата
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="↩️ Вернуть предыдущий промпт",
                callback_data=f"revert_prompt_{prompt_id}"
            )]
        ])

        # Отправляем информацию о промпте
        message_text = (
            f"📋 <b>Промпт #{prompt['id']}</b>\n"
            f"Время создания: {prompt['timestamp']}\n"
            f"Источник: {'🤖 AI' if prompt['ai'] else '👤 Ручное изменение'}\n\n"
            f"<b>Title промпт:</b>\n{prompt['title']}\n\n"
            f"<b>Full промпт:</b>\n{prompt['full']}"
        )

        await callback_query.message.edit_text(
            message_text,
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard
        )
        await callback_query.answer()

    except Exception as e:
        logger.error(f"Ошибка при просмотре промпта: {e}")
        await callback_query.answer("❌ Произошла ошибка")


@user_dp.callback_query(lambda c: c.data == "revert_to_previous")
async def callback_revert_to_previous(callback_query: types.CallbackQuery):
    """Обработчик кнопки возврата к предыдущему промпту"""
    try:
        if not check_edit_rights(callback_query.from_user.id):
            await callback_query.answer("❌ Нет прав на редактирование промптов")
            return

        # Проверяем путь к БД
        logger.info(f"Путь к БД: {DB_FILE}")
        if not os.path.exists(DB_FILE):
            logger.error("База данных не найдена!")
            await callback_query.answer("❌ База данных не найдена")
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        # Проверяем содержимое таблицы
        cursor.execute('SELECT COUNT(*) FROM prompts')
        count = cursor.fetchone()[0]
        logger.info(f"Всего промптов в БД: {count}")

        if count == 0:
            await callback_query.answer("❌ В базе нет промптов")
            conn.close()
            return

        # Получаем все промпты для отладки
        cursor.execute('SELECT id, timestamp FROM prompts ORDER BY timestamp DESC')
        all_prompts = cursor.fetchall()
        logger.info(f"Список всех промптов: {all_prompts}")

        # Получаем текущий промпт
        cursor.execute('SELECT id, title_prompt, full_prompt FROM prompts ORDER BY timestamp DESC LIMIT 1')
        current_prompt = cursor.fetchone()

        if not current_prompt:
            logger.error("Текущий промпт не найден")
            await callback_query.answer("❌ Текущий промпт не найден")
            conn.close()
            return

        logger.info(f"Текущий промпт ID: {current_prompt[0]}")

        # Получаем предыдущий промпт
        cursor.execute('''
            SELECT id, title_prompt, full_prompt 
            FROM prompts 
            WHERE id < ? 
            ORDER BY id DESC 
            LIMIT 1
        ''', (current_prompt[0],))
        prev_prompt = cursor.fetchone()

        if not prev_prompt:
            logger.error(f"Предыдущий промпт не найден для ID: {current_prompt[0]}")
            await callback_query.answer("❌ Предыдущий промпт не найден")
            conn.close()
            return

        logger.info(f"Предыдущий промпт ID: {prev_prompt[0]}")

        # Удаляем текущий промпт
        cursor.execute('DELETE FROM prompts WHERE id = ?', (current_prompt[0],))
        conn.commit()
        logger.info(f"Удален промпт с ID: {current_prompt[0]}")

        # Проверяем успешность удаления
        cursor.execute('SELECT COUNT(*) FROM prompts WHERE id = ?', (current_prompt[0],))
        if cursor.fetchone()[0] > 0:
            logger.error("Ошибка при удалении текущего промпта")

        conn.close()

        # Отправляем уведомление
        notification_text = (
            "🔄 <b>Выполнен возврат к предыдущей версии промптов</b>\n"
            f"Инициатор: {callback_query.from_user.full_name}\n"
            f"Возврат к версии #{prev_prompt[0]}"
        )

        # Отправляем уведомление во все чаты
        chats = get_all_authorized_chats()
        for chat_id in chats:
            try:
                if chat_id != callback_query.message.chat.id:
                    await callback_query.bot.send_message(
                        chat_id=chat_id,
                        text=notification_text,
                        parse_mode=ParseMode.HTML
                    )
            except Exception as e:
                logger.error(f"Ошибка при отправке уведомления в чат {chat_id}: {e}")

        # Показываем обновленные промпты
        await callback_query.message.answer(
            "📋 <b>Title промпт (предыдущая версия):</b>\n\n" + prev_prompt[1][:3000],
            parse_mode=ParseMode.HTML
        )

        keyboard = get_prompt_edit_keyboard()

        await callback_query.message.answer(
            "📋 <b>Full промпт (предыдущая версия):</b>\n\n" + prev_prompt[2][:3000],
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard
        )

        await callback_query.answer("✅ Успешно выполнен возврат к предыдущему промпту")

    except Exception as e:
        logger.error(f"Ошибка при возврате к предыдущему промпту: {e}")
        logger.error(traceback.format_exc())  # Добавляем полный стек ошибки
        await callback_query.answer("❌ Произошла ошибка")


# Обработчики состояний
@user_dp.message(PromptEditStates.waiting_for_password)
async def process_edit_password(message: types.Message, state: FSMContext):
    """Обработка пароля для редактирования промптов"""
    try:
        entered_password = message.text
        correct_password = get_edit_password()

        if not correct_password:
            await message.answer("❌ Система редактирования промптов не настроена")
            await state.clear()
            return

        if entered_password == correct_password:
            if grant_edit_rights(message.from_user.id):
                keyboard = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="📝 Изменить Title промпт", callback_data="edit_title_prompt")],
                    [InlineKeyboardButton(text="📝 Изменить Full промпт", callback_data="edit_full_prompt")],
                    [InlineKeyboardButton(text="👀 Просмотреть текущие промпты", callback_data="view_prompts")]
                ])
                await message.answer(
                    "✅ Доступ предоставлен! Выберите действие:",
                    reply_markup=keyboard
                )
            else:
                await message.answer("❌ Ошибка при предоставлении прав")
        else:
            await message.answer("❌ Неверный пароль")

        await state.clear()

    except Exception as e:
        logger.error(f"Ошибка при проверке пароля редактирования: {e}")
        await message.answer("❌ Произошла ошибка")
        await state.clear()

@user_dp.message(PromptEditStates.editing_title_prompt)
async def process_new_title_prompt(message: types.Message, state: FSMContext):
    try:
        if not check_edit_rights(message.from_user.id):
            await message.answer(
                "❌ Нет прав на редактирование",
                reply_markup=get_user_main_keyboard()
            )
            await state.clear()
            return

        current_prompts = get_latest_prompt()
        if not current_prompts:
            await message.answer("❌ Ошибка при получении текущих промптов")
            await state.clear()
            return

        if save_new_prompt(message.text, current_prompts['full'], is_ai=False):
            await message.answer(
                "✅ Title промпт успешно обновлен",
                reply_markup=get_prompt_edit_keyboard()
            )
        else:
            await message.answer(
                "❌ Ошибка при сохранении промпта",
                reply_markup=get_prompt_edit_keyboard()
            )

        await state.clear()

    except Exception as e:
        logger.error(f"Ошибка при сохранении title промпта: {e}")
        await message.answer(
            "❌ Произошла ошибка",
            reply_markup=get_user_main_keyboard()
        )
        await state.clear()

@user_dp.message(PromptEditStates.editing_full_prompt)
async def process_new_full_prompt(message: types.Message, state: FSMContext):
    try:
        if not check_edit_rights(message.from_user.id):
            await message.answer("❌ Нет прав на редактирование")
            await state.clear()
            return

        current_prompts = get_latest_prompt()
        if not current_prompts:
            await message.answer("❌ Ошибка при получении текущих промптов")
            await state.clear()
            return

        if save_new_prompt(current_prompts['title'], message.text, is_ai=False):
            await message.answer(
                "✅ Full промпт успешно обновлен",
                reply_markup=get_prompt_edit_keyboard()
            )
        else:
            await message.answer(
                "❌ Ошибка при сохранении промпта",
                reply_markup=get_prompt_edit_keyboard()
            )

        await state.clear()

    except Exception as e:
        logger.error(f"Ошибка при сохранении full промпта: {e}")
        await message.answer("❌ Произошла ошибка")
        await state.clear()


@user_dp.message(SearchStates.waiting_for_keywords)
async def process_search_keywords(message: types.Message, state: FSMContext):
    try:
        keywords = message.text.strip()

        if not keywords:
            await message.answer("❌ Введите ключевые слова для поиска.")
            return

        await message.answer("🔍 Ищу тендеры...")

        # Ищем тендеры
        tenders = search_tenders(keywords, days=7)

        if not tenders:
            await message.answer(
                f"🔍 По запросу '{keywords}' тендеры не найдены.",
                reply_markup=get_user_main_keyboard()
            )
        else:
            result_text = f"🔍 <b>Результаты поиска по запросу:</b> {keywords}\n"
            result_text += f"Найдено: {len(tenders)} тендеров\n\n"

            for i, tender in enumerate(tenders[:10], 1):
                tender_name = tender.get('tender_name', 'Н/Д')
                if len(tender_name) > 80:
                    tender_name = tender_name[:80] + "..."

                source = tender.get('source', 'Н/Д')
                is_relevant = "✅" if tender.get('is_relevant') else "❌"

                result_text += f"{i}. {is_relevant} <b>{tender_name}</b>\n"
                result_text += f"   📊 {source}\n"
                result_text += f"   🔗 {tender.get('tender_url', 'Н/Д')}\n\n"

            if len(tenders) > 10:
                result_text += f"... и еще {len(tenders) - 10} тендеров"

            await message.answer(
                result_text,
                parse_mode=ParseMode.HTML,
                reply_markup=get_user_main_keyboard(),
                disable_web_page_preview=True
            )

        await state.clear()

    except Exception as e:
        logger.error(f"Ошибка при поиске тендеров: {e}")
        await message.answer("❌ Произошла ошибка при поиске.")
        await state.clear()


@user_dp.callback_query(lambda c: c.data == "tenders_24h")
async def callback_tenders_24h(callback_query: types.CallbackQuery, state: FSMContext):
    try:
        if not is_chat_authorized(callback_query.message.chat.id):
            await callback_query.answer("❌ Чат не авторизован.")
            return

        await callback_query.answer("📋 Получаю релевантные тендеры за 24 часа...")

        # Получаем первую страницу с пагинацией
        result = await get_tenders_for_check_paginated(page=0, page_size=7)

        # Сохраняем состояние пагинации
        await state.set_state(PaginationStates.viewing_tenders_24h)
        await state.update_data(current_page=result['current_page'])

        # Создаем клавиатуру с пагинацией
        keyboard = tgbot.core.tgbot_keys.get_tenders_keyboard(
            has_prev=result['has_prev'],
            has_next=result['has_next'],
            current_page=result['current_page'],
            list_type="24h"
        )

        await callback_query.message.answer(
            result['message'],
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard,
            disable_web_page_preview=True
        )

    except Exception as e:
        logger.error(f"Ошибка в callback tenders_24h: {e}")
        await callback_query.answer("❌ Произошла ошибка.")


# ИЗМЕНЕНО: Callback для тендеров за неделю
@user_dp.callback_query(lambda c: c.data == "tenders_week")
async def callback_tenders_week(callback_query: types.CallbackQuery, state: FSMContext):
    try:
        if not is_chat_authorized(callback_query.message.chat.id):
            await callback_query.answer("❌ Чат не авторизован.")
            return

        await callback_query.answer("📅 Получаю релевантные тендеры за неделю...")

        # Получаем первую страницу с пагинацией
        result = await get_tenders_for_week_paginated(page=0, page_size=7)

        # Сохраняем состояние пагинации
        await state.set_state(PaginationStates.viewing_tenders_week)
        await state.update_data(current_page=result['current_page'])

        # Создаем клавиатуру с пагинацией
        keyboard = tgbot.core.tgbot_keys.get_tenders_keyboard(
            has_prev=result['has_prev'],
            has_next=result['has_next'],
            current_page=result['current_page'],
            list_type="week"
        )

        await callback_query.message.answer(
            result['message'],
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard,
            disable_web_page_preview=True
        )

    except Exception as e:
        logger.error(f"Ошибка в callback tenders_week: {e}")
        await callback_query.answer("❌ Произошла ошибка.")


@user_dp.callback_query(lambda c: c.data == "all_tenders_24h")
async def callback_all_tenders_24h(callback_query: types.CallbackQuery):
    try:
        if not is_chat_authorized(callback_query.message.chat.id):
            await callback_query.answer("❌ Чат не авторизован.")
            return

        await callback_query.answer("📊 Получаю все тендеры за 24 часа...")

        result_message = await get_all_tenders_24h()

        await callback_query.message.answer(
            result_message,
            parse_mode=ParseMode.HTML,
            reply_markup=tgbot.core.tgbot_keys.get_tenders_keyboard(),
            disable_web_page_preview=True
        )

    except Exception as e:
        logger.error(f"Ошибка в callback all_tenders_24h: {e}")
        await callback_query.answer("❌ Произошла ошибка.")


# НОВОЕ: Обработчик для кнопки "Назад" в пагинации
@user_dp.callback_query(lambda c: c.data.startswith('page_prev_'))
async def callback_page_prev(callback_query: types.CallbackQuery, state: FSMContext):
    try:
        if not is_chat_authorized(callback_query.message.chat.id):
            await callback_query.answer("❌ Чат не авторизован.")
            return

        # Парсим callback_data: page_prev_24h_2 или page_prev_week_1
        parts = callback_query.data.split('_')
        list_type = parts[2]  # "24h" или "week"
        current_page = int(parts[3])

        new_page = current_page - 1

        if list_type == "24h":
            result = await get_tenders_for_check_paginated(page=new_page, page_size=7)
            await state.set_state(PaginationStates.viewing_tenders_24h)
        else:  # week
            result = await get_tenders_for_week_paginated(page=new_page, page_size=7)
            await state.set_state(PaginationStates.viewing_tenders_week)

        await state.update_data(current_page=result['current_page'])

        # Создаем новую клавиатуру
        keyboard = tgbot.core.tgbot_keys.get_tenders_keyboard(
            has_prev=result['has_prev'],
            has_next=result['has_next'],
            current_page=result['current_page'],
            list_type=list_type
        )

        # Редактируем сообщение
        await callback_query.message.edit_text(
            result['message'],
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard,
            disable_web_page_preview=True
        )

        await callback_query.answer()

    except Exception as e:
        logger.error(f"Ошибка в callback page_prev: {e}")
        await callback_query.answer("❌ Произошла ошибка при переходе на предыдущую страницу.")


# НОВОЕ: Обработчик для кнопки "Дальше" в пагинации
@user_dp.callback_query(lambda c: c.data.startswith('page_next_'))
async def callback_page_next(callback_query: types.CallbackQuery, state: FSMContext):
    try:
        if not is_chat_authorized(callback_query.message.chat.id):
            await callback_query.answer("❌ Чат не авторизован.")
            return

        # Парсим callback_data: page_next_24h_0 или page_next_week_1
        parts = callback_query.data.split('_')
        list_type = parts[2]  # "24h" или "week"
        current_page = int(parts[3])

        new_page = current_page + 1

        if list_type == "24h":
            result = await get_tenders_for_check_paginated(page=new_page, page_size=7)
            await state.set_state(PaginationStates.viewing_tenders_24h)
        else:  # week
            result = await get_tenders_for_week_paginated(page=new_page, page_size=7)
            await state.set_state(PaginationStates.viewing_tenders_week)

        await state.update_data(current_page=result['current_page'])

        # Создаем новую клавиатуру
        keyboard = tgbot.core.tgbot_keys.get_tenders_keyboard(
            has_prev=result['has_prev'],
            has_next=result['has_next'],
            current_page=result['current_page'],
            list_type=list_type
        )

        # Редактируем сообщение
        await callback_query.message.edit_text(
            result['message'],
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard,
            disable_web_page_preview=True
        )

        await callback_query.answer()

    except Exception as e:
        logger.error(f"Ошибка в callback page_next: {e}")
        await callback_query.answer("❌ Произошла ошибка при переходе на следующую страницу.")


# НОВОЕ: Обработчик для кнопки "Закрыть пагинацию"
@user_dp.callback_query(lambda c: c.data == "close_pagination")
async def callback_close_pagination(callback_query: types.CallbackQuery, state: FSMContext):
    try:
        await callback_query.answer("Пагинация закрыта.")

        # Удаляем inline-клавиатуру
        await callback_query.message.edit_reply_markup(reply_markup=None)

        # Очищаем состояние
        await state.clear()

    except Exception as e:
        logger.error(f"Ошибка при закрытии пагинации: {e}")
        await callback_query.answer("❌ Произошла ошибка.")


# НОВОЕ: Обработчик для информации о текущей странице (неактивная кнопка)
@user_dp.callback_query(lambda c: c.data == "current_page_info")
async def callback_current_page_info(callback_query: types.CallbackQuery):
    await callback_query.answer("Это текущая страница")

@user_dp.callback_query(lambda c: c.data == "search_tenders")
async def callback_search_tenders(callback_query: types.CallbackQuery, state: FSMContext):
    try:
        if not is_chat_authorized(callback_query.message.chat.id):
            await callback_query.answer("❌ Чат не авторизован.")
            return

        await callback_query.answer()

        await callback_query.message.answer(
            "🔍 Введите ключевые слова для поиска тендеров:\n"
            "Можно указать несколько слов через пробел.\n\n"
            "Для отмены используйте /cancel",
            reply_markup=get_user_cancel_keyboard()
        )

        await state.set_state(SearchStates.waiting_for_keywords)

    except Exception as e:
        logger.error(f"Ошибка в callback search_tenders: {e}")
        await callback_query.answer("❌ Произошла ошибка.")


@user_dp.callback_query(lambda c: c.data == "tender_stats")
async def callback_tender_stats(callback_query: types.CallbackQuery):
    try:
        if not is_chat_authorized(callback_query.message.chat.id):
            await callback_query.answer("❌ Чат не авторизован.")
            return

        await callback_query.answer("📈 Получаю статистику...")

        stats = get_tender_statistics(days=7)

        if not stats:
            await callback_query.message.answer("❌ Не удалось получить статистику.")
            return

        total_stats = stats['total']
        source_stats = stats['by_source']
        daily_stats = stats['by_day']

        stats_text = f"📈 <b>Статистика тендеров за {stats['period_days']} дней</b>\n\n"
        stats_text += f"📊 <b>Общая статистика:</b>\n"
        stats_text += f"• Всего тендеров: {total_stats[0]}\n"
        stats_text += f"• Релевантных: {total_stats[1]}\n"
        stats_text += f"• Отправлено: {total_stats[2]}\n\n"

        if source_stats:
            stats_text += f"📋 <b>По источникам:</b>\n"
            for source, total, relevant in source_stats[:5]:
                stats_text += f"• {source}: {total} (релевантных: {relevant})\n"
            stats_text += "\n"

        if daily_stats:
            stats_text += f"📅 <b>По дням:</b>\n"
            for date, total, relevant in daily_stats[:7]:
                stats_text += f"• {date}: {total} (релевантных: {relevant})\n"

        await callback_query.message.answer(
            stats_text,
            parse_mode=ParseMode.HTML
        )

    except Exception as e:
        logger.error(f"Ошибка в callback tender_stats: {e}")
        await callback_query.answer("❌ Произошла ошибка.")


# НОВЫЕ ОБРАБОТЧИКИ ДЛЯ ПРЕДЛОЖЕННЫХ ПРОМПТОВ

# ОБНОВЛЕННЫЕ ОБРАБОТЧИКИ ДЛЯ ПРЕДЛОЖЕННЫХ ПРОМПТОВ

@user_dp.callback_query(lambda c: c.data.startswith("show_proposed_"))
async def callback_show_proposed_prompt(callback_query: types.CallbackQuery):
    """Показывает предложенный промпт"""
    try:
        prompt_id = int(callback_query.data.split("_")[2])

        proposed_prompt = get_proposed_prompt_by_id(prompt_id)
        if not proposed_prompt:
            await callback_query.answer("❌ Предложенный промпт не найден")
            return

        if proposed_prompt['status'] != 'pending':
            await callback_query.answer("❌ Этот промпт уже был обработан")
            return

        # Формируем сообщение только с предложенным промптом
        message_text = (
            f"🤖 <b>Предложенный ИИ промпт</b>\n\n"
            f"📅 <b>Создан:</b> {proposed_prompt['created_at']}\n\n"
            f"🆕 <b>ПРЕДЛОЖЕННЫЙ Title промпт:</b>\n\n"
            f"{proposed_prompt['title_prompt']}"
        )

        # Создаем клавиатуру с кнопками подтверждения
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"approve_prompt_{prompt_id}"),
                InlineKeyboardButton(text="❌ Отменить", callback_data=f"reject_prompt_{prompt_id}")
            ],
            [InlineKeyboardButton(text="📄 Показать Full промпт", callback_data=f"show_full_proposed_{prompt_id}")]
        ])

        # Проверяем длину сообщения (лимит телеграмма 4096 символов)
        if len(message_text) > 4000:  # Оставляем запас для клавиатуры
            # Разбиваем на части
            header = (
                f"🤖 <b>Предложенный ИИ промпт</b>\n\n"
                f"📅 <b>Создан:</b> {proposed_prompt['created_at']}\n\n"
                f"🆕 <b>ПРЕДЛОЖЕННЫЙ Title промпт:</b>\n\n"
            )

            # Отправляем заголовок
            await callback_query.message.answer(header, parse_mode=ParseMode.HTML)

            # Разбиваем промпт на части по 4000 символов
            prompt_text = proposed_prompt['title_prompt']
            chunks = [prompt_text[i:i + 4000] for i in range(0, len(prompt_text), 4000)]

            # Отправляем части промпта
            for i, chunk in enumerate(chunks):
                if i == len(chunks) - 1:  # Последняя часть - с клавиатурой
                    await callback_query.message.answer(
                        f"<code>{chunk}</code>",
                        parse_mode=ParseMode.HTML,
                        reply_markup=keyboard
                    )
                else:
                    await callback_query.message.answer(
                        f"<code>{chunk}</code>",
                        parse_mode=ParseMode.HTML
                    )
        else:
            # Отправляем как одно сообщение
            await callback_query.message.answer(
                message_text,
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard
            )

        await callback_query.answer()

    except Exception as e:
        logger.error(f"Ошибка при показе предложенного промпта: {e}")
        logger.error(traceback.format_exc())
        await callback_query.answer("❌ Произошла ошибка")


@user_dp.callback_query(lambda c: c.data.startswith("show_full_proposed_"))
async def callback_show_full_proposed_prompt(callback_query: types.CallbackQuery):
    """Показывает полный предложенный промпт"""
    try:
        prompt_id = int(callback_query.data.split("_")[3])

        proposed_prompt = get_proposed_prompt_by_id(prompt_id)
        if not proposed_prompt:
            await callback_query.answer("❌ Предложенный промпт не найден")
            return

        # Формируем сообщение только с предложенным полным промптом
        header = f"🆕 <b>ПРЕДЛОЖЕННЫЙ Full промпт:</b>\n\n"
        full_prompt = proposed_prompt['full_prompt']

        # Создаем клавиатуру с кнопками подтверждения
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"approve_prompt_{prompt_id}"),
                InlineKeyboardButton(text="❌ Отменить", callback_data=f"reject_prompt_{prompt_id}")
            ]
        ])

        # Проверяем длину сообщения
        message_text = header + full_prompt

        if len(message_text) > 4000:  # Оставляем запас для клавиатуры
            # Отправляем заголовок
            await callback_query.message.answer(header, parse_mode=ParseMode.HTML)

            # Разбиваем промпт на части по 4000 символов
            chunks = [full_prompt[i:i + 4000] for i in range(0, len(full_prompt), 4000)]

            # Отправляем части промпта
            for i, chunk in enumerate(chunks):
                if i == len(chunks) - 1:  # Последняя часть - с клавиатурой
                    await callback_query.message.answer(
                        f"<code>{chunk}</code>",
                        parse_mode=ParseMode.HTML,
                        reply_markup=keyboard
                    )
                else:
                    await callback_query.message.answer(
                        f"<code>{chunk}</code>",
                        parse_mode=ParseMode.HTML
                    )
        else:
            # Отправляем как одно сообщение
            await callback_query.message.answer(
                message_text,
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard
            )

        await callback_query.answer()

    except Exception as e:
        logger.error(f"Ошибка при показе полного предложенного промпта: {e}")
        logger.error(traceback.format_exc())
        await callback_query.answer("❌ Произошла ошибка")



@user_dp.callback_query(lambda c: c.data.startswith("approve_prompt_"))
async def callback_approve_prompt(callback_query: types.CallbackQuery):
    """Подтверждает предложенный промпт"""
    try:
        prompt_id = int(callback_query.data.split("_")[2])

        success, message = approve_proposed_prompt(prompt_id)

        if success:
            # Отправляем уведомление во все чаты
            chats = get_all_authorized_chats()
            notification_text = (
                f"✅ <b>Промпт подтвержден!</b>\n\n"
                f"Пользователь {callback_query.from_user.full_name} подтвердил новый промпт.\n"
                f"Промпт активирован и будет использоваться в следующих анализах."
            )

            for chat_id in chats:
                try:
                    if chat_id != callback_query.message.chat.id:
                        await callback_query.bot.send_message(
                            chat_id=chat_id,
                            text=notification_text,
                            parse_mode=ParseMode.HTML
                        )
                except Exception as e:
                    logger.error(f"Ошибка при отправке уведомления в чат {chat_id}: {e}")

            await callback_query.message.edit_text(
                f"✅ {message}",
                parse_mode=ParseMode.HTML
            )
        else:
            await callback_query.message.edit_text(
                f"❌ {message}",
                parse_mode=ParseMode.HTML
            )

        await callback_query.answer()

    except Exception as e:
        logger.error(f"Ошибка при подтверждении промпта: {e}")
        await callback_query.answer("❌ Произошла ошибка")


@user_dp.callback_query(lambda c: c.data.startswith("reject_prompt_"))
async def callback_reject_prompt(callback_query: types.CallbackQuery):
    """Отклоняет предложенный промпт"""
    try:
        prompt_id = int(callback_query.data.split("_")[2])

        success, message = reject_proposed_prompt(prompt_id)

        if success:
            # Отправляем уведомление во все чаты
            chats = get_all_authorized_chats()
            notification_text = (
                f"❌ <b>Промпт отклонен</b>\n\n"
                f"Пользователь {callback_query.from_user.full_name} отклонил предложенный промпт.\n"
                f"Текущие промпты остаются без изменений."
            )

            for chat_id in chats:
                try:
                    if chat_id != callback_query.message.chat.id:
                        await callback_query.bot.send_message(
                            chat_id=chat_id,
                            text=notification_text,
                            parse_mode=ParseMode.HTML
                        )
                except Exception as e:
                    logger.error(f"Ошибка при отправке уведомления в чат {chat_id}: {e}")

            await callback_query.message.edit_text(
                f"❌ {message}",
                parse_mode=ParseMode.HTML
            )
        else:
            await callback_query.message.edit_text(
                f"❌ {message}",
                parse_mode=ParseMode.HTML
            )

        await callback_query.answer()

    except Exception as e:
        logger.error(f"Ошибка при отклонении промпта: {e}")
        await callback_query.answer("❌ Произошла ошибка")


@user_dp.callback_query(lambda c: c.data == "download_excel")
async def callback_download_excel(callback_query: types.CallbackQuery):
    try:
        if not is_chat_authorized(callback_query.message.chat.id):
            await callback_query.answer("❌ Чат не авторизован.")
            return

        await callback_query.answer("📥 Создаю Excel файл...")

        # Получаем ВСЕ тендеры за последние 24 часа (не только релевантные)
        from db_manager import get_all_tenders_last_24h
        tenders = get_all_tenders_last_24h()

        if not tenders:
            await callback_query.message.answer("❌ Нет тендеров для экспорта.")
            return

        # Создаем Excel файл
        filepath = await create_tenders_excel(tenders, "all_tenders_24h")

        if not filepath or not os.path.exists(filepath):
            await callback_query.message.answer("❌ Не удалось создать Excel файл.")
            return

        # Подсчитываем статистику
        relevant_count = sum(1 for tender in tenders if tender.get('is_relevant'))
        total_count = len(tenders)

        # Отправляем файл
        document = types.FSInputFile(filepath)
        await callback_query.message.answer_document(
            document=document,
            caption=f"📥 <b>Все тендеры за последние 24 часа</b>\n\n"
                   f"📊 Всего тендеров: {total_count}\n"
                   f"✅ Релевантных: {relevant_count}\n"
                   f"❌ Нерелевантных: {total_count - relevant_count}"
        )

        # Удаляем временный файл через 5 минут
        asyncio.create_task(delete_file_after_delay(filepath, 300))

    except Exception as e:
        logger.error(f"Ошибка в callback download_excel: {e}")
        logger.error(traceback.format_exc())
        await callback_query.answer("❌ Произошла ошибка.")

@user_dp.callback_query(lambda c: c.data == "back_to_main")
async def callback_back_to_main(callback_query: types.CallbackQuery, state: FSMContext):
    """Возврат в главное меню"""
    await state.clear()
    await callback_query.message.edit_reply_markup(reply_markup=None)
    await callback_query.message.answer(
        "Вы вернулись в главное меню",
        reply_markup=get_user_main_keyboard()
    )
    await callback_query.answer()



@user_dp.message(F.text == "⚙️ Настройка промптов")
async def button_prompt_settings(message: types.Message, state: FSMContext):
    """Обработчик кнопки настройки промптов"""
    logger.info("Нажата кнопка настройки промптов")
    await cmd_edit_prompts(message, state)


async def delete_file_after_delay(filepath, delay_seconds):
    """Удаляет файл через указанное время."""
    try:
        await asyncio.sleep(delay_seconds)
        if os.path.exists(filepath):
            os.remove(filepath)
            logger.info(f"Удален временный файл: {filepath}")
    except Exception as e:
        logger.error(f"Ошибка при удалении файла {filepath}: {e}")


# Остальные команды пользовательского бота
@user_dp.message(Command("help"))
async def cmd_help(message: types.Message):
    try:
        chat_id = message.chat.id

        help_text = (
            "🤖 <b>Команды бота:</b>\n\n"
            "/start - Запуск бота\n"
            "/auth ПАРОЛЬ - Авторизация с паролем\n"
            "/check - Проверить релевантные тендеры за 24ч\n"
            "/search - Поиск тендеров по ключевым словам\n"
            "/status - Показать статус авторизации\n"
            "/about - Информация о боте\n"
            "/feedback - Отправить сообщение администратору\n"
            "/help - Показать эту справку\n"
        )

        if not is_chat_authorized(chat_id):
            help_text += "\n❌ Этот чат не авторизован. Используйте /auth ПАРОЛЬ для авторизации."

        await message.answer(help_text, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /help: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды.")


@user_dp.message(Command("about"))
async def cmd_about(message: types.Message):
    about_text = (
        "🤖 <b>О боте для отслеживания тендеров</b>\n\n"
        "Этот бот предназначен для автоматического отслеживания и уведомления о новых релевантных тендерах.\n\n"
        "<b>Как это работает:</b>\n"
        "1. Бот каждый час проверяет базу данных на наличие новых релевантных тендеров\n"
        "2. При обнаружении новых тендеров бот автоматически отправляет уведомления\n"
        "3. Вы можете проверить тендеры вручную с помощью команды /check\n\n"
        "<b>Доступные функции:</b>\n"
        "• Просмотр релевантных тендеров за 24 часа и неделю\n"
        "• Просмотр всех тендеров за 24 часа\n"
        "• Поиск тендеров по ключевым словам\n"
        "• Статистика по тендерам\n"
        "• Экспорт тендеров в Excel\n\n"
        "<b>Авторизация:</b>\n"
        "Для использования бота необходимо авторизоваться с помощью команды /auth ПАРОЛЬ\n\n"
        "Для получения пароля обратитесь к администратору."
    )
    await message.answer(about_text, parse_mode=ParseMode.HTML)


@user_dp.message(Command("status"))
async def cmd_status(message: types.Message):
    user_id = message.from_user.id
    chat_id = message.chat.id

    user_auth = is_user_authorized(user_id)
    chat_auth = is_chat_authorized(chat_id)

    status_text = "📊 <b>Статус авторизации:</b>\n\n"

    if user_auth:
        status_text += "👤 <b>Пользователь:</b> ✅ Авторизован\n"
    else:
        status_text += "👤 <b>Пользователь:</b> ❌ Не авторизован\n"

    if chat_auth:
        status_text += "💬 <b>Чат:</b> ✅ Авторизован\n"
    else:
        status_text += "💬 <b>Чат:</b> ❌ Не авторизован\n"

    await message.answer(status_text, parse_mode=ParseMode.HTML)


@user_dp.message(Command("feedback"))
async def cmd_feedback(message: types.Message, state: FSMContext):
    try:
        chat_id = message.chat.id
        if not is_chat_authorized(chat_id):
            await message.answer("❌ Этот чат не авторизован. Используйте /auth ПАРОЛЬ для авторизации.")
            return

        await message.answer(
            "📝 Пожалуйста, напишите ваше сообщение для администратора.\n"
            "Вы можете отправить текст, фото или документ.\n\n"
            "Для отмены используйте команду /cancel.",
            reply_markup=get_user_cancel_keyboard()
        )

        await state.set_state(FeedbackStates.waiting_for_feedback)
    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /feedback: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды.")





@user_dp.message(FeedbackStates.waiting_for_feedback)
async def process_feedback(message: types.Message, state: FSMContext):
    try:
        user_id = message.from_user.id
        username = message.from_user.username or "Нет username"
        first_name = message.from_user.first_name or "Нет имени"
        last_name = message.from_user.last_name or "Нет фамилии"

        message_type = message.content_type
        message_text = message.text or message.caption or "Нет текста"
        file_id = None

        if message_type == "photo":
            file_id = message.photo[-1].file_id
        elif message_type == "document":
            file_id = message.document.file_id

        feedback_id = save_feedback(user_id, message_text, message_type, file_id)

        admin_message = (
            f"📨 <b>Новое сообщение обратной связи</b> (ID: {feedback_id})\n\n"
            f"<b>От пользователя:</b> {first_name} {last_name} (@{username})\n"
            f"<b>ID пользователя:</b> {user_id}\n\n"
            f"<b>Сообщение:</b>\n{message_text}"
        )

        try:
            admin_bot = Bot(token=ADMIN_BOT_TOKEN)

            if message_type == "text":
                await admin_bot.send_message(
                    ADMIN_ID,
                    admin_message,
                    parse_mode=ParseMode.HTML,
                    reply_markup=get_admin_feedback_keyboard(feedback_id)
                )
            elif message_type == "photo":
                await admin_bot.send_photo(
                    ADMIN_ID,
                    file_id,
                    caption=admin_message,
                    parse_mode=ParseMode.HTML,
                    reply_markup=get_admin_feedback_keyboard(feedback_id)
                )
            elif message_type == "document":
                await admin_bot.send_document(
                    ADMIN_ID,
                    file_id,
                    caption=admin_message,
                    parse_mode=ParseMode.HTML,
                    reply_markup=get_admin_feedback_keyboard(feedback_id)
                )
            else:
                await admin_bot.send_message(
                    ADMIN_ID,
                    admin_message + f"\n\n<b>Тип контента:</b> {message_type}",
                    parse_mode=ParseMode.HTML,
                    reply_markup=get_admin_feedback_keyboard(feedback_id)
                )

            await admin_bot.session.close()

            logger.info(f"Отправлен фидбек от пользователя {user_id} администратору {ADMIN_ID}")

            await message.answer(
                "✅ Ваше сообщение успешно отправлено администратору. Спасибо за обратную связь!",
                reply_markup=get_user_main_keyboard()
            )
        except Exception as e:
            logger.error(f"Ошибка при отправке сообщения администратору: {e}")
            await message.answer(
                "❌ Не удалось отправить сообщение администратору. Пожалуйста, попробуйте позже.",
                reply_markup=get_user_main_keyboard()
            )

        await state.clear()
    except Exception as e:
        logger.error(f"Ошибка при обработке обратной связи: {e}")
        logger.error(traceback.format_exc())
        await message.answer(
            "❌ Произошла ошибка при отправке обратной связи. Пожалуйста, попробуйте позже.",
            reply_markup=get_user_main_keyboard()
        )
        await state.clear()


# НОВОЕ: Обработчик для быстрого перехода на страницу (если добавите эту функцию)
@user_dp.callback_query(lambda c: c.data.startswith('page_goto_'))
async def callback_page_goto(callback_query: types.CallbackQuery, state: FSMContext):
    try:
        if not is_chat_authorized(callback_query.message.chat.id):
            await callback_query.answer("❌ Чат не авторизован.")
            return

        # Парсим callback_data: page_goto_24h_0 или page_goto_week_5
        parts = callback_query.data.split('_')
        list_type = parts[2]  # "24h" или "week"
        target_page = int(parts[3])

        if list_type == "24h":
            result = await get_tenders_for_check_paginated(page=target_page, page_size=7)
            await state.set_state(PaginationStates.viewing_tenders_24h)
        else:  # week
            result = await get_tenders_for_week_paginated(page=target_page, page_size=7)
            await state.set_state(PaginationStates.viewing_tenders_week)

        await state.update_data(current_page=result['current_page'])

        # Создаем новую клавиатуру
        keyboard = tgbot.core.tgbot_keys.get_tenders_keyboard(
            has_prev=result['has_prev'],
            has_next=result['has_next'],
            current_page=result['current_page'],
            list_type=list_type
        )

        # Редактируем сообщение
        await callback_query.message.edit_text(
            result['message'],
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard,
            disable_web_page_preview=True
        )

        await callback_query.answer()

    except Exception as e:
        logger.error(f"Ошибка в callback page_goto: {e}")
        await callback_query.answer("❌ Произошла ошибка при переходе на страницу.")
# Обработка текстовых кнопок пользовательского бота
# ИЗМЕНЕНО: Обновляем обработчик кнопки "Проверить тендеры"
@user_dp.message(F.text == "📋 Проверить тендеры")
async def button_check_tenders(message: types.Message, state: FSMContext):
    await cmd_check(message, state)




# --- ЗАМЕНИТЕ СТАРЫЙ ОБРАБОТЧИК НА ЭТОТ БЛОК ---

@user_dp.message(F.text == "Статистика по ключевым словам")
async def select_stats_period(message: types.Message, state: FSMContext):
    """
    Предлагает выбрать период для статистики и переводит пользователя в состояние выбора.
    """
    if not is_user_authorized(message.from_user.id):
        await message.answer("❌ Вы не авторизованы. Используйте /start для авторизации.")
        return

    # Переводим пользователя в состояние выбора
    await state.set_state(StatsStates.choosing_period)

    await message.answer(
        "Выберите период, за который вы хотите получить статистику:",
        reply_markup=get_stats_keywords_period_keyboard()
    )


@user_dp.message(StatsStates.choosing_period, F.text == "📊 Статистика за день")
async def handle_daily_stats_choice(message: types.Message, state: FSMContext):
    """Обрабатывает выбор 'Статистика за день'."""
    await state.clear()
    await message.answer("⏳ Формирую статистику за 24 часа...", reply_markup=get_user_main_keyboard())

    try:
        total_count, keyword_stats = await get_keywords_statistics()

        if total_count == 0:
            await message.answer("За последние 24 часа релевантных тендеров не найдено.")
            return

        response = "📊 <b>Статистика по ключевым словам за последние 24 часа</b>\n\n"
        response += f"🔍 Всего найдено релевантных тендеров: {total_count}\n\n"
        response += "<b>По группам ключевых слов:</b>\n\n"

        for keyword_group, count in keyword_stats:
            keyword_display = (keyword_group[:100] + "...") if len(keyword_group) > 100 else keyword_group
            response += f"• {keyword_display}: {count}\n"

        await message.answer(response, parse_mode="HTML")

    except Exception as e:
        logger.error(f"Ошибка при получении статистики за день: {e}")
        await message.answer(f"❌ Произошла ошибка при получении статистики: {str(e)}")


@user_dp.message(StatsStates.choosing_period, F.text == "📅 Статистика за неделю")
async def handle_weekly_stats_choice(message: types.Message, state: FSMContext):
    """Обрабатывает выбор 'Статистика за неделю'."""
    await state.clear()
    await message.answer("⏳ Формирую статистику за неделю...", reply_markup=get_user_main_keyboard())

    try:
        weekly_stats = await get_weekly_keywords_statistics_by_day()

        if not weekly_stats or not any(day_data['total_count'] for day_data in weekly_stats.values()):
            await message.answer("За последнюю неделю релевантных тендеров не найдено.")
            return

        response = "📊 <b>Статистика по ключевым словам за неделю</b>\n\n"
        for day_name, day_data in weekly_stats.items():
            if day_data['total_count'] == 0:
                continue
            response += f"<b><u>{day_name}</u></b> (Всего: {day_data['total_count']})\n"
            for keyword_group, count in day_data['keywords']:
                keyword_display = (keyword_group[:60] + "...") if len(keyword_group) > 60 else keyword_group
                response += f"  • {keyword_display}: <code>{count}</code>\n"
            response += "\n"

        if len(response) > 4096:
            import io
            file = io.BytesIO(response.encode('utf-8'))
            await message.answer_document(
                types.BufferedInputFile(file.getvalue(), filename='weekly_stats.txt'),
                caption="📄 Отчет слишком большой, поэтому отправлен в виде файла."
            )
        else:
            await message.answer(response, parse_mode="HTML")

    except Exception as e:
        logger.error(f"Ошибка при получении недельной статистики: {e}")
        await message.answer(f"❌ Произошла ошибка при получении недельной статистики: {str(e)}")


@user_dp.message(StatsStates.choosing_period, F.text == "↩️ Отмена")
async def handle_stats_cancel_choice(message: types.Message, state: FSMContext):
    """Обрабатывает отмену и выходит из состояния."""
    await state.clear()
    await message.answer(
        "Действие отменено.",
        reply_markup=get_user_main_keyboard()
    )

@user_dp.message(F.text == "📝 Обратная связь")
async def button_feedback(message: types.Message, state: FSMContext):
    await cmd_feedback(message, state)


@user_dp.message(F.text == "ℹ️ Помощь")
async def button_help(message: types.Message):
    await cmd_help(message)


@user_dp.message(F.text == "📊 Статус")
async def button_status(message: types.Message):
    await cmd_status(message)


@user_dp.message(F.text == "📚 О боте")
async def button_about(message: types.Message):
    await cmd_about(message)

@user_dp.message(F.text == "🔍 Поиск тендеров")
async def message_search_tenders(message: types.Message, state: FSMContext):
    try:
        if not is_chat_authorized(message.chat.id):
            await message.answer("❌ Чат не авторизован.")
            return

        await message.answer()

        await message.answer(
            "🔍 Введите ключевые слова для поиска тендеров:\n"
            "Можно указать несколько слов через пробел.\n\n"
            "Для отмены используйте /cancel",
            reply_markup=get_user_cancel_keyboard()
        )

        await state.set_state(SearchStates.waiting_for_keywords)

    except Exception as e:
        logger.error(f"Ошибка в callback search_tenders: {e}")
        await message.answer("❌ Произошла ошибка.")

@user_dp.message(F.text == "⚙️ Настройки")
async def button_settings_menu(message: types.Message):
    await message.answer(
        "Вы вошли в меню настроек.",
        reply_markup=tgbot.core.tgbot_keys.get_settings_keyboard()
    )

@user_dp.message(F.text == "🔙 Главное меню")
async def button_back_to_main_menu(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Вы вернулись в главное меню.",
        reply_markup=get_user_main_keyboard()
    )

@user_dp.message(F.text == "🔔 Управление уведомлениями")
async def button_manage_notifications(message: types.Message):
    chat_id = message.chat.id
    if not is_chat_authorized(chat_id):
        await message.answer("❌ Этот чат не авторизован.")
        return

    current_status = get_prompt_notification_status(chat_id)
    status_text = "✅ Включены" if current_status else "☑️ Отключены"

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Включить", callback_data="notify_prompts_on"),
            InlineKeyboardButton(text="☑️ Выключить", callback_data="notify_prompts_off")
        ]
    ])

    await message.answer(
        f"Управление уведомлениями о новых промптах от ИИ.\n\n"
        f"Текущий статус для этого чата: <b>{status_text}</b>",
        reply_markup=keyboard,
        parse_mode=ParseMode.HTML
    )


@user_dp.callback_query(F.data == "notify_prompts_on")
async def callback_notify_on(callback_query: types.CallbackQuery):
    chat_id = callback_query.message.chat.id

    # === ИСПРАВЛЕНИЕ: Проверяем текущий статус ПЕРЕД действием ===
    if get_prompt_notification_status(chat_id):
        await callback_query.answer("✅ Уведомления уже включены")
        return  # Ничего не делаем, если уже включено

    if enable_prompt_notifications(chat_id):
        await callback_query.answer("✅ Уведомления включены")
        # Редактируем сообщение только если статус изменился
        await callback_query.message.edit_text(
            f"Управление уведомлениями о новых промптах от ИИ.\n\n"
            f"Текущий статус для этого чата: <b>✅ Включены</b>",
            reply_markup=callback_query.message.reply_markup,
            parse_mode=ParseMode.HTML
        )
    else:
        await callback_query.answer("❌ Произошла ошибка", show_alert=True)


@user_dp.callback_query(F.data == "notify_prompts_off")
async def callback_notify_off(callback_query: types.CallbackQuery):
    chat_id = callback_query.message.chat.id

    # === ИСПРАВЛЕНИЕ: Проверяем текущий статус ПЕРЕД действием ===
    if not get_prompt_notification_status(chat_id):
        await callback_query.answer("☑️ Уведомления уже отключены")
        return  # Ничего не делаем, если уже выключено

    if disable_prompt_notifications(chat_id):
        await callback_query.answer("☑️ Уведомления отключены")
        # Редактируем сообщение только если статус изменился
        await callback_query.message.edit_text(
            f"Управление уведомлениями о новых промптах от ИИ.\n\n"
            f"Текущий статус для этого чата: <b>☑️ Отключены</b>",
            reply_markup=callback_query.message.reply_markup,
            parse_mode=ParseMode.HTML
        )
    else:
        await callback_query.answer("❌ Произошла ошибка", show_alert=True)


# АДМИНСКИЙ БОТ

@admin_dp.message(Command("start"))
async def admin_cmd_start(message: types.Message):
    try:
        user_id = message.from_user.id

        if user_id != ADMIN_ID:
            await message.answer("❌ Вы не являетесь администратором этого бота.")
            return

        await message.answer(
            f"👋 Здравствуйте, администратор!\n\n"
            f"Это административный бот для управления ботом отслеживания тендеров.\n"
            f"Используйте клавиатуру ниже для доступа к функциям администратора.",
            reply_markup=get_admin_main_keyboard()
        )
    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /start для админа: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды.")


@admin_dp.message(Command("help"))
async def admin_cmd_help(message: types.Message):
    try:
        user_id = message.from_user.id

        if user_id != ADMIN_ID:
            await message.answer("❌ Вы не являетесь администратором этого бота.")
            return

        help_text = (
            "🤖 <b>Команды администратора:</b>\n\n"
            "/start - Запуск бота\n"
            "/help - Показать эту справку\n"
            "/stats - Показать статистику\n"
            "/users - Список авторизованных пользователей\n"
            "/chats - Список авторизованных чатов\n"
            "/feedback - Показать непрочитанные сообщения\n"
            "/reply USER_ID ТЕКСТ - Ответить пользователю\n"
            "/broadcast ТЕКСТ - Отправить сообщение всем пользователям\n"
            "/tender_stats - Статистика по тендерам\n"
            "/force_check - Принудительная проверка новых тендеров\n"
            "/set_edit_password ПАРОЛЬ - Установить пароль для редактирования промптов\n\n"
            "ℹ️ <b>Управление промптами:</b>\n"
            "1. Установите пароль командой /set_edit_password\n"
            "2. Пользователи смогут получить доступ к редактированию через /edit_prompts\n"
            "3. Все изменения промптов логируются\n"
        )

        await message.answer(help_text, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /help для админа: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды.")


@admin_dp.message(Command("force_check"))
async def admin_cmd_force_check(message: types.Message):
    try:
        user_id = message.from_user.id

        if user_id != ADMIN_ID:
            await message.answer("❌ Вы не являетесь администратором этого бота.")
            return

        await message.answer("🔍 Принудительная проверка новых тендеров...")

        # Создаем экземпляр пользовательского бота для отправки тендеров
        user_bot = Bot(token=USER_BOT_TOKEN)

        sent_count, result_message = await send_unsent_tenders(user_bot)

        await user_bot.session.close()

        await message.answer(f"✅ Проверка завершена.\n{result_message}")

    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /force_check для админа: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды.")


@admin_dp.message(Command("tender_stats"))
async def admin_cmd_tender_stats(message: types.Message):
    try:
        user_id = message.from_user.id

        if user_id != ADMIN_ID:
            await message.answer("❌ Вы не являетесь администратором этого бота.")
            return

        stats = get_tender_statistics(days=7)

        if not stats:
            await message.answer("❌ Не удалось получить статистику по тендерам.")
            return

        total_stats = stats['total']
        source_stats = stats['by_source']
        daily_stats = stats['by_day']

        stats_text = f"📈 <b>Статистика тендеров за {stats['period_days']} дней</b>\n\n"
        stats_text += f"📊 <b>Общая статистика:</b>\n"
        stats_text += f"• Всего тендеров: {total_stats[0]}\n"
        stats_text += f"• Релевантных: {total_stats[1]}\n"
        stats_text += f"• Отправлено в телеграм: {total_stats[2]}\n\n"

        if source_stats:
            stats_text += f"📋 <b>По источникам:</b>\n"
            for source, total, relevant in source_stats:
                stats_text += f"• {source}: {total} (релевантных: {relevant})\n"
            stats_text += "\n"

        if daily_stats:
            stats_text += f"📅 <b>По дням (последние 7 дней):</b>\n"
            for date, total, relevant in daily_stats:
                stats_text += f"• {date}: {total} (релевантных: {relevant})\n"

        await message.answer(stats_text, parse_mode=ParseMode.HTML)

    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /tender_stats для админа: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды.")


@admin_dp.message(Command("stats"))
async def admin_cmd_stats(message: types.Message):
    try:
        user_id = message.from_user.id

        if user_id != ADMIN_ID:
            await message.answer("❌ Вы не являетесь администратором этого бота.")
            return

        stats = get_statistics()

        stats_text = (
            "📊 <b>Статистика бота:</b>\n\n"
            f"👥 <b>Авторизованных пользователей:</b> {stats['users_count']}\n"
            f"💬 <b>Авторизованных чатов:</b> {stats['chats_count']}\n"
            f"📨 <b>Всего сообщений обратной связи:</b> {stats['feedback_count']}\n"
            f"📩 <b>Непрочитанных сообщений:</b> {stats['unreplied_count']}\n"
        )

        await message.answer(stats_text, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /stats для админа: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды.")


@admin_dp.message(Command("users"))
async def admin_cmd_users(message: types.Message):
    try:
        user_id = message.from_user.id

        if user_id != ADMIN_ID:
            await message.answer("❌ Вы не являетесь администратором этого бота.")
            return

        users = get_authorized_users()

        if not users:
            await message.answer("👥 Нет авторизованных пользователей.")
            return

        users_text = "👥 <b>Авторизованные пользователи:</b>\n\n"

        for i, user in enumerate(users, 1):
            username = user.get('username', 'Нет username')
            first_name = user.get('first_name', 'Нет имени')
            last_name = user.get('last_name', 'Нет фамилии')
            authorized_at = user.get('authorized_at', 'Неизвестно')

            users_text += (
                f"{i}. <b>ID:</b> {user['user_id']}\n"
                f"   <b>Имя:</b> {first_name} {last_name}\n"
                f"   <b>Username:</b> @{username}\n"
                f"   <b>Авторизован:</b> {authorized_at}\n\n"
            )

            if len(users_text) > 3500:
                await message.answer(users_text, parse_mode=ParseMode.HTML)
                users_text = "<b>Продолжение списка пользователей:</b>\n\n"

        if users_text:
            await message.answer(users_text, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /users для админа: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды.")


@admin_dp.message(Command("chats"))
async def admin_cmd_chats(message: types.Message):
    try:
        user_id = message.from_user.id

        if user_id != ADMIN_ID:
            await message.answer("❌ Вы не являетесь администратором этого бота.")
            return

        chats = get_authorized_chats_info()

        if not chats:
            await message.answer("💬 Нет авторизованных чатов.")
            return

        chats_text = "💬 <b>Авторизованные чаты:</b>\n\n"

        for i, chat in enumerate(chats, 1):
            chat_title = chat.get('chat_title', f"Чат {chat['chat_id']}")
            chat_type = chat.get('chat_type', 'Неизвестно')
            authorized_by = chat.get('authorized_by', 'Неизвестно')
            authorized_at = chat.get('authorized_at', 'Неизвестно')
            username = chat.get('username', 'Нет username')

            chats_text += (
                f"{i}. <b>ID чата:</b> {chat['chat_id']}\n"
                f"   <b>Название:</b> {chat_title}\n"
                f"   <b>Тип:</b> {chat_type}\n"
                f"   <b>Авторизован пользователем:</b> {authorized_by} (@{username})\n"
                f"   <b>Дата авторизации:</b> {authorized_at}\n\n"
            )

            if len(chats_text) > 3500:
                await message.answer(chats_text, parse_mode=ParseMode.HTML)
                chats_text = "<b>Продолжение списка чатов:</b>\n\n"

        if chats_text:
            await message.answer(chats_text, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /chats для админа: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды.")

@admin_dp.message(Command("feedback"))
async def admin_cmd_feedback(message: types.Message):
    try:
        user_id = message.from_user.id

        if user_id != ADMIN_ID:
            await message.answer("❌ Вы не являетесь администратором этого бота.")
            return

        feedback_messages = get_all_feedback(only_unreplied=True)

        if not feedback_messages:
            await message.answer("📩 Нет непрочитанных сообщений обратной связи.")
            return

        await message.answer(f"📩 Найдено {len(feedback_messages)} непрочитанных сообщений:")

        for feedback in feedback_messages:
            feedback_id = feedback['id']
            user_id = feedback['user_id']
            message_text = feedback['message_text']
            message_type = feedback['message_type']
            file_id = feedback['file_id']
            created_at = feedback['created_at']
            username = feedback['username'] or 'Нет username'
            first_name = feedback['first_name'] or 'Нет имени'
            last_name = feedback['last_name'] or 'Нет фамилии'

            feedback_text = (
                f"📨 <b>Сообщение обратной связи</b> (ID: {feedback_id})\n\n"
                f"<b>От пользователя:</b> {first_name} {last_name} (@{username})\n"
                f"<b>ID пользователя:</b> {user_id}\n"
                f"<b>Дата:</b> {created_at}\n\n"
                f"<b>Сообщение:</b>\n{message_text}"
            )

            if message_type == "text" or not file_id:
                await message.answer(
                    feedback_text,
                    parse_mode=ParseMode.HTML,
                    reply_markup=get_admin_feedback_keyboard(feedback_id)
                )
            elif message_type == "photo":
                await message.bot.send_photo(
                    message.chat.id,
                    file_id,
                    caption=feedback_text,
                    parse_mode=ParseMode.HTML,
                    reply_markup=get_admin_feedback_keyboard(feedback_id)
                )
            elif message_type == "document":
                await message.bot.send_document(
                    message.chat.id,
                    file_id,
                    caption=feedback_text,
                    parse_mode=ParseMode.HTML,
                    reply_markup=get_admin_feedback_keyboard(feedback_id)
                )
            else:
                await message.answer(
                    feedback_text + f"\n\n<b>Тип контента:</b> {message_type}",
                    parse_mode=ParseMode.HTML,
                    reply_markup=get_admin_feedback_keyboard(feedback_id)
                )
    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /feedback для админа: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды.")

@admin_dp.message(Command("reply"))
async def admin_cmd_reply(message: types.Message):
    try:
        user_id = message.from_user.id

        if user_id != ADMIN_ID:
            await message.answer("❌ Вы не являетесь администратором этого бота.")
            return

        command_args = message.text.split(maxsplit=2)

        if len(command_args) < 3:
            await message.answer(
                "⚠️ Неверный формат команды. Используйте:\n"
                "/reply USER_ID ТЕКСТ_СООБЩЕНИЯ\n\n"
                "Например: /reply 123456789 Спасибо за ваше сообщение!"
            )
            return

        try:
            target_user_id = int(command_args[1])
            reply_text = command_args[2]
        except ValueError:
            await message.answer("❌ ID пользователя должен быть числом.")
            return

        try:
            user_bot = Bot(token=USER_BOT_TOKEN)

            await user_bot.send_message(
                target_user_id,
                f"📬 <b>Ответ от администратора:</b>\n\n{reply_text}",
                parse_mode=ParseMode.HTML
            )

            await user_bot.session.close()

            await message.answer(f"✅ Ответ успешно отправлен пользователю {target_user_id}.")
        except Exception as e:
            await message.answer(f"❌ Не удалось отправить ответ пользователю: {str(e)}")
    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /reply для админа: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды.")

@admin_dp.message(Command("broadcast"))
async def admin_cmd_broadcast(message: types.Message):
    try:
        user_id = message.from_user.id

        if user_id != ADMIN_ID:
            await message.answer("❌ Вы не являетесь администратором этого бота.")
            return

        command_args = message.text.split(maxsplit=1)

        if len(command_args) < 2:
            await message.answer(
                "⚠️ Неверный формат команды. Используйте:\n"
                "/broadcast ТЕКСТ_СООБЩЕНИЯ\n\n"
                "Например: /broadcast Важное объявление для всех пользователей!"
            )
            return

        broadcast_text = command_args[1]

        chats = get_all_authorized_chats()

        if not chats:
            await message.answer("⚠️ Нет авторизованных чатов для рассылки.")
            return

        sent_count = 0
        failed_count = 0

        await message.answer(f"📣 Начинаю рассылку сообщения в {len(chats)} чатов...")

        user_bot = Bot(token=USER_BOT_TOKEN)

        for chat_id in chats:
            try:
                await user_bot.send_message(
                    chat_id,
                    f"📣 <b>Объявление от администратора:</b>\n\n{broadcast_text}",
                    parse_mode=ParseMode.HTML
                )
                sent_count += 1
                await asyncio.sleep(0.5)
            except Exception as e:
                logger.error(f"Ошибка при отправке сообщения в чат {chat_id}: {e}")
                failed_count += 1

        await user_bot.session.close()

        await message.answer(
            f"✅ Рассылка завершена.\n"
            f"📨 Отправлено: {sent_count}\n"
            f"❌ Не удалось отправить: {failed_count}"
        )
    except Exception as e:
        logger.error(f"Ошибка в обработчике команды /broadcast для админа: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды.")

# Обработчики callback-кнопок для админского бота
@admin_dp.callback_query(lambda c: c.data.startswith('reply_'))
async def process_reply_callback(callback_query: types.CallbackQuery, state: FSMContext):
    try:
        if callback_query.from_user.id != ADMIN_ID:
            await callback_query.answer("❌ Вы не являетесь администратором этого бота.")
            return

        feedback_id = int(callback_query.data.split('_')[1])

        feedback_messages = get_all_feedback()
        feedback = next((f for f in feedback_messages if f['id'] == feedback_id), None)

        if not feedback:
            await callback_query.answer("❌ Сообщение не найдено.")
            return

        await state.update_data(target_user_id=feedback['user_id'], feedback_id=feedback_id)

        await callback_query.message.answer(
            f"📝 Введите текст ответа для пользователя {feedback['first_name']} {feedback['last_name']} (@{feedback['username']}):"
        )

        await state.set_state(AdminReplyStates.waiting_for_message)

        await callback_query.answer()
    except Exception as e:
        logger.error(f"Ошибка при обработке callback reply: {e}")
        logger.error(traceback.format_exc())
        await callback_query.answer("❌ Произошла ошибка при обработке запроса.")

@admin_dp.callback_query(lambda c: c.data.startswith('mark_replied_'))
async def process_mark_replied_callback(callback_query: types.CallbackQuery):
    try:
        if callback_query.from_user.id != ADMIN_ID:
            await callback_query.answer("❌ Вы не являетесь администратором этого бота.")
            return

        feedback_id = int(callback_query.data.split('_')[2])

        if mark_feedback_as_replied(feedback_id):
            await callback_query.answer("✅ Сообщение отмечено как отвеченное.")

            message_text = callback_query.message.text or callback_query.message.caption
            if message_text:
                new_text = message_text + "\n\n✅ Отмечено как отвеченное"

                try:
                    if callback_query.message.text:
                        await callback_query.message.edit_text(
                            new_text,
                            parse_mode=ParseMode.HTML
                        )
                    elif callback_query.message.caption:
                        await callback_query.message.edit_caption(
                            caption=new_text,
                            parse_mode=ParseMode.HTML
                        )
                except Exception as e:
                    logger.error(f"Ошибка при обновлении сообщения: {e}")
        else:
            await callback_query.answer("❌ Не удалось отметить сообщение как отвеченное.")
    except Exception as e:
        logger.error(f"Ошибка при обработке callback mark_replied: {e}")
        logger.error(traceback.format_exc())
        await callback_query.answer("❌ Произошла ошибка при обработке запроса.")

@admin_dp.message(AdminReplyStates.waiting_for_message)
async def process_admin_reply(message: types.Message, state: FSMContext):
    try:
        data = await state.get_data()
        target_user_id = data.get('target_user_id')
        feedback_id = data.get('feedback_id')

        if not target_user_id:
            await message.answer("❌ Ошибка: ID пользователя не найден.")
            await state.clear()
            return

        reply_text = message.text

        try:
            user_bot = Bot(token=USER_BOT_TOKEN)

            await user_bot.send_message(
                target_user_id,
                f"📬 <b>Ответ от администратора:</b>\n\n{reply_text}",
                parse_mode=ParseMode.HTML
            )

            await user_bot.session.close()

            if feedback_id:
                mark_feedback_as_replied(feedback_id)

            await message.answer(f"✅ Ответ успешно отправлен пользователю {target_user_id}.")
        except Exception as e:
            await message.answer(f"❌ Не удалось отправить ответ пользователю: {str(e)}")

        await state.clear()
    except Exception as e:
        logger.error(f"Ошибка при отправке ответа администратором: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при отправке ответа.")
        await state.clear()

# Обработка текстовых кнопок админского бота
@admin_dp.message(F.text == "📨 Непрочитанные сообщения")
async def button_unreplied_messages(message: types.Message):
    await admin_cmd_feedback(message)

@admin_dp.message(F.text == "👥 Список пользователей")
async def button_users_list(message: types.Message):
    await admin_cmd_users(message)

@admin_dp.message(F.text == "💬 Список чатов")
async def button_chats_list(message: types.Message):
    await admin_cmd_chats(message)

@admin_dp.message(F.text == "📊 Статистика")
async def button_statistics(message: types.Message):
    await admin_cmd_stats(message)


@admin_dp.message(F.text == "📈 Статистика тендеров")
async def button_tender_statistics(message: types.Message):
    await admin_cmd_tender_stats(message)


@admin_dp.message(F.text == "🔍 Принудительная проверка")
async def button_force_check(message: types.Message):
    await admin_cmd_force_check(message)


@admin_dp.message(F.text == "⚙️ Настройки")
async def button_settings(message: types.Message):
    try:
        user_id = message.from_user.id

        if user_id != ADMIN_ID:
            await message.answer("❌ Вы не являетесь администратором этого бота.")
            return

        settings_text = (
            "⚙️ <b>Настройки бота</b>\n\n"
            "Текущие настройки:\n"
            f"🔑 <b>Пароль для авторизации:</b> {PASSWORD}\n"
            f"👤 <b>ID администратора:</b> {ADMIN_ID}\n\n"
            "Для изменения настроек используйте следующие команды:\n"
            "/set_password НОВЫЙ_ПАРОЛЬ - Изменить пароль для авторизации\n"
            "/set_admin_id НОВЫЙ_ID - Изменить ID администратора\n"
        )

        await message.answer(settings_text, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.error(f"Ошибка в обработчике кнопки настроек: {e}")
        logger.error(traceback.format_exc())
        await message.answer("❌ Произошла ошибка при обработке команды.")

@admin_dp.message(F.text == "🔑 Управление доступом")
async def button_manage_access(message: types.Message):
    try:
        if message.from_user.id != ADMIN_ID:
            return

        current_password = get_edit_password()
        status = "установлен" if current_password else "не установлен"

        await message.answer(
            f"🔑 <b>Управление доступом к промптам</b>\n\n"
            f"Текущий статус: пароль {status}\n\n"
            f"Для установки нового пароля используйте команду:\n"
            f"/set_edit_password НОВЫЙ_ПАРОЛЬ\n\n"
            f"После установки пароля пользователи смогут получить доступ "
            f"к редактированию промптов через команду /edit_prompts",
            parse_mode=ParseMode.HTML
        )
    except Exception as e:
        logger.error(f"Ошибка в обработчике кнопки управления доступом: {e}")
        await message.answer("❌ Произошла ошибка")


# Команды для администратора
@admin_dp.message(Command("set_edit_password"))
async def admin_cmd_set_edit_password(message: types.Message):
    """Установка пароля для редактирования промптов"""
    try:
        if message.from_user.id != ADMIN_ID:
            return

        args = message.text.split(maxsplit=1)
        if len(args) < 2:
            await message.answer("Использование: /set_edit_password НОВЫЙ_ПАРОЛЬ")
            return

        new_password = args[1]
        if set_edit_password(new_password):
            await message.answer("✅ Пароль для редактирования промптов установлен")
        else:
            await message.answer("❌ Ошибка при установке пароля")

    except Exception as e:
        logger.error(f"Ошибка при установке пароля редактирования: {e}")
        await message.answer("❌ Произошла ошибка")



# Функции для запуска ботов
async def start_user_bot():
    """Запуск пользовательского бота."""
    try:
        # Инициализируем базу данных
        init_database()

        logger.info("Создаем экземпляр бота...")
        bot = Bot(
            token=USER_BOT_TOKEN,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML)
        )

        # Устанавливаем команды бота с логированием
        commands = [
            BotCommand(command="start", description="Запустить бота"),
            BotCommand(command="help", description="Показать справку"),
            BotCommand(command="check", description="Проверить тендеры"),
            BotCommand(command="search", description="Поиск тендеров"),
            BotCommand(command="status", description="Показать статус"),
            BotCommand(command="edit_prompts", description="Настройка промптов"),
            BotCommand(command="feedback", description="Отправить отзыв"),
            BotCommand(command="about", description="О боте"),
            BotCommand(command="auth", description="Авторизация"),
            # Новые команды ниже
            BotCommand(command="check_proxy", description="Проверить соединение прокси"),
            BotCommand(command="change_proxy", description="Сменить прокси (user:pass@ip:port)")
        ]

        logger.info("Устанавливаем команды бота...")
        try:
            await bot.set_my_commands(commands)
            logger.info("Команды бота успешно установлены")
        except Exception as e:
            logger.error(f"Ошибка при установке команд бота: {e}")

        # Проверяем установленные команды
        try:
            bot_commands = await bot.get_my_commands()
            logger.info(f"Установленные команды: {[cmd.command for cmd in bot_commands]}")
        except Exception as e:
            logger.error(f"Ошибка при получении команд бота: {e}")

        logger.info("Запускаем периодические задачи...")
        asyncio.create_task(periodic_cleanup())

        logger.info("Пользовательский бот запущен")
        await user_dp.start_polling(bot)

    except Exception as e:
        logger.error(f"Ошибка при запуске пользовательского бота: {e}")
        logger.error(traceback.format_exc())


async def start_admin_bot():
    """Запуск админского бота."""
    try:
        # Инициализируем бота с параметрами по умолчанию
        bot = Bot(
            token=ADMIN_BOT_TOKEN,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML)
        )
        commands = [
            BotCommand(command="start", description="Запустить бота"),
            BotCommand(command="help", description="Показать справку"),
            BotCommand(command="stats", description="Статистика"),
            BotCommand(command="users", description="Список пользователей"),
            BotCommand(command="chats", description="Список чатов"),
            BotCommand(command="feedback", description="Непрочитанные сообщения"),
            BotCommand(command="set_edit_password", description="Установить пароль промптов")
        ]
        await bot.set_my_commands(commands)

        logger.info("Админский бот запущен")

        # Запускаем бота
        await admin_dp.start_polling(bot)

    except Exception as e:
        logger.error(f"Ошибка при запуске админского бота: {e}")
        logger.error(traceback.format_exc())


async def periodic_cleanup():
    """Периодическая очистка временных файлов (каждые 6 часов)."""
    while True:
        try:
            await asyncio.sleep(21600)  # 6 часов
            cleanup_temp_files()
            logger.info("Выполнена периодическая очистка временных файлов")
        except Exception as e:
            logger.error(f"Ошибка при периодической очистке: {e}")


# Функция для запуска обоих ботов одновременно
async def start_both_bots():
    """Запуск обоих ботов одновременно."""
    try:
        logger.info("Запуск обоих ботов...")

        # Создаем задачи для обоих ботов
        user_bot_task = asyncio.create_task(start_user_bot())
        admin_bot_task = asyncio.create_task(start_admin_bot())

        # Ждем завершения любой из задач
        await asyncio.gather(user_bot_task, admin_bot_task)

    except Exception as e:
        logger.error(f"Ошибка при запуске ботов: {e}")
        logger.error(traceback.format_exc())


# Обработчик неизвестных сообщений для пользовательского бота
@user_dp.message()
async def handle_unknown_message(message: types.Message):
    """Обработчик неизвестных сообщений."""
    try:
        chat_id = message.chat.id

        if not is_chat_authorized(chat_id):
            await message.answer(
                "❌ Этот чат не авторизован. Используйте /auth ПАРОЛЬ для авторизации.\n"
                "Для получения помощи используйте /help"
            )
        else:
            await message.answer(
                "❓ Неизвестная команда. Используйте /help для просмотра доступных команд.",
                reply_markup=get_user_main_keyboard()
            )
    except Exception as e:
        logger.error(f"Ошибка в обработчике неизвестных сообщений: {e}")


# Обработчик неизвестных сообщений для админского бота
@admin_dp.message()
async def handle_unknown_admin_message(message: types.Message):
    """Обработчик неизвестных сообщений для админа."""
    try:
        user_id = message.from_user.id

        if user_id != ADMIN_ID:
            await message.answer("❌ Вы не являетесь администратором этого бота.")
        else:
            await message.answer(
                "❓ Неизвестная команда. Используйте /help для просмотра доступных команд.",
                reply_markup=get_admin_main_keyboard()
            )
    except Exception as e:
        logger.error(f"Ошибка в обработчике неизвестных сообщений админа: {e}")


# Обработчик ошибок для пользовательского бота
@user_dp.error()
async def error_handler(event, exception):
    """Обработчик ошибок для пользовательского бота."""
    logger.error(f"Ошибка в пользовательском боте: {exception}")
    logger.error(traceback.format_exc())


# Обработчик ошибок для админского бота
@admin_dp.error()
async def admin_error_handler(event, exception):
    """Обработчик ошибок для админского бота."""
    logger.error(f"Ошибка в админском боте: {exception}")
    logger.error(traceback.format_exc())



if __name__ == "__main__":
    # Запуск ботов
    asyncio.run(start_both_bots())


