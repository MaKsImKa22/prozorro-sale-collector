import csv

import pytest

from collector.api import ProzorroSaleClient
from collector.history import auction_chain
from collector.normalize import normalize
from collector.storage import Storage


def make_procedure(auction_id, status="active_tendering", modified="2026-12-01T10:00:00Z",
                   previous=None, attempts=1, amount=1000.0):
    """Мінімальна процедура у форматі API (лише поля, які ми використовуємо)."""
    return {
        "_id": "id-" + auction_id,
        "auctionId": auction_id,
        "status": status,
        "sellingMethod": "basicSell-english",
        "title": {"uk_UA": "  Лот   " + auction_id + " "},
        "value": {"amount": amount, "currency": "UAH"},
        "tenderAttempts": attempts,
        "previousAuctionId": previous,
        "auctionPeriod": {"startDate": "2026-12-05T10:00:00Z"},
        "datePublished": "2026-11-20T10:00:00Z",
        "dateModified": modified,
    }


def test_normalize_takes_ukrainian_title_and_builds_links():
    record = normalize(make_procedure("BSE001-UA-1"))
    assert record["title"] == "Лот BSE001-UA-1"
    assert record["amount"] == 1000.0
    assert record["source_url"] == "https://prozorro.sale/auction/BSE001-UA-1/"
    assert record["api_url"].endswith("/search/byAuctionId/BSE001-UA-1")


def test_normalize_requires_auction_id():
    with pytest.raises(ValueError):
        normalize({"_id": "x"})


def test_same_auction_twice_is_not_duplicated():
    storage = Storage()
    record = normalize(make_procedure("A-1"))
    assert storage.save(record) == "new"
    assert storage.save(record) == "unchanged"
    assert storage.count() == 1


def test_newer_version_updates_and_keeps_status_history():
    storage = Storage()
    storage.save(normalize(make_procedure("A-1", status="active_tendering", modified="2026-12-01T10:00:00Z")))
    result = storage.save(normalize(make_procedure("A-1", status="unsuccessful", modified="2026-12-02T10:00:00Z")))
    assert result == "updated"
    assert storage.get("A-1")["status"] == "unsuccessful"
    assert [h["status"] for h in storage.status_history("A-1")] == ["active_tendering", "unsuccessful"]


def test_older_version_does_not_overwrite_newer():
    storage = Storage()
    storage.save(normalize(make_procedure("A-1", status="complete", modified="2026-12-02T10:00:00Z")))
    assert storage.save(normalize(make_procedure("A-1", status="active", modified="2026-12-01T10:00:00Z"))) == "unchanged"
    assert storage.get("A-1")["status"] == "complete"


def test_auction_chain_follows_previous_auction_ids():
    data = {
        "A-3": make_procedure("A-3", previous="A-2", attempts=3),
        "A-2": make_procedure("A-2", status="unsuccessful", previous="A-1", attempts=2),
        "A-1": make_procedure("A-1", status="unsuccessful", attempts=1),
    }
    chain = auction_chain("A-3", data.get)
    assert [r["auction_id"] for r in chain] == ["A-3", "A-2", "A-1"]
    assert [r["tender_attempts"] for r in chain] == [3, 2, 1]


def test_auction_chain_stops_on_loop():
    data = {
        "A-1": make_procedure("A-1", previous="A-2"),
        "A-2": make_procedure("A-2", previous="A-1"),
    }
    assert len(auction_chain("A-1", data.get)) == 2


def test_pagination_continues_from_last_date_modified(monkeypatch):
    pages = {
        "2026-12-01T00:00:00Z": [make_procedure("A-1", modified="2026-12-01T01:00:00Z"),
                                 make_procedure("A-2", modified="2026-12-01T02:00:00Z")],
        "2026-12-01T02:00:00Z": [make_procedure("A-2", modified="2026-12-01T02:00:00Z"),
                                 make_procedure("A-3", modified="2026-12-01T03:00:00Z")],
    }
    client = ProzorroSaleClient(pause=0)
    asked = []

    def fake_page(since, limit=100):
        asked.append(since)
        return pages.get(since, [])

    monkeypatch.setattr(client, "modified_since", fake_page)
    storage = Storage()
    results = [storage.save(normalize(p)) for p in client.iter_modified_since("2026-12-01T00:00:00Z", pages=3)]

    assert asked[:2] == ["2026-12-01T00:00:00Z", "2026-12-01T02:00:00Z"]
    assert results.count("unchanged") == 1  # A-2 на межі сторінок прийшов двічі
    assert storage.count() == 3


def test_export_csv_with_status_filter(tmp_path):
    storage = Storage()
    storage.save(normalize(make_procedure("A-1", status="unsuccessful")))
    storage.save(normalize(make_procedure("A-2", status="complete")))
    path = tmp_path / "lots.csv"
    assert storage.export_csv(path, status="unsuccessful") == 1
    with open(path, encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    assert rows[0]["auction_id"] == "A-1"
