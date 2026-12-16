export const html = `<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="https://unpkg.com/maplibre-gl@5.6.2/dist/maplibre-gl.css" integrity="sha256-Q8HYhrX98KrE5xNb1vhLgj2fSCg6ZIASZl+b5SwBOJ8=" crossorigin="">
<style>body,#map{margin:0;height:100vh;background:#EEF1F8}b{display:grid;place-items:center;width:30px;height:30px;border:3px solid white;border-radius:50% 50% 50% 0;transform:rotate(-45deg);background:#244EDB;color:white;box-shadow:0 2px 6px #244EDB33}i{transform:rotate(45deg);font:800 15px system-ui}.end{background:#141D32;color:white}.car{background:#244EDB} .vehicle{width:40px;height:40px;filter:drop-shadow(0 2px 3px #0006);z-index:3;pointer-events:none}.vehicle svg{display:block;width:100%;height:100%} .maplibregl-ctrl-attrib{font-size:11px;padding:2px 20px;line-height:15px}</style>
<div id="map">Carte indisponible. Vérifiez la connexion et WebGL 2.</div>
<script src="https://unpkg.com/maplibre-gl@5.6.2/dist/maplibre-gl.js" integrity="sha256-FSX5cSI9gfFp8EnxzlAIPm8WQ6prDqBxZlOlUNLVf8I=" crossorigin=""></script>
<script>
const send=x=>window.ReactNativeWebView?window.ReactNativeWebView.postMessage(JSON.stringify(x)):parent.postMessage(x,'*')
const container=document.getElementById('map')
let map, latest, previous='', pins=[], ready=false
let animation,vehicle
function play(motion,line){
  if(!motion || line.length<2){
    if(vehicle)vehicle.marker.remove()
    vehicle=null
    cancelAnimationFrame(animation)
    return
  }
  if(vehicle && vehicle.key===motion.key){
    vehicle.end=motion.end
    return
  }
  cancelAnimationFrame(animation)
  if(vehicle)vehicle.marker.remove()
  const box=document.createElement('div')
  box.className='vehicle'
  box.setAttribute('role','img')
  box.setAttribute('aria-label','Position simulée du conducteur')
  const bike=motion.category==='moto'
  const paint=motion.category==='taxi'?'#2164ae':'#141D32'
  box.innerHTML='<svg viewBox="0 0 40 40"><circle cx="20" cy="20" r="19" fill="#ffffff" stroke="#a4b9b4"/>'+
    (bike?'<path d="M20 7V33" stroke="#142f30" stroke-width="6" stroke-linecap="round"/><path d="M10 12H30" stroke="#141D32" stroke-width="4"/><ellipse cx="20" cy="21" rx="6" ry="9" fill="#1b8a77"/><circle cx="20" cy="16" r="5" fill="#ffb84a"/>':
    '<rect x="11" y="4" width="18" height="32" rx="6" fill="'+paint+'"/><path d="M13 11Q20 8 27 11L25 16H15Z M15 26H25L27 30H13Z" fill="#c7e8ed"/><path d="M13 8h4m6 0h4" stroke="#ffda76" stroke-width="2"/><path d="M13 33h4m6 0h4" stroke="#fa6755" stroke-width="2"/>')+'</svg>'
  const marker=new maplibregl.Marker({element:box}).setLngLat(line[0]).addTo(map)
  vehicle={marker,key:motion.key,end:motion.end}
  const distances=[0]
  const cos=Math.cos(line[0][1]*Math.PI/180)
  for(let i=1;i<line.length;i++){
    const a=line[i-1],b=line[i]
    distances.push(distances[i-1]+Math.hypot((b[0]-a[0])*cos,b[1]-a[1]))
  }
  let last=0
  const interval=window.matchMedia('(prefers-reduced-motion: reduce)').matches?1000:40
  function frame(time){
    if(time-last<interval){animation=requestAnimationFrame(frame);return}
    last=time
    const f=Math.min(1,Math.max(0,1-(vehicle.end-Date.now())/(motion.seconds*1000)))
    const target=f*distances[distances.length-1]
    let lo=1,hi=line.length-1
    while(lo<hi){const mid=(lo+hi)>>1;if(distances[mid]<target)lo=mid+1;else hi=mid}
    const a=line[lo-1],b=line[lo]
    const part=(target-distances[lo-1])/Math.max(1e-12,distances[lo]-distances[lo-1])
    marker.setLngLat([a[0]+(b[0]-a[0])*part,a[1]+(b[1]-a[1])*part])
    box.firstChild.style.transform='rotate('+(Math.atan2((b[0]-a[0])*cos,b[1]-a[1])*180/Math.PI-map.getBearing())+'deg)'
    if(f<1)animation=requestAnimationFrame(frame)
  }
  animation=requestAnimationFrame(frame)
}
function draw(data){
 latest=data
 if(!ready)return
 pins.forEach(pin=>pin.remove())
 pins=[]
 const bounds=new maplibregl.LngLatBounds()
 function marker(p,t,c){
   if(!p)return
   const element=document.createElement('div')
   const badge=document.createElement('b')
   badge.className=c
   const text=document.createElement('i')
   text.textContent=t
   badge.append(text)
   element.append(badge)
   const ll=[p.longitude,p.latitude]
   bounds.extend(ll)
   pins.push(new maplibregl.Marker({element,anchor:'bottom'}).setLngLat(ll).addTo(map))
 }
 const line=data.line
 play(data.motion,line)
 map.getSource('route').setData({type:'FeatureCollection',features:line.length>1?[{type:'Feature',properties:{},geometry:{type:'LineString',coordinates:line}}]:[]})
 data.points.forEach((p,i)=>marker(p,i===0?'A':i===data.points.length-1?'B':i,i===data.points.length-1?'end':''))
 data.heat?.forEach(p=>marker(p,p.requests,p.requests>=15?'car':'end'))
 data.nearby?.forEach(p=>marker(p,p.label.slice(0,1),'car'))
 marker(data.car,'C','car')
 marker(data.pending,'+','car')
 const key=JSON.stringify([data.motion?.key,data.nearby,data.heat,data.points,data.points.length ? !!data.car : data.car,!!line.length])
 if(key!==previous && !bounds.isEmpty()){
   line.forEach(ll=>bounds.extend(ll))
   map.fitBounds(bounds,{padding:48,maxZoom:16,duration:previous && !window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 450 : 0})
 }
 previous=key
 map.getCanvas().style.cursor=data.pick?'crosshair':''
}
window.addEventListener('message',e=>{if(e.source===parent&&e.data?.points)draw(e.data)})
try{
 if(!window.maplibregl)throw Error()
 container.textContent=''
 map=new maplibregl.Map({container,style:'https://tiles.openfreemap.org/styles/liberty',center:[-6.83,34.03],zoom:11,attributionControl:false,dragRotate:false})
 map.addControl(new maplibregl.AttributionControl({compact:false}))
 map.addControl(new maplibregl.NavigationControl({showCompass:false}),'top-right')
 map.on('error',()=>send({error:true}))
 map.on('load',()=>{
   // Keep labels and attribution intact. Recolour the base before adding the route.
   for(const layer of map.getStyle().layers){
     const id=layer.id.toLowerCase()
     if(layer.type==='background')map.setPaintProperty(layer.id,'background-color','#F3F5FA')
     if(layer.type==='fill' && !layer.paint?.['fill-pattern']){
       const fill=/water|ocean/.test(id)?'#C2D9F6':/park|wood|green/.test(id)?'#DEE9E8':
         /building/.test(id)?'#DFE4EF':'#EEF1F6'
       map.setPaintProperty(layer.id,'fill-color',fill)
     }
     if(layer.type==='line' && /road|motorway|highway|street/.test(id))
       map.setPaintProperty(layer.id,'line-color',/case|casing|outline/.test(id)?'#D2D9E6':'#FFFFFF')
   }
   map.addSource('route',{type:'geojson',data:{type:'FeatureCollection',features:[]}})
   for(const [id,color,width] of [['outline','#fff',9],['path','#244EDB',5]]){
     map.addLayer({id,type:'line',source:'route',layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':color,'line-width':width}})
   }
   ready=true
   if(latest)draw(latest)
   send({ready:true})
 })
 map.on('click',e=>{if(latest?.pick)send({tap:e.lngLat})})
 map.on('moveend',()=>send({center:map.getCenter()}))
 new ResizeObserver(()=>map.resize()).observe(container)
}catch{
 container.textContent='Carte indisponible. Vérifiez la connexion et WebGL 2.'
 send({error:true})
}
</script></html>`
