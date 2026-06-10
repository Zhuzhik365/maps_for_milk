import json
from pathlib import Path
from app.schemas import Candidate, Leg, Location, RouteRequest, RouteResponse
from app.services.yandex_client import YandexClient
from app.services.ati_client import AtiClient
from app.services.rzd_client import RzdClient
from app.services.searates_client import SeaRatesClient
from app.utils import days_until, haversine_km, point

def load_hubs():
    rows=json.loads((Path(__file__).resolve().parents[1]/'data/russian_export_hubs.json').read_text(encoding='utf-8'))
    return [Location(**r) for r in rows]
def nearest_hubs(origin, limit=3):
    hubs=load_hubs(); p=point(origin)
    return hubs[:limit] if not p else sorted(hubs,key=lambda h:haversine_km(p,(h.lat,h.lon)))[:limit]
def summarize(cid,title,rec,legs,req):
    s=req.settings; reloads=max(0,len(legs)-1); allowed=days_until(s.delivery_date)
    dist=sum(l.distance_km for l in legs); dur=sum(l.duration_days for l in legs)+reloads*.5
    cost=sum(l.cost_rub_per_ton for l in legs)+reloads*s.terminal_reload_rub_per_ton
    notes=[]
    for l in legs: notes += l.notes
    return Candidate(id=cid,recommendation=rec,title=title,legs=legs,total_distance_km=round(dist,2),total_duration_days=round(dur,2),cost_rub_per_ton=round(cost,2),total_cost_rub=round(cost*s.cargo_tons,2),feasible_by_deadline=dur<=allowed+s.max_delay_days,feasible_by_price=s.max_price_per_ton is None or cost<=s.max_price_per_ton,deadline_delta_days=round(dur-allowed,2),notes=notes)
def rank(cands, priority):
    if priority=='cheap': return sorted(cands,key=lambda c:c.cost_rub_per_ton)
    if priority=='fast': return sorted(cands,key=lambda c:c.total_duration_days)
    mnC,mxC=min(c.cost_rub_per_ton for c in cands),max(c.cost_rub_per_ton for c in cands); mnT,mxT=min(c.total_duration_days for c in cands),max(c.total_duration_days for c in cands)
    def score(c):
        cn=0 if mnC==mxC else (c.cost_rub_per_ton-mnC)/(mxC-mnC); tn=0 if mnT==mxT else (c.total_duration_days-mnT)/(mxT-mnT)
        return .52*cn+.48*tn+(0 if c.feasible_by_deadline else .25)+(0 if c.feasible_by_price else .25)
    return sorted(cands,key=score)
async def calculate(req):
    yandex=YandexClient(); ati=AtiClient(); rzd=RzdClient(); searates=SeaRatesClient(); s=req.settings; origin=req.origin; dest=req.destination
    if origin.country_code=='RU' and dest.country_code=='RU':
        rr=await ati.average_road_rate(origin.name,dest.name,s.cargo_tons) or s.road_rub_per_ton_km
        road=await yandex.truck_route(origin,dest,rr); rail=await rzd.rail_tariff(origin,dest,s.rail_rub_per_ton_km)
        cands=[summarize('ru-road','Авто внутри РФ','Минимальный срок',[road],req),summarize('ru-rail','ЖД внутри РФ','Минимальная цена',[rail],req),summarize('ru-balanced','Сбалансированный РФ','Сбалансированный',[rail],req)]
    else:
        cands=[]
        for hub in nearest_hubs(origin,3):
            rr=await ati.average_road_rate(origin.name,hub.name,s.cargo_tons) or s.road_rub_per_ton_km
            road=await yandex.truck_route(origin,hub,rr); rail=await rzd.rail_tariff(origin,hub,s.rail_rub_per_ton_km); sea=await searates.sea_leg(hub,dest,s.sea_rub_per_ton_km)
            cands.append(summarize(f'road-sea-{hub.locode}',f'Авто РФ → {hub.name} → SeaRates','Минимальный срок',[road,sea],req))
            cands.append(summarize(f'rail-sea-{hub.locode}',f'ЖД РФ → {hub.name} → SeaRates','Минимальная цена',[rail,sea],req))
    ranked=rank(cands,s.priority)[:3]; labels=['Минимальная цена','Минимальный срок','Сбалансированный']
    ranked=[c.model_copy(update={'recommendation':labels[i]}) for i,c in enumerate(ranked)]
    return RouteResponse(allowed_days=days_until(s.delivery_date),provider_strategy='RU legs: Yandex/ATI/RZD-FAS; international legs: SeaRates',origin=origin,destination=dest,candidates=ranked,warnings=[])
