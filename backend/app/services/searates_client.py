from __future__ import annotations

import httpx
from app.config import settings
from app.schemas import Leg, Location
from app.utils import dedupe_close_points, haversine_km, line, point, polyline_distance_km


def _contains(text: str, *words: str) -> bool:
    t = (text or "").lower()
    return any(w.lower() in t for w in words)


def black_sea_corridor(origin_port: Location, dest: Location) -> list[list[float]]:
    """Реалистичный fallback-морской коридор по Чёрному морю вместо прямой линии."""
    if origin_port.lat is None or origin_port.lon is None or dest.lat is None or dest.lon is None:
        return []

    port = origin_port.name.lower()
    target = dest.name.lower()
    start = [origin_port.lat, origin_port.lon]
    end = [dest.lat, dest.lon]

    if _contains(port, "азов"):
        pts = [
            start,
            [47.05, 39.25],  # выход из Азова / Дон
            [46.55, 37.60],  # Азовское море
            [45.35, 36.65],  # район Керченского пролива
            [43.85, 34.80],  # центральная часть Чёрного моря
            [41.30, 29.15],  # северный вход в Босфор
        ]
    elif _contains(port, "таман"):
        pts = [
            start,
            [45.10, 36.50],
            [43.80, 34.80],
            [41.30, 29.15],
        ]
    elif _contains(port, "новороссий"):
        pts = [
            start,
            [43.90, 36.80],
            [43.10, 34.50],
            [41.30, 29.15],
        ]
    else:
        pts = [start, [43.60, 34.20], [41.30, 29.15]]

    # Если порт назначения — Стамбул, заканчиваем в Босфоре/Стамбуле.
    if _contains(target, "стамбул", "istanbul"):
        pts.append(end)
    # Если Турция южнее, идём через Босфор/Дарданеллы в Средиземное море.
    elif dest.country_code.upper() == "TR":
        pts += [[40.15, 26.40], [37.40, 30.50], end]
    # Египет / Средиземное море.
    elif dest.country_code.upper() in {"EG", "GR", "IT", "ES"}:
        pts += [[40.15, 26.40], [36.20, 25.40], [34.00, 27.50], end]
    else:
        pts.append(end)

    return dedupe_close_points(pts)


def baltic_corridor(origin_port: Location, dest: Location) -> list[list[float]]:
    if origin_port.lat is None or origin_port.lon is None or dest.lat is None or dest.lon is None:
        return []
    pts = [
        [origin_port.lat, origin_port.lon],
        [59.90, 28.20],  # Финский залив
        [58.20, 20.80],  # Балтика
        [55.80, 12.60],  # Датские проливы
        [53.60, 5.00],   # Северное море
    ]
    if dest.country_code.upper() in {"TR", "EG", "GR", "IT", "ES"}:
        pts += [[48.80, -5.40], [36.10, -5.35], [36.20, 25.40], [dest.lat, dest.lon]]
    else:
        pts.append([dest.lat, dest.lon])
    return dedupe_close_points(pts)


def far_east_corridor(origin_port: Location, dest: Location) -> list[list[float]]:
    if origin_port.lat is None or origin_port.lon is None or dest.lat is None or dest.lon is None:
        return []
    pts = [[origin_port.lat, origin_port.lon], [41.70, 132.20], [35.20, 130.00], [30.00, 125.00], [dest.lat, dest.lon]]
    return dedupe_close_points(pts)


def sea_corridor(origin_port: Location, dest: Location) -> list[list[float]]:
    name = origin_port.name.lower()
    if _contains(name, "азов", "таман", "новороссий"):
        return black_sea_corridor(origin_port, dest)
    if _contains(name, "санкт", "петербург"):
        return baltic_corridor(origin_port, dest)
    if _contains(name, "владивосток"):
        return far_east_corridor(origin_port, dest)
    return line(origin_port, dest)


class SeaRatesClient:
    async def sea_leg(self, origin_port: Location, dest: Location, rub_per_ton_km: float) -> Leg:
        notes: list[str] = []
        provider = "SeaRates Route Planner fallback corridor"
        geometry = sea_corridor(origin_port, dest)
        a = point(origin_port)
        b = point(dest)
        dist = polyline_distance_km(geometry) if geometry else (haversine_km(a, b) * 1.06 if a and b else 1500)

        if settings.searates_api_key and not settings.demo_mode:
            payload = {
                "waypoints": [
                    {
                        "type": "SEA",
                        "name": origin_port.name,
                        "country_code": origin_port.country_code,
                        "locode": origin_port.locode,
                        "lat": origin_port.lat,
                        "lng": origin_port.lon,
                        "transport_mode_to_next": "SEA",
                    },
                    {
                        "type": "SEA",
                        "name": dest.name,
                        "country_code": dest.country_code,
                        "locode": dest.locode,
                        "lat": dest.lat,
                        "lng": dest.lon,
                    },
                ]
            }
            try:
                async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as c:
                    r = await c.post(settings.searates_routeplanner_url, params={"api_key": settings.searates_api_key}, json=payload)
                    r.raise_for_status()
                    data = r.json()
                provider = "SeaRates Route Planner API"
                notes.append(f"SeaRates response accepted: {data.get('status_code', 'OK')}. Если API вернёт polyline в вашем тарифе, сюда можно подставить точную геометрию провайдера.")
            except Exception as exc:
                notes.append(f"SeaRates API недоступен, использован морской fallback-коридор: {exc}")
        else:
            notes.append("DEMO_MODE или нет ключа SeaRates: использован реалистичный морской fallback-коридор, а не прямая линия.")

        return Leg(
            mode="SEA_INTL",
            provider=provider,
            from_name=origin_port.name,
            to_name=dest.name,
            distance_km=round(dist, 2),
            duration_days=round(max(dist / 320, 0.1), 2),
            cost_rub_per_ton=round(dist * rub_per_ton_km, 2),
            geometry=geometry,
            notes=notes,
        )
