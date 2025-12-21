@echo off
chcp 65001 >nul
title Запуск телеграм бота для БАмИЖТ

echo ========================================
echo  Быстрая настройка для бота
echo ========================================
echo.

:: Загружаем переменные из файла secrets.env если существует
if exist secrets.env (
    for /f "usebackq delims=" %%a in ("secrets.env") do (
        set "line=%%a"
        call :process_line
    )
    echo [+] Переменные загружены из файла 'secrets.env'
    echo.
)
goto :after_load

:process_line
:: Пропускаем комментарии и пустые строки
if "%line%"=="" goto :eof
if "%line:~0,1%"=="#" goto :eof

:: Устанавливаем переменную (используем call для установки)
call set "%line%"
goto :eof

:after_load

:: Проверка переменной TELEGRAM_BOT_TOKEN
if "%TELEGRAM_BOT_TOKEN%"=="" (
    echo [!] TELEGRAM_BOT_TOKEN не установлен
    :ask_token
    set /p TELEGRAM_BOT_TOKEN="Введите токен Telegram бота: "
    :: Убираем лишние пробелы в начале и конце
    set "TELEGRAM_BOT_TOKEN=%TELEGRAM_BOT_TOKEN: =%"
    if "%TELEGRAM_BOT_TOKEN%"=="" (
        echo [ОШИБКА] Токен не может быть пустым!
        goto ask_token
    )
    
    echo.
    set /p save_token="Хотите сохранить токен навсегда? (Y/N, Enter - пропустить): "
    if /i "%save_token%"=="Y" (
        setx TELEGRAM_BOT_TOKEN "%TELEGRAM_BOT_TOKEN%" >nul
        echo [+] Токен сохранен в переменные окружения
    )
    echo.
) else (
    echo [+] TELEGRAM_BOT_TOKEN установлен!
)

:: Проверка переменной GIGACHAT_AUTH_KEY (опционально)
:: Сначала проверяем, установлена ли переменная и не пустая ли она
if not defined GIGACHAT_AUTH_KEY (
    goto :gigachat_not_set
) else (
    if "%GIGACHAT_AUTH_KEY%"=="" (
        goto :gigachat_not_set
    ) else (
        echo [+] GIGACHAT_AUTH_KEY установлен!
        echo.
        goto :db_check
    )
)

:gigachat_not_set
echo [!] GIGACHAT_AUTH_KEY не установлен (режим ИИ будет недоступен)
set /p setup_gigachat="Настроить GigaChat сейчас? (Y/N, Enter - пропустить): "
    
if /i "%setup_gigachat%"=="Y" (
    echo.
    set /p GIGACHAT_AUTH_KEY="Введите ключ GigaChat (Enter - оставить пустым - режим ИИ будет недоступен): "
    if not "%GIGACHAT_AUTH_KEY%"=="" (
        echo.
        set /p save_key="Хотите сохранить ключ навсегда? (Y/N, Enter - пропустить): "
        if /i "%save_key%"=="Y" (
            setx GIGACHAT_AUTH_KEY "%GIGACHAT_AUTH_KEY%" >nul
            echo [+] Ключ GigaChat сохранен
        )
    )
)
echo.

:db_check
:: Проверка переменной DB_BOT_PATH
if "%DB_BOT_PATH%"=="" (
    if exist db.json (
        set "DB_BOT_PATH=db.json"
        echo [*] Используется локальная база: db.json
        echo.
    ) else (
        echo [ОШИБКА] База данных db.json не найдена!
        pause
        exit /b 1
    )
) else (
    if not exist "%DB_BOT_PATH%" (
        echo [ОШИБКА] База данных не найдена: %DB_BOT_PATH%
        pause
        exit /b 1
    )
    echo [+] DB_BOT_PATH установлен: %DB_BOT_PATH%
    echo.
)

:: Создание/обновление secrets.env
(
    echo # Секретные переменные для бота
    echo TELEGRAM_BOT_TOKEN=%TELEGRAM_BOT_TOKEN%
    echo GIGACHAT_AUTH_KEY=%GIGACHAT_AUTH_KEY%
    echo DB_BOT_PATH=%DB_BOT_PATH%
) > secrets.env

echo ========================================
echo  Запуск бота...
echo ========================================
echo.

:: Запуск бота
python bot.py

if %errorlevel% neq 0 (
    echo.
    echo [ОШИБКА] Бот завершился с ошибкой!
    echo.
)

pause