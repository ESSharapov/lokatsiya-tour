import AdminPage from './AdminPages';
import {HelpModal,HelpRole} from './Help';
import {ResetContext} from './ResetFilters';
import {useEffect,useMemo,useState,type FormEvent} from 'react';
import {createRoot} from 'react-dom/client';
import {
  BarChart3,MapPin,UserRound,ChevronDown,LogOut,Download,TrendingUp,MessageCircle,Layers,
  Building2,Construction,CalendarDays,MapPinned,LayoutGrid,Database,ChartNoAxesCombined,
  Menu,X,CheckCircle2,Star,MessageSquare,BookOpen,Users,History,Monitor,
} from 'lucide-react';
import {api} from './api';
import MapPanel from './MapPanel';
import DynamicsPage from './DynamicsPage';
import GovernmentPage from './GovernmentPages';
import InvestorPage from './InvestorPages';
import ResearcherPage from './ResearcherPages';
import {ObjectsTopicsPage,ProblemsPerceptionPage} from './AnalystPages';
import {CategoryPie,TopChart} from './Charts';
import type {User,NavItem,FilterChoices,Overview,FilterState} from './types';
import {emptyFilter,queryString} from './types';
import './styles.css';

const ROLES=[
 {id:'tourist_analyst',name:'Аналитик туристической организации',who:'Для туроператоров, туристических организаций и специалистов, работающих с туристическими направлениями.',questions:['Какие туристические объекты наиболее популярны?','Как меняется туристический интерес по сезонам?','Что посетителям нравится и не нравится?','Как сравниваются туристические территории?']},
 {id:'government',name:'Специалист органа власти',who:'Для сотрудников органов власти и организаций, отвечающих за развитие туризма и территорий.',questions:['Какие территории нуждаются во внимании?','Какие инфраструктурные проблемы чаще отмечают туристы?','Как меняются показатели территорий?','Где заметны сезонные колебания?']},
 {id:'investor',name:'Инвестор/девелопер',who:'Для инвесторов, девелоперов и команд, оценивающих перспективность туристических локаций.',questions:['Какие локации перспективны для развития?','Где наблюдается устойчивый туристический интерес?','Какими характеристиками обладают локации?','Какие направления развития стоит дополнительно изучить?']},
 {id:'researcher',name:'Аналитик предметной области',who:'Для исследователей, аналитиков и специалистов, работающих с туристическими данными.',questions:['Какие объекты и территории представлены в выборке?','Насколько полно представлены данные?','Как сравнивать территории и периоды?','Какие данные доступны для последующего анализа?']}
];
function NavIcon({icon}:{icon:string}){
 const icons:Record<string,typeof MapPin>={'chart-column-increasing':BarChart3,'trending-up':TrendingUp,'message-circle':MessageCircle,'layers':Layers,'map':MapPin,'construction':Construction,'calendar-days':CalendarDays,'map-pinned':MapPinned,'building-2':Building2,'scan':Database,'layout-grid':LayoutGrid,'chart-no-axes-combined':ChartNoAxesCombined,'download':Download,'users':Users,'history':History,'monitor':Monitor};
 const Comp=icons[icon]||BarChart3;return <Comp size={19} strokeWidth={1.9}/>;
}
function Auth({onLogin}:{onLogin:(u:User)=>void}){
 const [mode,setMode]=useState<'login'|'register'|'reset'>('login'),[email,setEmail]=useState(''),[password,setPassword]=useState(''),[role,setRole]=useState(''),[err,setErr]=useState(''),[success,setSuccess]=useState(''),[loading,setLoading]=useState(false),[resetCode,setResetCode]=useState('');
 const selected=ROLES.find(r=>r.id===role);
 async function submit(e:FormEvent){e.preventDefault();setErr('');setSuccess('');setLoading(true);try{
  if(mode==='register'){await api('/auth/register',{method:'POST',body:JSON.stringify({email,password,role})});setMode('login');setRole('');setSuccess('Аккаунт создан. Теперь войдите.');setPassword('')}
  else if(mode==='reset'){await api('/auth/reset-password',{method:'POST',body:JSON.stringify({email,token:resetCode,password})});setMode('login');setPassword('');setResetCode('');setSuccess('Пароль изменён. Теперь войдите.')}
  else{const u=await api<User>('/auth/login',{method:'POST',body:JSON.stringify({email,password})});onLogin(u)}
 }catch(ex){setErr((ex as Error).message)}finally{setLoading(false)}}
 return <main className="auth-page"><div className={'auth-stage '+(mode==='register'&&role?'expanded':'')}>
  {mode==='register'&&selected&&<aside className="role-help"><div className="role-eyebrow">О выбранной роли</div><h2>{selected.name}</h2><h3>Кому подходит</h3><p>{selected.who}</p><h3>На какие вопросы поможет ответить приложение</h3><ul>{selected.questions.map(q=><li key={q}>{q}</li>)}</ul></aside>}
  <div className="auth-card"><div className="auth-brand"><img src="/logo.png" alt="Локация Тур"/><div><strong>Локация <span>Тур</span></strong><small>Аналитика туристических объектов</small></div></div>
   <h1>{mode==='login'?'Вход в приложение':mode==='reset'?'Восстановление пароля':'Регистрация'}</h1>
   {success&&<div className="success-message"><CheckCircle2 size={18}/>{success}</div>}
   {err&&<div className="error-message" role="alert">{err}</div>}
   <form onSubmit={submit}>
    {mode==='register'&&<label>Роль<select value={role} onChange={e=>setRole(e.target.value)} required><option value="">Выберите роль</option>{ROLES.map(r=><option key={r.id} value={r.id}>{r.name}</option>)}</select></label>}
    <label>Электронная почта<input type="email" autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)} required placeholder="example@mail.ru"/></label>
    {mode==='reset'&&<label>Одноразовый код от администратора<input value={resetCode} onChange={e=>setResetCode(e.target.value)} required autoComplete="off"/></label>}
    <label>{mode==='reset'?'Новый пароль (от 12 символов)':'Пароль'}<input minLength={mode==='reset'?12:undefined} type="password" autoComplete={mode==='login'?'current-password':'new-password'} value={password} onChange={e=>setPassword(e.target.value)} required placeholder="Введите пароль"/></label>
    <button className="primary wide" disabled={loading} type="submit">{loading?'Проверка…':mode==='login'?'Войти':mode==='reset'?'Установить пароль':'Зарегистрироваться'}</button>
   </form>
   {mode==='login'&&<p className="auth-switch"><button onClick={()=>{setMode('reset');setPassword('');setErr('');setSuccess('')}}>Восстановить пароль по коду</button></p>}
   <p className="auth-switch">{mode==='login'?'Нет аккаунта?':mode==='reset'?'Вернуться ко входу:':'Уже зарегистрированы?'} <button onClick={()=>{setMode(mode==='login'?'register':'login');setErr('');setSuccess('');setRole('')}}>{mode==='login'?'Создать аккаунт':'Войти'}</button></p>
  </div>
 </div></main>
}
function FilterBar({filters,setFilters,options,exporting,onExport}:{filters:FilterState,setFilters:(f:FilterState)=>void,options:FilterChoices,exporting:boolean,onExport:()=>void}){
 const selectedObjects=options.objects.filter(o=>!filters.city_id||o.city_id===Number(filters.city_id));
 return <div className="filter-toolbar">
  <label className="toolbar-field"><span>Населённый пункт</span><select value={filters.city_id} onChange={e=>setFilters({...filters,city_id:e.target.value,object_id:''})}><option value="">Все</option>{options.cities.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
  <label className="toolbar-field"><span>Объект</span><select value={filters.object_id} onChange={e=>setFilters({...filters,object_id:e.target.value})}><option value="">Все объекты</option>{selectedObjects.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
  <div className="toolbar-dates"><span>Период отзывов</span><label aria-label="Период с"><input type="date" value={filters.date_from} onChange={e=>setFilters({...filters,date_from:e.target.value})}/></label><span>—</span><label aria-label="Период по"><input type="date" value={filters.date_to} onChange={e=>setFilters({...filters,date_to:e.target.value})}/></label></div>
  <label className="toolbar-field"><span>Платформа отзывов</span><select value={filters.platform_id} onChange={e=>setFilters({...filters,platform_id:e.target.value})}><option value="">Все площадки</option>{options.platforms.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
  <button className="primary export-btn" onClick={onExport} disabled={exporting}><Download size={18}/>{exporting?'Формирование…':'Экспорт в Excel'}</button>
 </div>
}
function KpiCard({label,value,icon:Icon}:{label:string,value:string,icon:typeof MapPin}){return <div className="kpi-card"><div className="kpi-symbol"><Icon size={24} strokeWidth={1.9}/></div><div><div className="kpi-label">{label}</div><div className="kpi-value">{value}</div></div></div>}
export function OverviewPage(){
 const [filters,setFilters]=useState<FilterState>(emptyFilter),[options,setOptions]=useState<FilterChoices>({cities:[],objects:[],platforms:[]}),[data,setData]=useState<Overview|null>(null),[exporting,setExporting]=useState(false),[error,setError]=useState(''),[busy,setBusy]=useState(true);
 useEffect(()=>{api<FilterChoices>('/filters').then(setOptions).catch(e=>setError(e.message))},[]);
 const qs=useMemo(()=>queryString(filters),[filters]);
 useEffect(()=>{let valid=true;setBusy(true);api<Overview>('/overview'+(qs?'?'+qs:'')).then(d=>{if(valid){setData(d);setError('')}}).catch(e=>{if(valid)setError(e.message)}).finally(()=>{if(valid)setBusy(false)});return()=>{valid=false}},[qs]);
 async function exportExcel(){setExporting(true);setError('');try{
  const r=await fetch('/api/export/overview.xlsx'+(qs?'?'+qs:''));if(!r.ok)throw new Error('Не удалось создать файл Excel');
  const blob=await r.blob();const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='lokatsiya-tour-overview.xlsx';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000)
 }catch(e){setError((e as Error).message)}finally{setExporting(false)}}
 const n=(v:number|null)=>v==null?'—':v.toLocaleString('ru-RU',{maximumFractionDigits:2});
 return <div className="overview">
  <FilterBar filters={filters} setFilters={setFilters} options={options} exporting={exporting} onExport={exportExcel}/>
  {error&&<div className="error-banner" role="alert">{error}</div>}
  <div className="kpi-row"><KpiCard label="Количество объектов" value={n(data?.kpi.objects??null)} icon={MapPin}/><KpiCard label="Количество оценок" value={n(data?.kpi.ratings??null)} icon={Star}/><KpiCard label="Количество отзывов" value={n(data?.kpi.reviews??null)} icon={MessageSquare}/><KpiCard label="Средняя оценка" value={n(data?.kpi.avg_rating??null)} icon={BarChart3}/></div>
  {busy&&<div className="content-meta">Обновление показателей…</div>}
  <div className="primary-charts">
   <section className="panel map-panel"><div className="panel-heading">География интереса</div><div className="map-frame"><MapPanel objects={data?.objects??[]}/></div></section>
   <section className="panel top-panel"><div className="panel-heading">Топ объектов по количеству оценок</div>{data?.top.length?<TopChart top={data.top}/>:<div className="empty-chart">Нет данных для выбранных фильтров</div>}</section>
  </div>
  <div className="secondary-charts">
   <section className="panel"><div className="panel-heading">Распределение объектов по категориям</div>{data?.categories.length?<CategoryPie categories={data.categories}/>:<div className="empty-chart">Нет данных</div>}</section>
   <section className="panel objects-panel"><div className="panel-heading">Туристические объекты</div><div className="table-scroll"><table><thead><tr><th>Название</th><th>Населённый пункт</th><th>Категория</th><th>Средняя оценка</th><th>Количество оценок</th></tr></thead><tbody>{data?.objects.map(o=><tr key={o.object_id}><td>{o.object_name}</td><td>{o.city_name}</td><td>{o.category_name}</td><td>{n(o.rating)}</td><td>{n(o.rating_count)}</td></tr>)}</tbody></table></div></section>
  </div>

 </div>
}
function App(){
 const [user,setUser]=useState<User|null>(null),[loading,setLoading]=useState(true),[nav,setNav]=useState<NavItem[]>([]),[tab,setTab]=useState(''),[mobileMenu,setMobileMenu]=useState(false),[profileOpen,setProfileOpen]=useState(false),[resetVersion,setResetVersion]=useState(0),[help,setHelp]=useState<'help'|'data'|'about'|null>(null),[preview,setPreview]=useState<string|null>(null),[navError,setNavError]=useState('');
 useEffect(()=>{api<User>('/auth/me').then(setUser).catch(()=>{}).finally(()=>setLoading(false))},[]);
 useEffect(()=>{if(!user)return;let active=true;setNavError('');api<NavItem[]>('/navigation'+(preview?'?preview='+encodeURIComponent(preview):'')).then(x=>{if(active){setNav(x);setTab(t=>x.some(y=>y.id===t)?t:(x[0]?.id||''))}}).catch(e=>{if(active)setNavError(e.message)});return()=>{active=false}},[user,preview]);
 async function logout(){await api('/auth/logout',{method:'POST'}).catch(()=>{});setUser(null);setNav([]);setTab('');setHelp(null);setPreview(null)}
 if(loading)return <div className="loading-screen">Загрузка «Локация Тур»…</div>;
 if(!user)return <Auth onLogin={setUser}/>;
 const viewRole=preview||user.role,viewName=ROLES.find(r=>r.id===viewRole)?.name||user.role_name;
 function switchPreview(role:string|null){setNav([]);setTab(role?'':'admin_preview');setHelp(null);setPreview(role);setMobileMenu(false)}
 return <HelpRole.Provider value={viewRole}><div className="app-shell">
  <aside className={'sidebar '+(mobileMenu?'show':'')}>
   <div className="brand"><img src="/logo.png" alt=""/><strong>Локация<br/>Тур</strong><button className="mobile-close" onClick={()=>setMobileMenu(false)}><X/></button></div>
   <div className="role-area"><button className="role-button" onClick={()=>setProfileOpen(v=>!v)}><UserRound size={23}/><span>{viewName}</span><ChevronDown size={16}/></button>{profileOpen&&<div className="account-menu"><small>{user.email}</small><button onClick={logout}><LogOut size={16}/> Выйти</button></div>}</div>
   <nav className="sidebar-nav">{nav.map(t=><button key={t.id} className={'nav-link '+(tab===t.id?'active':'')} onClick={()=>{setTab(t.id);setMobileMenu(false)}}><NavIcon icon={t.icon}/><span>{t.title}</span></button>)}</nav>
   <div className="sidebar-footer"><button onClick={()=>{setHelp('help');setMobileMenu(false)}}><BookOpen size={16}/> Справка</button><button onClick={()=>{setHelp('data');setMobileMenu(false)}}><Database size={16}/> О данных</button><button onClick={()=>{setHelp('about');setMobileMenu(false)}}><BookOpen size={16}/> О системе</button><button onClick={logout}><LogOut size={16}/> Выход</button></div>
  </aside>
  {mobileMenu&&<button className="mobile-shade" aria-label="Закрыть меню" onClick={()=>setMobileMenu(false)}/>}
  <main className="workspace"><div className="mobile-header"><button onClick={()=>setMobileMenu(true)} aria-label="Открыть меню"><Menu/></button><img src="/logo.png" alt=""/><strong>Локация Тур</strong></div>
   {preview&&<div className="admin-preview-banner"><strong>Режим просмотра администратора · {viewName}</strong><button onClick={()=>switchPreview(null)}>Вернуться к администрированию</button></div>}
   {navError&&<div role="alert" className="error-banner">{navError}</div>}
   <ResetContext.Provider value={()=>setResetVersion(v=>v+1)}><div className="page-body" key={`${viewRole}:${tab}:${resetVersion}`}>{viewRole==='admin'&&tab.startsWith('admin_')?<AdminPage page={tab} onPreview={switchPreview}/>:viewRole==='tourist_analyst'&&tab==='territory_dynamics'?<DynamicsPage/>:viewRole==='tourist_analyst'&&tab==='objects_topics'?<ObjectsTopicsPage/>:viewRole==='tourist_analyst'&&tab==='problems_perception'?<ProblemsPerceptionPage/>:viewRole==='government'&&(tab==='interest_geography'||tab==='priorities'||tab==='sentiment_seasons')?<GovernmentPage key={tab} page={tab}/>:viewRole==='investor'&&(tab==='location_trends'||tab==='object_seasons'||tab==='potential')?<InvestorPage key={tab} page={tab}/>:viewRole==='researcher'&&(tab==='interest_structure'||tab==='territory_compare'||tab==='perception_change')?<ResearcherPage key={tab} page={tab}/>:<div className="empty-section"><div className="empty-icon"><LayoutGrid size={30}/></div><h2>{nav.find(x=>x.id===tab)?.title||'Раздел'}</h2><p>Раздел пока не заполнен.</p></div>}
   </div></ResetContext.Provider>
  </main>
 {help&&<HelpModal key={help} kind={help} roleName={viewName} nav={nav} onClose={()=>setHelp(null)}/>}
 </div></HelpRole.Provider>;
}

createRoot(document.getElementById('root')!).render(<App/>);
