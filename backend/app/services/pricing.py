from __future__ import annotations

from app.data.network import Lane


class PricingService:
    def quote(
        self,
        lane: Lane,
        *,
        weight_kg: float,
        volume_cbm: float,
        weather_multiplier: float,
        congestion_multiplier: float,
    ) -> dict:
        transport_usd = round(lane.base_cost_usd + (weight_kg * lane.variable_cost_per_kg) + (volume_cbm * 18), 2)
        handling_usd = round(lane.handling_fee_usd, 2)
        fuel_surcharge_usd = round(transport_usd * lane.fuel_surcharge_rate, 2)
        weather_penalty_usd = round(transport_usd * weather_multiplier, 2)
        congestion_penalty_usd = round(transport_usd * congestion_multiplier, 2)
        total_usd = round(
            transport_usd + handling_usd + fuel_surcharge_usd + weather_penalty_usd + congestion_penalty_usd,
            2,
        )
        return {
            "transport_usd": transport_usd,
            "handling_usd": handling_usd,
            "fuel_surcharge_usd": fuel_surcharge_usd,
            "weather_penalty_usd": weather_penalty_usd,
            "congestion_penalty_usd": congestion_penalty_usd,
            "total_usd": total_usd,
        }


pricing_service = PricingService()
