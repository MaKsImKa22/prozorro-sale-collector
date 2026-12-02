"""Перетворення сирої процедури з API у плаский запис для бази чи таблиці."""

SOURCE_URL = "https://prozorro.sale/auction/{auction_id}/"
API_URL = "https://procedure.prozorro.sale/api/search/byAuctionId/{auction_id}"


def _text(value):
    """Поля на кшталт title приходять як {"uk_UA": "...", "en_US": "..."}."""
    if isinstance(value, dict):
        return (value.get("uk_UA") or value.get("en_US") or "").strip()
    return (value or "").strip()


def normalize(procedure):
    auction_id = procedure.get("auctionId")
    if not auction_id:
        raise ValueError("У процедури немає auctionId")
    value = procedure.get("value") or {}
    auction_period = procedure.get("auctionPeriod") or {}
    return {
        "auction_id": auction_id,
        "procedure_id": procedure.get("_id"),
        "status": procedure.get("status"),
        "selling_method": procedure.get("sellingMethod"),
        "title": " ".join(_text(procedure.get("title")).split()),
        "amount": value.get("amount"),
        "currency": value.get("currency"),
        "tender_attempts": procedure.get("tenderAttempts"),
        "previous_auction_id": procedure.get("previousAuctionId"),
        "auction_start": auction_period.get("startDate"),
        "date_published": procedure.get("datePublished"),
        "date_modified": procedure.get("dateModified"),
        "source_url": SOURCE_URL.format(auction_id=auction_id),
        "api_url": API_URL.format(auction_id=auction_id),
    }
