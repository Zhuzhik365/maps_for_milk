from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    demo_mode: bool = True

    # Optional paid/commercial providers. Not required for the free Codespaces demo.
    yandex_maps_api_key: str | None = None
    yandex_geocoder_api_key: str | None = None
    ati_api_key: str | None = None
    rzd_api_key: str | None = None
    searates_api_key: str | None = None

    # Free / no-key providers used by default.
    nominatim_url: str = "https://nominatim.openstreetmap.org/search"
    osrm_route_url: str = "https://router.project-osrm.org/route/v1/driving"

    # Optional paid URLs.
    yandex_router_url: str = "https://api.routing.yandex.net/v2/route"
    yandex_geocoder_url: str = "https://geocode-maps.yandex.ru/1.x/"
    ati_average_rates_url: str = "https://api.ati.su/v1/average-prices"
    searates_routeplanner_url: str = "https://routeplanner.searates.com/routes"

    request_timeout_seconds: int = 90
    app_user_agent: str = "grain-logistics-student-mvp/1.0"
    nominatim_email: str | None = None

    class Config:
        env_file = ".env"

settings = Settings()
