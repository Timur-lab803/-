RoboNick — Nickname Generator Telegram Bot (full package)

Что внутри:
- bot.py — основной код бота
- requirements.txt — зависимости
- .env.example — пример переменных окружения
- README.md — эта инструкция

Быстрый старт:
1. Скопируйте папку на сервер или локальную машину.
2. Создайте виртуальное окружение:
   python3 -m venv venv
   source venv/bin/activate
3. Установите зависимости:
   pip install -r requirements.txt
4. Создайте файл .env на основе .env.example и вставьте TELEGRAM_BOT_TOKEN.
5. Запустите бота:
   python bot.py

Рекомендации для Linux-сервера (systemd):
1. Поместите файлы в /opt/nickbot
2. Создайте виртуальное окружение, установите зависимости
3. Создайте юнит-файл /etc/systemd/system/nickbot.service
   [Unit]
   Description=Nickname Bot
   After=network.target

   [Service]
   User=www-data
   WorkingDirectory=/opt/nickbot
   EnvironmentFile=/opt/nickbot/.env
   ExecStart=/opt/nickbot/venv/bin/python /opt/nickbot/bot.py
   Restart=always
   RestartSec=5

   [Install]
   WantedBy=multi-user.target

4. systemctl daemon-reload
   systemctl enable nickbot
   systemctl start nickbot
