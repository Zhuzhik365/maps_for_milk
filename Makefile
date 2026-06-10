.PHONY: up down logs rebuild backend frontend

up:
	@if [ ! -f .env ]; then cp .env.example .env; fi
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f

rebuild:
	docker compose build --no-cache

backend:
	cd backend && uvicorn app.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev
