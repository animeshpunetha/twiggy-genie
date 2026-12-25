"""Order simulator: the status depends only on how long ago the order was placed.

No background job is needed, so tracking stays correct after a server restart.
"""

from datetime import datetime
from enum import StrEnum

SECONDS_PER_STAGE = 30  # demo speed


class OrderStatus(StrEnum):
    PLACED = "PLACED"
    ACCEPTED = "ACCEPTED"
    PREPARING = "PREPARING"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


LIFECYCLE = (
    OrderStatus.PLACED,
    OrderStatus.ACCEPTED,
    OrderStatus.PREPARING,
    OrderStatus.OUT_FOR_DELIVERY,
    OrderStatus.DELIVERED,
)
CANCELLABLE = frozenset({OrderStatus.PLACED, OrderStatus.ACCEPTED})


def status_at(placed_at: datetime, cancelled_at: datetime | None, now: datetime) -> OrderStatus:
    if cancelled_at is not None:
        return OrderStatus.CANCELLED
    stage = int((now - placed_at).total_seconds() // SECONDS_PER_STAGE)
    return LIFECYCLE[max(0, min(stage, len(LIFECYCLE) - 1))]
