@echo off
chcp 65001
echo ===================================
echo Starting settings.py...
echo ===================================

rem Попытка запустить с помощью команды python
python settings.py

rem Проверка результата выполнения
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Error: Failed to run krus.py!
    echo Make sure Python is installed and in your PATH.
) else (
    echo.
    echo krus.py completed successfully!
)

echo ===================================
pause