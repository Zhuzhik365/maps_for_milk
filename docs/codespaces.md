# Запуск в GitHub Codespaces

## 1. Залей проект в GitHub

```bash
git init
git add .
git commit -m "Initial logistics MVP"
git branch -M main
git remote add origin https://github.com/<your-login>/<repo>.git
git push -u origin main
```

## 2. Открой Codespace

В GitHub: **Code → Codespaces → Create codespace on main**.

Проект сам создаст `.env` из `.env.example`.

## 3. Запусти через Docker Compose

```bash
docker compose up --build
```

Или короче:

```bash
make up
```

## 4. Открой приложение

Codespaces автоматически пробросит порты:

- `5173` — frontend;
- `8000` — backend.

Открывай порт `5173` в Preview.

## 5. Проверка backend

```bash
curl http://localhost:8000/api/health
```

## 6. Где вставлять токены

В корневой файл `.env`:

```bash
DEMO_MODE=false
YANDEX_MAPS_API_KEY=...
YANDEX_GEOCODER_API_KEY=...
ATI_API_KEY=...
RZD_API_KEY=...
SEARATES_API_KEY=...
```

Если токенов пока нет, оставь `DEMO_MODE=true` — проект всё равно запустится.
