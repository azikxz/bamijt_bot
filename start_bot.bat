@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
title Запуск телеграм бота для БАмИЖТ

echo ========================================
echo  Быстрая настройка для бота
echo ========================================
echo.

:: Загружаем переменные из файла secrets.env если существует
if exist secrets.env (
    for /f "usebackq tokens=1* delims==" %%a in ("secrets.env") do (
        set "key=%%a"
        set "value=%%b"
        :: Пропускаем комментарии и пустые строки
        if not "!key!"=="" (
            if not "!key:~0,1!"=="#" (
                set "!key!=!value!"
            )
        )
    )
    echo [*] Переменные загружены из файла 'secrets.env'
    echo.
)

:: ===============================================
:: Проверка TELEGRAM_BOT_TOKEN
:: ===============================================
:check_telegram_token
if defined TELEGRAM_BOT_TOKEN (
    if not "!TELEGRAM_BOT_TOKEN!"=="" (
        echo [+] TELEGRAM_BOT_TOKEN установлен!
        goto check_gigachat
    )
)

echo [-] TELEGRAM_BOT_TOKEN не установлен
:ask_token
set "TELEGRAM_BOT_TOKEN="
set /p "TELEGRAM_BOT_TOKEN=Введите токен Telegram бота: "

:: Убираем пробелы в начале и конце
for /f "tokens=* delims= " %%a in ("!TELEGRAM_BOT_TOKEN!") do set "TELEGRAM_BOT_TOKEN=%%a"

if "!TELEGRAM_BOT_TOKEN!"=="" (
    echo [ОШИБКА] Токен не может быть пустым!
    echo.
    goto ask_token
)

:: Проверка формата токена (должен содержать двоеточие)
echo !TELEGRAM_BOT_TOKEN! | findstr ":" >nul
if errorlevel 1 (
    echo [ОШИБКА] Токен имеет неверный формат! Ожидается формат: 1234567890:ABC-DEF...
    echo.
    goto ask_token
)

echo.
echo [+] Токен принят!
set /p "save_token=Сохранить токен в переменные окружения Windows? (Y/N, Enter - пропустить): "
if /i "!save_token!"=="Y" (
    setx TELEGRAM_BOT_TOKEN "!TELEGRAM_BOT_TOKEN!" >nul
    echo [+] Токен сохранен в переменные окружения Windows
)
echo.

:: ===============================================
:: Проверка GIGACHAT_AUTH_KEY
:: ===============================================
:check_gigachat
if defined GIGACHAT_AUTH_KEY (
    if not "!GIGACHAT_AUTH_KEY!"=="" (
        echo [+] GIGACHAT_AUTH_KEY установлен!
        goto db_check
    )
)

echo [-] GIGACHAT_AUTH_KEY не установлен (режим ИИ будет недоступен)
set /p "setup_gigachat=Настроить GigaChat сейчас? (Y/N, Enter - пропустить): "

if /i "!setup_gigachat!"=="Y" (
    echo.
    set "GIGACHAT_AUTH_KEY="
    set /p "GIGACHAT_AUTH_KEY=Введите ключ GigaChat (Enter - оставить пустым): "

    :: Убираем пробелы в начале и конце
    for /f "tokens=* delims= " %%a in ("!GIGACHAT_AUTH_KEY!") do set "GIGACHAT_AUTH_KEY=%%a"

    if not "!GIGACHAT_AUTH_KEY!"=="" (
        echo [+] Ключ GigaChat принят!
        echo.
        set /p "save_key=Сохранить ключ в переменные окружения Windows? (Y/N, Enter - пропустить): "
        if /i "!save_key!"=="Y" (
            setx GIGACHAT_AUTH_KEY "!GIGACHAT_AUTH_KEY!" >nul
            echo [+] Ключ сохранен в переменные окружения Windows
        )
    ) else (
        echo [*] Ключ GigaChat не указан, режим ИИ будет недоступен
    )
)
echo.

:: ===============================================
:: Проверка DB_BOT_PATH
:: ===============================================
:db_check
if not defined DB_BOT_PATH (
    set "DB_BOT_PATH="
)

if "!DB_BOT_PATH!"=="" (
    if exist db.json (
        set "DB_BOT_PATH=db.json"
        echo [*] Используется локальная база: db.json
        echo.
    ) else (
        echo [ОШИБКА] База данных db.json не найдена!
        echo [*] Создайте файл db.json или укажите путь к базе в переменной DB_BOT_PATH
        echo.
        pause
        exit /b 1
    )
) else (
    if not exist "!DB_BOT_PATH!" (
        echo [ОШИБКА] База данных не найдена: !DB_BOT_PATH!
        echo.
        pause
        exit /b 1
    )
    echo [+] DB_BOT_PATH установлен: !DB_BOT_PATH!
    echo.
)

:: ===============================================
:: Сохранение в secrets.env (всегда)
:: ===============================================
(
    echo # Секретные переменные для бота
    echo # Обновлено: %date% %time%
    echo TELEGRAM_BOT_TOKEN=!TELEGRAM_BOT_TOKEN!
    echo GIGACHAT_AUTH_KEY=!GIGACHAT_AUTH_KEY!
    echo DB_BOT_PATH=!DB_BOT_PATH!
) > secrets.env
echo [*] Настройки сохранены в 'secrets.env'
echo.

echo ========================================
echo  Запуск бота...
echo ========================================
echo.

:: Экспорт переменных для Python
set "TELEGRAM_BOT_TOKEN=!TELEGRAM_BOT_TOKEN!"
set "GIGACHAT_AUTH_KEY=!GIGACHAT_AUTH_KEY!"
set "DB_BOT_PATH=!DB_BOT_PATH!"

:: Запуск бота
python bot.py

if !errorlevel! neq 0 (
    echo.
    echo ========================================
    echo [ОШИБКА] Бот завершился с ошибкой!
    echo Код ошибки: !errorlevel!
    echo ========================================
    echo.
) else (
    echo.
    echo [+] Бот завершил работу успешно
    echo.
)

pause
endlocal