import React, { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Clock, LocateFixed, MapPin, Route, Search, Ship, Train, Truck, Wallet } from "lucide-react";
import { MapContainer, Marker, Polyline, Popup, TileLayer, useMap } from "react-leaflet";
import L from "leaflet";

delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
  iconUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
  shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
});

const demoOrigin = { name: "Воронеж", country_code: "RU", lat: 51.6608, lon: 39.2003 };
const demoDest = { name: "Стамбул", country_code: "TR", lat: 41.0082, lon: 28.9784 };

const modeMeta = {
  ROAD_RU: { label: "Авто РФ", Icon: Truck, color: "#f97316", badge: "bg-orange-100 text-orange-700" },
  RAIL_RU: { label: "ЖД РФ", Icon: Train, color: "#8b5cf6", badge: "bg-violet-100 text-violet-700" },
  SEA_INTL: { label: "SeaRates", Icon: Ship, color: "#0284c7", badge: "bg-sky-100 text-sky-700" },
};

function addDays(n) {
  const d = new Date();
  d.setDate(d.getDate() + n);
  return d.toISOString().slice(0, 10);
}
function money(v) { return new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 }).format(v || 0) + " ₽"; }
function days(v) { return `${Number(v || 0).toFixed(1)} дн.`; }

async function searchAddress(q) {
  const r = await fetch(`/api/geocode?q=${encodeURIComponent(q)}&limit=5`);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

function AddressPicker({ title, value, setValue }) {
  const [query, setQuery] = useState(value.name || "");
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");

  async function onSearch() {
    setLoading(true); setErr("");
    try {
      const res = await searchAddress(query);
      setItems(res);
      if (res.length === 0) {
        setErr("Не нашёл адрес. Попробуй: Воронеж, Россия / Стамбул, Турция. Для демо Воронеж и Стамбул теперь есть в локальном fallback.");
      }
      if (res.length === 1) apply(res[0]);
    } catch (e) {
      setErr(`Ошибка поиска адреса: ${String(e.message || e).slice(0, 180)}`);
    } finally { setLoading(false); }
  }
  function apply(item) {
    setValue({ name: item.name, country_code: item.country_code || "RU", lat: item.lat, lon: item.lon });
    setQuery(item.display_name);
    setItems([]);
  }
  return (
    <section className="rounded-3xl bg-white p-5 shadow-sm">
      <h2 className="mb-4 text-xl font-black">{title}</h2>
      <div className="flex gap-2">
        <input className="min-w-0 flex-1 rounded-2xl border px-4 py-3" value={query} onChange={e => setQuery(e.target.value)} onKeyDown={e => { if (e.key === "Enter") onSearch(); }} placeholder="Введи адрес: Воронеж, Россия" />
        <button onClick={onSearch} disabled={loading} className="rounded-2xl bg-slate-950 px-4 py-3 font-bold text-white disabled:opacity-50"><Search className="h-5 w-5" /></button>
      </div>
      {err && <p className="mt-2 text-sm text-rose-600">{err}</p>}
      {items.length > 0 && (
        <div className="mt-3 max-h-64 overflow-auto rounded-2xl border bg-white">
          {items.map((item, idx) => (
            <button key={idx} onClick={() => apply(item)} className="block w-full border-b px-3 py-3 text-left text-sm hover:bg-slate-50">
              <b>{item.name}</b>
              <p className="text-xs text-slate-500">{item.display_name}</p>
              <p className="text-xs text-slate-400">{item.country_code} · {item.lat.toFixed(5)}, {item.lon.toFixed(5)} · {item.provider}</p>
            </button>
          ))}
        </div>
      )}
      <div className="mt-3 grid grid-cols-3 gap-2 text-sm">
        <div className="rounded-2xl bg-slate-50 p-3"><p className="text-xs text-slate-500">Страна</p><b>{value.country_code}</b></div>
        <div className="rounded-2xl bg-slate-50 p-3"><p className="text-xs text-slate-500">Широта</p><b>{value.lat?.toFixed?.(4) ?? "—"}</b></div>
        <div className="rounded-2xl bg-slate-50 p-3"><p className="text-xs text-slate-500">Долгота</p><b>{value.lon?.toFixed?.(4) ?? "—"}</b></div>
      </div>
    </section>
  );
}

function mapBounds(result, activeIndex = 0) {
  const pts = [];
  const active = result?.candidates?.[activeIndex] || result?.candidates?.[0];
  if (result?.origin?.lat && result?.origin?.lon) pts.push([result.origin.lat, result.origin.lon]);
  if (result?.destination?.lat && result?.destination?.lon) pts.push([result.destination.lat, result.destination.lon]);
  active?.legs?.forEach(l => l.geometry?.forEach(p => pts.push(p)));
  return pts.length ? pts : [[40, 20], [60, 50]];
}


function MapAutoFix({ bounds, activeIndex }) {
  const map = useMap();
  useEffect(() => {
    const run = () => {
      map.invalidateSize({ animate: false });
      if (bounds?.length) {
        map.fitBounds(bounds, { padding: [30, 30], animate: false });
      }
    };
    run();
    const timers = [100, 350, 800].map((ms) => setTimeout(run, ms));
    const container = map.getContainer();
    const observer = new ResizeObserver(run);
    observer.observe(container);
    window.addEventListener("resize", run);
    return () => {
      timers.forEach(clearTimeout);
      observer.disconnect();
      window.removeEventListener("resize", run);
    };
  }, [map, bounds, activeIndex]);
  return null;
}

function MapPanel({ result, activeIndex }) {
  const active = result?.candidates?.[activeIndex] || result?.candidates?.[0];
  const bounds = useMemo(() => mapBounds(result, activeIndex), [result, activeIndex]);
  return (
    <section className="h-[440px] min-h-[440px] overflow-hidden rounded-3xl bg-white p-3 shadow-sm">
      <div className="h-full min-h-[416px] w-full overflow-hidden rounded-2xl">
      <MapContainer key={`map-${result?.origin?.lat || 0}-${result?.destination?.lat || 0}-${activeIndex}`} bounds={bounds} className="h-full min-h-[416px] w-full" scrollWheelZoom>
        <MapAutoFix bounds={bounds} activeIndex={activeIndex} />
        <TileLayer attribution='&copy; OpenStreetMap contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        {result?.origin?.lat && <Marker position={[result.origin.lat, result.origin.lon]}><Popup>Откуда: {result.origin.name}</Popup></Marker>}
        {result?.destination?.lat && <Marker position={[result.destination.lat, result.destination.lon]}><Popup>Куда: {result.destination.name}</Popup></Marker>}
        {active?.legs?.map((leg, i) => {
          const meta = modeMeta[leg.mode] || modeMeta.ROAD_RU;
          return leg.geometry?.length ? <Polyline key={i} positions={leg.geometry} pathOptions={{ color: meta.color, weight: 5, dashArray: leg.mode === "RAIL_RU" ? "7 7" : leg.mode === "SEA_INTL" ? "11 7" : undefined }} /> : null;
        })}
      </MapContainer>
      </div>
    </section>
  );
}

function RouteCard({ candidate, active, onClick }) {
  return (
    <button onClick={onClick} className={`w-full rounded-3xl border bg-white p-5 text-left shadow-sm transition hover:shadow-lg ${active ? "border-sky-500 bg-sky-50" : "border-slate-200"}`}>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div><span className="rounded-full bg-slate-950 px-3 py-1 text-xs font-bold text-white">{candidate.recommendation}</span><h3 className="mt-2 text-xl font-black">{candidate.title}</h3></div>
        <div className="text-right"><p className="text-xl font-black">{money(candidate.total_cost_rub)}</p><p className="text-sm text-slate-500">{money(candidate.cost_rub_per_ton)} / т</p></div>
      </div>
      <div className="mb-4 grid grid-cols-3 gap-2 text-sm">
        <div className="rounded-2xl bg-slate-50 p-3"><Clock className="mb-1 h-4 w-4" /><b>{days(candidate.total_duration_days)}</b></div>
        <div className="rounded-2xl bg-slate-50 p-3"><Route className="mb-1 h-4 w-4" /><b>{Math.round(candidate.total_distance_km)} км</b></div>
        <div className="rounded-2xl bg-slate-50 p-3"><Wallet className="mb-1 h-4 w-4" /><b>{candidate.feasible_by_price ? "OK" : "дорого"}</b></div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] text-left text-sm"><thead className="text-xs uppercase text-slate-500"><tr className="border-b"><th className="py-3">Тип</th><th>Провайдер</th><th>Откуда</th><th>Куда</th><th>Длина</th><th>Срок</th><th>Цена</th></tr></thead><tbody>{candidate.legs.map((leg,i)=>{const meta=modeMeta[leg.mode]||modeMeta.ROAD_RU;const Icon=meta.Icon;return <tr key={i} className="border-b border-slate-100"><td className="py-3"><span className={`inline-flex items-center gap-1 rounded-full px-2 py-1 font-bold ${meta.badge}`}><Icon className="h-4 w-4" />{meta.label}</span></td><td>{leg.provider}</td><td>{leg.from_name}</td><td>{leg.to_name}</td><td>{Math.round(leg.distance_km)} км</td><td>{days(leg.duration_days)}</td><td>{money(leg.cost_rub_per_ton)} / т</td></tr>})}</tbody></table>
      </div>
      {candidate.notes?.length>0 && <div className="mt-4 rounded-2xl bg-amber-50 p-3 text-sm text-amber-900">{candidate.notes.map((n,i)=><p key={i}>• {n}</p>)}</div>}
    </button>
  );
}

