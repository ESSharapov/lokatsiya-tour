import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './styles.css'

const ROLE = 'Аналитик туристической организации'
type User = {id:number; email:string; role:string}
type Screen = 'login'|'register'

async function api<T>(url:string, init?:RequestInit):Promise<T> {
  const response = await fetch(url, { credentials:'same-origin', headers:{'Content-Type':'application/json'}, ...init })
  if (!response.ok) {
    const body = await response.json().catch(()=>({detail:'Ошибка соединения'}))
    const detail = body.detail
    throw new Error(typeof detail === 'string' ? detail : 'Проверьте введённые данные')
  }
  if (response.status === 204) return undefined as T
  return response.json()
}
function App(){
  const [user,setUser] = useState<User|null>(null)
  const [checking,setChecking] = useState(true)
  const [screen,setScreen] = useState<Screen>('login')
  const [email,setEmail] = useState('')
  const [password,setPassword] = useState('')
  const [error,setError] = useState('')
  const [notice,setNotice] = useState('')
  const [busy,setBusy] = useState(false)
  useEffect(()=>{api<User>('/api/auth/me').then(setUser).catch(()=>{}).finally(()=>setChecking(false))},[])
  function switchScreen(next:Screen){setScreen(next);setPassword('');setError('');setNotice('')}
  async function submit(event:React.FormEvent){
    event.preventDefault();setError('');setNotice('');setBusy(true)
    try {
      if(screen==='register'){
        await api<User>('/api/auth/register',{method:'POST',body:JSON.stringify({role:ROLE,email,password})})
        setPassword('');setScreen('login');setNotice('Аккаунт создан. Теперь войдите.')
      } else {
        const loggedIn = await api<User>('/api/auth/login',{method:'POST',body:JSON.stringify({email,password})})
        setUser(loggedIn);setPassword('')
      }
    } catch(e){setError(e instanceof Error?e.message:'Неизвестная ошибка')}
    finally{setBusy(false)}
  }
  async function logout(){setBusy(true);setError('');try{await api<void>('/api/auth/logout',{method:'POST'});setUser(null);switchScreen('login')}catch(e){setError(e instanceof Error?e.message:'Ошибка выхода')}finally{setBusy(false)}}
  if(checking) return <main className="center"><p>Проверка сессии…</p></main>
  if(user) return <main className="dashboard"><header className="topbar"><div><strong>Локация Тур</strong><small>Пилотная версия · Итерация 1</small></div><div className="account"><span>{user.email}</span><button className="secondary" disabled={busy} onClick={logout}>Выйти</button></div></header><section className="welcome"><span className="eyebrow">АНАЛИТИЧЕСКОЕ ПРИЛОЖЕНИЕ</span><h1>Добро пожаловать</h1><p>Вы вошли как <b>{user.role}</b>.</p><div className="placeholder">Основа приложения готова. Вкладки и данные туристических объектов появятся в следующей итерации.</div>{error&&<p className="error" role="alert">{error}</p>}</section></main>
  return <main className="center"><section className="auth"><div className="brand">Локация <span>Тур</span></div><p className="subtitle">Аналитика туристических объектов</p><h1>{screen==='login'?'Вход в приложение':'Регистрация'}</h1><form onSubmit={submit}>
    {screen==='register'&&<label>Роль<select value={ROLE} disabled><option>{ROLE}</option></select></label>}
    <label>Электронная почта<input type="email" autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)} required placeholder="name@example.com"/></label>
    <label>Пароль<input type="password" autoComplete={screen==='register'?'new-password':'current-password'} value={password} onChange={e=>setPassword(e.target.value)} required placeholder="Введите пароль"/></label>
    {notice&&<p className="notice" role="status">{notice}</p>}{error&&<p className="error" role="alert">{error}</p>}
    <button className="primary" disabled={busy} type="submit">{busy?'Проверка…':screen==='login'?'Войти':'Зарегистрироваться'}</button>
  </form><p className="switch">{screen==='login'?'Нет аккаунта?':'Уже зарегистрированы?'} <button className="link" onClick={()=>switchScreen(screen==='login'?'register':'login')}>{screen==='login'?'Создать аккаунт':'Войти'}</button></p></section></main>
}

createRoot(document.getElementById('root')!).render(<React.StrictMode><App/></React.StrictMode>)
