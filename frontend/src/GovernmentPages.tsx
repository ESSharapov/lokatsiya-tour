import {SortableTable} from './SortableTable';
import {blendedText} from './chartPresentation';
import {ResetFilters} from './ResetFilters';
import {useEffect,useMemo,useState,type ReactNode,type CSSProperties} from 'react';
import ReactECharts from './UnifiedChart';
import {MapPinned,MessageSquare,Star,ThumbsDown,Percent} from 'lucide-react';
import {api} from './api';
import type {Choice} from './types';
import {Card,Loading,Notes,useOptions,ExportButton,Field,Blank,Kpi} from './AnalystPages';
import {ChangeChart,SentimentComparison,fmt,percent,wrapLabel,type ReviewKPI,type AspectRow,type ComparisonRow} from './ComparisonCharts';
import TerritoryMap,{type TerritoryPoint} from './TerritoryMap';

export type GovernmentTab='interest_geography'|'priorities'|'sentiment_seasons';
const endpointByPage:Record<GovernmentTab,string>={interest_geography:'interest-geography',priorities:'priorities',sentiment_seasons:'sentiment-seasons'};
const blue='#3B82F6',green='#168A5B',red='#E65345',grey='#9CA3AF',gold='#F59E0B';
const seasons=['Зима','Весна','Лето','Осень'];
const moods=[{key:'positive',name:'Позитивные',color:green},{key:'neutral',name:'Нейтральные',color:grey},{key:'negative',name:'Негативные',color:red},{key:'mixed',name:'Смешанные',color:gold}] as const;
const pct=(v:number|null|undefined)=>v==null?'—':percent(v)+'%';
const base={animationDuration:260,textStyle:{fontFamily:'Arial,sans-serif'},tooltip:{trigger:'axis' as const,confine:true},grid:{left:55,right:35,top:50,bottom:45},xAxis:{axisLabel:{color:'#677789'}},yAxis:{axisLabel:{color:'#677789'},splitLine:{lineStyle:{color:'#edf0f3'}}}};
type CityRow=TerritoryPoint & {avg_rating:number,rating_share:number|null,positive:number,positive_percent:number|null,neutral:number,mixed:number,monthly:{month:string,count:number|null,observed_days:number}[],seasons:{season:string,count:number|null,percent:number|null}[]};
type Problem={name:string,reviews:number};
type MatrixRow={id:number,name:string,rating_count:number,reviews:number,positive:number,positive_percent:number|null,low_sample:boolean,sector:string};
type HeatRow={name:string,values:(number|null)[]};
type Priority=AspectRow & {city_id:number,city:string,reviews:number,review_share:number|null};
type MonthSentiment={month:string,observed_days:number,reviews:number,positive_percent:number|null,neutral_percent:number|null,negative_percent:number|null,mixed_percent:number|null};
type Aggregate={kpi:ReviewKPI,cities:CityRow[],aspects:AspectRow[],problems:Problem[],priority_rows:Priority[],problem_heatmap:HeatRow[],seasonal_problems:HeatRow[],seasonality:{month:string,count:number|null,observed_days:number,index:number|null}[],month_sentiment:MonthSentiment[],coverage_from:string|null,coverage_to:string|null};
type GovernmentData={a:Aggregate,b:Aggregate|null,comparison:ComparisonRow[],matrix:MatrixRow[],notes:string[]};