export default function App() {
  const [origin, setOrigin] = useState(demoOrigin);
  const [destination, setDestination] = useState(demoDest);
  const [deliveryDate, setDeliveryDate] = useState(addDays(14));
  const [priority, setPriority] = useState("balanced");
  const [result, setResult] = useState(null);
  const [activeIndex, setActiveIndex] = useState(0);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function calculate() {
    setLoading(true); setError("");
    try {
      const payload = { origin, destination, settings: { delivery_date: deliveryDate, cargo_tons: 500, priority } };
      const r = await fetch("/api/routes", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      if (!r.ok) throw new Error(await r.text());
      const data = await r.json();
      setResult(data); setActiveIndex(0);
    } catch (e) { setError(String(e.message || e)); }
    finally { setLoading(false); }
  }

  return (
    <div className="min-h-screen bg-slate-100 p-4 text-slate-900 md:p-8">
      <div className="mx-auto max-w-7xl">
        <header className="mb-6 rounded-[2rem] bg-slate-950 p-6 text-white shadow-xl md:p-8">
          <div className="mb-4 inline-flex rounded-full bg-white/10 px-4 py-2 text-sm">Free maps by default: OSM + Nominatim + OSRM</div>
          <h1 className="text-3xl font-black md:text-5xl">Гибридная логистика зерна</h1>
          <p className="mt-3 max-w-3xl text-slate-300">Вводишь адрес обычным текстом. Карта и геокодинг работают бесплатно без Яндекса; Яндекс можно подключить позже как платный/опциональный слой.</p>
        </header>
        <div className="grid gap-5 lg:grid-cols-[430px_1fr]">
          <aside className="space-y-5">
            <AddressPicker title="Откуда" value={origin} setValue={setOrigin} />
            <AddressPicker title="Куда" value={destination} setValue={setDestination} />
            <section className="rounded-3xl bg-white p-5 shadow-sm"><h2 className="mb-4 text-xl font-black">Настройки</h2><label className="mb-2 block text-sm font-bold">Дата доставки</label><input type="date" value={deliveryDate} onChange={e=>setDeliveryDate(e.target.value)} className="mb-4 w-full rounded-2xl border px-4 py-3"/><div className="space-y-2">{[["cheap","Минимальная цена"],["fast","Минимальный срок"],["balanced","Сбалансированный"]].map(([id,label])=><label key={id} className="flex items-center gap-3 rounded-2xl border p-3 text-sm font-bold"><input type="radio" checked={priority===id} onChange={()=>setPriority(id)} />{label}</label>)}</div><button onClick={calculate} disabled={loading} className="mt-4 w-full rounded-2xl bg-sky-600 px-4 py-3 font-black text-white disabled:opacity-50">{loading ? "Считаю..." : "Рассчитать"}</button>{error && <div className="mt-4 rounded-2xl bg-rose-50 p-3 text-sm text-rose-700">{error}</div>}</section>
          </aside>
          <main className="space-y-5">
            <MapPanel result={result} activeIndex={activeIndex} />
            {!result ? <section className="rounded-3xl border border-dashed border-slate-300 bg-white p-10 text-center text-slate-500"><LocateFixed className="mx-auto mb-3 h-8 w-8" />Введи адреса, выбери найденные варианты и нажми «Рассчитать».</section> : <><section className="rounded-3xl bg-white p-5 shadow-sm"><h2 className="text-xl font-black">Стратегия</h2><p className="mt-2 text-slate-600">{result.provider_strategy}</p><p className="mt-1 text-sm text-slate-500">Допустимое время: {result.allowed_days} дн.</p></section>{result.candidates.map((c,i)=><RouteCard key={c.id} candidate={c} active={i===activeIndex} onClick={()=>setActiveIndex(i)} />)}</>}
          </main>
        </div>
      </div>
    </div>
  );
}
