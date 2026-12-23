import { useEffect,useRef } from 'react';
import maplibregl,{type Map as M} from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import type {TouristObject} from './types';
import {CATEGORY_COLORS} from './types';

type Props={objects:TouristObject[]};
export default function MapPanel({objects}:Props){
 const ref=useRef<HTMLDivElement>(null),map=useRef<M|null>(null),points=useRef<TouristObject[]>([]);
 points.current=objects;
 useEffect(()=>{
  if(!ref.current)return;
  const m=new maplibregl.Map({container:ref.current,center:[60.4,57.5],zoom:5.7,style:{version:8,sources:{osm:{type:'raster',tiles:['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],tileSize:256,attribution:'© OpenStreetMap contributors'}},layers:[{id:'osm',type:'raster',source:'osm'}]}});
  map.current=m;m.addControl(new maplibregl.NavigationControl({showCompass:false}),'top-right');
  m.on('load',async()=>{
   try{
    const r=await fetch('/api/geojson');if(!r.ok)return;const boundary=await r.json();
    m.addSource('region',{type:'geojson',data:boundary});
    m.addLayer({id:'region-outline',type:'line',source:'region',paint:{'line-color':'#BE3205','line-width':2.2}});
   }catch(e){console.warn('Граница региона не загружена',e)}
   m.addSource('spots',{type:'geojson',data:{type:'FeatureCollection',features:[]}});
   m.addLayer({id:'spots-circle',type:'circle',source:'spots',paint:{
    'circle-radius':['interpolate',['linear'],['sqrt',['get','ratings']],0,4,50,5.5,300,7.5,1500,10,6000,14,35000,20],
    'circle-color':['match',['get','category'],'Природные объекты',CATEGORY_COLORS['Природные объекты'],'Культурные объекты',CATEGORY_COLORS['Культурные объекты'],'Архитектурные объекты',CATEGORY_COLORS['Архитектурные объекты'],'Развлекательные объекты',CATEGORY_COLORS['Развлекательные объекты'],'Религиозные объекты',CATEGORY_COLORS['Религиозные объекты'],'Научные объекты',CATEGORY_COLORS['Научные объекты'],'#BE3205'],
    'circle-opacity':0.85,'circle-stroke-width':1,'circle-stroke-color':'#ffffff','circle-stroke-opacity':0.8
   }});
   m.on('mouseenter','spots-circle',()=>m.getCanvas().style.cursor='pointer');
   m.on('mouseleave','spots-circle',()=>m.getCanvas().style.cursor='');
   m.on('click','spots-circle',(e)=>{
    const f=e.features?.[0];if(!f)return;
    const p=f.properties||{};
    const root=document.createElement('div');root.className='map-tooltip';
    for(const [key,value] of [['Название',p.name],['Категория',p.category],['Средняя оценка',p.rating],['Количество оценок',Number(p.ratings||0).toLocaleString('ru-RU')]]){
     const div=document.createElement('div');const strong=document.createElement('strong');strong.textContent=key+': ';div.append(strong,document.createTextNode(String(value??'')));root.appendChild(div)
    }
    new maplibregl.Popup({closeButton:true,maxWidth:'290px'}).setLngLat((f.geometry as {type:string,coordinates:[number,number]}).coordinates).setDOMContent(root).addTo(m);
   });
   updateData(m,points.current);
  });
  return()=>{m.remove();map.current=null}
 },[]);
 useEffect(()=>{if(map.current?.isStyleLoaded()) updateData(map.current,objects)},[objects]);
 return <div ref={ref} className="map-canvas" aria-label="Интерактивная карта туристических объектов"/>;
}
function updateData(m:M,objects:TouristObject[]){
 const src=m.getSource('spots') as maplibregl.GeoJSONSource|undefined;
 if(!src)return;
 src.setData({type:'FeatureCollection',features:objects.map(o=>({type:'Feature',properties:{name:o.object_name,category:o.category_name,rating:o.rating,ratings:o.rating_count},geometry:{type:'Point',coordinates:[o.longitude,o.latitude]}}))});
}
