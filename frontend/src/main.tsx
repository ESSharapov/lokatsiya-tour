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

type User = { id: number; email: string; role: string }
type Tab = { id: string; label: string; view: 'objects' | 'placeholder' }
type Navigation = { role: string; tabs: Tab[] }
type Screen = 'login' | 'register'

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
  const [role, setRole] = useState<string>(ROLES[0])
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
    setScreen(next); setPassword(''); setError(''); setNotice('')
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault(); setError(''); setNotice(''); setBusy(true)
    try {
      if (screen === 'register') {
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
      <header className="topbar"><div><strong>Локация Тур</strong><small>Пилотная версия · Итерация 4</small></div>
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
              onClick={() => setActiveTab(tab.id)}>{tab.label}</button>)}
          </nav>
          {selected?.view === 'objects' ? <Overview /> : <section className="tabcontent">
            <h1>{selected?.label}</h1><div className="placeholder">Раздел пока пустой. Аналитические компоненты будут добавлены в следующих итерациях.</div>
          </section>}
        </>}
        {error && <p className="error" role="alert">{error}</p>}
      </section>
    </main>
  }

  return <main className="center"><section className="auth">
    <div className="brand">Локация <span>Тур</span></div>
    <p className="subtitle">Аналитика туристических объектов</p>
    <h1>{screen === 'login' ? 'Вход в приложение' : 'Регистрация'}</h1>
    <form onSubmit={submit}>
      {screen === 'register' && <label>Роль<select value={role} onChange={e => setRole(e.target.value)}>{ROLES.map(r => <option key={r} value={r}>{r}</option>)}</select></label>}
      <label>Электронная почта<input type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} required placeholder="name@example.com" /></label>
      <label>Пароль<input type="password" autoComplete={screen === 'register' ? 'new-password' : 'current-password'} value={password} onChange={e => setPassword(e.target.value)} required placeholder="Введите пароль" /></label>
      {notice && <p className="notice" role="status">{notice}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <button className="primary" disabled={busy} type="submit">{busy ? 'Проверка…' : screen === 'login' ? 'Войти' : 'Зарегистрироваться'}</button>
    </form>
    <p className="switch">{screen === 'login' ? 'Нет аккаунта?' : 'Уже зарегистрированы?'} <button className="link" onClick={() => switchScreen(screen === 'login' ? 'register' : 'login')}>{screen === 'login' ? 'Создать аккаунт' : 'Войти'}</button></p>
  </section></main>
}

createRoot(document.getElementById('root')!).render(<React.StrictMode><App /></React.StrictMode>)
