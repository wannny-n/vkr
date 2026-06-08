@ECHO OFF
chcp 1251

TITLE Установщик зависимостей проекта

ECHO ==========================================================
ECHO ==                                                      ==
ECHO ==      Установка библиотек и браузеров Playwright      ==
ECHO ==                                                      ==
ECHO ==========================================================
ECHO.

:: Проверяем, существует ли файл requirements.txt
ECHO [+] Проверка наличия файла requirements.txt...
IF NOT EXIST requirements.txt (
    ECHO [!] ОШИБКА: Файл requirements.txt не найден в этой папке.
    ECHO     Пожалуйста, убедитесь, что скрипт запущен из корня проекта.
    PAUSE
    EXIT /B 1
)
ECHO [v] Файл найден.

ECHO.
ECHO [+] Шаг 1 из 2: Установка Python библиотек из requirements.txt...
pip install -r requirements.txt

ECHO.
ECHO [+] Шаг 2 из 2: Установка браузеров для Playwright (Chromium, Firefox, WebKit)...
ECHO     Это может занять несколько минут и потребует ~1 ГБ свободного места.
playwright install

ECHO.
ECHO ==========================================================
ECHO ==                                                      ==
ECHO ==                   Установка завершена!               ==
ECHO ==                                                      ==
ECHO ==========================================================
ECHO.
PAUSE