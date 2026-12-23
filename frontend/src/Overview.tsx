import { useEffect, useMemo, useRef, useState } from 'react'

type Category = { id: number; name: string }
type TouristObject = { id: number; name: string; city_id: number; city: string; category_id: number; category: string; rating: number; rating_count: number }
type SortKey = 'name' | 'city' | 'category' | 'rating' | 'rating_count'
type SortDir = 'asc' | 'desc'

async function getData<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(path, { credentials: 'same-origin', signal })
  if (!res.ok) throw new Error(res.status === 401 ? 'Сессия истекла. Обновите страницу и войдите снова.' : 'Не удалось получить данные. Проверьте импорт CSV и подключение к серверу.')
  return res.json() as Promise<T>
}

export function Overview() {
  const [categories, setCategories] = useState<Category[]>([])
  const [selected, setSelected] = useState<number[]>([])
  const [objects, setObjects] = useState<TouristObject[]>([])
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [sortKey, setSortKey] = useState<SortKey>('name')
  const [sortDir, setSortDir] = useState<SortDir>('asc')
  const selectorRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const controller = new AbortController()
    getData<Category[]>('/api/categories', controller.signal).then(setCategories).catch(e => { if (!controller.signal.aborted) setError(e.message) })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError('')
    const params = new URLSearchParams()
    selected.forEach(id => params.append('category_id', String(id)))
    getData<TouristObject[]>(`/api/objects${params.size ? '?' + params : ''}`, controller.signal)
      .then(setObjects)
      .catch(e => { if (!controller.signal.aborted) setError(e.message) })
      .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [selected])

  useEffect(() => {
    function outside(e: MouseEvent) { if (selectorRef.current && !selectorRef.current.contains(e.target as Node)) setOpen(false) }
    function escape(e: KeyboardEvent) { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', outside)
    document.addEventListener('keydown', escape)
    return () => { document.removeEventListener('mousedown', outside); document.removeEventListener('keydown', escape) }
  }, [])

  const visibleCategories = categories.filter(c => c.name.toLocaleLowerCase('ru').includes(search.trim().toLocaleLowerCase('ru')))
  const selectedNames = categories.filter(c => selected.includes(c.id)).map(c => c.name)
  const sorted = useMemo(() => [...objects].sort((a, b) => {
    const av = a[sortKey], bv = b[sortKey]
    const compared = typeof av === 'number' && typeof bv === 'number' ? av - bv : String(av).localeCompare(String(bv), 'ru')
    return (sortDir === 'asc' ? 1 : -1) * (compared || a.id - b.id)
  }), [objects, sortKey, sortDir])
  function toggle(id: number) { setSelected(old => old.includes(id) ? old.filter(x => x !== id) : [...old, id]) }
  function sort(key: SortKey) { if (sortKey === key) setSortDir(d => d === 'asc' ? 'desc' : 'asc'); else { setSortKey(key); setSortDir('asc') } }
  const columns: { key: SortKey; label: string; numeric?: boolean }[] = [
    { key: 'name', label: 'Название' },
    { key: 'city', label: 'Населённый пункт' },
    { key: 'category', label: 'Категория объекта' },
    { key: 'rating', label: 'Средняя оценка', numeric: true },
    { key: 'rating_count', label: 'Количество оценок', numeric: true }
  ]
  return <section className="tabcontent">
    <h1>Общая статистика по области</h1>
    <div className="filter-panel">
      <label id="category-label">Категория объекта</label>
      <div className="multi-select" ref={selectorRef}>
        <button type="button" className="multi-trigger" aria-labelledby="category-label" aria-expanded={open} aria-haspopup="true" onClick={() => setOpen(v => !v)}>
          <span className={selected.length ? '' : 'muted'}>{selected.length === 0 ? 'Все категории' : selected.length === categories.length ? 'Все категории выбраны' : selected.length === 1 ? selectedNames[0] : `Выбрано категорий: ${selected.length}`}</span><span aria-hidden="true">⌄</span>
        </button>
        {open && <div className="multi-menu">
          <input type="search" value={search} onChange={e => setSearch(e.target.value)} aria-label="Поиск категории" placeholder="Поиск категории" autoFocus />
          <div className="multi-actions"><button type="button" onClick={() => setSelected(categories.map(c => c.id))}>Выбрать все</button><button type="button" onClick={() => setSelected([])}>Сбросить</button></div>
          <div className="multi-options">{visibleCategories.length ? visibleCategories.map(c => <label key={c.id} className="option"><input type="checkbox" checked={selected.includes(c.id)} onChange={() => toggle(c.id)} />{c.name}</label>) : <div className="no-options">Категории не найдены</div>}</div>
        </div>}
      </div>
    </div>
    <div className="table-panel">
      <div className="table-heading"><h2>Туристические объекты</h2><span aria-live="polite">{loading ? 'Загрузка…' : `Объектов: ${objects.length}`}</span></div>
      {error && <div role="alert" className="error table-error">{error}</div>}
      <div className="table-scroll"><table className="objects-table"><thead><tr>{columns.map(c => <th key={c.key} scope="col" className={c.numeric ? 'number' : ''} aria-sort={sortKey === c.key ? sortDir === 'asc' ? 'ascending' : 'descending' : undefined}><button type="button" onClick={() => sort(c.key)} aria-label={`Сортировать: ${c.label}`}>{c.label} <span aria-hidden="true">{sortKey === c.key ? sortDir === 'asc' ? '↑' : '↓' : '↕'}</span></button></th>)}</tr></thead>
      <tbody>{!loading && !error && sorted.map(obj => <tr key={obj.id}><td>{obj.name}</td><td>{obj.city}</td><td>{obj.category}</td><td className="number">{obj.rating.toLocaleString('ru-RU', { minimumFractionDigits: 1, maximumFractionDigits: 2 })}</td><td className="number">{obj.rating_count.toLocaleString('ru-RU')}</td></tr>)}</tbody></table>
      {loading && <div className="table-status" role="status">Загрузка объектов…</div>}
      {!loading && !error && objects.length === 0 && <div className="table-status">Нет объектов в выбранных категориях. Попробуйте сбросить фильтр.</div>}
      </div>
    </div>
  </section>
}
