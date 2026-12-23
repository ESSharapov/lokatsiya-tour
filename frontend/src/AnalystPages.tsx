import {useEffect,useMemo,useState,type ReactNode} from 'react';
import ReactECharts from 'echarts-for-react';
import {Download,Info,MapPinned,ThumbsUp,ThumbsDown,MessageSquare,Percent} from 'lucide-react';
import MapPanel from './MapPanel';
import {api} from './api';
import type {FilterChoices,TouristObject} from './types';

type Options={categories:{id:number,name:string}[],topics:string[],characteristics:string[]};
type Ranked=TouristObject & {city_id:number,category_id:number,reviews_count:number,seasons:{season:string,count:number,percent:number|null}[]};
type TopicRow={topic:string,reviews:number,percent:number};
type ObjectsData={objects:Ranked[],rank_reviews:Ranked[],rank_ratings:Ranked[],topics:TopicRow[],heatmap:Ranked[],total_reviews:number,notes:string[]};
type KPI={reviews:number,positive:number,negative:number,neutral:number,mixed:number,negative_percent:number|null};
type Aspect={name:string,total:number,positive:number,neutral:number,negative:number,negative_percent:number|null};
type Problem={name:string,reviews:number};
type ObNeg={object_id:number,object_name:string,city_name:string,reviews:number,negative:number,negative_percent:number|null,main_problem:string|null,low_sample:boolean};
type Matrix={id:number,name:string,reviews:number,negative_percent:number|null,low_sample:boolean};
type Aggregate={kpi:KPI,aspects:Aspect[],problems_all:Problem[],problems_infrastructure:Problem[],objects:ObNeg[],matrix_objects:Matrix[],matrix_territories:Matrix[]};
type PositivePoint={id:number,name:string,city_name:string,rating_count:number,reviews:number,positive:number,positive_percent:number|null,low_sample:boolean};
type PerceptionData={interest_positive_matrix:PositivePoint[],a:Aggregate,b:Aggregate|null,comparison:{name:string,a_negative_percent:number|null,b_negative_percent:number|null,delta_pp:number|null}[],notes:string[],infra_topics:string[]};
const accent='#BE3205',blue='#3B82F6',green='#168A5B',red='#E65345',grey='#A5A5A5';
const n=(x:number|null|undefined,d=1)=>x==null?'—':x.toLocaleString('ru-RU',{minimumFractionDigits:0,maximumFractionDigits:d});
const pct2=(x:number|null|undefined)=>x==null?'—':x.toLocaleString('ru-RU',{minimumFractionDigits:2,maximumFractionDigits:2});
const median=(values:number[])=>{const a=[...values].sort((x,y)=>x-y);if(!a.length)return 0;const k=Math.floor(a.length/2);return a.length%2?a[k]:(a[k-1]+a[k])/2};
const base={animationDuration:260,textStyle:{fontFamily:'Arial,sans-serif'},grid:{top:30,left:165,right:38,bottom:40,containLabel:false},tooltip:{trigger:'axis' as const},xAxis:{axisLabel:{color:'#677789'}},yAxis:{axisLabel:{color:'#677789'}}};
function Card({title,children}:{title:string,children:ReactNode}){return <section className="panel analyst-card"><h2 className="panel-heading">{title}</h2>{children}</section>}
function Loading({busy,error}:{busy:boolean,error:string}){return <>{error&&<div className="error-banner" role="alert">{error}</div>}{busy&&<div className="dynamics-loading">Обновление данных…</div>}</>}
function Notes({items}:{items?:string[]}){return <div className="dynamics-notes"><Info size={18}/><div>{items?.map((t,i)=><p key={i}>{t}</p>)}</div></div>}
function useOptions(){const [choices,setChoices]=useState<FilterChoices>({cities:[],objects:[],platforms:[]});const [extra,setExtra]=useState<Options>({categories:[],topics:[],characteristics:[]});useEffect(()=>{api<FilterChoices>('/filters').then(setChoices).catch(()=>{});api<Options>('/analytic-options').then(setExtra).catch(()=>{})},[]);return {choices,extra}}
function ExportButton({endpoint,qs,name}:{endpoint:string,qs:string,name:string}){const [busy,setBusy]=useState(false),[error,setError]=useState('');async function download(){setBusy(true);setError('');try{const r=await fetch('/api/export/'+endpoint+'?'+qs,{credentials:'same-origin'});if(!r.ok){const obj=await r.json().catch(()=>({}));throw new Error(obj.detail||'Не удалось создать Excel')};const blob=await r.blob();const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000)}catch(e){setError((e as Error).message)}finally{setBusy(false)}}return <div className="analyst-export"><button className="primary dynamics-export" onClick={download} disabled={busy}><Download size={18}/>{busy?'Формирование…':'Экспорт в Excel'}</button>{error&&<small role="alert">{error}</small>}</div>}
function Field({label,children}:{label:string,children:ReactNode}){return <label className="dynamics-field"><span>{label}</span>{children}</label>}
function Blank({text='Нет данных в выбранной выборке'}:{text?:string}){return <div className="empty-chart">{text}</div>}
function Kpi({label,value,children}:{label:string,value:string,children?:ReactNode}){return <div className="dynamics-stat"><div className="dynamics-stat-label">{children}{label}</div><div className="dynamics-stat-number">{value}</div></div>}
export function ObjectsTopicsPage(){
 const {choices,extra}=useOptions(),[city,setCity]=useState(''),[cats,setCats]=useState<number[]>([]),[season,setSeason]=useState('Все'),[from,setFrom]=useState('2025-01-01'),[to,setTo]=useState('2025-12-31');
 const [metric,setMetric]=useState<'ratings'|'reviews'>('ratings'),[heatMetric,setHeatMetric]=useState<'count'|'percent'>('percent'),[selected,setSelected]=useState<number|null>(null);
 const [data,setData]=useState<ObjectsData|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const qs=useMemo(()=>{const q=new URLSearchParams({season,date_from:from,date_to:to});if(city)q.set('city_id',city);if(cats.length)q.set('category_ids',cats.join(','));return q.toString()},[city,cats,season,from,to]);
 useEffect(()=>{if(!from||!to||from>to){setError('Проверьте даты');setData(null);return}let valid=true;setBusy(true);api<ObjectsData>('/objects-topics?'+qs).then(d=>{if(valid){setData(d);setError('')}}).catch(e=>{if(valid)setError(e.message)}).finally(()=>{if(valid)setBusy(false)});return()=>{valid=false}},[qs,from,to]);
 const rank=metric==='ratings'?data?.rank_ratings:data?.rank_reviews;
 const metricLabel=metric==='ratings'?'Количество оценок':'Количество отзывов';
 const rankingOption={...base,tooltip:{trigger:'axis'},grid:{left:195,right:80,top:15,bottom:35},xAxis:{type:'value',min:0},yAxis:{type:'category',inverse:true,data:rank?.map(o=>o.object_name)||[],axisLabel:{width:178,overflow:'truncate'}},series:[{type:'bar',name:metricLabel,data:rank?.map(o=>({value:metric==='ratings'?o.rating_count:o.reviews_count,itemStyle:{color:o.object_id===selected?accent:blue}}))||[],barMaxWidth:23,label:{show:true,position:'right',formatter:(p:{value:number})=>n(p.value,0),fontSize:11,color:'#475569'}}]};
 const topicOption={...base,grid:{left:205,top:15,right:85,bottom:35},tooltip:{trigger:'axis',valueFormatter:(v:number)=>`${n(v)}%`},xAxis:{type:'value',name:'Доля отзывов, %',min:0},yAxis:{type:'category',inverse:true,data:data?.topics.map(t=>t.topic)||[],axisLabel:{width:184,overflow:'truncate'}},series:[{type:'bar',name:'Доля отзывов',data:data?.topics.map(t=>t.percent)||[],itemStyle:{color:blue},barMaxWidth:21,label:{show:true,position:'right',formatter:(p:{value:number})=>`${n(p.value,2)}%`,fontSize:11,color:'#475569'}}]};
 const heatRows=(data?.heatmap||[]).slice(0,20);
 const heatVals=heatRows.flatMap((o,i)=>o.seasons.map((s,j)=>[j,i,heatMetric==='count'?s.count:s.percent??0]));
 const heatOption={...base,tooltip:{position:'top',formatter:(p:{data:number[]})=>`${heatRows[p.data[1]]?.object_name}<br/>${['Зима','Весна','Лето','Осень'][p.data[0]]}: ${n(p.data[2])}${heatMetric==='percent'?'%':' отзывов'}`},grid:{left:210,right:65,top:17,bottom:45},xAxis:{type:'category',data:['Зима','Весна','Лето','Осень'],splitArea:{show:true}},yAxis:{type:'category',data:heatRows.map(x=>x.object_name),inverse:true,axisLabel:{width:195,overflow:'truncate'},splitArea:{show:true}},visualMap:{min:0,max:heatMetric==='percent'?100:Math.max(1,...heatVals.map(x=>x[2])),calculable:true,orient:'vertical',right:0,top:'middle',inRange:{color:['#eaf3ff','#1d4ed8']}},series:[{type:'heatmap',data:heatVals,label:{show:true,formatter:(p:{data:number[]})=>heatMetric==='count'?n(p.data[2],0):`${n(p.data[2],1)}%`,fontSize:11,color:'#172b4d',textBorderColor:'rgba(255,255,255,.7)',textBorderWidth:2}}]};
 const mapObjects=(data?.objects||[]).map(o=>({...o,rating_count:metric==='ratings'?o.rating_count:o.reviews_count}));
 return <div className="dynamics-page analyst-page">
  <div className="analyst-toolbar">
   <Field label="Территория"><select value={city} onChange={e=>{setCity(e.target.value);setSelected(null)}}><option value="">Вся область</option>{choices.cities.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></Field>
   <Field label="Категории объектов"><select value="" onChange={e=>{const id=Number(e.target.value);if(id)setCats(old=>old.includes(id)?old:old.concat(id))}}><option value="">{cats.length?`Выбрано: ${cats.length}`:'Все категории'}</option>{extra.categories.filter(c=>!cats.includes(c.id)).map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select>{cats.length>0&&<div className="selected-categories">{cats.map(id=><button key={id} onClick={()=>setCats(cats.filter(c=>c!==id))} title="Убрать категорию">{extra.categories.find(c=>c.id===id)?.name} ×</button>)}<button onClick={()=>setCats([])}>Очистить</button></div>}</Field>
   <Field label="Сезон"><select value={season} onChange={e=>setSeason(e.target.value)}>{['Все','Зима','Весна','Лето','Осень'].map(s=><option key={s}>{s}</option>)}</select></Field>
   <Field label="Период с"><input type="date" value={from} onChange={e=>setFrom(e.target.value)}/></Field>
   <Field label="Период по"><input type="date" value={to} onChange={e=>setTo(e.target.value)}/></Field>
   <ExportButton endpoint="objects-topics.xlsx" qs={qs} name="lokatsiya-tour-objects-topics.xlsx"/>
  </div>
  <Loading busy={busy} error={error}/>
  <div className="dynamics-summary"><Kpi label="Объектов" value={n(data?.objects.length,0)}><MapPinned size={17}/></Kpi><Kpi label="Отзывов за период" value={n(data?.total_reviews,0)}><MessageSquare size={17}/></Kpi><Kpi label="Тематик в выборке" value={n(data?.topics.length,0)}/><Kpi label="Выделен объект" value={selected?data?.objects.find(x=>x.object_id===selected)?.object_name||'—':'Не выбран'}/></div>
  <div className="dynamics-grid">
   <Card title="География интереса"><div className="analyst-small-controls"><span>Размер маркера: {metricLabel.toLowerCase()}</span></div><div className="map-frame"><MapPanel objects={mapObjects} onSelect={setSelected} selectedId={selected}/></div></Card>
   <Card title="Объекты — лидеры интереса"><div className="analyst-small-controls"><select value={metric} onChange={e=>setMetric(e.target.value as 'ratings'|'reviews')}><option value="ratings">Количество оценок</option><option value="reviews">Количество отзывов</option></select></div>{rank?.length?<ReactECharts option={rankingOption} style={{height:400}} onEvents={{click:(p:{dataIndex:number})=>setSelected(rank[p.dataIndex]?.object_id||null)}}/>:<Blank/>}</Card>
   <Card title="Темы пользовательского интереса"><p className="chart-caption">Доля уникальных отзывов с темой; сумма долей может превышать 100%.</p>{data?.topics.length?<ReactECharts option={topicOption} style={{height:Math.max(360,data.topics.length*35)}}/>:<Blank/>}</Card>
   <Card title="Объекты × сезоны"><div className="analyst-small-controls"><select value={heatMetric} onChange={e=>setHeatMetric(e.target.value as 'count'|'percent')}><option value="percent">Доля отзывов объекта, %</option><option value="count">Количество отзывов</option></select></div><p className="chart-caption">Четыре сезона всегда показаны; выбранный сезон применяется к другим графикам.</p>{heatRows.length?<ReactECharts option={heatOption} style={{height:Math.max(370,heatRows.length*29)}}/>:<Blank/>}</Card>
  </div>
  <Notes items={data?.notes}/>
 </div>
}

export function ProblemsPerceptionPage(){
 const {choices,extra}=useOptions(),[city,setCity]=useState(''),[objectsSel,setObjectsSel]=useState<number[]>([]),[from,setFrom]=useState('2025-01-01'),[to,setTo]=useState('2025-12-31'),[fromB,setFromB]=useState(''),[toB,setToB]=useState(''),[topic,setTopic]=useState(''),[characteristic,setCharacteristic]=useState('');
 const [data,setData]=useState<PerceptionData|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[aspectMode,setAspectMode]=useState<'count'|'percent'>('percent'),[problemMode,setProblemMode]=useState<'all'|'infra'>('all');
 const availableObjects=choices.objects.filter(o=>!city||o.city_id===Number(city));
 const qs=useMemo(()=>{const q=new URLSearchParams({date_from:from,date_to:to});if(city)q.set('city_id',city);if(objectsSel.length)q.set('object_ids',objectsSel.join(','));if(fromB)q.set('compare_from',fromB);if(toB)q.set('compare_to',toB);if(topic)q.set('topic',topic);if(characteristic)q.set('characteristic',characteristic);return q.toString()},[city,objectsSel,from,to,fromB,toB,topic,characteristic]);
 useEffect(()=>{if(!from||!to||from>to||(!!fromB!==!!toB)||(!!fromB&&fromB>toB)){setError('Проверьте даты периодов А и Б');setData(null);return}let active=true;setBusy(true);api<PerceptionData>('/problems-perception?'+qs).then(d=>{if(active){setData(d);setError('')}}).catch(e=>{if(active)setError(e.message)}).finally(()=>{if(active)setBusy(false)});return()=>{active=false}},[qs,from,to,fromB,toB]);
 const a=data?.a;
 const aspects=(a?.aspects||[]).slice(0,20);
 const positive=aspects.map(r=>aspectMode==='count'?r.positive:r.total?Number((100*r.positive/r.total).toFixed(2)):0), neutral=aspects.map(r=>aspectMode==='count'?r.neutral:r.total?Number((100*r.neutral/r.total).toFixed(2)):0),negative=aspects.map(r=>aspectMode==='count'?r.negative:r.total?Number((100*r.negative/r.total).toFixed(2)):0);
 const aspectOption={...base,tooltip:{trigger:'axis',valueFormatter:(v:number)=>aspectMode==='percent'?pct2(v)+'%':n(v,0)},grid:{left:205,right:45,top:17,bottom:40},legend:{bottom:0},xAxis:{type:'value',max:aspectMode==='percent'?100:undefined,axisLabel:{formatter:aspectMode==='percent'?'{value}%':'{value}'}},yAxis:{type:'category',inverse:true,data:aspects.map(x=>x.name),axisLabel:{width:190,overflow:'truncate'}},series:[{name:'Положительная',type:'bar',stack:'total',data:positive,itemStyle:{color:green}},{name:'Нейтральная',type:'bar',stack:'total',data:neutral,itemStyle:{color:grey}},{name:'Отрицательная',type:'bar',stack:'total',data:negative,itemStyle:{color:red}}]};
 const problems=(problemMode==='all'?a?.problems_all:a?.problems_infrastructure)||[];
 const problemList=problems.slice(0,15);
 const problemOption={...base,grid:{left:205,right:75,top:15,bottom:30},xAxis:{type:'value',min:0},yAxis:{type:'category',inverse:true,data:problemList.map(x=>x.name),axisLabel:{width:190,overflow:'truncate'}},series:[{type:'bar',name:'Уникальные отзывы',data:problemList.map(x=>x.reviews),itemStyle:{color:blue},barMaxWidth:23,label:{show:true,position:'right',formatter:(p:{value:number})=>n(p.value,0),fontSize:11,color:'#475569'}}]};
 const matrix=(data?.interest_positive_matrix||[]).filter(x=>x.positive_percent!==null&&x.rating_count>0);
 const medianRatings=median(matrix.map(x=>x.rating_count)),medianPositive=median(matrix.map(x=>x.positive_percent!));
 // The logarithmic scale requires positive values. All 50 pilot objects have >0 ratings.
 // Compute stable, human-readable boundaries instead of exposing IEEE-754 rounding artifacts.
 const positiveRatings=matrix.map(x=>x.rating_count).filter(v=>v>0);
 const minRatings=positiveRatings.length?Math.pow(10,Math.floor(Math.log10(Math.min(...positiveRatings)))):1;
 const largestRatings=Math.max(1,...positiveRatings);
 const niceStep=largestRatings<=1000?100:largestRatings<=10000?1000:5000;
 const maxRatings=Math.ceil(largestRatings/niceStep)*niceStep;
 const axisRating=(v:number)=>n(v,0);
 const classify=(rating:number,positivity:number)=>rating>=medianRatings?(positivity>=medianPositive?'Особые':'Известные'):(positivity>=medianPositive?'Скромные':'Малозаметные');
 const sectors=[
  {name:'Малозаметные',color:'rgba(239,68,68,0.18)',x0:0,x1:medianPositive,y0:minRatings,y1:medianRatings},
  {name:'Скромные',color:'rgba(34,197,94,0.18)',x0:medianPositive,x1:100,y0:minRatings,y1:medianRatings},
  {name:'Известные',color:'rgba(245,158,11,0.18)',x0:0,x1:medianPositive,y0:medianRatings,y1:maxRatings},
  {name:'Особые',color:'rgba(59,130,246,0.18)',x0:medianPositive,x1:100,y0:medianRatings,y1:maxRatings},
 ];
 const matrixOption={...base,grid:{left:105,right:35,top:38,bottom:78},tooltip:{trigger:'item',formatter:(p:{data:{name:string,value:number[],reviews:number,positive:number,low_sample:boolean}})=>`${p.data.name}<br/>Количество оценок: ${n(p.data.value[1],0)}<br/>Положительных отзывов: ${n(p.data.positive,0)} из ${n(p.data.reviews,0)}<br/>Доля позитива: ${pct2(p.data.value[0])}%<br/>Сектор: ${classify(p.data.value[1],p.data.value[0])}${p.data.low_sample?'<br/>Малая выборка':''}`},xAxis:{type:'value',name:'Доля положительных отзывов, %',min:0,max:100,nameLocation:'middle',nameGap:39},yAxis:{type:'log',logBase:10,name:'Количество оценок',min:minRatings,max:maxRatings,nameLocation:'middle',nameGap:72,axisLabel:{color:'#677789',formatter:axisRating},minorTick:{show:false}},series:[{type:'scatter',symbolSize:11,data:matrix.map(x=>({name:x.name,value:[x.positive_percent,x.rating_count],reviews:x.reviews,positive:x.positive,low_sample:x.low_sample,itemStyle:{color:x.low_sample?grey:blue},label:{show:true,position:'top',formatter:x.name,fontSize:10,color:'#334155'}})),labelLayout:{hideOverlap:true},markArea:{silent:true,label:{show:true,position:'insideTop',fontSize:12,fontWeight:'bold',color:'#334155'},data:sectors.map(q=>[{name:q.name,itemStyle:{color:q.color,borderWidth:0},xAxis:q.x0,yAxis:q.y0},{xAxis:q.x1,yAxis:q.y1}])},markLine:{silent:true,symbol:'none',lineStyle:{type:'dashed',width:1.6,color:'#64748b'},label:{show:true,formatter:'Медиана',color:'#475569'},data:[{xAxis:medianPositive},{yAxis:medianRatings}]}}]};
 const table=(a?.objects||[]).filter(o=>o.reviews>0);
 const sentimentSeries=(part:Aggregate|undefined|null)=>{const k=part?.kpi;const total=k?.reviews||0;return [{name:'Позитивные',value:k?.positive||0,color:green},{name:'Смешанные',value:k?.mixed||0,color:'#D6A53D'},{name:'Нейтральные',value:k?.neutral||0,color:grey},{name:'Негативные',value:k?.negative||0,color:red}].map(s=>({...s,percent:total?100*s.value/total:0}))};
 return <div className="dynamics-page analyst-page">
  <div className="analyst-toolbar perception-toolbar">
   <Field label="Территория"><select value={city} onChange={e=>{setCity(e.target.value);setObjectsSel([])}}><option value="">Вся область</option>{choices.cities.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></Field>
   <Field label="Объект"><select value="" onChange={e=>{const id=Number(e.target.value);if(id)setObjectsSel(old=>old.includes(id)?old:old.concat(id))}}><option value="">{objectsSel.length?`Выбрано: ${objectsSel.length}`:'Все объекты'}</option>{availableObjects.filter(o=>!objectsSel.includes(o.id)).map(o=><option value={o.id} key={o.id}>{o.name}</option>)}</select>{objectsSel.length>0&&<div className="selected-categories">{objectsSel.map(id=><button key={id} onClick={()=>setObjectsSel(objectsSel.filter(v=>v!==id))}>{availableObjects.find(o=>o.id===id)?.name} ×</button>)}<button onClick={()=>setObjectsSel([])}>Очистить</button></div>}</Field>
   <Field label="Период А · с"><input type="date" value={from} onChange={e=>setFrom(e.target.value)}/></Field>
   <Field label="Период А · по"><input type="date" value={to} onChange={e=>setTo(e.target.value)}/></Field>
   <Field label="Период Б · с"><input type="date" value={fromB} onChange={e=>setFromB(e.target.value)}/></Field>
   <Field label="Период Б · по"><input type="date" value={toB} onChange={e=>setToB(e.target.value)}/></Field>
   <Field label="Тема"><select value={topic} onChange={e=>setTopic(e.target.value)}><option value="">Все темы</option>{extra.topics.map(t=><option key={t}>{t}</option>)}</select></Field>
   <Field label="Характеристика"><select value={characteristic} onChange={e=>setCharacteristic(e.target.value)}><option value="">Все характеристики</option>{extra.characteristics.map(c=><option key={c}>{c}</option>)}</select></Field>
   <ExportButton endpoint="problems-perception.xlsx" qs={qs} name="lokatsiya-tour-problems-perception.xlsx"/>
  </div>
  <Loading busy={busy} error={error}/>
  <div className="dynamics-summary"><Kpi label="Количество отзывов" value={n(a?.kpi.reviews,0)}><MessageSquare size={17}/></Kpi><Kpi label="Позитивные" value={n(a?.kpi.positive,0)}><ThumbsUp size={17}/></Kpi><Kpi label="Негативные" value={n(a?.kpi.negative,0)}><ThumbsDown size={17}/></Kpi><Kpi label="Доля негатива" value={a?.kpi.negative_percent==null?'—':n(a.kpi.negative_percent)+'%'}><Percent size={17}/></Kpi></div>
  <div className="dynamics-grid">
   <Card title="Характеристики по тональности"><div className="analyst-small-controls"><select value={aspectMode} onChange={e=>setAspectMode(e.target.value as 'count'|'percent')}><option value="percent">Доля, %</option><option value="count">Количество отзывов</option></select></div>{aspects.length?<ReactECharts option={aspectOption} style={{height:Math.max(400,aspects.length*27+90)}}/>:<Blank/>}</Card>
   <Card title="Матрица «Интерес × позитив»"><p className="chart-caption">Только туристические объекты. По горизонтали — доля положительных отзывов во всей доступной выборке, по вертикали — оценки Яндекс.Карт за всё время. Фильтры периода, территории, объекта и тем не влияют на матрицу. По вертикали используется логарифмический масштаб для читаемости объектов с небольшим количеством оценок. Пунктир — медианы.</p>{matrix.length?<ReactECharts option={matrixOption} style={{height:510}} notMerge/>:<Blank/>}</Card>
   <Card title="Наиболее частые проблемы"><div className="analyst-small-controls"><select value={problemMode} onChange={e=>setProblemMode(e.target.value as 'all'|'infra')}><option value="all">Все негативные характеристики</option><option value="infra">Инфраструктурные проблемы</option></select></div>{problemList.length?<ReactECharts option={problemOption} style={{height:Math.max(370,problemList.length*34)}}/>:<Blank/>}</Card>
   <Card title="Изменение восприятия между периодами"><p className="chart-caption">{data?.b?'Сравнение долей общей тональности отзывов.':'Укажите обе даты периода Б, чтобы включить сравнение.'}</p>{data?.b?<div className="sentiment-compare">{[data.a,data.b].map((part,i)=><div key={i}><strong>Период {i?'Б':'А'} · {n(part.kpi.reviews,0)} отзывов</strong><div className="sentiment-bar">{sentimentSeries(part).map(s=><div key={s.name} style={{width:s.percent+'%',background:s.color}} title={`${s.name}: ${n(s.percent)}%`} />)}</div></div>)}<div className="sentiment-legend">{sentimentSeries(data.a).map(s=><span key={s.name}><i style={{background:s.color}}/>{s.name}</span>)}</div><div className="table-scroll comparison-table"><table><thead><tr><th>Характеристика</th><th>А, % негатива</th><th>Б, % негатива</th><th>Изменение, п.п.</th></tr></thead><tbody>{data.comparison.map(r=><tr key={r.name}><td>{r.name}</td><td>{pct2(r.a_negative_percent)}%</td><td>{pct2(r.b_negative_percent)}%</td><td>{r.delta_pp==null?'—':(r.delta_pp>0?'+':'')+n(r.delta_pp)}</td></tr>)}</tbody></table></div></div>:<Blank text="Период Б не выбран"/>}</Card>
  </div>
  <Card title="Туристические объекты по уровню негативного восприятия"><p className="chart-caption">Отсортировано по доле негативных отзывов; менее 10 отзывов — малая выборка.</p><div className="table-scroll analyst-table"><table><thead><tr><th>Объект</th><th>Территория</th><th>Отзывы</th><th>Негативные</th><th>Доля негатива</th><th>Частая проблема</th></tr></thead><tbody>{table.map(o=><tr key={o.object_id}><td>{o.object_name}{o.low_sample?' ⚠':''}</td><td>{o.city_name}</td><td>{o.reviews}</td><td>{o.negative}</td><td>{n(o.negative_percent)}%</td><td>{o.main_problem||'—'}</td></tr>)}</tbody></table></div></Card>
  <Notes items={data?.notes}/>
 </div>
}
