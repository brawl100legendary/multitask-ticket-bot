# MultiTaskServer Ticket Bot

Discord тикет-бот на `discord.py` с модальными анкетами, выбором игры для тиртеста, логированием и гибкой настройкой категорий.

## Возможности
- **Роль игровых** — форма для списка игр и игровых ников
- **SMP Whitelist** — заявка на проходку (возраст, плейтайм, ник, микрофон, клипы, правила)
- **Подача в стафф** — анкета на дизайнера / модератора / тех-админа
- **Тиртест** — выбор из 4 игр (`Minecraft`, `Brawl Stars`, `Brawl Stars High`, `The Strongest Battlegrounds`) с авто-тегом `@Tester (MC)`, `@Tester (BS)` или `@Tester (RB)`
- **Подтверждение Доната** — ник в Minecraft + запрос чека в созданном тикете
- **Логирование** — отправка логов открытия и закрытия тикетов в `LOG_CHANNEL_ID`
- **Отдельные категории** — общая `TICKET_CATEGORY_ID` или отдельные ID под каждую ветку

## Структура
```text
multitask-tickets/
├── bot.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
└── assets/
    └── server-icon.png
```

## Запуск
1. Установи зависимости:
   ```bash
   pip install -r requirements.txt
   ```
2. Скопируй `.env.example` в `.env` и заполни токен бота и ID каналов/категорий/ролей:
   ```bash
   cp .env.example .env
   ```
3. Запусти бота:
   ```bash
   python3 bot.py
   ```
4. Если `PANEL_CHANNEL_ID` не задан или нужно отправить панель вручную, используй слэш-команду:
   `/ticket-panel channel:#открыть-тикет`

## Права бота в Discord
- Manage Channels
- Send Messages
- Embed Links
- Attach Files
- Read Message History
