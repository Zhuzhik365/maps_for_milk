from datetime import date
from typing import Literal
from pydantic import BaseModel

Mode = Literal['ROAD_RU','RAIL_RU','SEA_INTL']
Priority = Literal['cheap','fast','balanced']

class Location(BaseModel):
    name: str
    country_code: str = 'RU'
    lat: float | None = None
    lon: float | None = None
    locode: str | None = None

class SettingsIn(BaseModel):
    delivery_date: date
    cargo_tons: float = 500
    priority: Priority = 'balanced'
    max_delay_days: float = 0
    max_price_per_ton: float | None = None
    road_rub_per_ton_km: float = 5.5
    rail_rub_per_ton_km: float = 2.2
    sea_rub_per_ton_km: float = 1.35
    terminal_reload_rub_per_ton: float = 260

class RouteRequest(BaseModel):
    origin: Location
    destination: Location
    settings: SettingsIn

class Leg(BaseModel):
    mode: Mode
    provider: str
    from_name: str
    to_name: str
    distance_km: float
    duration_days: float
    cost_rub_per_ton: float
    geometry: list[list[float]] = []
    notes: list[str] = []

class Candidate(BaseModel):
    id: str
    recommendation: str
    title: str
    legs: list[Leg]
    total_distance_km: float
    total_duration_days: float
    cost_rub_per_ton: float
    total_cost_rub: float
    feasible_by_deadline: bool
    feasible_by_price: bool
    deadline_delta_days: float
    notes: list[str] = []

class RouteResponse(BaseModel):
    allowed_days: int
    provider_strategy: str
    origin: Location
    destination: Location
    candidates: list[Candidate]
    warnings: list[str] = []

class GeocodeResult(BaseModel):
    name: str
    display_name: str
    country_code: str
    lat: float
    lon: float
    provider: str
