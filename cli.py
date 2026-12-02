"""Командний рядок.

Приклади:
  python cli.py collect --since 2026-12-01T00:00:00Z --pages 3
  python cli.py collect --since 2026-12-01T00:00:00Z --method basicSell
  python cli.py chain LRE001-UA-20261013-51544
  python cli.py export lots.csv --status unsuccessful
"""

import argparse
import sys

from collector.api import ProzorroSaleClient
from collector.history import auction_chain
from collector.normalize import normalize
from collector.storage import Storage


def cmd_collect(args):
    client, storage = ProzorroSaleClient(), Storage(args.db)
    stats = {"new": 0, "updated": 0, "unchanged": 0, "skipped": 0}
    for procedure in client.iter_modified_since(args.since, pages=args.pages, limit=args.limit):
        method = procedure.get("sellingMethod") or ""
        if args.method and not method.startswith(args.method):
            stats["skipped"] += 1
            continue
        try:
            stats[storage.save(normalize(procedure))] += 1
        except ValueError:
            stats["skipped"] += 1
    print(f"Нових: {stats['new']}, оновлено: {stats['updated']}, без змін (дублікати): "
          f"{stats['unchanged']}, пропущено фільтром: {stats['skipped']}. Усього в базі: {storage.count()}")


def cmd_chain(args):
    chain = auction_chain(args.auction_id, ProzorroSaleClient().by_auction_id)
    if not chain:
        print("Аукціон не знайдено")
        return
    print(f"Спроб продажу в ланцюжку: {len(chain)}")
    for record in chain:
        print(f"- {record['auction_id']} | {record['status']} | спроба {record['tender_attempts']} | "
              f"{record['amount']} {record['currency']} | {record['source_url']}")


def cmd_export(args):
    count = Storage(args.db).export_csv(args.path, status=args.status)
    print(f"Записано рядків: {count} -> {args.path}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Збирач лотів Prozorro.Продажі (навчальний демо-проєкт)")
    parser.add_argument("--db", default="lots.db", help="файл SQLite (за замовчуванням lots.db)")
    sub = parser.add_subparsers(dest="command", required=True)

    collect = sub.add_parser("collect", help="зібрати процедури, змінені після дати")
    collect.add_argument("--since", required=True, help="дата ISO 8601, напр. 2026-12-01T00:00:00Z")
    collect.add_argument("--pages", type=int, default=1, help="скільки сторінок забрати")
    collect.add_argument("--limit", type=int, default=100, help="записів на сторінку (API віддає до 100)")
    collect.add_argument("--method", help="фільтр за початком sellingMethod, напр. basicSell або landRental")
    collect.set_defaults(func=cmd_collect)

    chain = sub.add_parser("chain", help="історія повторних торгів за previousAuctionId")
    chain.add_argument("auction_id")
    chain.set_defaults(func=cmd_chain)

    export = sub.add_parser("export", help="вивантажити базу в CSV")
    export.add_argument("path")
    export.add_argument("--status", help="лише лоти з цим статусом, напр. unsuccessful")
    export.set_defaults(func=cmd_export)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
