import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './styles.css'
import { Overview } from './Overview'

const ROLES = [
  'Аналитик туристической организации',
  'Специалист органа власти',
  'Инвестор/девелопер',
  'Аналитик предметной области'
] as const

const ROLE_HINTS: Record<string, { audience: string; questions: string[] }> = {
  'Аналитик туристической организации': {
    audience: 'Для туроператоров, туристических организаций и специалистов, работающих с туристическими направлениями.',
    questions: ['Какие туристические объекты наиболее популярны?', 'Как меняется туристический интерес по сезонам?', 'Что посетителям нравится и не нравится?', 'Как сравниваются туристические территории?']
  },
  'Специалист органа власти': {
    audience: 'Для сотрудников органов власти и организаций, отвечающих за развитие туризма и территорий.',
    questions: ['Какие территории нуждаются во внимании?', 'Какие инфраструктурные проблемы чаще отмечают туристы?', 'Как меняются показатели территорий?', 'Где заметны сезонные колебания?']
  },
  'Инвестор/девелопер': {
    audience: 'Для инвесторов, девелоперов и команд, оценивающих перспективность туристических локаций.',
    questions: ['Какие локации перспективны для развития?', 'Где наблюдается устойчивый туристический интерес?', 'Какими характеристиками обладают локации?', 'Какие направления развития стоит дополнительно изучить?']
  },
  'Аналитик предметной области': {
    audience: 'Для исследователей, аналитиков и специалистов, работающих с туристическими данными.',
    questions: ['Какие объекты и территории представлены в выборке?', 'Насколько полно представлены данные?', 'Как сравнивать территории и периоды?', 'Какие данные доступны для последующего анализа?']
  }
}

type User = { id: number; email: string; role: string }
type Tab = { id: string; label: string; view: 'objects' | 'placeholder' }
type Navigation = { role: string; tabs: Tab[] }
type Screen = 'login' | 'register'
function TabIcon({ index }: { index: number }) {
  const common = { fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const }
  const shapes = [
    <><path d="M4 20V12M10 20V7M16 20V4M22 20V10"/></>,
    <><path d="m3 17 6-6 4 3 8-9"/><path d="M16 5h5v5"/></>,
    <><path d="M20 17a3 3 0 0 1-3 3H8l-5 2v-5a3 3 0 0 1-1-2V7a4 4 0 0 1 4-4h12a4 4 0 0 1 4 4v7a3 3 0 0 1-2 3Z"/></>,
    <><path d="m12 3 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 16l9 5 9-5"/></>,
  ]
  return <svg aria-hidden="true" viewBox="0 0 24 24" width="19" height="19" {...common}>{shapes[index % shapes.length]}</svg>
}

async function api<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, { credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, ...init })
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: 'Ошибка соединения' }))
    const detail = body.detail
    throw new Error(typeof detail === 'string' ? detail : 'Проверьте введённые данные')
  }
  if (response.status === 204) return undefined as T
  return response.json()
}

