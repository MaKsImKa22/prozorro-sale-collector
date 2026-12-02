"""Ланцюжок повторних торгів: від поточного аукціону назад через previousAuctionId."""

from .normalize import normalize


def auction_chain(auction_id, fetch, max_depth=10):
    """Повертає список нормалізованих аукціонів від найновішого до першого.

    `fetch(auction_id)` - функція, що повертає сиру процедуру або None
    (у робочому коді це ProzorroSaleClient.by_auction_id, у тестах - заглушка).
    Захист від циклів і надто довгих ланцюжків."""
    chain, seen = [], set()
    current = auction_id
    while current and current not in seen and len(chain) < max_depth:
        seen.add(current)
        procedure = fetch(current)
        if not procedure:
            break
        record = normalize(procedure)
        chain.append(record)
        current = record["previous_auction_id"]
    return chain
