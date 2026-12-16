import {backendUrl} from './backend'
import {illustration} from '../../../packages/contracts/src/art'
import {
  Phone,
  CarFront,
  CarTaxiFront,
  Motorbike,
  UsersRound,
  History,
  MessageCircle,
  UserRound,
  Gauge,
  Navigation,
  Clock3,
  CalendarDays,
  Star,
  Plus,
  PencilLine,
  MapPin,
  MapPinned,
  LocateFixed,
  ChevronDown,
  ChevronUp,
  ChevronRight,
  ChevronLeft,
  CheckCircle2,
  ArrowRight,
  Home,
  Circle,
  Square,
} from 'lucide-react'
export const glyph = (key: string) =>
  (
    ({
      phone: Phone,
      back: ChevronLeft,
      schedule: CalendarDays,
      Réserver: Navigation,
      Accueil: Home,
      Conducteur: CarFront,
      Covoiturage: UsersRound,
      Activité: History,
      Messages: MessageCircle,
      Profil: UserRound,
      Administration: Gauge,
      voiture: CarFront,
      taxi: CarTaxiFront,
      moto: Motorbike,
      locate: LocateFixed,
      recent: History,
      suggestion: MapPin,
      favorite: Star,
      edit: PencilLine,
      add: Plus,
      Maintenant: Clock3,
      Programmer: CalendarDays,
      'Choisir sur la carte': MapPinned,
      'Utiliser ma position': LocateFixed,
    }) as Record<string, typeof CarFront>
  )[key]
export const locationHint = (label: string) =>
  label === 'Départ'
    ? 'Adresse de départ'
    : label === 'Destination'
      ? 'Où souhaitez-vous aller ?'
      : label.startsWith('Étape') || label === 'Position du conducteur'
        ? 'Rechercher un lieu…'
        : undefined