export function MultiField({label,allLabel,options,selected,onChange}:{label:string,allLabel:string,options:Choice[],selected:number[],onChange:(ids:number[])=>void}){
 return <div className="dynamics-field"><span>{label}</span><select aria-label={label} value="" onChange={e=>{const id=Number(e.target.value);if(id&&!selected.includes(id))onChange([...selected,id])}}><option value="">{selected.length?`Выбрано: ${selected.length}`:allLabel}</option>{options.filter(o=>!selected.includes(o.id)).map(o=><option key={o.id} value={o.id}>{o.name}</option>)}</select>{selected.length>0&&<div className="selected-categories">{selected.map(id=><button type="button" key={id} onClick={()=>onChange(selected.filter(i=>i!==id))} title="Убрать">{options.find(x=>x.id===id)?.name||id} ×</button>)}<button type="button" onClick={()=>onChange([])}>Очистить</button></div>}</div>;
}
export function Table({head,children,large=false}:{head:string[],children:ReactNode,large?:boolean}){return <SortableTable head={head} className={'table-scroll government-table '+(large?'government-table-large':'')}>{children}</SortableTable>}
export function HorizontalBars({rows,unit,labelWidth=185,onSelect,selectedId,limitHeight=false,decimals=0}:{rows:{name:string,value:number|null,id?:number}[],unit:string,labelWidth?:number,onSelect?:(id:number)=>void,selectedId?:number|null,limitHeight?:boolean,decimals?:number}){
 if(!rows.length||!rows.some(r=>r.value!=null))return <Blank/>;
 const isPercent=unit.includes('%');const max=Math.max(1,...rows.map(r=>r.value??0));
 const f=(v:number|null|undefined)=>v==null?'—':isPercent?pct(v):decimals?percent(v):fmt(v);
 const widthChars=Math.max(16,Math.floor(labelWidth/7.4));
 const rowHeight=Math.max(30,...rows.map(r=>wrapLabel(r.name,widthChars).split('\n').length*15+11));
 const option={...base,tooltip:{trigger:'axis',confine:true,valueFormatter:(v:number|null)=>f(v)},grid:{left:labelWidth+12,right:80,top:12,bottom:35},xAxis:{type:'value',min:0,max:isPercent?Math.max(1,max*1.12):Math.ceil(max*1.12),axisLabel:{formatter:(v:number)=>isPercent?fmt(v,1)+'%':fmt(v)}},yAxis:{type:'category',inverse:true,data:rows.map(r=>r.name),axisLabel:{width:labelWidth,overflow:'break',interval:0,fontSize:11,lineHeight:14,formatter:(v:string)=>wrapLabel(v,widthChars)},axisTick:{show:false},axisLine:{show:false}},series:[{type:'bar',name:unit,barMaxWidth:23,data:rows.map(r=>({value:r.value,itemStyle:{color:selectedId!=null&&r.id===selectedId?'#BE3205':blue}})),label:{show:true,position:'right',fontSize:11,formatter:(p:{value:number|null})=>p.value==null?'':f(p.value)}}]};
 return <div className={'wide-chart-scroll '+(limitHeight?'government-chart-limit':'')} style={limitHeight?{height:Math.min(495,Math.max(220,rows.length*rowHeight+55))}:undefined}><ReactECharts option={option} style={{height:Math.max(220,rows.length*rowHeight+55),minWidth:Math.max(410,labelWidth+260)}} notMerge onEvents={onSelect?{click:(p:{dataIndex:number})=>{const id=rows[p.dataIndex]?.id;if(id!=null)onSelect(id)}}:undefined}/></div>;
}
export function HeatTable({columns,rows,isPercent=false,unit='Количество отзывов'}:{columns:string[],rows:HeatRow[],isPercent?:boolean,unit?:string}){
 if(!rows.length||!columns.length||!rows.some(r=>r.values.some(v=>v!=null)))return <Blank/>;
 const maximum=isPercent?100:Math.max(1,...rows.flatMap(r=>r.values.map(v=>v??0)));
 const show=(v:number|null)=>v==null?'—':isPercent?pct(v):fmt(v);
 return <><div className="heat-scroll" style={{'--heat-natural-height':`${Math.min(540, Math.max(100,rows.length*38+46))}px`} as CSSProperties}><table className="government-heat"><thead><tr><th> </th>{columns.map(c=><th key={c}>{c}</th>)}</tr></thead><tbody>{rows.map(r=><tr key={r.name}><th scope="row">{r.name}</th>{columns.map((c,i)=>{const v=r.values[i]??null;const level=v==null?0:Math.min(1,v/maximum);return <td key={c} title={`${r.name} · ${c}: ${show(v)}${v==null?' (нет данных)':''}`} style={{background:v==null?'#F3F4F6':`rgba(59,130,246,${.06+.88*level})`,color:v==null?'#23364D':blendedText([59,130,246],.06+.88*level)}}>{show(v)}</td>})}</tr>)}</tbody></table></div><div className="heat-legend"><span>0</span><i/><span>{show(maximum)}</span><span>{unit} · — нет данных</span></div></>;
}
function MonthlyInterest({cities}:{cities:CityRow[]}){
 if(!cities.length)return <Blank/>;
 const months=cities[0].monthly.map(r=>r.month);const order=[...cities].sort((a,b)=>b.reviews-a.reviews||a.name.localeCompare(b.name));
 if(!order.some(c=>c.monthly.some(m=>m.count!==null)))return <Blank/>;
 const colors=['#3B82F6','#1E40AF','#0EA5E9','#60A5FA','#475569','#0369A1','#93C5FD','#2563EB','#0891B2','#6D91BE','#155E75','#64748B'];
 const option={...base,legend:{type:'scroll',top:3,selected:Object.fromEntries(order.map((c,i)=>[c.name,i<5]))},grid:{left:55,right:25,top:48,bottom:months.length>24?75:50},xAxis:{type:'category',data:months,axisLabel:{rotate:months.length>16?35:0,fontSize:10}},yAxis:{type:'value',min:0,name:'Отзывы',axisLabel:{formatter:(v:number)=>fmt(v)}},dataZoom:months.length>24?[{type:'slider',start:0,end:100,bottom:3,height:18}]:[],series:order.map((c,i)=>({name:c.name,type:'line',connectNulls:false,symbol:'circle',symbolSize:5,itemStyle:{color:colors[i%colors.length]},lineStyle:{type:i%2?'dashed':'solid'},label:{show:months.length<=12,position:'top',fontSize:10,formatter:(p:{value:number|null})=>p.value==null?'':fmt(p.value)},data:c.monthly.map(r=>r.count)}))};
 return <><p className="chart-caption">По умолчанию показаны до пяти территорий с наибольшим количеством отзывов; остальные доступны в легенде.</p><ReactECharts option={option} style={{height:400}} notMerge/></>;
}
export function TerritoryMatrix({rows}:{rows:MatrixRow[]}){
 const points=rows.filter(r=>r.positive_percent!=null&&r.rating_count>0);
 if(!points.length)return <Blank/>;
 const median=(values:number[])=>{const a=[...values].sort((a,b)=>a-b),mid=Math.floor(a.length/2);return a.length%2?a[mid]:(a[mid-1]+a[mid])/2};
 const midX=median(points.map(r=>r.positive_percent!)),midY=median(points.map(r=>r.rating_count));
 const minY=Math.pow(10,Math.floor(Math.log10(Math.min(...points.map(r=>r.rating_count)))));
 const maxRating=Math.max(...points.map(r=>r.rating_count)),step=maxRating<=1000?100:maxRating<=10000?1000:5000;
 const maxY=Math.max(minY*1.1,Math.ceil(maxRating/step)*step);
 const sectors=[{name:'Малозаметные',color:'rgba(239,68,68,.18)',x0:0,x1:midX,y0:minY,y1:midY},{name:'Скромные',color:'rgba(34,197,94,.18)',x0:midX,x1:100,y0:minY,y1:midY},{name:'Известные',color:'rgba(245,158,11,.18)',x0:0,x1:midX,y0:midY,y1:maxY},{name:'Особые',color:'rgba(59,130,246,.18)',x0:midX,x1:100,y0:midY,y1:maxY}];
 const option={...base,grid:{left:98,right:35,top:34,bottom:70},tooltip:{trigger:'item',confine:true,renderMode:'richText',formatter:(p:{data:{row:MatrixRow}})=>{const r=p.data.row;return `${r.name}\nОценки: ${fmt(r.rating_count)}\nПоложительных отзывов: ${fmt(r.positive)} из ${fmt(r.reviews)}\nДоля позитива: ${pct(r.positive_percent)}\nСектор: ${r.sector}${r.low_sample?'\nМалая выборка':''}`}},xAxis:{type:'value',min:0,max:100,name:'Доля положительных отзывов, %',nameLocation:'middle',nameGap:37},yAxis:{type:'log',logBase:10,min:minY,max:maxY,name:'Количество оценок',nameLocation:'middle',nameGap:67,axisLabel:{formatter:(v:number)=>fmt(v)},minorTick:{show:false}},series:[{type:'scatter',symbolSize:11,data:points.map(r=>({name:r.name,row:r,value:[r.positive_percent,r.rating_count],itemStyle:{color:r.low_sample?grey:blue},label:{show:false}})),emphasis:{label:{show:false}},markArea:{silent:true,label:{show:true,position:'insideTop',fontSize:11,fontWeight:'bold',color:'#334155'},data:sectors.map(q=>[{name:q.name,itemStyle:{color:q.color,borderWidth:0},xAxis:q.x0,yAxis:q.y0},{xAxis:q.x1,yAxis:q.y1}])},markLine:{silent:true,symbol:'none',lineStyle:{type:'dashed',width:1.6,color:'#64748b'},label:{show:true,formatter:'Медиана',color:'#475569'},data:[{xAxis:midX},{yAxis:midY}]}}]};
 return <ReactECharts option={option} style={{height:470}} notMerge/>;
}
export function AspectBars({rows}:{rows:AspectRow[]}){
 const [mode,setMode]=useState<'percent'|'count'>('percent');
 if(!rows.length)return <Blank/>;
 const isPercent=mode==='percent';const values=(r:AspectRow,key:'positive'|'neutral'|'negative')=>isPercent?100*r[key]/r.total:r[key];
 const rowHeight=Math.max(32,...rows.map(r=>wrapLabel(r.name,27).split('\n').length*15+10));
 const option={...base,legend:{bottom:0},tooltip:{trigger:'axis',confine:true,valueFormatter:(v:number)=>isPercent?pct(v):fmt(v)},grid:{left:232,right:35,top:15,bottom:52},xAxis:{type:'value',min:0,max:isPercent?100:undefined,axisLabel:{formatter:(v:number)=>isPercent?fmt(v,0)+'%':fmt(v)}},yAxis:{type:'category',inverse:true,data:rows.map(r=>r.name),axisLabel:{width:218,overflow:'break',interval:0,lineHeight:14,fontSize:11,formatter:(v:string)=>wrapLabel(v,27)}},series:[{key:'positive',name:'Положительная',color:green},{key:'neutral',name:'Нейтральная',color:grey},{key:'negative',name:'Отрицательная',color:red}].map(s=>({name:s.name,type:'bar',stack:'total',barMaxWidth:23,itemStyle:{color:s.color},data:rows.map(r=>values(r,s.key as 'positive'|'neutral'|'negative')),label:{show:true,position:'inside',fontSize:10,color:'#FFFFFF',formatter:(p:{value:number})=>isPercent?(p.value>=14?pct(p.value):''):(p.value>=Math.max(2,...rows.map(r=>r.total*.12))?fmt(p.value):'')}}))};
 return <><div className="analyst-small-controls"><select aria-label="Показатель тональности характеристик" value={mode} onChange={e=>setMode(e.target.value as 'percent'|'count')}><option value="percent">Доля, %</option><option value="count">Количество наблюдений</option></select></div><div className="wide-chart-scroll government-chart-limit" style={{height:Math.min(495,Math.max(270,rows.length*rowHeight+75))}}><ReactECharts option={option} style={{minWidth:520,height:Math.max(270,rows.length*rowHeight+75)}} notMerge/></div></>;
}
function SentimentTrend({a}:{a:Aggregate}){
 const rows=a.month_sentiment;
 if(!rows.some(r=>r.reviews>0))return <Blank/>;
 const option={...base,legend:{top:3,type:'scroll'},grid:{left:55,right:28,top:46,bottom:rows.length>24?75:45},tooltip:{trigger:'axis',confine:true,valueFormatter:(v:number|null)=>pct(v)},xAxis:{type:'category',data:rows.map(r=>r.month),axisLabel:{rotate:rows.length>16?35:0,fontSize:10}},yAxis:{type:'value',min:0,max:100,axisLabel:{formatter:'{value}%'}},dataZoom:rows.length>24?[{type:'slider',start:0,end:100,bottom:3,height:18}]:[],series:moods.map(m=>({name:m.name,type:'line',symbol:'circle',symbolSize:5,connectNulls:false,itemStyle:{color:m.color},data:rows.map(r=>r[`${m.key}_percent`]),label:{show:rows.length<=12,position:'top',fontSize:10,formatter:(p:{value:number|null})=>p.value==null?'':pct(p.value)}}))};
 return <><p className="chart-caption">Доли четырёх типов тональности в отзывах периода А. Пропуски — месяцы без отзывов.</p><ReactECharts option={option} style={{height:390}} notMerge/></>;
}
function SeasonProfile({a}:{a:Aggregate}){
 const rows=a.seasonality;
 if(!rows.some(r=>r.index!=null))return <Blank text="Недостаточно данных для индекса сезонности"/>;
 const option={...base,grid:{left:55,right:25,top:25,bottom:45},tooltip:{trigger:'axis',confine:true,renderMode:'richText',formatter:(p:{dataIndex:number}[])=>{const r=rows[p[0]?.dataIndex];return r?`${r.month}\nОтзывы: ${fmt(r.count)}\nДней наблюдения: ${fmt(r.observed_days)}\nИндекс: ${r.index==null?'—':pct(r.index)}`:''}},xAxis:{type:'category',data:rows.map(r=>r.month.slice(0,3))},yAxis:{type:'value',min:0,name:'Индекс, %',axisLabel:{formatter:'{value}%'}},series:[{type:'bar',name:'Индекс сезонности',barMaxWidth:25,itemStyle:{color:blue,borderRadius:[3,3,0,0]},data:rows.map(r=>r.index),label:{show:true,position:'top',fontSize:10,formatter:(p:{value:number|null})=>p.value==null?'':pct(p.value)},markLine:{silent:true,symbol:'none',lineStyle:{type:'dashed',color:'#64748b'},label:{formatter:'100%'},data:[{yAxis:100}]}}]};
 return <><p className="chart-caption">100% — средняя дневная интенсивность отзывов за период А. Пустой месяц — нет покрытия данных.</p><ReactECharts option={option} style={{height:390}} notMerge/></>;
}

