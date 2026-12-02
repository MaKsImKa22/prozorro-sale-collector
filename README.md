# Збирач лотів Prozorro.Продажі

> **Навчальний демо-проєкт.** Я зробив його, щоб розібратися, як збирати відкриті дані з Prozorro.Продажі. Код написано з Claude Code, а я перевірив і протестував результат сам.

Скрипт на Python, що бере аукціони з **відкритого API Prozorro.Продажі** (`procedure.prozorro.sale`) і складає їх у базу SQLite. Він:

- забирає процедури, змінені після вказаної дати, посторінково;
- **не плодить дублікатів**: ключ - номер аукціону (`auctionId`), а старіша версія запису не перезаписує новішу;
- зберігає **історію статусів** лоту (наприклад, `active_tendering` → `unsuccessful`);
- будує **ланцюжок повторних торгів** через `previousAuctionId`: видно, скільки разів лот виставляли і чим закінчилась кожна спроба;
- до кожного лота додає **посилання на першоджерело** (сторінка на prozorro.sale і запис в API);
- вивантажує результат у CSV, який можна імпортувати в Airtable або Google Sheets.

Сторінки сайту скрипт не розбирає: дані беруться з API, тому вони точніші і не ламаються, коли змінюється дизайн сайту.

## Приклад

```
$ python cli.py collect --since 2026-12-01T00:00:00Z --pages 3
Нових: 298, оновлено: 0, без змін (дублікати): 2, пропущено фільтром: 0. Усього в базі: 298

$ python cli.py chain LRE001-UA-20261013-51544
Спроб продажу в ланцюжку: 3
- LRE001-UA-20261013-51544 | complete | спроба 3 | 38475.68 UAH | https://prozorro.sale/auction/LRE001-UA-20261013-51544/
- LRE001-UA-20260807-96441 | unsuccessful | спроба 2 | 38475.68 UAH | https://prozorro.sale/auction/LRE001-UA-20260807-96441/
- LRE001-UA-20260702-07095 | unsuccessful | спроба 1 | 38475.68 UAH | https://prozorro.sale/auction/LRE001-UA-20260702-07095/

$ python cli.py export unsuccessful.csv --status unsuccessful
Записано рядків: 3 -> unsuccessful.csv
```

(Результат реального запуску 02.12.2026. Цифри будуть інші, бо дані на Prozorro постійно змінюються.)

## Як запустити

Потрібен лише Python 3.10+, сторонніх бібліотек немає.

```
python cli.py collect --since 2026-12-01T00:00:00Z --pages 3      # зібрати 3 сторінки по 100 записів
python cli.py collect --since 2026-12-01T00:00:00Z --method basicSell   # лише певний тип продажу
python cli.py chain <auctionId>                                   # історія повторних торгів
python cli.py export lots.csv [--status unsuccessful]              # вивантаження в CSV
```

Тести (без доступу до мережі, на підготовлених даних):

```
pip install pytest
python -m pytest
```

## Як це влаштовано

| Файл | Що робить |
|---|---|
| `collector/api.py` | запити до API: сторінка змін після дати, пошук за `auctionId`, повтори при помилках мережі, паузи між запитами |
| `collector/normalize.py` | перетворює велику процедуру з API на плаский запис (назва, статус, сума, спроба, посилання) |
| `collector/storage.py` | SQLite: таблиця лотів без дублікатів, історія статусів, експорт у CSV |
| `collector/history.py` | ланцюжок повторних торгів з захистом від циклів |
| `cli.py` | команди `collect`, `chain`, `export` |

Ендпоінти API, які використано:
- `GET /api/search/byDateModified/{дата}?limit=100` - процедури, змінені після дати, від старих до нових;
- `GET /api/search/byAuctionId/{auctionId}` - одна процедура за номером аукціону.

## Що ще можна додати

- відправку записів напряму в Airtable через його API (зараз - CSV для імпорту);
- запуск за розкладом (cron на сервері) і збереження дати останнього збору;
- фільтри за регіоном, типом майна і сумою.

---

## English (short)

**Learning/demo project.** A small Python collector for the public Prozorro.Sale API (Ukrainian state auctions). It pages through procedures modified after a date, stores them in SQLite without duplicates (key: `auctionId`, older versions never overwrite newer ones), keeps status history, follows `previousAuctionId` to show repeated auctions, links every record to its source, and exports CSV for Airtable. No third-party dependencies; tests run offline with pytest.
