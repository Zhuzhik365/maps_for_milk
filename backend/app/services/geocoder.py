from __future__ import annotations

import re
import unicodedata
import httpx
from app.config import settings
from app.schemas import GeocodeResult

# Offline fallback gazetteer for the demo. This is NOT a route directory,
# just a small address/place index so the app works even if public geocoders
# block Codespaces IPs or rate-limit requests.
LOCAL_PLACES = [
    # Russia - grain origins / export hubs
    {"name": "Воронеж", "display_name": "Воронеж, Воронежская область, Россия", "country_code": "RU", "lat": 51.6608, "lon": 39.2003, "aliases": ["voronezh", "воронеж"]},
    {"name": "Курск", "display_name": "Курск, Курская область, Россия", "country_code": "RU", "lat": 51.7304, "lon": 36.1926, "aliases": ["kursk", "курск"]},
    {"name": "Ростов-на-Дону", "display_name": "Ростов-на-Дону, Ростовская область, Россия", "country_code": "RU", "lat": 47.2357, "lon": 39.7015, "aliases": ["rostov", "ростов", "ростов-на-дону", "ростов на дону"]},
    {"name": "Краснодар", "display_name": "Краснодар, Краснодарский край, Россия", "country_code": "RU", "lat": 45.0355, "lon": 38.9753, "aliases": ["krasnodar", "краснодар"]},
    {"name": "Новороссийск", "display_name": "Порт Новороссийск, Краснодарский край, Россия", "country_code": "RU", "lat": 44.7239, "lon": 37.7689, "aliases": ["novorossiysk", "новороссийск", "порт новороссийск"]},
    {"name": "Азов", "display_name": "Порт Азов, Ростовская область, Россия", "country_code": "RU", "lat": 47.1124, "lon": 39.4236, "aliases": ["azov", "азов", "порт азов"]},
    {"name": "Тамань", "display_name": "Порт Тамань, Краснодарский край, Россия", "country_code": "RU", "lat": 45.2181, "lon": 36.7166, "aliases": ["taman", "тамань", "порт тамань"]},
    {"name": "Санкт-Петербург", "display_name": "Санкт-Петербург, Россия", "country_code": "RU", "lat": 59.9311, "lon": 30.3609, "aliases": ["spb", "санкт-петербург", "санкт петербург", "питер"]},
    {"name": "Владивосток", "display_name": "Владивосток, Приморский край, Россия", "country_code": "RU", "lat": 43.1155, "lon": 131.8855, "aliases": ["vladivostok", "владивосток"]},
    {"name": "Астрахань", "display_name": "Астрахань, Россия", "country_code": "RU", "lat": 46.3497, "lon": 48.0408, "aliases": ["astrakhan", "астрахань"]},
    # International import ports
    {"name": "Стамбул", "display_name": "Стамбул, Турция", "country_code": "TR", "lat": 41.0082, "lon": 28.9784, "aliases": ["istanbul", "стамбул"]},
    {"name": "Мерсин", "display_name": "Мерсин, Турция", "country_code": "TR", "lat": 36.8121, "lon": 34.6415, "aliases": ["mersin", "мерсин"]},
    {"name": "Александрия", "display_name": "Александрия, Египет", "country_code": "EG", "lat": 31.2001, "lon": 29.9187, "aliases": ["alexandria", "александрия"]},
    {"name": "Баку", "display_name": "Баку, Азербайджан", "country_code": "AZ", "lat": 40.4093, "lon": 49.8671, "aliases": ["baku", "баку"]},
    {"name": "Актау", "display_name": "Актау, Казахстан", "country_code": "KZ", "lat": 43.6532, "lon": 51.1975, "aliases": ["aktau", "актау"]},
]


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").strip().lower()
    s = s.replace("ё", "е")
    s = re.sub(r"[^a-zа-я0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _local_search(query: str, limit: int = 5) -> list[GeocodeResult]:
    q = _norm(query)
    if not q:
        return []
    matches = []
    for p in LOCAL_PLACES:
        haystack = [_norm(p["name"]), _norm(p["display_name"])] + [_norm(a) for a in p.get("aliases", [])]
        score = 0
        for h in haystack:
            if q == h:
                score = max(score, 100)
            elif q in h or h in q:
                score = max(score, 70)
            elif all(part in h for part in q.split()):
                score = max(score, 50)
        if score:
            matches.append((score, p))
    matches.sort(key=lambda x: x[0], reverse=True)
    return [
        GeocodeResult(
            name=p["name"],
            display_name=p["display_name"],
            country_code=p["country_code"],
            lat=p["lat"],
            lon=p["lon"],
            provider="Local demo gazetteer",
        )
        for _, p in matches[:limit]
    ]


async def geocode(query: str, limit: int = 5) -> list[GeocodeResult]:
    query = query.strip()
    if not query:
        return []

    # 1) Fast local demo results first. This prevents common city searches from failing
    # when public Nominatim blocks a Codespaces/shared-cloud IP.
    local = _local_search(query, limit)
    if local:
        return local

    # 2) Paid/optional: if Yandex key exists and DEMO_MODE=false, use it.
    if settings.yandex_geocoder_api_key and not settings.demo_mode:
        try:
            y = await _yandex_geocode(query, limit)
            if y:
                return y
        except Exception:
            pass

    # 3) Free geocoders. Try Nominatim, then Photon. Never crash the UI.
    for fn in (_nominatim_geocode, _photon_geocode):
        try:
            res = await fn(query, limit)
            if res:
                return res
        except Exception:
            continue

    # 4) If user typed "Voronezh Russia" etc, local search one more time after dropping country words.
    simplified = re.sub(r"\b(россия|russia|turkey|турция|египет|egypt)\b", "", query, flags=re.I).strip(" ,")
    if simplified and simplified != query:
        return _local_search(simplified, limit)
    return []


async def _nominatim_geocode(query: str, limit: int) -> list[GeocodeResult]:
    params = {
        "q": query,
        "format": "jsonv2",
        "addressdetails": 1,
        "limit": min(max(limit, 1), 10),
        "accept-language": "ru,en",
        # email is optional, but helps identify requests when set in .env
        **({"email": settings.nominatim_email} if getattr(settings, "nominatim_email", None) else {}),
    }
    headers = {"User-Agent": settings.app_user_agent}
    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds, headers=headers) as client:
        r = await client.get(settings.nominatim_url, params=params)
        r.raise_for_status()
        rows = r.json()

    out = []
    for row in rows:
        addr = row.get("address") or {}
        country = (addr.get("country_code") or "").upper()
        display = row.get("display_name") or query
        name = row.get("name") or display.split(",")[0]
        out.append(GeocodeResult(
            name=name,
            display_name=display,
            country_code=country or "RU",
            lat=float(row["lat"]),
            lon=float(row["lon"]),
            provider="OpenStreetMap Nominatim",
        ))
    return out


