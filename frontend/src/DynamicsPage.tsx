import {useEffect,useMemo,useState,type ReactNode} from 'react';
import ReactECharts from 'echarts-for-react';
import {Download,Info,TrendingUp,CalendarDays,Activity} from 'lucide-react';
import {api} from './api';
import type {FilterChoices} from './types';

type Monthly={month:string,count:number,observed_days:number};
type Season={month_number:number,month:string,count:number,observed_days:number,index:number|null};
type Topic={name:string,reviews:number,percent:number};
type Territory={id:'a'|'b',city_id:number|null,name:string,total_reviews:number,monthly:Monthly[],seasonality:Season[],max_month:string|null,max_index:number|null,min_month:string|null,min_index:number|null,topics:Topic[]};
type Comparison={topic:string,a_count:number,a_percent:number,b_count?:number,b_percent?:number};
type Data={date_from:string,date_to:string,coverage_from:string,coverage_to:string,series:Territory[],comparison:Comparison[],warnings:string[],method:string};
const blue='#3B82F6',otherBlue='#1D4ED8';
const number=(n:number|null|undefined)=>n==null?'—':n.toLocaleString('ru-RU',{maximumFractionDigits:1});
function optionBase(){return {animationDuration:250,tooltip:{trigger:'axis' as const},legend:{top:1,textStyle:{fontSize:12}},grid:{left:53,right:25,top:45,bottom:45},textStyle:{fontFamily:'Inter, Arial, sans-serif'},xAxis:{axisLabel:{color:'#64748b',fontSize:11},axisLine:{lineStyle:{color:'#dbe0e6'}}},yAxis:{axisLabel:{color:'#64748b'},splitLine:{lineStyle:{color:'#eef0f3'}}}}}
function Card({title,children}:{title:string,children:ReactNode}){return <section className="panel dynamics-card"><h2 className="panel-heading">{title}</h2>{children}</section>}
export default function DynamicsPage(){
 const [cities,setCities]=useState<FilterChoices['cities']>([]),[a,setA]=useState(''),[b,setB]=useState(''),[from,setFrom]=useState('2025-01-01'),[to,setTo]=useState('2025-12-31');
 const [data,setData]=useState<Data|null>(null),[busy,setBusy]=useState(false),[exporting,setExporting]=useState(false),[error,setError]=useState('');
 const qs=useMemo(()=>{const q=new URLSearchParams({date_from:from,date_to:to});if(a)q.set('city_a',a);if(b)q.set('city_b',b);return q.toString()},[a,b,from,to]);
 useEffect(()=>{api<FilterChoices>('/filters').then(x=>setCities(x.cities)).catch(e=>setError(e.message))},[]);
 useEffect(()=>{if(!from||!to||from>to){setData(null);setError('Проверьте даты выбранного периода');return}let active=true;setBusy(true);api<Data>('/territory-dynamics?'+qs).then(d=>{if(active){setData(d);setError('')}}).catch(e=>{if(active){setData(null);setError(e.message)}}).finally(()=>{if(active)setBusy(false)});return()=>{active=false}},[qs,from,to]);
 async function exportExcel(){setExporting(true);setError('');try{const r=await fetch('/api/export/territory-dynamics.xlsx?'+qs,{credentials:'same-origin'});if(!r.ok)throw new Error('Не удалось сформировать Excel');const blob=await r.blob();const url=URL.createObjectURL(blob);const link=document.createElement('a');link.href=url;link.download='lokatsiya-tour-dynamics.xlsx';document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),2000)}catch(e){setError((e as Error).message)}finally{setExporting(false)}}
 const two=(data?.series.length||0)>1;
 const monthData=data?.series[0]?.monthly.map(x=>x.month)||[];
 const monthlyOption={...optionBase(),tooltip:{trigger:'axis',valueFormatter:(v:number)=>`${number(v)} отзывов`},xAxis:{type:'category',data:monthData,axisLabel:{rotate:(monthData.length>12?45:0),color:'#64748b'}},yAxis:{type:'value',min:0,name:'Отзывы',nameTextStyle:{color:'#64748b'},splitLine:{lineStyle:{color:'#edf0f2'}}},series:(data?.series||[]).map((s,i)=>({name:s.name,type:'line',symbol:'circle',symbolSize:6,smooth:.22,connectNulls:false,itemStyle:{color:i?otherBlue:blue},lineStyle:{width:3,type:i?'dashed':'solid'},label:{show:true,position:'top',fontSize:10,color:'#475569',formatter:(p:{value:number})=>number(p.value)},data:s.monthly.map(x=>x.count)}))};
 const monthNames=data?.series[0]?.seasonality.map(x=>x.month.slice(0,3))||[];
 const seasonOption={...optionBase(),tooltip:{trigger:'axis',formatter:(arr:Array<{seriesName:string,value:number|null,axisValue:string}>)=>arr.map(x=>`${x.seriesName}: ${x.value===null?'Нет данных':number(x.value)+'%'}`).join('<br/>')},xAxis:{type:'category',data:monthNames},yAxis:{type:'value',name:'Индекс, %',min:0,splitLine:{lineStyle:{color:'#edf0f2'}}},series:[...(data?.series||[]).map((s,i)=>({name:s.name,type:'bar',barMaxWidth:24,itemStyle:{color:i?otherBlue:blue,borderRadius:[3,3,0,0]},label:{show:true,position:'top',fontSize:10,color:'#475569',formatter:(p:{value:number|null})=>p.value==null?'':`${number(p.value)}%`},data:s.seasonality.map(x=>x.index)})),{name:'Средний уровень (100%)',type:'line',data:monthNames.map(()=>100),symbol:'none',lineStyle:{type:'dashed',width:1.5,color:'#64748b'},itemStyle:{color:'#64748b'}}]};
 const topicLabels=data?.comparison.map(x=>x.topic).reverse()||[];
 const comparisonOption={...optionBase(),grid:{left:175,right:75,top:45,bottom:40},tooltip:{trigger:'axis',axisPointer:{type:'shadow'},valueFormatter:(v:number)=>`${number(v)}%`},xAxis:{type:'value',min:0,axisLabel:{formatter:'{value}%',color:'#64748b'}},yAxis:{type:'category',data:topicLabels,axisLabel:{width:155,overflow:'truncate',fontSize:11,color:'#455369'}},series:[{name:data?.series[0]?.name||'Территория А',type:'bar',barMaxWidth:13,itemStyle:{color:blue},label:{show:true,position:'right',fontSize:10,color:'#475569',formatter:(p:{value:number})=>`${number(p.value)}%`},data:[...(data?.comparison||[])].reverse().map(x=>x.a_percent)},...(two?[{name:data?.series[1]?.name||'Территория Б',type:'bar',barMaxWidth:13,itemStyle:{color:otherBlue},label:{show:true,position:'right',fontSize:10,color:'#475569',formatter:(p:{value:number})=>`${number(p.value)}%`},data:[...(data?.comparison||[])].reverse().map(x=>x.b_percent||0)}]:[])]};
 return <div className="dynamics-page">
   <div className="dynamics-toolbar">
    <label className="dynamics-field"><span>Территория А</span><select value={a} onChange={e=>{setA(e.target.value);if(b===e.target.value)setB('')}}><option value="">Вся область</option>{cities.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
    <label className="dynamics-field"><span>Территория Б</span><select value={b} onChange={e=>setB(e.target.value)}><option value="">Не выбрана</option>{cities.filter(x=>String(x.id)!==a).map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
    <label className="dynamics-field"><span>Период с</span><input aria-label="Период с" type="date" value={from} onChange={e=>setFrom(e.target.value)}/></label>
    <label className="dynamics-field"><span>Период по</span><input aria-label="Период по" type="date" value={to} onChange={e=>setTo(e.target.value)}/></label>
    <button className="primary dynamics-export" disabled={exporting||busy||!data} onClick={exportExcel}><Download size={17}/>{exporting?'Формирование…':'Экспорт в Excel'}</button>
   </div>
   {error&&<div className="error-banner" role="alert">{error}</div>}
   <div className="dynamics-summary">
    {(data?.series||[]).map((s,i)=><div className="dynamics-stat" key={s.id}><div className="dynamics-stat-label"><Activity size={17} color={i?otherBlue:blue}/>{s.name}: отзывов за период</div><div className="dynamics-stat-number">{number(s.total_reviews)}</div></div>)}
    <div className="dynamics-stat"><div className="dynamics-stat-label"><TrendingUp size={17} color={blue}/>Максимальный индекс · А</div><div className="dynamics-stat-number">{number(data?.series[0]?.max_index)}{data?.series[0]?.max_index!=null?'%':''}</div><div className="dynamics-stat-note">{data?.series[0]?.max_month||'Недостаточно данных'}</div></div>
    <div className="dynamics-stat"><div className="dynamics-stat-label"><CalendarDays size={17} color={blue}/>Минимальный индекс · А</div><div className="dynamics-stat-number">{number(data?.series[0]?.min_index)}{data?.series[0]?.min_index!=null?'%':''}</div><div className="dynamics-stat-note">{data?.series[0]?.min_month||'Недостаточно данных'}</div></div>
   </div>
   {busy&&<div className="dynamics-loading">Обновление данных…</div>}
   <Card title="Динамика интереса по месяцам"><div className="chart-caption">Количество отзывов в выбранном периоде · {two?'сравнение территорий':'одна территория'}</div><ReactECharts option={monthlyOption} style={{width:'100%',height:390}} notMerge/></Card>
   <div className="dynamics-grid">
    <Card title="Месячный профиль и индекс сезонности"><div className="chart-caption">100% — средняя дневная интенсивность отзывов за выбранный период</div><ReactECharts option={seasonOption} style={{width:'100%',height:380}} notMerge/></Card>
    <Card title="Сравнение тематической структуры"><div className="chart-caption">Доля уникальных отзывов с темой, %; суммы по темам могут превышать 100%</div>{data?.comparison.length?<ReactECharts option={comparisonOption} style={{width:'100%',height:Math.max(380,topicLabels.length*31+105)}} notMerge/>:<div className="empty-chart">Нет тематических данных для периода</div>}</Card>
   </div>
   <div className="dynamics-notes"><Info size={18}/><div><strong>О методике</strong><p>Индекс доступен для любого выбранного периода, в том числе неполного месяца. Учитывается число календарных дней в пересечении с доступным периодом отзывов. Для короткого интервала он отражает относительную активность в выборке, а не устойчивую сезонность.</p>{data?.warnings.map((w,i)=><p key={i}>{w}</p>)}</div></div>
  </div>
}
