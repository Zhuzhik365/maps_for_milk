from __future__ import annotations
import httpx
from app.config import settings
from app.schemas import Leg, Location
from app.utils import haversine_km, line, point


class YandexClient:
    async def truck_route(self, origin: Location, dest: Location, rub_per_ton_km: float) -> Leg:
        a = point(origin)
        b = point(dest)
        if not a or not b:
            return self._fallback(origin, dest, rub_per_ton_km, 'Нет координат: fallback road')

        # Free default: OSRM demo server. This is enough for Codespaces/student prototype.
        if not settings.yandex_maps_api_key or settings.demo_mode:
            osrm_leg = await self._osrm_route(origin, dest, rub_per_ton_km)
            if osrm_leg:
                return osrm_leg
            return self._fallback(origin, dest, rub_per_ton_km, 'OSRM недоступен: fallback road')

        # Optional paid: Yandex Router Truck if user has selected a tariff/API access.
        params = {
            'apikey': settings.yandex_maps_api_key,
            'waypoints': f'{origin.lon},{origin.lat}|{dest.lon},{dest.lat}',
            'mode': 'truck',
            'results': 1,
        }
        try:
            async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
                r = await client.get(settings.yandex_router_url, params=params)
                r.raise_for_status()
                data = r.json()
            route = data.get('route') or (data.get('routes') or [{}])[0]
            total_m = 0.0
            total_s = 0.0
            geometry = []
            for leg in route.get('legs', []):
                for step in leg.get('steps', []):
                    total_m += float(step.get('length', 0))
                    total_s += float(step.get('duration', 0))
                    points = step.get('polyline', {}).get('points', [])
                    geometry.extend([[p[0], p[1]] for p in points if len(p) >= 2])
            distance = total_m / 1000 if total_m else haversine_km(a, b) * 1.22
            duration = total_s / 86400 if total_s else distance / 450
            return Leg(mode='ROAD_RU', provider='Yandex Router Truck', from_name=origin.name, to_name=dest.name, distance_km=round(distance, 2), duration_days=round(max(duration, 0.1), 2), cost_rub_per_ton=round(distance * rub_per_ton_km, 2), geometry=geometry or line(origin, dest))
        except Exception as exc:
            osrm_leg = await self._osrm_route(origin, dest, rub_per_ton_km)
            if osrm_leg:
                osrm_leg.notes.append(f'Yandex недоступен: {exc}. Использован бесплатный OSRM.')
                return osrm_leg
            return self._fallback(origin, dest, rub_per_ton_km, f'Yandex/OSRM error: {exc}')

    async def _osrm_route(self, origin: Location, dest: Location, rate: float) -> Leg | None:
        if origin.lat is None or origin.lon is None or dest.lat is None or dest.lon is None:
            return None
        coords = f'{origin.lon},{origin.lat};{dest.lon},{dest.lat}'
        url = f'{settings.osrm_route_url}/{coords}'
        params = {'overview': 'full', 'geometries': 'geojson', 'alternatives': 'false'}
        try:
            async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
                r = await client.get(url, params=params)
                r.raise_for_status()
                data = r.json()
            route = data['routes'][0]
            distance = route['distance'] / 1000
            duration = route['duration'] / 86400
            geometry = [[lat, lon] for lon, lat in route['geometry']['coordinates']]
            return Leg(mode='ROAD_RU', provider='OSRM / OpenStreetMap free road route', from_name=origin.name, to_name=dest.name, distance_km=round(distance, 2), duration_days=round(max(duration, 0.1), 2), cost_rub_per_ton=round(distance * rate, 2), geometry=geometry, notes=['Бесплатный режим: OSRM demo server. Для production лучше поднять свой OSRM или подключить платный роутер.'])
        except Exception:
            return None

    def _fallback(self, origin: Location, dest: Location, rate: float, note: str) -> Leg:
        a = point(origin)
        b = point(dest)
        distance = haversine_km(a, b) * 1.22 if a and b else 900
        return Leg(mode='ROAD_RU', provider='Fallback road model', from_name=origin.name, to_name=dest.name, distance_km=round(distance, 2), duration_days=round(max(distance / 450, 0.1), 2), cost_rub_per_ton=round(distance * rate, 2), geometry=line(origin, dest), notes=[note])