import { useEffect, useRef, useState } from 'react'
import { html } from '../../../packages/contracts/src/map'
import {
  labels,
  type Kit,
  type MapData,
} from '../../../packages/contracts/src/Mobility'
import { createApi } from '@dini/contracts'
export const kit: Kit = {
  CarArt:({category,alternate})=><img alt="" width="64" height="40"
    src={'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(illustration(category).replace('#244EDB',alternate?'#476493':'#244EDB'))}/>,
  Slides:function OfferSlides({pages,index,select}){
    const ref=useRef<HTMLDivElement>(null)
    useEffect(()=>{
      const el=ref.current
      if(!el)return
      const align=()=>{el.scrollLeft=el.clientWidth*index}
      align()
      const observer=new ResizeObserver(align)
      observer.observe(el)
      return ()=>observer.disconnect()
    },[index])
    return <div className="offerSlides" role="region" aria-label="Offres des conducteurs" ref={ref}
      onScroll={e=>{
        const el=e.currentTarget
        const n=Math.round(el.scrollLeft/el.clientWidth)
        if(n>=0 && n<pages.length && Math.abs(el.scrollLeft-n*el.clientWidth)<2 && n!==index) select(n)
      }}>
      {pages.map((page,i)=><div key={i} inert={index!==i}>{page}</div>)}
    </div>
  },
  Proof: ({value,label,format})=><img alt={label||'Justificatif étudiant'} style={format==='driver'?{width:58,height:58,borderRadius:29,alignSelf:'center'}:format==='avatar'?{width:108,height:108,borderRadius:'50%',objectFit:'cover',alignSelf:'center'}:{width:'100%',maxHeight:format==='qr'?300:480,objectFit:'contain'}} src={'data:image/jpeg;base64,'+value}/>,
  pickProof: ()=>new Promise((resolve,reject)=>{
    const input=document.createElement('input')
    input.type='file'
    input.accept='image/jpeg,image/png'
    input.oncancel=()=>resolve(undefined)
    input.onchange=async()=>{
      const file=input.files?.[0]
      if(!file)return resolve(undefined)
      try{
        if(file.size>12000000 || !['image/jpeg','image/png'].includes(file.type))throw Error()
        const photo=await createImageBitmap(file)
        const canvas=document.createElement('canvas')
        const scale=Math.min(1,1600/Math.max(photo.width,photo.height))
        canvas.width=Math.round(photo.width*scale)
        canvas.height=Math.round(photo.height*scale)
        const ctx=canvas.getContext('2d')!
        ctx.fillStyle='#fff'
        ctx.fillRect(0,0,canvas.width,canvas.height)
        ctx.drawImage(photo,0,0,canvas.width,canvas.height)
        photo.close()
        resolve(canvas.toDataURL('image/jpeg',.84).split(',')[1])
      }catch{reject(Error('Choisissez une photo JPEG ou PNG de moins de 12 Mo.'))}
    }
    input.click()
  }),
  Box: ({ kind, children }) => (
    <div className={'dm ' + (kind || '')}>{children}</div>
  ),
  T: ({ kind, children }) =>
    kind === 'title' ? (
      <h1 className="title">{children}</h1>
    ) : (
      <div className={kind} role={kind === 'notice' ? 'status' : undefined}>
        {children}
      </div>
    ),
  Handle: function Handle({ closed, toggle }) {
    const start=useRef<number|null>(null)
    const swiped=useRef(false)
    return (
    <button
      className="handle"
      aria-expanded={!closed}
      aria-label={closed ? 'Afficher le panneau' : 'Réduire le panneau'}
      onPointerDown={e=>{
        start.current=e.clientY
        swiped.current=false
        e.currentTarget.setPointerCapture(e.pointerId)
      }}
      onPointerCancel={()=>{start.current=null}}
      onPointerUp={e=>{
        if(start.current===null)return
        const dy=e.clientY-start.current
        start.current=null
        swiped.current=Math.abs(dy)>24
        if(closed?dy< -24:dy>24)toggle()
      }}
      onClick={e=>{if(!e.detail || !swiped.current)toggle()}}
    >
      {closed ? (
        <>
          <ChevronUp size={18} /> Afficher le panneau
        </>
      ) : (
        <ChevronDown size={20} />
      )}
    </button>
  )},
  B: ({ children, on, disabled, primary, variant = '', note, expanded }) => {
    if(variant==='star')return <button className="ratingStar" disabled={disabled}
      aria-label={String(children)+' sur 5'} data-lit={!!primary} onClick={on}>
      <Star size={28} fill={primary?'currentColor':'none'} aria-hidden/>
    </button>
    const Icon = glyph(variant || String(children))
    const vehicle = ['taxi', 'voiture', 'moto'].includes(variant)
    return (
      <button
        type="button"
        disabled={disabled}
        aria-expanded={expanded}
        aria-pressed={variant==='weekDate' || vehicle || ['Maintenant','Programmer'].includes(String(variant || children)) ? !!primary : undefined}
        className={['action', variant, primary ? 'primary' : ''].join(' ')}
        onClick={on}
      >
        {vehicle ? <img width="72" height="40" alt="" src={'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(illustration(variant))}/> : Icon && <Icon aria-hidden size={18} />}
        <span>
          {children}
          {note && <small>{note}</small>}
        </span>
        {variant==="menu" && <ChevronRight size={20} aria-hidden/>}
        {expanded !== undefined && (expanded ? <ChevronUp size={22} aria-hidden/> : <ChevronDown size={22} aria-hidden/>)}
        {vehicle && primary && <CheckCircle2 size={20} />}
        {primary && !Icon && !vehicle && <ArrowRight size={19} />}
      </button>
    )
  },
  I: ({ value, label, set, keys, focus, type, presentation, translateHint }) => (
    <label className={locationHint(label) ? 'address' : ''}>
      {locationHint(label) &&
        (label === 'Destination' ? (
          <Square size={13} fill="currentColor" />
        ) : (
          <Circle size={15} strokeWidth={4} />
        ))}
      {presentation || label}
      <input
        type={type || 'text'}
        placeholder={translateHint && locationHint(label) ? translateHint(locationHint(label)!) : locationHint(label)}
        autoComplete={locationHint(label) ? 'off' : undefined}
        value={value}
        onFocus={focus}
        onClick={focus}
        onChange={(e) => set(e.target.value)}
        onKeyDown={(e) => {
          if (keys?.(e.key)) e.preventDefault()
        }}
      />
    </label>
  ),
  Map: function City({ data, event }) {
    const ref = useRef<HTMLIFrameElement>(null)
    const send = () => ref.current?.contentWindow?.postMessage(data, '*')
    useEffect(() => {
      const listener = (e: MessageEvent) => {
        if (e.source === ref.current?.contentWindow) {
          if (e.data.ready) send()
          else event(e.data)
        }
      }
      window.addEventListener('message', listener)
      send()
      return () => window.removeEventListener('message', listener)
    })
    return (
      <iframe
        className="city"
        ref={ref}
        title="Carte du trajet"
        sandbox="allow-scripts allow-popups"
        srcDoc={html}
        onLoad={send}
      />
    )
  },
  open: (url) => { window.open(url, '_blank', 'noopener,noreferrer') },
  web:
    location.protocol === 'http:' &&
    backendUrl?.endsWith(':8000')
      ? backendUrl.replace(':8000', ':5173')
      : location.origin,
  locate: () =>
    new Promise(
      (ok, no) =>
        navigator.geolocation?.getCurrentPosition(
          (p) =>
            p.coords.accuracy > 200
              ? no(new Error('Position imprécise. Saisissez une adresse ou choisissez un point sur la carte.'))
              : ok({
                  latitude: p.coords.latitude,
                  longitude: p.coords.longitude,
                }),
          () =>
            no(
              new Error(
                'Position refusée ou indisponible. Choisissez sur la carte.',
              ),
            ),
          { enableHighAccuracy: true, timeout: 12000 },
        ) ??
        (!navigator.geolocation &&
          no(
            new Error('Localisation indisponible. Utilisez HTTPS ou la carte.'),
          )),
    ),
  share: async (url) => {
    if (navigator.share) await navigator.share({ url })
    else window.prompt('Copiez votre lien privé', url)
  },
}
export function Shared({ token }: { token: string }) {
  const [info, set] = useState<{
    position: (NonNullable<MapData['car']> & { at: string }) | null
    status: string
    simulated: boolean
  }>()
  const [error, fail] = useState('')
  useEffect(() => {
    const api = createApi(
      backendUrl,
    )
    let active = true
    let timer: ReturnType<typeof setTimeout>
    let expiry: ReturnType<typeof setTimeout>
    set(undefined)
    fail('')
    async function load() {
      try {
        const data = await api.request<NonNullable<typeof info>>('/shared', 'POST', { token })
        if (!active) return
        clearTimeout(expiry)
        set(data)
        if (data.position) {
          const delay = Math.max(0, 60000 - (Date.now() - Date.parse(data.position.at)))
          expiry = setTimeout(() => set({ ...data, position: null }), Math.min(delay, 60000))
        }
      } catch {
        if (!active) return
        clearTimeout(expiry)
        set(undefined)
        fail('Suivi indisponible ou lien expiré')
      }
      if (active) timer = setTimeout(load, 8000)
    }
    void load()
    return () => {
      active = false
      clearTimeout(timer)
      clearTimeout(expiry)
    }
  }, [token])
  return (
    <main className="shell">
      <h1>Dini Meak</h1>
      {info ? (
        <>
          <h2>
            {labels[info.status]} {info.simulated ? '· simulé' : ''}
          </h2>
          {info.position ? (
            <>
            <p>Position reçue à {new Date(info.position.at).toLocaleTimeString('fr-MA', { timeZone: 'Africa/Casablanca' })}</p>
            <kit.Map
              data={{ points: [], car: info.position, line: [], pick: false }}
              event={() => {}}
            />
            </>
          ) : (
            'Aucune position récente partagée'
          )}
        </>
      ) : (
        error || 'Chargement…'
      )}
    </main>
  )
}
