import { useEffect, useMemo, useRef, useState } from 'react'
import { ObjectMap, type ObjectRow, type Region } from './ObjectMap'

type Choice = { id: number; name: string }
type Summary = { object_count: number; rating_count: number; review_count: number; average_rating: number | null }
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

const CATEGORY_COLORS: Record<string, string> = {
  'Природные объекты': '#168A5B',
  'Культурные объекты': '#E65345',
  'Архитектурные объекты': '#2878D0',
  'Развлекательные объекты': '#F3A51C',
  'Религиозные объекты': '#8456C7',
  'Научные объекты': '#16A6B6',
}
const FALLBACK_COLORS = Object.values(CATEGORY_COLORS)

function CategoryChart({objects}:{objects:ObjectRow[]}) {
  const counts = useMemo(() => {
    const byCategory = new Map<string,number>()
    objects.forEach(o => byCategory.set(o.category,(byCategory.get(o.category)||0)+1))
    return [...byCategory].sort((a,b)=>b[1]-a[1])
  },[objects])
  const total = objects.length
  const slices = useMemo(() => {
    let angle = -Math.PI / 2
    return counts.map(([name,count],i) => {
      const a0 = angle
      const a1 = angle + count / total * Math.PI * 2
      angle = a1
      return {name,count,color:CATEGORY_COLORS[name] || FALLBACK_COLORS[i%FALLBACK_COLORS.length],a0,a1,mid:(a0+a1)/2,percent:count/total*100}
    })
  },[counts,total])
  // Place percentage labels OUTSIDE the circle; distribute labels on each side to avoid overlap.
  const labels = useMemo(() => {
    const cx=142, cy=138, radius=85
    const positions = slices.map((s,i) => {
      const dx=Math.cos(s.mid), dy=Math.sin(s.mid)
      return {i,side:dx>=0?'right' as const:'left' as const,idealY:cy+dy*112,y:cy+dy*112,
        startX:cx+dx*radius,startY:cy+dy*radius,
        bendX:cx+dx*(radius+13),bendY:cy+dy*(radius+13),
        textX:dx>=0?270:14}
    })
    for (const side of ['left','right'] as const) {
      const group=positions.filter(p=>p.side===side).sort((a,b)=>a.idealY-b.idealY)
      const minimum=19
      group.forEach((p,i)=>{p.y=Math.max(16,Math.min(260,p.idealY)); if(i)p.y=Math.max(p.y,group[i-1].y+minimum)})
      if(group.length && group[group.length-1].y>260){
        const excess=group[group.length-1].y-260
        group.forEach(p=>p.y-=excess)
      }
    }
    return positions
  },[slices])
  const arcPath=(a0:number,a1:number) => {
    const cx=142,cy=138,r=85
    // A single category is a full circle, which SVG arcs otherwise cannot depict.
    if(a1-a0>=Math.PI*2-0.00001) return `M ${cx-r} ${cy} a ${r} ${r} 0 1 0 ${r*2} 0 a ${r} ${r} 0 1 0 ${-r*2} 0`
    const p0=[cx+r*Math.cos(a0),cy+r*Math.sin(a0)]
    const p1=[cx+r*Math.cos(a1),cy+r*Math.sin(a1)]
    return `M ${cx} ${cy} L ${p0[0]} ${p0[1]} A ${r} ${r} 0 ${a1-a0>Math.PI?1:0} 1 ${p1[0]} ${p1[1]} Z`
  }
  return <section className="chart-panel category-chart"><div className="panel-heading"><h2>Распределение объектов по категориям</h2></div>
    {total ? <div className="pie-chart-layout">
      <div className="pie-legend" aria-label="Легенда категорий">
        {slices.map(s=><div key={s.name} title={`${s.name}: ${s.count}`}><i style={{background:s.color}}/><span>{s.name}</span></div>)}
      </div>
      <svg className="pie-graphic" viewBox="0 0 284 276" role="img" aria-label={`Круговая диаграмма: ${slices.map(s=>`${s.name} — ${s.percent.toFixed(1)}%`).join('; ')}`}>
        {slices.map(s=><path key={s.name} d={arcPath(s.a0,s.a1)} fill={s.color} stroke="#fff" strokeWidth="1.5"><title>{s.name}: {s.count} ({s.percent.toFixed(1)}%)</title></path>)}
        {labels.map(p=>{const s=slices[p.i];return <g key={s.name}>
          <path d={`M ${p.startX} ${p.startY} L ${p.bendX} ${p.bendY} L ${p.side==='right'?p.textX-4:p.textX+4} ${p.y}`} fill="none" stroke={s.color} strokeWidth="1.5"/>
          <text x={p.textX} y={p.y} textAnchor={p.side==='right'?'start':'end'} dominantBaseline="central" fill="#293649" fontWeight="600" fontSize="12">{Number(s.percent.toFixed(1)).toLocaleString('ru-RU')}%</text>
        </g>})}
      </svg>
    </div> : <p className="chart-empty">Нет объектов</p>}
  </section>
}
function TopObjectsChart({objects}:{objects:ObjectRow[]}) {
  const top = useMemo(()=>[...objects].sort((a,b)=>b.rating_count-a.rating_count).slice(0,10),[objects])
  const max=top[0]?.rating_count||1
  return <section className="chart-panel"><div className="panel-heading"><h2>Топ объектов по количеству оценок</h2></div>
    <div className="top-bars">{top.length?top.map(o=><div className="top-bar-row" key={o.id} title={`${o.name}: ${o.rating_count.toLocaleString('ru-RU')}`}>
      <span className="top-bar-name">{o.name}</span><div className="top-bar-track"><div style={{width:`${o.rating_count/max*100}%`}}/></div><span className="top-bar-value">{o.rating_count.toLocaleString('ru-RU')}</span>
    </div>):<p className="chart-empty">Нет объектов</p>}</div>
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
    <div className="overview-middle"><CategoryChart objects={filteredObjects}/><TopObjectsChart objects={filteredObjects}/>{loading ? <div className="placeholder">Загрузка карты…</div> : <ObjectMap region={region} objects={filteredObjects} />}</div>
    <section className="table-panel"><div className="table-heading"><h2>Туристические объекты</h2><span>В таблице: {filteredObjects.length}</span></div>
      <div className="table-scroll"><table className="objects-table"><thead><tr>{columns.map(c => <th key={c.key} className={c.numeric ? 'number' : ''}><button onClick={()=>sort(c.key)} type="button">{c.label} {sortKey===c.key ? sortDir==='asc'?'↑':'↓':'↕'}</button></th>)}</tr></thead><tbody>{sorted.map(o=><tr key={o.id}><td>{o.name}</td><td>{o.city}</td><td>{o.category}</td><td className="number">{o.rating.toLocaleString('ru-RU',{minimumFractionDigits:1,maximumFractionDigits:2})}</td><td className="number">{fmt(o.rating_count)}</td></tr>)}</tbody></table>{!sorted.length && <div className="table-status">Нет объектов по выбранным фильтрам</div>}</div>
    </section>
  </section>
}
