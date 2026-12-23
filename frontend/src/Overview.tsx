import { useEffect, useMemo, useRef, useState } from 'react'
import { MapContainer, TileLayer, Polygon, CircleMarker, Tooltip, ZoomControl, useMap } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'

type Choice = { id: number; name: string }
type ObjectRow = { id: number; name: string; city_id: number; city: string; category_id: number; category: string; rating: number; rating_count: number; latitude: number; longitude: number }
type Summary = { object_count: number; rating_count: number; review_count: number; average_rating: number | null }
type Region = { name: string; rings: [number, number][][] }
type SortKey = 'name' | 'city' | 'category' | 'rating' | 'rating_count'

async function getData<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(path, { credentials: 'same-origin', signal })
  if (!res.ok) throw new Error(res.status === 401 ? 'Сессия истекла. Войдите повторно.' : 'Ошибка загрузки данных — проверьте импорт CSV.')
  return res.json() as Promise<T>
}

function MultiFilter({ label, options, selected, onChange, disabled = false }: { label: string; options: Choice[]; selected: number[]; onChange: (value: number[]) => void; disabled?: boolean }) {
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState('')
  const root = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const outside = (e: MouseEvent) => { if (!root.current?.contains(e.target as Node)) setOpen(false) }
    const escape = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', outside); document.addEventListener('keydown', escape)
    return () => { document.removeEventListener('mousedown', outside); document.removeEventListener('keydown', escape) }
  }, [])
  const filtered = options.filter(o => o.name.toLocaleLowerCase('ru').includes(search.toLocaleLowerCase('ru')))
  const names = options.filter(o => selected.includes(o.id)).map(o => o.name)
  return <div className="field-filter" ref={root}>
    <label>{label}</label>
    <button className="multi-trigger" type="button" disabled={disabled} aria-label={label} aria-expanded={open} onClick={() => setOpen(v => !v)}>
      <span className={selected.length ? '' : 'muted'}>{selected.length === 0 ? 'Все' : selected.length === 1 ? names[0] : `Выбрано: ${selected.length}`}</span><span aria-hidden="true">⌄</span>
    </button>
    {open && <div className="multi-menu">
      <input type="search" value={search} onChange={e => setSearch(e.target.value)} aria-label={`Поиск: ${label}`} placeholder="Поиск" autoFocus />
      <div className="multi-actions"><button type="button" onClick={() => onChange(options.map(o => o.id))}>Выбрать все</button><button type="button" onClick={() => onChange([])}>Сбросить</button></div>
      <div className="multi-options">{filtered.map(o => <label key={o.id} className="option"><input type="checkbox" checked={selected.includes(o.id)} onChange={() => onChange(selected.includes(o.id) ? selected.filter(id => id !== o.id) : [...selected, o.id])} />{o.name}</label>)}{filtered.length === 0 && <p className="no-options">Не найдено</p>}</div>
    </div>}
  </div>
}

function FitRegion({ rings }: { rings: [number, number][][] }) {
  const map = useMap()
  useEffect(() => {
    if (!rings.length) return
    const bounds = rings.flat().filter(p => p.length === 2)
    if (bounds.length) map.fitBounds(bounds, { padding: [20, 20], maxZoom: 8 })
  }, [map, rings])
  return null
}

function MapResize() {
  const map = useMap()
  useEffect(() => {
    const host = map.getContainer()
    const observer = new ResizeObserver(() => map.invalidateSize({ pan: false }))
    observer.observe(host)
    map.invalidateSize({ pan: false })
    return () => observer.disconnect()
  }, [map])
  return null
}

function markerRadius(count: number) {
  // Square root scale ensures high-volume objects remain visually distinguishable.
  return Math.min(24, Math.max(4, 3 + Math.sqrt(Math.max(0, count)) / 9))
}