function App() {
  const [user, setUser] = useState<User | null>(null)
  const [checking, setChecking] = useState(true)
  const [screen, setScreen] = useState<Screen>('login')
  const [role, setRole] = useState<string>('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [nav, setNav] = useState<Navigation | null>(null)
  const [activeTab, setActiveTab] = useState('')
  const [navigationError, setNavigationError] = useState('')

  useEffect(() => {
    api<User>('/api/auth/me').then(setUser).catch(() => {}).finally(() => setChecking(false))
  }, [])

  useEffect(() => {
    if (!user) { setNav(null); setActiveTab(''); setNavigationError(''); return }
    let cancelled = false
    setNav(null)
    setNavigationError('')
    api<Navigation>('/api/navigation')
      .then(data => {
        if (cancelled) return
        setNav(data)
        setActiveTab(data.tabs[0]?.id ?? '')
      })
      .catch(e => { if (!cancelled) setNavigationError(e instanceof Error ? e.message : 'Не удалось загрузить вкладки') })
    return () => { cancelled = true }
  }, [user])

  function switchScreen(next: Screen) {
    setScreen(next); setRole(''); setPassword(''); setError(''); setNotice('')
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault(); setError(''); setNotice(''); setBusy(true)
    try {
      if (screen === 'register') {
        if (!role) { setError('Выберите роль'); return }
        await api<User>('/api/auth/register', { method: 'POST', body: JSON.stringify({ role, email, password }) })
        setPassword(''); setScreen('login'); setNotice('Аккаунт создан. Теперь войдите.')
      } else {
        const loggedIn = await api<User>('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) })
        setUser(loggedIn); setPassword('')
      }
    } catch (e) { setError(e instanceof Error ? e.message : 'Неизвестная ошибка') }
    finally { setBusy(false) }
  }

  async function logout() {
    setBusy(true); setError('')
    try {
      await api<void>('/api/auth/logout', { method: 'POST' })
      setUser(null); switchScreen('login')
    } catch (e) { setError(e instanceof Error ? e.message : 'Ошибка выхода') }
    finally { setBusy(false) }
  }

  if (checking) return <main className="center"><p>Проверка сессии…</p></main>

  if (user) {
    const selected = nav?.tabs.find(t => t.id === activeTab)
    return <main className="dashboard">
      <header className="topbar"><div className="brand-row"><img src="/lokatsiya-logo.png" alt="" className="brand-logo"/><div><strong>Локация <span className="brand-highlight">Тур</span></strong><small>Аналитика туристических объектов</small></div></div>
        <div className="account"><div className="account-ident"><span>{user.email}</span><small>{user.role}</small></div><button className="secondary" disabled={busy} onClick={logout}>Выйти</button></div>
      </header>
      <section className="workspace">
        {navigationError && <p className="error" role="alert">{navigationError}</p>}
        {!nav && !navigationError && <p role="status">Загрузка разделов…</p>}
        {nav && <>
          <nav className="tabs" aria-label="Разделы аналитики">
            {nav.tabs.map((tab, index) => <button key={tab.id} type="button"
              className={tab.id === activeTab ? 'tab active' : 'tab'}
              aria-current={tab.id === activeTab ? 'page' : undefined}
              aria-label={`${tab.label}, вкладка ${index + 1}`}
              onClick={() => setActiveTab(tab.id)}><span className="tab-icon"><TabIcon index={index} /></span>{tab.label}</button>)}
          </nav>
          {selected?.view === 'objects' ? <Overview /> : <section className="tabcontent">
            <div className="placeholder">Раздел пока пустой. Аналитические компоненты будут добавлены в следующих итерациях.</div>
          </section>}
        </>}
        {error && <p className="error" role="alert">{error}</p>}
      </section>
    </main>
  }

  const hint = screen === 'register' && role ? ROLE_HINTS[role] : undefined
  return <main className="auth-page">
    <div className={`auth-layout ${screen === 'register' ? 'is-register' : 'is-login'} ${hint ? 'has-hint' : ''}`}>
      {screen === 'register' && <aside className={`role-hint ${hint ? 'role-hint-visible' : ''}`} aria-hidden={!hint} aria-live="polite">
        {hint && <div className="role-hint-content" key={role}>
          <div className="hint-eyebrow">О выбранной роли</div>
          <h2>{role}</h2>
          <h3>Кому подходит</h3>
          <p>{hint.audience}</p>
          <h3>На какие вопросы поможет ответить приложение</h3>
          <ul>{hint.questions.map(q => <li key={q}>{q}</li>)}</ul>
        </div>}
      </aside>}
      <section className="auth" aria-label={screen === 'login' ? 'Вход' : 'Регистрация'}>
        <div className="brand-row auth-brand"><img src="/lokatsiya-logo.png" alt="" className="brand-logo"/><div className="brand">Локация <span>Тур</span></div></div>
        <p className="subtitle">Аналитика туристических объектов</p>
        <h1>{screen === 'login' ? 'Вход в приложение' : 'Регистрация'}</h1>
        <form onSubmit={submit}>
          {screen === 'register' && <label>Роль
            <select value={role} onChange={e => setRole(e.target.value)} required>
              <option value="" disabled>Выберите роль</option>
              {ROLES.map(r => <option key={r} value={r}>{r}</option>)}
            </select>
          </label>}
          <label>Электронная почта<input type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} required placeholder="name@example.com" /></label>
          <label>Пароль<input type="password" autoComplete={screen === 'register' ? 'new-password' : 'current-password'} value={password} onChange={e => setPassword(e.target.value)} required placeholder="Введите пароль" /></label>
          {notice && <p className="notice success-notice" role="status"><span aria-hidden="true">✓</span>{notice}</p>}
          {error && <p className="error" role="alert">{error}</p>}
          <button className="primary" disabled={busy} type="submit">{busy ? 'Проверка…' : screen === 'login' ? 'Войти' : 'Зарегистрироваться'}</button>
        </form>
        <p className="switch">{screen === 'login' ? 'Нет аккаунта?' : 'Уже зарегистрированы?'} <button type="button" className="link" onClick={() => switchScreen(screen === 'login' ? 'register' : 'login')}>{screen === 'login' ? 'Создать аккаунт' : 'Войти'}</button></p>
      </section>
    </div>
  </main>
}

createRoot(document.getElementById('root')!).render(<React.StrictMode><App /></React.StrictMode>)
