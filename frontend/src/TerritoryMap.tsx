import {useEffect,useRef} from 'react';
import maplibregl,{type Map as M} from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import {fmt,percent} from './ComparisonCharts';

export type TerritoryPoint={id:number,name:string,latitude:number,longitude:number,objects:number,ratings:number,reviews:number,negative:number,negative_percent:number|null,problem_reviews:number};
export type TerritoryMetric='ratings'|'reviews'|'problem_reviews';
const labels:Record<TerritoryMetric,string>={ratings:'Количество оценок',reviews:'Количество отзывов',problem_reviews:'Отзывы с отрицательными характеристиками'};
function updateData(map:M,points:TerritoryPoint[],metric:TerritoryMetric,selectedId:number|null){
 const src=map.getSource('territories') as maplibregl.GeoJSONSource|undefined;if(!src)return;
 const maximum=Math.max(1,...points.map(p=>p[metric]));
 src.setData({type:'FeatureCollection',features:points.filter(p=>Number.isFinite(p.latitude)&&Number.isFinite(p.longitude)).map(p=>({type:'Feature',properties:{...p,metric_label:labels[metric],metric_value:p[metric],selected:p.id===selectedId,radius:p[metric]?5+17*Math.sqrt(p[metric]/maximum):4,color:p[metric]?(metric==='problem_reviews'?'#E65345':'#3B82F6'):'#A5A5A5'},geometry:{type:'Point',coordinates:[p.longitude,p.latitude]}}))});
}
export default function TerritoryMap({points,metric,selectedId=null,onSelect}:{points:TerritoryPoint[],metric:TerritoryMetric,selectedId?:number|null,onSelect?:(id:number)=>void}){
 const container=useRef<HTMLDivElement>(null),map=useRef<M|null>(null);
 const current=useRef({points,metric,selectedId,onSelect});current.current={points,metric,selectedId,onSelect};
 useEffect(()=>{
  if(!container.current)return;
  const m=new maplibregl.Map({container:container.current,center:[60.4,57.5],zoom:5.7,style:{version:8,sources:{osm:{type:'raster',tiles:['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],tileSize:256,attribution:'© OpenStreetMap contributors'}},layers:[{id:'osm',type:'raster',source:'osm'}]}});
  map.current=m;let active=true;const popup=new maplibregl.Popup({closeButton:false,closeOnClick:false,maxWidth:'320px'});
  m.addControl(new maplibregl.NavigationControl({showCompass:false}),'top-right');
  m.on('load',()=>{
   if(!active)return;
   m.addSource('territories',{type:'geojson',data:{type:'FeatureCollection',features:[]}});
   m.addLayer({id:'territory-markers',type:'circle',source:'territories',paint:{'circle-radius':['get','radius'],'circle-color':['get','color'],'circle-opacity':.85,'circle-stroke-width':['case',['get','selected'],3,1],'circle-stroke-color':['case',['get','selected'],'#BE3205','#ffffff']}});
   fetch('/api/geojson').then(r=>r.ok?r.json():null).then(boundary=>{if(active&&boundary){m.addSource('region',{type:'geojson',data:boundary});m.addLayer({id:'region-outline',type:'line',source:'region',paint:{'line-color':'#BE3205','line-width':2.2}},'territory-markers')}}).catch(()=>{});
   function show(f:maplibregl.MapGeoJSONFeature|undefined){
    if(!f)return;
    const p=f.properties;const content=document.createElement('div');content.className='map-tooltip';
    const name=document.createElement('strong');name.textContent=String(p.name);content.append(name);
    const rows=[['Объекты',fmt(Number(p.objects))],['Оценки за всё время',fmt(Number(p.ratings))],['Отзывы за период',fmt(Number(p.reviews))]];
    if(current.current.metric==='problem_reviews')rows.push(['Отзывы с отрицательными характеристиками',fmt(Number(p.problem_reviews))],['Негативные отзывы',fmt(Number(p.negative))],['Доля негативных отзывов',Number(p.reviews)?percent(Number(p.negative_percent))+'%':'—']);
    for(const [label,value] of rows){const row=document.createElement('div');row.textContent=`${label}: ${value}`;content.append(row)}
    popup.setLngLat((f.geometry as {type:string,coordinates:[number,number]}).coordinates).setDOMContent(content).addTo(m);
   }
   m.on('mouseenter','territory-markers',()=>{m.getCanvas().style.cursor='pointer'});
   m.on('mousemove','territory-markers',e=>show(e.features?.[0]));
   m.on('mouseleave','territory-markers',()=>{m.getCanvas().style.cursor='';popup.remove()});
   m.on('click','territory-markers',e=>{const f=e.features?.[0];if(f){current.current.onSelect?.(Number(f.properties.id));show(f)}});
   updateData(m,current.current.points,current.current.metric,current.current.selectedId);
  });
  const observer=new ResizeObserver(()=>m.resize());observer.observe(container.current);
  return()=>{active=false;observer.disconnect();popup.remove();m.remove();map.current=null};
 },[]);
 useEffect(()=>{if(map.current?.getSource('territories'))updateData(map.current,points,metric,selectedId)},[points,metric,selectedId]);
 return <div ref={container} className="map-canvas" aria-label="Интерактивная карта населённых пунктов"/>;
}