function ObjectMap({ region, objects }: { region: Region | null; objects: ObjectRow[] }) {
  return <section className="map-panel" aria-label="Карта туристических объектов">
    <div className="panel-heading"><h2>География интереса</h2><span>Точек: {objects.length}</span></div>
    <div className="map-canvas">
      <MapContainer center={[57.0, 60.5]} zoom={7} minZoom={5} zoomControl={false} scrollWheelZoom={true} className="leaflet-map">
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <ZoomControl position="topright" />
        <MapResize />
        {region && <><Polygon positions={region.rings} pathOptions={{ color: '#BE3205', weight: 2, opacity: .9, fillColor: '#BE3205', fillOpacity: .035 }} /><FitRegion rings={region.rings} /></>}
        {objects.map(o => <CircleMarker key={o.id} center={[o.latitude, o.longitude]} radius={markerRadius(o.rating_count)} pathOptions={{ color: '#fff', weight: 1, opacity: .85, fillColor: '#BE3205', fillOpacity: .75 }}>
          <Tooltip sticky direction="top" opacity={1} className="tour-tooltip"><div><strong>Название:</strong> {o.name}</div><div><strong>Категория:</strong> {o.category}</div><div><strong>Оценка:</strong> {o.rating.toLocaleString('ru-RU', { maximumFractionDigits: 2 })}</div><div><strong>Количество оценок:</strong> {o.rating_count.toLocaleString('ru-RU')}</div></Tooltip>
        </CircleMarker>)}
      </MapContainer>
      <div className="map-legend"><strong>Количество оценок</strong>{[3000, 1000, 300, 100, 25].map((n, i) => <div key={n}><i style={{ width: `${19 - i * 3}px`, height: `${19 - i * 3}px`, background: '#BE3205', opacity: .9 - i * .12 }} />{i === 0 ? '≥ 3 000' : i === 1 ? '1 000–2 999' : i === 2 ? '300–999' : i === 3 ? '100–299' : '< 100'}</div>)}</div>
    </div>
  </section>
}