async def _photon_geocode(query: str, limit: int) -> list[GeocodeResult]:
    # Public no-key fallback backed by OSM data. Best-effort for demo usage.
    params = {"q": query, "limit": min(max(limit, 1), 10), "lang": "ru"}
    headers = {"User-Agent": settings.app_user_agent}
    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds, headers=headers) as client:
        r = await client.get("https://photon.komoot.io/api/", params=params)
        r.raise_for_status()
        data = r.json()

    out = []
    for feature in data.get("features", []):
        props = feature.get("properties") or {}
        coords = (feature.get("geometry") or {}).get("coordinates") or []
        if len(coords) < 2:
            continue
        lon, lat = coords[0], coords[1]
        name = props.get("name") or query
        city = props.get("city") or props.get("state") or ""
        country = props.get("country") or ""
        cc = (props.get("countrycode") or "").upper()
        display = ", ".join([x for x in [name, city, country] if x])
        out.append(GeocodeResult(
            name=name,
            display_name=display or query,
            country_code=cc or "RU",
            lat=float(lat),
            lon=float(lon),
            provider="Photon/OSM fallback",
        ))
    return out


async def _yandex_geocode(query: str, limit: int) -> list[GeocodeResult]:
    params = {
        "apikey": settings.yandex_geocoder_api_key,
        "geocode": query,
        "format": "json",
        "lang": "ru_RU",
        "results": min(max(limit, 1), 10),
    }
    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
        r = await client.get(settings.yandex_geocoder_url, params=params)
        r.raise_for_status()
        data = r.json()

    members = data.get("response", {}).get("GeoObjectCollection", {}).get("featureMember", [])
    out = []
    for item in members:
        obj = item.get("GeoObject", {})
        lon, lat = map(float, obj.get("Point", {}).get("pos", "0 0").split())
        meta = obj.get("metaDataProperty", {}).get("GeocoderMetaData", {})
        display = meta.get("text") or query
        country = "RU"
        components = meta.get("Address", {}).get("Components", [])
        for c in components:
            if c.get("kind") == "country":
                cname = c.get("name", "").lower()
                if "турц" in cname:
                    country = "TR"
                elif "егип" in cname:
                    country = "EG"
                elif "азер" in cname:
                    country = "AZ"
                elif "казах" in cname:
                    country = "KZ"
                elif "рос" in cname:
                    country = "RU"
        out.append(GeocodeResult(name=display.split(",")[0], display_name=display, country_code=country, lat=lat, lon=lon, provider="Yandex Geocoder"))
    return out
