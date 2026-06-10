from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from app.schemas import RouteRequest, RouteResponse, GeocodeResult
from app.services.orchestrator import calculate
from app.services.geocoder import geocode

app = FastAPI(title='Russia-inside / SeaRates-outside Logistics API', version='4.1.0')
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_credentials=True, allow_methods=['*'], allow_headers=['*'])

@app.get('/api/health')
async def health():
    return {'ok': True, 'strategy': 'free maps by default: Nominatim + OSM tiles + OSRM'}

@app.get('/api/geocode', response_model=list[GeocodeResult])
async def geocode_endpoint(q: str = Query(..., min_length=2), limit: int = 5):
    return await geocode(q, limit)

@app.post('/api/routes', response_model=RouteResponse)
async def routes(payload: RouteRequest):
    return await calculate(payload)
