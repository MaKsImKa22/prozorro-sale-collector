"""Клієнт відкритого API Prozorro.Продажі (procedure.prozorro.sale).

Використовуємо лише стандартну бібліотеку (urllib), щоб проєкт не мав залежностей.
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://procedure.prozorro.sale/api"
USER_AGENT = "prozorro-sale-collector (learning demo)"


class ApiError(Exception):
    """Помилка запиту до API."""


class ProzorroSaleClient:
    def __init__(self, base_url=BASE_URL, timeout=30, retries=3, pause=1.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self.pause = pause  # пауза між запитами, щоб не навантажувати сервер

    def _get(self, path):
        url = f"{self.base_url}/{path.lstrip('/')}"
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        last_error = None
        for attempt in range(1, self.retries + 1):
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    if response.status == 204:
                        return None
                    return json.loads(response.read().decode("utf-8"))
            except (urllib.error.URLError, TimeoutError) as error:
                last_error = error
                time.sleep(self.pause * attempt)
        raise ApiError(f"Не вдалося отримати {url}: {last_error}")

    def modified_since(self, since, limit=100):
        """Одна сторінка процедур, змінених після дати `since` (ISO 8601), від старих до нових."""
        since = urllib.parse.quote(since, safe=":-.")
        data = self._get(f"search/byDateModified/{since}?limit={int(limit)}")
        return data or []

    def iter_modified_since(self, since, pages=1, limit=100):
        """Посторінково віддає процедури. Наступна сторінка починається з dateModified
        останнього запису попередньої. Записи на межі сторінок можуть повторитись -
        дублікати прибирає сховище (ключ - auctionId)."""
        for _ in range(pages):
            batch = self.modified_since(since, limit=limit)
            if not batch:
                return
            yield from batch
            last = batch[-1].get("dateModified")
            if not last or last == since:
                return
            since = last
            time.sleep(self.pause)

    def by_auction_id(self, auction_id):
        """Повна процедура за номером аукціону (наприклад, LRE001-UA-20261013-51544)."""
        auction_id = urllib.parse.quote(auction_id, safe="-")
        return self._get(f"search/byAuctionId/{auction_id}")