function GeographyContent({a}:{a:Aggregate}){
 const [metric,setMetric]=useState<'ratings'|'reviews'>('ratings'),[selected,setSelected]=useState<number|null>(null);
 const rank=[...a.cities].sort((a,b)=>b[metric]-a[metric]||a.name.localeCompare(b.name));
 const metricLabel=metric==='ratings'?'Количество оценок':'Количество отзывов';
 return <><div className="dynamics-summary"><Kpi label="Территорий" value={fmt(a.cities.length)}><MapPinned size={17}/></Kpi><Kpi label="Объектов" value={fmt(a.cities.reduce((s,c)=>s+c.objects,0))}/><Kpi label="Оценок за всё время" value={fmt(a.cities.reduce((s,c)=>s+c.ratings,0))}><Star size={17}/></Kpi><Kpi label="Отзывов за период" value={fmt(a.kpi.reviews)}><MessageSquare size={17}/></Kpi></div>
 <div className="dynamics-grid">
  <Card title="География интереса"><p className="chart-caption">Маркер — населённый пункт, размер — {metricLabel.toLowerCase()}. Серый — нулевое значение. Нажатие выделяет территорию в рейтинге.</p>{a.cities.length?<div className="map-frame"><TerritoryMap points={a.cities} metric={metric} selectedId={selected} onSelect={setSelected}/></div>:<Blank/>}</Card>
  <Card title="Территории — лидеры интереса"><div className="analyst-small-controls"><select aria-label="Показатель интереса территорий" value={metric} onChange={e=>setMetric(e.target.value as 'ratings'|'reviews')}><option value="ratings">Количество оценок</option><option value="reviews">Количество отзывов</option></select></div><HorizontalBars rows={rank.map(c=>({name:c.name,value:c[metric],id:c.id}))} unit={metricLabel} onSelect={setSelected} selectedId={selected} limitHeight/></Card>
 </div>
 <Card title="Динамика пользовательского интереса по месяцам"><MonthlyInterest cities={a.cities}/></Card>
 <Card title="Концентрация интереса"><p className="chart-caption">Доля накопленных оценок территории в общем количестве оценок выбранных территорий.</p><HorizontalBars rows={a.cities.map(c=>({name:c.name,value:c.rating_share}))} unit="Доля оценок, %" limitHeight/></Card>
 <Card title="Сводные показатели территорий">{rank.length?<Table head={['Территория','Объекты','Оценки за всё время','Отзывы','Средний рейтинг','Доля позитива','Доля негатива','Доля оценок']} large>{rank.map(c=><tr key={c.id} className={selected===c.id?'government-selected':''}><td>{c.name}</td><td>{fmt(c.objects)}</td><td>{fmt(c.ratings)}</td><td>{fmt(c.reviews)}</td><td>{percent(c.avg_rating)}</td><td>{pct(c.positive_percent)}</td><td>{pct(c.negative_percent)}</td><td>{pct(c.rating_share)}</td></tr>)}</Table>:<Blank/>}</Card></>;
}
function PrioritiesContent({data}:{data:GovernmentData}){
 const a=data.a;
 return <><div className="dynamics-summary"><Kpi label="Территорий" value={fmt(a.cities.length)}><MapPinned size={17}/></Kpi><Kpi label="Отзывов за период" value={fmt(a.kpi.reviews)}><MessageSquare size={17}/></Kpi><Kpi label="Отзывы с отрицательными характеристиками" value={fmt(a.cities.reduce((s,c)=>s+c.problem_reviews,0))}><ThumbsDown size={17}/></Kpi><Kpi label="Доля негативных отзывов" value={pct(a.kpi.negative_percent)}><Percent size={17}/></Kpi></div>
 <div className="dynamics-grid">
  <Card title="География проблем"><p className="chart-caption">Размер маркера — число уникальных отзывов с хотя бы одной отрицательной характеристикой. Серый — таких отзывов нет. Маркер — центр выбранных объектов территории.</p>{a.cities.length?<div className="map-frame"><TerritoryMap points={a.cities} metric="problem_reviews"/></div>:<Blank/>}</Card>
  <Card title="Наиболее частые проблемы"><p className="chart-caption">Количество уникальных отзывов с отрицательным упоминанием каждой характеристики. Действуют фильтры темы и характеристики.</p><HorizontalBars rows={a.problems.map(p=>({name:p.name,value:p.reviews}))} unit="Уникальные отзывы" labelWidth={220} limitHeight/></Card>
  <Card title="Матрица «Интерес × позитив»"><p className="chart-caption">Каждая точка — населённый пункт. Все накопленные оценки и все доступные отзывы независимо от фильтров. Логарифмическая шкала по вертикали; пунктир — медианы.</p><TerritoryMatrix rows={data.matrix}/></Card>
  <Card title="Сильные и слабые стороны"><p className="chart-caption">Тематическая тональность характеристик выбранных территорий и объектов.</p><AspectBars rows={a.aspects}/></Card>
 </div>
 <Card title="Территории × проблемы"><p className="chart-caption">Уникальные отзывы с отрицательным упоминанием характеристики по населённым пунктам. Ноль — проблема не упоминалась в выбранных отзывах.</p><HeatTable columns={a.problems.map(p=>p.name)} rows={a.problem_heatmap}/></Card>
 <Card title="Приоритеты развития"><p className="chart-caption">Рейтинг территориальных проблем по частоте. Доля негатива характеристики — отрицательные наблюдения среди всех наблюдений по этой характеристике; доля отзывов с проблемой — от всех отзывов территории.</p>{a.priority_rows.length?<Table head={['Территория','Характеристика','Отзывы с проблемой','Наблюдения по характеристике','Доля негатива характеристики','Доля отзывов с проблемой']} large>{a.priority_rows.map(r=><tr key={`${r.city_id}-${r.name}`}><td>{r.city}</td><td>{r.name}</td><td>{fmt(r.reviews)}</td><td>{fmt(r.total)}</td><td>{pct(r.negative_percent)}</td><td>{pct(r.review_share)}</td></tr>)}</Table>:<Blank/>}</Card></>;
}
function SeasonsContent({data}:{data:GovernmentData}){
 const [mode,setMode]=useState<'count'|'percent'>('percent');const a=data.a;
 return <><div className="dynamics-summary"><Kpi label="Отзывов · А" value={fmt(a.kpi.reviews)}><MessageSquare size={17}/></Kpi><Kpi label="Доля позитива · А" value={a.kpi.reviews?pct(100*a.kpi.positive/a.kpi.reviews):'—'}/><Kpi label="Доля негатива · А" value={pct(a.kpi.negative_percent)}/><Kpi label="Отзывов · Б" value={fmt(data.b?.kpi.reviews)}/></div>
 <div className="dynamics-grid"><Card title="Динамика общей тональности отзывов"><SentimentTrend a={a}/></Card><Card title="Месячный профиль и индекс сезонности"><SeasonProfile a={a}/></Card></div>
 <div className="dynamics-grid"><Card title="Территории × сезоны"><div className="analyst-small-controls"><select aria-label="Показатель сезонности территорий" value={mode} onChange={e=>setMode(e.target.value as 'count'|'percent')}><option value="percent">Доля отзывов территории, %</option><option value="count">Количество отзывов</option></select></div><p className="chart-caption">Период А. Доли рассчитаны внутри каждой территории.</p><HeatTable columns={seasons} rows={a.cities.map(c=>({name:c.name,values:c.seasons.map(s=>s[mode])}))} isPercent={mode==='percent'} unit={mode==='percent'?'Доля отзывов, %':'Количество отзывов'}/></Card>
 <Card title="Проблемы × сезоны"><p className="chart-caption">Период А. Уникальные отзывы с отрицательным упоминанием каждой характеристики по сезонам.</p><HeatTable columns={seasons} rows={a.seasonal_problems}/></Card></div>
 <Card title="Сравнение восприятия между периодами"><p className="chart-caption">{data.b?'Сравнение периода Б с периодом А.':'Укажите обе даты периода Б, чтобы включить сравнение.'}</p><SentimentComparison a={data.a} b={data.b}/></Card>
 <Card title="Изменение доли негатива по характеристикам"><p className="chart-caption">Изменение доли негативных упоминаний по характеристикам (Б − А), в процентных пунктах.</p><ChangeChart a={data.a} b={data.b} comparison={data.comparison}/></Card></>;
}

