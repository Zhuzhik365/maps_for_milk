# Бесплатные карты и адресный поиск

## Что используется без ключей

- `GET /api/geocode?q=...` → OpenStreetMap Nominatim.
- Frontend карта → Leaflet + OpenStreetMap tiles.
- Авто-маршрут → OSRM public demo server.

## Почему это бесплатно

Это публичные сервисы сообщества OpenStreetMap. Они не требуют API-key для маленького учебного проекта.

## Почему это не production

У Nominatim есть ограничение примерно 1 запрос/сек и требование нормального User-Agent. У OSM tiles нет SLA и тяжёлые приложения могут быть заблокированы. OSRM public demo тоже не стоит использовать как промышленный сервис.

Для production:

```text
свой Nominatim / Pelias
свой OSRM / Valhalla / GraphHopper
свой tile server или коммерческий tile provider
```
