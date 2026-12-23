import { useEffect, useRef } from 'react'
import maplibregl, { type GeoJSONSource, type Map as MapLibreMap } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'

export type ObjectRow = { id: number; name: string; city_id: number; city: string; category_id: number; category: string; rating: number; rating_count: number; latitude: number; longitude: number }
export type Region = { name: string; rings: [number, number][][] }

const emptyFC = (): GeoJSON.FeatureCollection => ({type:'FeatureCollection', features:[]})

// Data source stores [latitude, longitude]; GeoJSON requires [longitude, latitude].
function polygonData(region: Region | null): GeoJSON.FeatureCollection {
  if (!region) return emptyFC()
  const coordinates = region.rings.filter(r => r.length >= 3).map(r => {
    const ring = r.map(([lat, lon]) => [lon,lat])
    if (ring[0][0] !== ring[ring.length-1][0] || ring[0][1] !== ring[ring.length-1][1]) ring.push([...ring[0]])
    return [ring]
  })
  return {type:'FeatureCollection',features: coordinates.length ? [{type:'Feature',properties:{name:region.name},geometry:{type:'MultiPolygon',coordinates}}] : []}
}
function pointData(objects: ObjectRow[]): GeoJSON.FeatureCollection {
  return {type:'FeatureCollection',features:objects.filter(o => Number.isFinite(o.latitude) && Number.isFinite(o.longitude)).map(o => ({
    type:'Feature',geometry:{type:'Point',coordinates:[o.longitude,o.latitude]},properties:{id:o.id,name:o.name,category:o.category,rating:o.rating,rating_count:o.rating_count}
  }))}
}
function fitRegion(map: MapLibreMap, region: Region | null) {
  if (!region) return
  const bounds = new maplibregl.LngLatBounds()
  region.rings.forEach(ring => ring.forEach(([lat,lon]) => bounds.extend([lon,lat])))
  if (!bounds.isEmpty()) map.fitBounds(bounds,{padding:24,maxZoom:8,duration:0})
}

const rasterStyle: maplibregl.StyleSpecification = {
  version:8,
  sources:{'osm':{type:'raster',tiles:['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],tileSize:256,attribution:'© OpenStreetMap contributors'}},
  layers:[{id:'osm',type:'raster',source:'osm'}]
}
export function ObjectMap({region,objects}:{region:Region|null;objects:ObjectRow[]}) {
  const containerRef=useRef<HTMLDivElement>(null)
  const mapRef=useRef<MapLibreMap|null>(null)
  const dataRef=useRef({region,objects})
  dataRef.current={region,objects}
  useEffect(() => {
    if (!containerRef.current) return
    const map=new maplibregl.Map({container:containerRef.current,style:rasterStyle,center:[60.5,57],zoom:6,attributionControl:false})
    mapRef.current=map
    map.addControl(new maplibregl.NavigationControl({showCompass:false}),'top-right')
    map.addControl(new maplibregl.AttributionControl({compact:true}),'bottom-right')
    let popup:maplibregl.Popup|null=null
    map.on('load',() => {
      map.addSource('region',{type:'geojson',data:polygonData(dataRef.current.region)})
      map.addLayer({id:'region-fill',type:'fill',source:'region',paint:{'fill-color':'#BE3205','fill-opacity':0.045}})
      map.addLayer({id:'region-border',type:'line',source:'region',paint:{'line-color':'#BE3205','line-width':2}})
      map.addSource('objects',{type:'geojson',data:pointData(dataRef.current.objects)})
      map.addLayer({id:'object-circles',type:'circle',source:'objects',paint:{
        'circle-color':'#BE3205','circle-opacity':0.77,'circle-stroke-color':'#fff','circle-stroke-width':1,
        'circle-radius':['min',24,['max',4,['+',3,['/',['sqrt',['max',0,['get','rating_count']]],9]]]]
      }})
      fitRegion(map,dataRef.current.region)
      map.on('mousemove','object-circles',e => {
        map.getCanvas().style.cursor='pointer'
        const f=e.features?.[0]
        if (!f || f.geometry.type!=='Point') return
        const p=f.properties || {}
        const coords=(f.geometry.coordinates as number[]).slice() as [number,number]
        const element=document.createElement('div')
        element.className='map-tooltip-content'
        for (const [label,value] of [['Название',p.name],['Категория',p.category],['Средняя оценка',Number(p.rating).toLocaleString('ru-RU',{maximumFractionDigits:2})],['Количество оценок',Number(p.rating_count).toLocaleString('ru-RU')]]) {
          const line=document.createElement('div');const strong=document.createElement('strong');strong.textContent=label+': ';line.append(strong,document.createTextNode(String(value??'')));element.appendChild(line)
        }
        if (!popup) popup=new maplibregl.Popup({closeButton:false,closeOnClick:false,offset:14,maxWidth:'310px'})
        popup.setLngLat(coords).setDOMContent(element).addTo(map)
      })
      map.on('mouseleave','object-circles',() => {map.getCanvas().style.cursor='';popup?.remove();popup=null})
    })
    return () => {popup?.remove();map.remove();mapRef.current=null}
  },[])
  useEffect(() => {
    const map=mapRef.current
    if (!map || !map.isStyleLoaded()) return
    (map.getSource('objects') as GeoJSONSource|undefined)?.setData(pointData(objects));
    (map.getSource('region') as GeoJSONSource|undefined)?.setData(polygonData(region))
  },[objects,region])
  return <section className="map-panel" aria-label="Карта туристических объектов">
    <div className="panel-heading"><h2>География интереса</h2><span>Точек: {objects.length}</span></div>
    <div className="map-canvas"><div ref={containerRef} className="maplibre-map" />
      <div className="map-legend"><strong>Количество оценок</strong>{[3000,1000,300,100,25].map((n,i)=><div key={n}><i style={{width:`${19-i*3}px`,height:`${19-i*3}px`,background:'#BE3205',opacity:.9-i*.12}} />{i===0?'≥ 3 000':i===1?'1 000–2 999':i===2?'300–999':i===3?'100–299':'< 100'}</div>)}</div>
    </div>
  </section>
}
