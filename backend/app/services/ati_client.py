import httpx
from app.config import settings
class AtiClient:
    async def average_road_rate(self, origin_name: str, dest_name: str, tons: float) -> float | None:
        if not settings.ati_api_key or settings.demo_mode: return None
        try:
            headers={'Authorization':f'Bearer {settings.ati_api_key}'}; payload={'from':origin_name,'to':dest_name,'weight':tons}
            async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as c:
                r=await c.post(settings.ati_average_rates_url,headers=headers,json=payload); r.raise_for_status(); data=r.json()
            return data.get('rub_per_ton_km') or data.get('rate_per_ton_km')
        except Exception: return None
