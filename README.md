# MM Watch — парсер вакансий и база тёплых контактов для CG-фрилансера

Мониторит публичные Telegram-каналы, hh.ru и карьерные страницы студий,
фильтрует по типам постов, ведёт базу контактов и рейтов, шлёт дайджест
в Telegram-бот. Отдельно умеет доставать тёплые контакты из вашей
собственной истории переписок (Telethon, локально).

## Быстрый старт
1. Python 3.10+, `pip install requests beautifulsoup4 lxml telethon "python-socks[asyncio]"`
2. `copy config.example.json config.json` и заполните через `python make_config.py`
3. `python mmwatch.py --selftest`
4. `python mmwatch.py --pages 3`
5. `python contacts.py --seed` (положите рядом приватный contacts_seed.txt)
6. `python tg_personal.py --scan`, затем `--apply`
7. Планировщик: действие `powershell.exe -ExecutionPolicy Bypass -File run.ps1`,
   рабочая папка проекта, триггеры 09:00 и 18:00.

## Команды
- mmwatch: --pages N, --reindex, --rates, --leads, --list TYPE, --probe, --test-notify
- sites: без аргументов (hh + карьерные страницы)
- contacts / cupdate: --seed, --list, --add, --set ID STATUS, --html, --harvest, --dump
- tg_personal: --scan, --apply, --months N, --limit N, --proxy host:port

## Приватность и безопасность
- config.json, *.session, mmwatch.db, contacts_seed.txt — приватные, в git не попадают.
- Токены и api_hash не публиковать; при утечке отозвать токен у @BotFather.
- Личные переписки третьих лиц не публиковать: только анонимизированные агрегаты.
- Файлы с кириллицей сохранять в UTF-8 without signature; при ошибке кодировки — fixenc.ps1.

## Грабли (проверено)
- Telethon: iter_messages (не iter_history), всё через await/asyncio.run.
- Провайдер может резать DC Telegram: diag_net.py; обход — proxy или модем.
- JSON руками не править: make_config.py.
- После вставки кода: python -m py_compile файл.py.
