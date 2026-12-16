from decimal import Decimal as D
from types import SimpleNamespace
from datetime import datetime, timezone

from app.fares import fare

rates = SimpleNamespace(base_mad=D(8), per_km_mad=D(2), per_minute_mad=D(".5"))


def cost(category, metres=6000, seconds=600, readings=None):
    base, distance, time, extra = fare(category, {"distance_m": metres, "duration_s": seconds},
                                      rates, readings or {})
    return base + distance + time, extra


def test_vehicle_costs():
    car, c = cost("voiture")
    bike, b = cost("moto")
    assert (car, bike) == (D("32.51"), D("18.97"))
    assert c["fuel_kind"] == "reference" and c["fuel_mad"] == 5.01
    assert b["fuel_mad"] == 1.50 and b["fuel_type"] == "essence"
    assert c["fuel_litres"] == .318 and b["fuel_litres"] == .105


def test_readings_are_independent():
    fuel = SimpleNamespace(price_mad_per_litre=D(20), id=1, observed_at=datetime.now(timezone.utc),
                           source_name="test", evidence_kind="simulated")
    diesel = {"diesel": fuel}
    assert cost("moto", readings=diesel) == cost("moto")
    assert cost("voiture", readings=diesel)[1]["fuel_mad"] == 6.36
    assert cost("moto", readings={"essence": fuel})[1]["fuel_mad"] == 2.10
    assert cost("taxi", readings=diesel)[0] == cost("taxi")[0]


def test_meter_floor_and_completed_ticks():
    assert cost("taxi", 20)[0] == 8
    assert cost("taxi", 5999)[0] == D("13.40")
    assert cost("taxi", 6000, 1200)[0] == D("13.60")


def test_expenses_include_unpaid_trips_and_missing_history():
    from app.everyday import earnings_summary
    paid = SimpleNamespace(paid_at=True)
    unpaid = SimpleNamespace(paid_at=None)
    quote = SimpleNamespace(total_mad=D("18.97"), options={"fuel_mad": 1.50, "maintenance_mad": .72})
    trips = [(paid, quote), (unpaid, quote)]
    result = earnings_summary(trips)
    assert result["gross"] == 37.94 and result["paid"] == 18.97
    assert result["paid_after_costs"] == 14.53
    assert earnings_summary([(unpaid, quote)])["paid_after_costs"] == -2.22
    assert earnings_summary(trips + [(paid, SimpleNamespace(total_mad=D(8), options={}))])["paid_after_costs"] is None
