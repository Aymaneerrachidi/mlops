"""On-demand estimates only. See COUTS.md for evidence and assumptions."""
from decimal import Decimal as D, ROUND_HALF_UP

PUMP_SOURCE = "https://fr.le360.ma/economie/carburants-afriquia-creuse-lecart-les-stations-service-concurrentes-montent-au-creneau_NLMO74VE7VD65HXCLONRPQ5POE/"
PUMP_DATE = "2026-12-01"
MEDIANS = {"diesel": D("15.74"), "essence": D("14.29")}
# Fuel, L/100 km, maintenance/km, service, demo multiplier on admin rates.
PROFILES = {
    "voiture": ("diesel", D("5.3"), D(".25"), D("1"), D("1")),
    "moto": ("essence", D("1.75"), D(".12"), D(".50"), D(".65")),
    "taxi": ("diesel", D("5.3"), D(".25"), D("0"), D("1")),
}


def money(value):
    return value.quantize(D(".01"), rounding=ROUND_HALF_UP)


def fare(category, route, params, readings):
    fuel, consumption, upkeep, service, factor = PROFILES[category]
    reading = readings.get(fuel)
    price = reading.price_mad_per_litre if reading else MEDIANS[fuel]
    metres = D(str(route["distance_m"]))
    km = metres / 1000
    litres = km * consumption / 100
    pump = money(litres * price)
    maintenance = money(km * upkeep)
    details = {
        "formula": "cost-v2", "fuel_type": fuel, "litres_per_100km": str(consumption),
        "fuel_litres": float(litres), "price_per_litre": str(price), "fuel_mad": float(pump),
        "maintenance_per_km": str(upkeep), "maintenance_mad": float(maintenance),
        "service_mad": float(service), "fuel_id": str(reading.id) if reading else None,
        "fuel_date": reading.observed_at.isoformat() if reading else PUMP_DATE,
        "fuel_kind": reading.evidence_kind if reading else "reference",
        "fuel_source": reading.source_name if reading else "Le360 · Casablanca · médiane de 5 stations",
        "fuel_url": PUMP_SOURCE if not reading else None,
        "fuel_included_in_meter": category == "taxi",
    }
    if category == "moto":
        details.update(formula="cost-v3", vehicle_reference="Peugeot Kisbee S 50 cm³ (45 km/h)")
    if category == "taxi":
        # Simulated daytime meter. No idling data, never bill the full route time as waiting.
        base = D("1.60")
        ticks = int(metres // 100)
        rate = money(params.per_km_mad / 10)
        minimum = params.base_mad
        top_up = max(D("0"), minimum - base - ticks * rate)
        details.update(formula="meter-demo-v1", tick_m=100, ticks=ticks, tick_mad=float(rate),
                       minimum_mad=float(minimum), minimum_adjustment_mad=float(top_up))
        return base, ticks * rate + top_up, D("0"), details

    base = money(params.base_mad * factor)
    travel = money(km * params.per_km_mad * factor)
    duration = money(D(str(route["duration_s"])) / 60 * params.per_minute_mad * factor)
    details.update(rate_factor=str(factor), travel_mad=float(travel),
                   km_rate=str(params.per_km_mad * factor),
                   minute_rate=str(params.per_minute_mad * factor))
    return base, travel + maintenance + pump + service, duration, details