const fmt = (n: number) => n.toLocaleString('ru-RU')
export function Overview() {
  const [cities, setCities] = useState<Choice[]>([])
  const [platforms, setPlatforms] = useState<Choice[]>([])
  const [allObjects, setAllObjects] = useState<ObjectRow[]>([])
  const [region, setRegion] = useState<Region | null>(null)
  const [cityIds, setCityIds] = useState<number[]>([])
  const [objectIds, setObjectIds] = useState<number[]>([])
  const [platformIds, setPlatformIds] = useState<number[]>([])
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [summary, setSummary] = useState<Summary | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [sortKey, setSortKey] = useState<SortKey>('name')
  const [sortDir, setSortDir] = useState<'asc'|'desc'>('asc')

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([getData<Choice[]>('/api/cities', controller.signal), getData<Choice[]>('/api/platforms', controller.signal), getData<ObjectRow[]>('/api/objects', controller.signal), getData<Region>('/api/region-boundary', controller.signal)])
      .then(([c,p,o,r]) => {setCities(c);setPlatforms(p);setAllObjects(o);setRegion(r)})
      .catch(e => { if (!controller.signal.aborted) setError(e.message) })
      .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const params = new URLSearchParams()
    cityIds.forEach(i => params.append('city_id', String(i)))
    objectIds.forEach(i => params.append('object_id', String(i)))
    platformIds.forEach(i => params.append('platform_id', String(i)))
    if (dateFrom) params.set('date_from', dateFrom)
    if (dateTo) params.set('date_to', dateTo)
    if (dateFrom && dateTo && dateFrom > dateTo) {setSummary(null);setError('Начало периода не может быть позже окончания');return}
    getData<Summary>(`/api/overview/summary?${params}`, controller.signal).then(setSummary).catch(e => { if (!controller.signal.aborted) setError(e.message) })
    return () => controller.abort()
  }, [cityIds, objectIds, platformIds, dateFrom, dateTo])

  const availableObjects = useMemo(() => allObjects.filter(o => !cityIds.length || cityIds.includes(o.city_id)).map(o => ({ id: o.id, name: o.name })), [allObjects, cityIds])
  const filteredObjects = useMemo(() => allObjects.filter(o => (!cityIds.length || cityIds.includes(o.city_id)) && (!objectIds.length || objectIds.includes(o.id))), [allObjects, cityIds, objectIds])
  const sorted = useMemo(() => [...filteredObjects].sort((a,b) => {
    const av = a[sortKey], bv = b[sortKey]
    const n = typeof av === 'number' && typeof bv === 'number' ? av - bv : String(av).localeCompare(String(bv), 'ru')
    return (sortDir === 'asc' ? 1 : -1) * (n || a.id-b.id)
  }), [filteredObjects, sortKey, sortDir])
  function sort(k: SortKey) { if (sortKey === k) setSortDir(d => d === 'asc' ? 'desc' : 'asc'); else {setSortKey(k);setSortDir('asc')} }
  function changeCities(ids: number[]) {setCityIds(ids);setObjectIds([])}
  const cards = [
    { label: 'Количество объектов', value: summary ? fmt(summary.object_count) : '—' },
    { label: 'Количество оценок', value: summary ? fmt(summary.rating_count) : '—' },
    { label: 'Количество отзывов', value: summary ? fmt(summary.review_count) : '—' },
    { label: 'Средняя оценка', value: summary?.average_rating == null ? '—' : summary.average_rating.toLocaleString('ru-RU', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) },
  ]
  const columns: { key: SortKey; label: string; numeric?: boolean }[] = [
    {key:'name',label:'Название'}, {key:'city',label:'Населённый пункт'}, {key:'category',label:'Категория объекта'}, {key:'rating',label:'Средняя оценка',numeric:true}, {key:'rating_count',label:'Количество оценок',numeric:true}
  ]
  return <section className="tabcontent overview-content">
    <div className="overview-filters">
      <MultiFilter label="Населённый пункт" options={cities} selected={cityIds} onChange={changeCities} />
      <MultiFilter label="Объект" options={availableObjects} selected={objectIds} onChange={setObjectIds} />
      <div className="field-filter period-filter"><label>Период отзывов</label><div className="date-range"><input aria-label="Период с" type="date" value={dateFrom} onChange={e=>setDateFrom(e.target.value)} /><span>—</span><input aria-label="Период по" type="date" value={dateTo} onChange={e=>setDateTo(e.target.value)} /></div></div>
      <MultiFilter label="Платформа отзывов" options={platforms} selected={platformIds} onChange={setPlatformIds} />
    </div>
    {error && <p role="alert" className="error">{error}</p>}
    <div className="kpi-grid">{cards.map(c => <div key={c.label} className="kpi-card"><div><div className="kpi-label">{c.label}</div><div className="kpi-value">{c.value}</div></div></div>)}</div>
    <div className="overview-middle"><div className="overview-middle-spacer" aria-hidden="true" />{loading ? <div className="placeholder">Загрузка карты…</div> : <ObjectMap region={region} objects={filteredObjects} />}</div>
    <section className="table-panel"><div className="table-heading"><h2>Туристические объекты</h2><span>В таблице: {filteredObjects.length}</span></div>
      <div className="table-scroll"><table className="objects-table"><thead><tr>{columns.map(c => <th key={c.key} className={c.numeric ? 'number' : ''}><button onClick={()=>sort(c.key)} type="button">{c.label} {sortKey===c.key ? sortDir==='asc'?'↑':'↓':'↕'}</button></th>)}</tr></thead><tbody>{sorted.map(o=><tr key={o.id}><td>{o.name}</td><td>{o.city}</td><td>{o.category}</td><td className="number">{o.rating.toLocaleString('ru-RU',{minimumFractionDigits:1,maximumFractionDigits:2})}</td><td className="number">{fmt(o.rating_count)}</td></tr>)}</tbody></table>{!sorted.length && <div className="table-status">Нет объектов по выбранным фильтрам</div>}</div>
    </section>
  </section>
}