export default function GovernmentPage({page}:{page:GovernmentTab}){
 const {choices,extra}=useOptions(),[cities,setCities]=useState<number[]>([]),[categories,setCategories]=useState<number[]>([]),[objects,setObjects]=useState<number[]>([]);
 const [from,setFrom]=useState('2025-01-01'),[to,setTo]=useState('2025-12-31'),[fromB,setFromB]=useState(''),[toB,setToB]=useState(''),[topic,setTopic]=useState(''),[characteristic,setCharacteristic]=useState('');
 const [data,setData]=useState<GovernmentData|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const geography=page==='interest_geography',priorities=page==='priorities',seasonal=page==='sentiment_seasons';
 const endpoint=endpointByPage[page];
 const availableObjects=choices.objects.filter(o=>!cities.length||(o.city_id!=null&&cities.includes(o.city_id)));
 const invalid=!from||!to||from>to||(seasonal&&((!!fromB!==!!toB)||(!!fromB&&fromB>toB)));
 const qs=useMemo(()=>{const q=new URLSearchParams({date_from:from,date_to:to});if(cities.length)q.set('city_ids',cities.join(','));if(geography&&categories.length)q.set('category_ids',categories.join(','));if(priorities&&objects.length)q.set('object_ids',objects.join(','));if(seasonal&&fromB&&toB){q.set('compare_from',fromB);q.set('compare_to',toB)}if(!geography&&topic)q.set('topic',topic);if(!geography&&characteristic)q.set('characteristic',characteristic);return q.toString()},[cities,categories,objects,from,to,fromB,toB,topic,characteristic,geography,priorities,seasonal]);
 useEffect(()=>{if(invalid){setError('Проверьте даты выбранных периодов');setData(null);setBusy(false);return}let active=true;setBusy(true);setError('');api<GovernmentData>('/government/'+endpoint+'?'+qs).then(d=>{if(active)setData(d)}).catch(e=>{if(active){setData(null);setError(e.message)}}).finally(()=>{if(active)setBusy(false)});return()=>{active=false}},[endpoint,qs,invalid]);
 return <div className="dynamics-page analyst-page government-page">
  <div className="government-toolbar">
   <MultiField label="Территории" allLabel="Вся область" options={choices.cities} selected={cities} onChange={ids=>{setCities(ids);setObjects(old=>old.filter(id=>!ids.length||ids.includes(choices.objects.find(o=>o.id===id)?.city_id??-1)))}}/>
   {geography&&<MultiField label="Категории объектов" allLabel="Все категории" options={extra.categories} selected={categories} onChange={setCategories}/>}
   {priorities&&<MultiField label="Объекты" allLabel="Все объекты" options={availableObjects} selected={objects} onChange={setObjects}/>}
   <Field label={seasonal?'Период А · с':'Период с'}><input type="date" value={from} onChange={e=>setFrom(e.target.value)}/></Field>
   <Field label={seasonal?'Период А · по':'Период по'}><input type="date" value={to} onChange={e=>setTo(e.target.value)}/></Field>
   {seasonal&&<><Field label="Период Б · с"><input type="date" value={fromB} onChange={e=>setFromB(e.target.value)}/></Field><Field label="Период Б · по"><input type="date" value={toB} onChange={e=>setToB(e.target.value)}/></Field></>}
   {!geography&&<><Field label="Тема"><select value={topic} onChange={e=>{setTopic(e.target.value);setCharacteristic('')}}><option value="">Все темы</option>{extra.topics.map(t=><option key={t}>{t}</option>)}</select></Field><Field label="Характеристика"><select value={characteristic} onChange={e=>setCharacteristic(e.target.value)}><option value="">Все характеристики</option>{extra.characteristics.map(c=><option key={c}>{c}</option>)}</select></Field></>}
   <ResetFilters/><ExportButton endpoint={'government/'+endpoint+'.xlsx'} qs={qs} name={'lokatsiya-tour-government-'+endpoint+'.xlsx'} disabled={busy||invalid||!data}/>
  </div>
  <Loading busy={busy} error={error}/>
  {data&&!invalid&&<>{geography?<GeographyContent a={data.a}/>:priorities?<PrioritiesContent data={data}/>:<SeasonsContent data={data}/>}<Notes items={data.notes}/></>}
  {!data&&!busy&&!error&&<Blank/>}
 </div>;
}
