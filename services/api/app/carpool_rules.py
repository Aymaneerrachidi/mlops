"""Cost sharing for carpooling. Independent of on-demand ride pricing."""
from decimal import Decimal, ROUND_DOWN

SHARE_RULE_VERSION = "share-2026-12-v1"


def maximum_contribution(estimated_cost_mad: Decimal, passenger_seats: int) -> Decimal:
    """Driver and all offered passenger seats divide the declared cost equally.

    The driver keeps any unfilled-seat share. Round down so the published
    passenger contribution never exceeds this per-person ceiling.
    """
    return (estimated_cost_mad / Decimal(passenger_seats + 1)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
