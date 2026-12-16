import {moroccoZone} from './moroccoTime'
import {
  useEffect,
  useState,
  useRef,
  type ComponentType,
  type ReactNode,
} from 'react'
import {
  apiErrorMessage,
  createApi,
  type Position as P,
  type User,
  type Ride,
  type Rating,
  type Receipt,
  type Quote,
  type CarpoolTrip,
  type Vehicle,
} from './index'

import {ProfileCard, Reader, ShowQR, RideProfile} from './ProfileCard'
import {DailySettings, EarningsPanel, type Daily, type Earnings, type Review, type Heat} from './Daily'
type NearbyDriver = {trips:number; rating:number; minutes:number; name:string; avatar:string; vehicle:string; position:P; distance_m:number}
export type MapData = {
  heat?: Heat[]
  points: (P | null)[]
  line: number[][]
  car?: P
  nearby?: P[]
  expanded?:boolean
  motion?: {key:string; end:number; seconds:number; category:string}
  pick: boolean
  pending?: P
}
export type MapEvent = {
  tap?: { lat: number; lng: number }
  center?: { lat: number; lng: number }
  ready?: boolean
  error?: boolean
}
type Pass = {id:string;status:string;campus:P;until?:string}
type Dossier = Pass & {user:string;name:string;simulated:boolean}
export type Kit = {
  native?:boolean
  Slides: ComponentType<{pages:ReactNode[]; index:number; select:(i:number)=>void}>
  CarArt: ComponentType<{category:string; alternate:boolean}>
  pickProof: (camera?:boolean) => Promise<string | undefined>
  Proof: ComponentType<{value:string;label?:string;format?:'avatar'|'qr'|'driver'}>
  Box: ComponentType<{ children?: ReactNode; kind?: string }>
  T: ComponentType<{ children: ReactNode; kind?: string }>
  B: ComponentType<{
    children: ReactNode
    expanded?: boolean
    variant?: string
    note?: string
    on: () => void
    primary?: boolean
    disabled?: boolean
  }>
  I: ComponentType<{
    presentation?: string
    translateHint?:(value:string)=>string
    label: string
    value: string
    set: (s: string) => void
    focus?: () => void
    keys?: (key: string) => boolean
    type?: string
  }>
  Handle: ComponentType<{ closed: boolean; toggle: () => void }>
  Map: ComponentType<{ compact?:boolean; data: MapData; event: (e: MapEvent) => void }>
  locate: () => Promise<{ latitude: number; longitude: number }>
  share: (url: string) => Promise<void>
  open: (url:string) => void
  pushToken?: () => Promise<string>
  web: string
}
type Session = <T>(op: (token: string) => Promise<T>) => Promise<T>
type Q = Quote & {
  options: {
    category: string
    stops: P[]
    landmark?: string
    formula: string
    vehicle_reference?: string
    fuel_type?: string
    fuel_litres?: number
    fuel_source?: string
    price_per_litre?: string
    litres_per_100km?: string
    travel_mad?: number
    ticks?: number
    tick_m?: number
    tick_mad?: number
    minimum_mad?: number
    minimum_adjustment_mad?: number
    fuel_mad?: number
    maintenance_mad?: number
    service_mad?: number
    fuel_kind: string
    fuel_date: string
  }
}
type R = Omit<Ride, 'quote'> & {
  quote: Q
  demo_motion?: {seconds:number; remaining:number; distance_m:number; eta:string; fallback:boolean; approach:number[][]|null; end:number}
  demo_offers?: string[]
  demo_mode?: string
  demo_declined?: boolean
  paid: boolean
  scheduled_at: string
  vehicle?: Vehicle
  link_until?:string|null
  trusted_tracking?:boolean
  tracking?: P & { at: string }
}
function TripSummary({kit,ride,viewer,call}:{
  kit:Kit; ride:R; viewer:string; call:<V>(path:string,data?:unknown)=>Promise<V>
}) {
  const {Box,T,B,I}=kit
  const path='/rides/'+ride.id
  const [receipt,setReceipt]=useState<Receipt>()
  const [rated,setRated]=useState<Rating>()
  const [score,setScore]=useState(0)
  const [comment,setComment]=useState('')
  const [error,setError]=useState('')
  const [saving,setSaving]=useState(false)
  const [attempt,retry]=useState(0)
  useEffect(()=>{
    let active=true
    Promise.all([call<Receipt>(path+'/receipt'),call<Rating[]>(path+'/ratings')])
      .then(([summary,ratings])=>{
        if(!active)return
        setRated(ratings.find(r=>r.author_id===viewer))
        setReceipt(summary)
        setError('')
      }).catch(e=>{if(active)setError(apiErrorMessage(e))})
    return ()=>{active=false}
  },[path,viewer,attempt])
  async function submit(){
    if(!score || saving)return
    setSaving(true)
    try {
      setRated(await call<Rating>(path+'/ratings',{score,comment:comment.trim()}))
      setError('')
    } catch(e){setError(apiErrorMessage(e))}
    finally{setSaving(false)}
  }
  return <Box kind="tripSummary">
    {error ? <><T kind="notice">{error}</T><B on={()=>retry(x=>x+1)}>Actualiser le récapitulatif</B></> :
      !receipt && <T>Chargement du récapitulatif…</T>}
    {receipt && <>
      <T kind="strong">{(receipt.total_estimated_mad??ride.quote.pricing.total_mad).toFixed(2).replace('.',',')} MAD · devis estimé</T>
      <T>{ride.demo_mode?'Simulation · aucun paiement':receipt.note}</T>
      {rated ? <T kind="notice">Merci pour votre avis · {rated.score}/5</T> : <>
        <T kind="strong">Comment était le trajet ?</T>
        <Box kind="ratingRow">{[1,2,3,4,5].map(n=>
          <B key={n} variant="star" disabled={saving} primary={n<=score} on={()=>setScore(n)}>{n}</B>)}</Box>
        {score>0 && <>
          <I label="Commentaire facultatif" value={comment} set={t=>setComment(t.slice(0,300))}/>
          <B primary disabled={saving} on={()=>void submit()}>{saving?'Envoi…':'Envoyer ma note · '+score+'/5'}</B>
        </>}
      </>}
      <Fold kit={kit} title="Voir le récapitulatif">
        <T>{receipt.origin} → {receipt.destination}</T>
        <T>Référence · {receipt.reference}</T>
        <T>Calcul · {receipt.pricing_version}</T>
        <T>Ce document ne prouve pas un paiement.</T>
      </Fold>
    </>}
  </Box>
}

function JourneyClock({kit, motion, pickup}: {kit:Kit;motion:NonNullable<R['demo_motion']>;pickup:boolean}) {
  const {Box,T}=kit
  const [tick,setTick]=useState(Date.now)
  useEffect(()=>{
    const interval=setInterval(()=>setTick(Date.now()),500)
    return ()=>clearInterval(interval)
  },[])
  const remaining=Math.max(0,Math.min(motion.seconds,(motion.end-tick)/1000))
  const metres=Math.round(motion.distance_m*remaining/motion.seconds/10)*10
  const time=new Intl.DateTimeFormat('fr-MA',{hour:'2-digit',minute:'2-digit',hour12:false,timeZone:moroccoZone(motion.eta)}).format(new Date(motion.eta))
  return <Box kind="journeyClock">
    <T kind="caption">{pickup?'Prise en charge estimée':'Arrivée estimée'} · {time}</T>
    <T kind="strong">{remaining>0 ? (metres>=1000?(metres/1000).toFixed(1).replace('.',',')+' km':metres+' m')+' avant '+(pickup?'le départ':'l’arrivée'):'Confirmation en cours…'}</T>
    <T kind="caption">Démo accélérée · {Math.ceil(remaining)} s{motion.fallback?' · tracé direct simulé':''}</T>
  </Box>
}

function DemoContact({kit,ride}:{kit:Kit;ride:R}) {
  const {Box,T,B}=kit
  const [calling,setCalling]=useState(false)
  const [elapsed,setElapsed]=useState(0)
  useEffect(()=>{
    if(!calling)return
    const id=setInterval(()=>setElapsed(n=>n+1),1000)
    return ()=>clearInterval(id)
  },[calling])
  if(!calling)return <B variant="phone" on={()=>{setElapsed(0);setCalling(true)}}>Appeler {ride.driver_name}</B>
  return <Box kind="fare">
    <T kind="strong">Appel simulé · {ride.driver_name}</T>
    <T>Numéro masqué · aucun appel réel</T>
    <T>{elapsed<2?'Connexion…':ride.status==='driver_arrived'
      ? '« Je suis au point de départ. Vous me voyez ? »'
      : '« Bonjour, je suis en route. À tout de suite ! »'}</T>
    <B on={()=>setCalling(false)}>Raccrocher</B>
  </Box>
}

function DeparturePicker({kit,value,set}:{kit:Kit;value:string;set:(next:string)=>void}) {
  const {B,Box,T,I}=kit
  const [panel,show]=useState<'day'|'hour'|'minute'|'manual'|''>('')
  const [draft,pick]=useState('')
  const [hour,pickHour]=useState('')
  const pad=(n:number)=>String(n).padStart(2,'0')
  const now=new Date()
  const zone=moroccoZone(now.toISOString())
  const dayKey=(day:Date)=>new Intl.DateTimeFormat('sv-SE',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit'}).format(day)
  const days=Array.from({length:14},(_,i)=>{
    const day=new Date(now.getTime()+i*86400000)
    return {key:dayKey(day),text:i===0?'Aujourd’hui':i===1?'Demain':new Intl.DateTimeFormat('fr-FR',{timeZone:zone,weekday:'short',day:'numeric',month:'short'}).format(day)}
  })
  return <Box kind="fold">
    <B variant="disclosure" expanded={!!panel} on={()=>show(panel?'':'day')}
      note={value?value.split('T')[0].split('-').reverse().join('/')+' · '+(value.split('T')[1]||''):'Choisir un jour et une heure'}>
      Départ · heure du Maroc
    </B>
    {!!panel && <Box kind="revealed">
      {panel==='day' && <Box kind="row">{days.map(d=>
        <B key={d.key} on={()=>{pick(d.key);show('hour')}}>{d.text}</B>)}</Box>}
      {(panel==='hour'||panel==='minute') && <>
        <B variant="back" on={()=>show(panel==='minute'?'hour':'day')}>
          {draft.split('-').reverse().join('/')+(panel==='minute'?' · '+hour+' h':'')}
        </B>
        <T>{panel==='hour'?'Choisissez l’heure':'Choisissez les minutes'}</T>
        <Box kind="row">{panel==='hour'
          ? Array.from({length:24},(_,n)=><B key={n} on={()=>{pickHour(pad(n));show('minute')}}>{pad(n)+' h'}</B>)
          : ['00','15','30','45'].map(m=><B key={m} on={()=>{set(draft+'T'+hour+':'+m);show('')}}>{hour+':'+m}</B>)}
        </Box>
      </>}
      {panel==='manual' ? <I label="AAAA-MM-JJ HH:mm" value={value.replace('T',' ')} set={s=>set(s.replace(' ','T'))}/>
        : <B on={()=>show('manual')}>Saisir une autre date ou heure</B>}
    </Box>}
  </Box>
}

function Fold({kit, title, children, initial=false, note}: {
  kit:Kit; title:string; children:ReactNode; initial?:boolean; note?:string
}) {
  const [open,setOpen]=useState(initial)
  return <kit.Box kind="fold">
    <kit.B variant="disclosure" expanded={open} note={open ? undefined : note} on={()=>setOpen(!open)}>{title}</kit.B>
    {open && <kit.Box kind="revealed">{children}</kit.Box>}
  </kit.Box>
}

type CampusRequest = { id:string; origin:P; at:string }
type CampusGroup = { origin:P; destination:P; at:string; local:string; count:number; simulated:boolean }
type Circle = {id:string; origin:P; destination:P; students:number; volunteers:number;
  membership:'student'|'driver'|null; can_study:boolean; simulated:boolean; total:number;
  dates:{at:string; local:string; posted:boolean}[]}
type PoolView = 'circles'|'newCircle'|'form'|'mine'|'results'|'campus'|'board'
type Trip = Omit<CarpoolTrip, 'bookings'> & {
  campus_match?: boolean
  student_only?: boolean
  community?: string
  series?: string
  rating?: number
  reviews: number
  stops: P[]
  bookings: (CarpoolTrip['bookings'][number] & {
    quantity: number
    paid: boolean
  })[]
}
type Saved = { _recent?: P[] } & Record<string, unknown>
type Ticket = { id: string; subject: string; body: string; answer?: string }
const date = (s: string) =>
  new Intl.DateTimeFormat('fr-MA', {
    dateStyle: 'short',
    timeStyle: 'short',
    timeZone: moroccoZone(s),
  }).format(new Date(s))
export const labels: Record<string, string> = {
  requested: 'En attente',
  accepted: 'Conducteur confirmé',
  driver_arrived: 'Conducteur arrivé',
  in_progress: 'En route',
  completed: 'Terminé',
  cancelled: 'Annulé',
  published: 'Publié',
  refused: 'Refusé',
}
export function countsByStatus(
  counts: Record<string, number>,
  booking = false,
) {
  return (
    Object.entries(counts)
      .map(
        ([status, count]) =>
          (booking && status === 'accepted'
            ? 'Accepté'
            : labels[status] || status) +
          ' · ' +
          count,
      )
      .join('   /   ') || 'Aucune donnée'
  )
}
const categories = ['voiture', 'taxi', 'moto']

type Field = { text: string; p?: P }
const empty = (): Field => ({ text: '' })
const resolved = (p: P) => ({ text: p.label, p })
export function Mobility({
  kit,
  closed,
  user,
  api,
  session,
  page,
  entry,
  go,
}: {
  kit: Kit
  closed: () => void
  user: User
  api: ReturnType<typeof createApi>
  session: Session
  page: string
  entry?: string
  go: (s: string, target?: string) => void
}) {
  const { Box, T, B, I, Map, Handle } = kit
  const [section, setSection] = useState<''|'pass'|'qr'|'settings'|'help'>(entry==='pass'?'pass':'')
  const [historyLimit, setHistoryLimit] = useState(5)
  const driver = page === 'Conducteur',
    pool = page === 'Covoiturage',
    history = page === 'Activité',
    help = page === 'Profil' || page === 'Administration'
  const [daily, setDaily] = useState<Daily>()
  const [reviews, setReviews] = useState<Review[]>([])
  const [earnings, setEarnings] = useState<Earnings>()
  const [heat, setHeat] = useState<Heat[]>()
  const [forecast,setForecast]=useState('')
  const [weeks,setWeeks] = useState(1)
  const [solidarity,setSolidarity]=useState(false)
  const [university,setUniversity]=useState('')
  const [campuses,setCampuses]=useState<P[]>([])
  const [campus,setCampus]=useState<P>()
  const [proof,setProof]=useState('')
  const [reviewPhoto,setReviewPhoto]=useState<{id:string;proof:string}>()
  const [queue,setQueue]=useState<Dossier[]>([])
  const [demo,setDemo]=useState('offers')
  const [slide,setSlide]=useState(0)

  const [driverPreview,setDriverPreview] = useState<{id:string; list:NearbyDriver[]}>()
  const pass=daily?.student_pass
  const approved=pass?.status==='approved' && Date.parse(pass.until||'')>Date.now()
  const [group,setGroup] = useState(false)
  const [journey,setJourney] = useState('')
  const [arrival,setArrival]=useState('')
  const [recommend,setRecommend]=useState('')
  const [showAudit,toggleAudit]=useState(false)
  const [quality,setQuality]=useState<{eligible:number;bursts:number}>()
  const [landmark,setLandmark] = useState('')
  const [incident,setIncident] = useState('')
  type DateChoice = {id:string;departure_at:string;free:number}
  const [series,setSeries] = useState<{id:string;dates:DateChoice[];selected:string[]}>()
  const [detour,setDetour] = useState<{id:string;text:string}>()
  const [now,setNow] = useState(Date.now)
  const [campusMode,setCampusMode]=useState(false)
  const [poolPage,setPoolPage]=useState<PoolView>('form')
  const [circles,setCircles]=useState<Circle[]>()
  const [selectedCircle,selectCircle]=useState<Circle>()
  const [term,setTerm]=useState(8)
  const [poolMenu,showPoolMenu]=useState(false)
  const [request,setRequest]=useState<CampusRequest|null>()
  const [board,setBoard]=useState<CampusGroup[]>()
  const [consent,agree]=useState(false)
  const [answering,setAnswering]=useState(false)
  const [publish, setPublish] = useState(!user.roles.includes('passenger'))
  const [fields, setFields] = useState<Field[]>([empty(), empty()])
  const [index, setIndex] = useState(-1),
    [pick, setPick] = useState(false)
  const [pending, setPending] = useState<P>(),
    [suggest, setSuggest] = useState<P[]>([])
  const [highlight, select] = useState(-1),
    [hint, setHint] = useState(''),
    [retry, retrySearch] = useState(0)
  const [saved, save] = useState<Saved>({}),
    [fav, setFav] = useState('')
  const center = useRef({ lat: 34.03, lon: -6.83 }),
    revision = useRef(0),
    geoId = useRef(0)
  const [quote, setQuote] = useState<Q>(),
    [category, setCategory] = useState('voiture')
  const [line, setLine] = useState<number[][]>([]),
    [pins, setPins] = useState<P[]>([])
  const [rides, setRides] = useState<R[]>([]),
    [offers, setOffers] = useState<R[]>([])
  const [trips, setTrips] = useState<Trip[]>([]),
    [results, setResults] = useState<Trip[]>()
  const [fleet, setFleet] = useState<
    { category: string; seats: number; demo: boolean }[]
  >([])
  const [cars, setCars] = useState<Vehicle[]>([]),
    [vehicle, setVehicle] = useState('')
  const [online, setOnline] = useState(false),
    [make, setMake] = useState(''),
    [model, setModel] = useState(''),
    [plate, setPlate] = useState('')
  const [seats, setSeats] = useState('1'),
    [count, setCount] = useState('1'),
    [cost, setCost] = useState(''),
    [price, setPrice] = useState(''),
    [conditions, setConditions] = useState('')
  const [later, setLater] = useState(false),
    [when, setWhen] = useState(''),
    [day, setDay] = useState('')
  const [busy, setBusy] = useState(false),
    [message, msg] = useState(''),
    [network, net] = useState('Chargement…')
  const [tickets, setTickets] = useState<Ticket[]>([]),
    [body, setBody] = useState(''),
    [audit, setAudit] = useState<string[]>([])
  const [code, setCode] = useState(''),
    [reason, setReason] = useState(''),
    [filter, setFilter] = useState('Tout')
  const [focus, setFocus] = useState(''),
    [collapsed, collapse] = useState(false)
  const [confirmed, confirm] = useState(false),
    [gps, setGps] = useState(false)
  const [approach, setApproach] = useState<{
    geometry: { coordinates: number[][] }
    duration_s: number
  }>()
  const epoch = useRef(0),
    lock = useRef(false)
  const call = <V,>(path: string, data?: unknown, signal?: AbortSignal) =>
    session((token) =>
      api.request<V>(
        path,
        data === undefined ? 'GET' : 'POST',
        data,
        token,
        signal,
      ),
    )
  const active = rides.filter(
    (r) =>
      !['completed', 'cancelled'].includes(r.status) &&
      (driver ? r.driver_id : r.passenger_id) === user.id,
  )
  const current =
    active.find((r) => r.id === focus) ||
    active.find((r) => r.driver_id) ||
    active.find((r) => !r.scheduled_at) ||
    (active.length ? active[0] : undefined)
  const finished = page==='Réserver' && !current && rides.find(r=>r.id===focus && r.passenger_id===user.id && r.status==='completed')
  const quickRequest = user.is_simulated && !user.private_pilot && !later && demo==='offers'
  const live = !!current && !pool && !history && !help
  useEffect(()=>{
    if(live && !driver && current.status==='in_progress')setFocus(current.id)
  },[live,driver,current?.status,current?.id])
  const motion=live ? current.demo_motion : undefined
  useEffect(()=>{
    if (!motion || !current || current.status==='driver_arrived') return
    setFocus(current.id)
    const timer=setTimeout(()=>void reload(),Math.max(1200,motion.end-Date.now()+500))
    return ()=>clearTimeout(timer)
  },[current?.id,current?.status,motion?.end])
  useEffect(()=>setSlide(0),[current?.id])
  useEffect(()=>{
    if(!current?.demo_mode || current.status!=='requested' || current.demo_mode==='refused' || current.demo_offers?.length===2)return
    const id=setInterval(()=>void reload(),1500)
    return ()=>clearInterval(id)
  },[current?.id,current?.status,current?.demo_mode,current?.demo_offers?.length])
  const previewId = user.is_simulated && !user.private_pilot && !driver && !pool && !history && !help
    ? live && current.demo_mode ? current.quote.id : undefined
    : undefined
  useEffect(()=>{
    if (!previewId) return
    let active = true
    call<NearbyDriver[]>('/quotes/'+previewId+'/demo-drivers').then(list=>{
      if (active) setDriverPreview({id:previewId,list})
    }).catch(e=>{if(active) msg(apiErrorMessage(e))})
    return ()=>{active=false}
  },[previewId])
  const matching = live ? current.demo_mode : demo
  const candidates = driverPreview && driverPreview.id===previewId ? driverPreview.list.filter(d=>
    matching==='offers' ? current?.status!=='requested' || current.demo_offers?.includes(d.name) :
    matching==='accept' ? d.name==='Salma' : matching==='retry' || d.name==='Nabil'
  ) : []
  const nearby = candidates.filter(d=>!live || (current.status==='requested'
    ? current.demo_mode!=='refused' && !(current.demo_declined && d.name==='Nabil')
    : current.driver_name===d.name))
  function offerDeck(r:R) {
    const i=Math.min(slide,nearby.length-1)
    const chosen=nearby[i]
    const fare=r.quote.pricing.total_mad.toFixed(2).replace('.',',')+' MAD'
    return <Box kind="offerDeck">
      <T kind="title">{chosen?'Offres reçues · démo':'Recherche en cours…'}</T>
      <T kind="caption">{r.quote.origin.label.split(',')[0]} → {r.quote.destination.label.split(',')[0]}</T>
      {chosen ? <>
        <kit.Slides index={i} select={setSlide} pages={nearby.map((d,idx)=>
          <Box key={d.name} kind="offerCard">
            <Box kind="driverLine">
              <kit.Proof format="driver" value={d.avatar} label={d.name}/>
              <Box kind="driverInfo">
                <T kind="strong">{d.name}</T>
                <T>★ {d.rating.toFixed(2).replace('.',',')} · {d.trips.toLocaleString('fr-FR')} courses</T>
              </Box>
            </Box>
            <Box kind="driverLine">
              <kit.CarArt category={r.quote.options.category} alternate={d.name==='Salma'}/>
              <Box kind="driverInfo">
                <T kind="strong">{d.vehicle}</T>
                <T>À {d.distance_m<1000?Math.round(d.distance_m/10)*10+' m':(d.distance_m/1000).toFixed(1).replace('.',',')+' km'} · ≈ {d.minutes} min</T>
              </Box>
            </Box>
            {button('Choisir '+d.name+' · '+fare,()=>run(()=>call('/rides/'+r.id+'/offers/'+encodeURIComponent(d.name),{})),true,i!==idx)}
          </Box>
        )}/>
        {nearby.length>1 ? <Box kind="offerNav">
          <B variant="prevOffer" disabled={!i} on={()=>setSlide(i-1)}>Précédent</B>
          <T kind="caption">{i+1} / {nearby.length}</T>
          <B variant="nextOffer" disabled={i===nearby.length-1} on={()=>setSlide(i+1)}>Suivant</B>
        </Box> : <T kind="caption">En attente d’autres offres…</T>}

      </> : <T>Demande envoyée aux conducteurs proches du départ.</T>}
      <T kind="caption">Profils et délais simulés · distances à vol d’oiseau</T>
      <Fold kit={kit} title="Détail du devis">{detail(r.quote)}</Fold>
      {cancelAction('Annuler la course','/rides/'+r.id+'/cancel')}
    </Box>
  }
  function driverCards() {
    if (!nearby.length) return null
    return <Box kind="nearby">
      <T kind="caption">{live ? current.driver_id?'Course confirmée · simulation':'À proximité · simulation' : 'À vol d’oiseau · positions simulées'}</T>
      {nearby.map((d,i)=><Box kind="driverLine" key={d.name}>
        <kit.Proof format="driver" value={d.avatar} label={d.name}/>
        <Box kind="driverInfo">
          <T kind="strong">{d.name} · {d.vehicle}</T>
          <T>{live && current.status==='driver_arrived' ? 'Au point de départ' :
            live && current.status==='in_progress' ? 'En route' :
            (d.distance_m<1000 ? Math.round(d.distance_m/10)*10+' m' : (d.distance_m/1000).toFixed(1).replace('.',',')+' km')+' du départ'}</T>
          {live && current.status==='requested' && <T kind="caption">{i?'En attente':'Demande envoyée'}</T>}
          {live && current.vehicle && <T>{current.vehicle.plate}</T>}
        </Box>
      </Box>)}
      {live && ['requested','accepted'].includes(current.status) && <T kind="caption">Distance à vol d’oiseau</T>}
    </Box>
  }
  async function reload() {
    const id = ++epoch.current
    try {
      const [own, available, vehicles, ready, options, mine, booked] =
        await Promise.all([
          call<R[]>('/rides'),
          driver ? call<R[]>('/rides/available') : [],
          user.roles.includes('driver') ? session(api.vehicles) : [],
          driver ? session(api.availability) : null,
          call<typeof fleet>('/fleet'),
          user.roles.includes('driver') ? call<Trip[]>('/carpools/mine') : [],
          user.roles.includes('passenger')
            ? call<Trip[]>('/carpools/bookings/mine')
            : [],
        ])
      if (id !== epoch.current) return
      const received=Date.now()
      setRides(own.map(r=>r.demo_motion ? {...r,demo_motion:{...r.demo_motion,end:received+r.demo_motion.remaining*1000}}:r))
      setOffers(available)
      const activeCars = vehicles.filter((v) => v.is_active)
      setCars(activeCars)
      setVehicle(previous => activeCars.some(v => v.id === previous)
        ? previous : activeCars.length === 1 ? activeCars[0].id : '')
      setOnline(!!ready?.is_available)
      setFleet(options)
      setTrips([...mine, ...booked])
      net('')
      const info = await call<Daily>('/daily')
      if (id !== epoch.current) return
      setDaily(info)
      if(pool){
        const directory=await call<Circle[]>('/circles')
        if(id!==epoch.current)return
        setCircles(directory)
      }
      if (pool && user.roles.includes('passenger') && info.student_pass?.status==='approved') {
        const active = await call<CampusRequest|null>('/carpools/campus-request')
        if (id !== epoch.current) return
        setRequest(active)
      } else setRequest(null)
      if (pool && user.roles.includes('driver')) {
        const rows = await call<CampusGroup[]>('/carpools/campus-board')
        if (id !== epoch.current) return
        setBoard(rows)
      }
      if (driver) setEarnings(await call<Earnings>('/daily/earnings'))
      if (page==='Administration') {
        setQueue(await call<Dossier[]>('/daily/students'))
        setReviews(await call<Review[]>('/daily/reviews'))
        setQuality(await call('/daily/quality'))
      }
      if (help) setTickets(await call<Ticket[]>('/tickets'))
      if (page === 'Administration')
        setAudit(
          (
            await call<{ action: string; created_at: string }[]>('/admin/audit')
          ).map((a) => date(a.created_at) + ' · ' + a.action),
        )
    } catch (e) {
      if (id === epoch.current) net('Reconnexion… ' + apiErrorMessage(e))
    }
  }
  function openCampus() {
    return run(async () => {
      const departures = await call<Trip[]>('/carpools/campus')
      setCount('1')
      setSeries(undefined)
      showPoolMenu(false)
      setCampusMode(true)
      setResults(departures)
      setPoolPage('results')
    })
  }
  useEffect(() => {
    void reload()
    if (pool && entry === 'campus') void openCampus()
    void call<Saved>('/places')
      .then(save)
      .catch((e) => msg(apiErrorMessage(e)))
    const t = setInterval(reload, user.private_pilot ? 5000 : 8000)
    return () => {
      clearInterval(t)
      epoch.current++
    }
  }, [page, user.id])
  useEffect(() => {
    if (!live && (!driver || !offers.length)) return
    const tick = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(tick)
  }, [driver,offers.length,live])
  useEffect(() => {
    if (!user.private_pilot || !driver || !online || live) return
    const timer = setInterval(
      () => void call('/driver/heartbeat', {}).catch(() => void reload()),
      15000,
    )
    return () => clearInterval(timer)
  }, [user.private_pilot, driver, online, live])
  async function run(fn: () => Promise<unknown>, notice = '') {
    if (lock.current) return
    lock.current = true
    setBusy(true)
    msg('')
    try {
      await fn()
      msg(notice)
      await reload()
    } catch (e) {
      msg(apiErrorMessage(e))
    } finally {
      lock.current = false
      setBusy(false)
    }
  }
  const button = (
    title: string,
    on: () => unknown,
    primary = false,
    disabled = false,
  ) => (
    <B key={title} on={on} primary={primary} disabled={busy || disabled}>
      {title}
    </B>
  )
  const post = (
    title: string,
    path: string,
    data: unknown = {},
    primary = false,
  ) => button(title, () => run(() => call(path, data), 'Enregistré'), primary)
  const [regionHint, setRegionHint] = useState('')
  const field = fields[index]
  useEffect(() => {
    setRegionHint('')
    setSuggest([])
    select(-1)
    setHint('')
    if (!field || field.p || field.text.trim().length < 2 || pick) return
    const normalize=(value:string)=>value.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim()
    const local=[...(saved._recent||[]),...Object.entries(saved).filter(([name])=>name!=='_recent').map(([,p])=>p as P)]
      .filter((p,i,all)=>normalize(p.label).includes(normalize(field.text)) && all.findIndex(v=>v.label===p.label)===i).slice(0,3)
    setSuggest(local)
    const c = new AbortController()
    setHint('Recherche…')
    const timer = setTimeout(async () => {
      try {
        const list = await call<P[]>(
          '/geo',
          { q: field.text.trim(), ...center.current },
          c.signal,
        )
        if (!c.signal.aborted) {
          const combined=[...local,...list.filter((p,i)=>!local.some(v=>v.label===p.label) && list.findIndex(v=>v.label===p.label)===i)]
          setSuggest(combined.slice(0,6))
          setHint(combined.length ? '' : 'Aucun résultat. Ajoutez la ville ou choisissez un point sur la carte.')
        }
      } catch (e) {
        if (!c.signal.aborted) setHint(apiErrorMessage(e))
      }
    }, 350)
    return () => {
      clearTimeout(timer)
      c.abort()
    }
  }, [field, retry, pick])
  function change(next: Field[]) {
    revision.current++
    geoId.current++
    agree(false)
    setFields(next)
    setLandmark('')
    setRecommend('')
    setArrival('')
    setDetour(undefined)
    setSeries(undefined)
    setQuote(undefined)
    confirm(false)
    setResults(undefined)
    setLine([])
    setPins([])
    setPending(undefined)
  }
  function choose(i: number, p: P) {
    msg('')
    change(fields.map((f, j) => (i === j ? resolved(p) : f)))
    setIndex(-1)
    setPick(false)
    void call<Saved>('/places', { ...p, name: '_recent' })
      .then(save)
      .catch((e) => msg(apiErrorMessage(e)))
  }
  async function reverse(i: number, lat: number, lon: number, manual = true) {
    const id = ++geoId.current
    setPending(undefined)
    setHint('Adresse en cours…')
    let label = manual ? 'Point choisi sur la carte' : 'Ma position',
      error = ''
    try {
      label = (await call<P[]>('/geo', { lat, lon }))[0]?.label || label
    } catch (e) {
      error = apiErrorMessage(e)
    }
    if (id !== geoId.current) return
    setHint(error)
    const p: P = { label, latitude: lat, longitude: lon, source: 'manual' }
    if (manual) setPending(p)
    else choose(i, p)
  }
  function keys(k: string) {
    if (k === 'Escape') {
      setIndex(-1)
      setPick(false)
      return true
    }
    if (!suggest.length) return false
    if (k === 'ArrowDown' || k === 'ArrowUp') {
      select(
        (highlight + (k === 'ArrowDown' ? 1 : -1) + suggest.length) %
          suggest.length,
      )
      return true
    }
    if (k === 'Enter') {
      choose(index, suggest[Math.max(0,highlight)])
      return true
    }
    return false
  }
  const points = fields.map((f) => f.p).filter((p): p is P => !!p)
  const route = {
    origin: points[0],
    destination: points[points.length - 1],
    stops: points.slice(1, -1),
  }
  function place(f: Field, i: number) {
    const stop = i > 0 && i < fields.length - 1
    return (
      <Box key={i} kind="place">
        <I
          label={
            driver
              ? 'Position du conducteur'
              : i === 0
                ? 'Départ'
                : stop
                  ? 'Étape ' + i
                  : 'Destination'
          }
          value={f.text}
          keys={keys}
          focus={() => {
            setIndex(i)
            setPick(false)
            setPending(undefined)
            geoId.current++
          }}
          set={(text) => {
            change(fields.map((v, j) => (j === i ? { text } : v)))
            setIndex(i)
            setPick(false)
          }}
        />
        {index === i && (
          <>
            {pick ? (
              <>
                <T>Touchez un point sur la carte</T>
                {pending && (
                  <>
                    <T>{pending.label}</T>
                    {button(
                      'Confirmer ce point',
                      () => choose(i, pending),
                      true,
                    )}
                  </>
                )}
                {button('Retour à la recherche', () => {
                  geoId.current++
                  setPick(false)
                  setPending(undefined)
                })}
              </>
            ) : (
              <>
                {suggest.map((p, n) => (
                  <B
                    key={n}
                    variant="suggestion"
                    note={p.label.split(', ').slice(1).join(', ')}
                    primary={highlight === n}
                    on={() => choose(i, p)}
                  >
                    {p.label.split(', ')[0]}
                  </B>
                ))}
                <Box kind="row">
                  {button('Utiliser ma position', () =>
                    run(()=>locate(i)),
                  )}
                  {button('Choisir sur la carte', () => {
                    setPick(true)
                    collapse(false)
                  })}
                </Box>
                {!f.text && (
                  <>
                    {Object.entries(saved)
                      .filter(([name]) => name !== '_recent')
                      .map(([name, p]) =>
                        button(name, () => choose(i, p as P)),
                      )}
                    {saved._recent?.map((p, n) => (
                      <B key={n} on={() => choose(i, p)}>
                        {p.label}
                      </B>
                    ))}
                  </>
                )}
                {!user.private_pilot && !f.p && /[a-z]{3}/i.test(f.text) && f.text.trim().length >= 4 && (
                  <>
                    {button('Aide pour trouver la région', () =>
                      run(async () => {
                        const id = revision.current
                        const result = await call<{ region: string | null; version: string; evidence: {fragment: string}[] }>(
                          '/ml/region', { address: f.text.trim() },
                        )
                        if (revision.current === id) setRegionHint(result.region
                          ? result.region + ' · MENPS v' + result.version + ' · Indices : ' +
                            result.evidence.map(e => e.fragment.trim()).join(', ') + ' · À vérifier'
                          : 'Indices insuffisants')
                      }),
                    )}
                    {!!regionHint && <T>{regionHint}</T>}
                  </>
                )}
                {f.p && <Fold kit={kit} title="Ajouter aux favoris">
                  <>
                    <I
                      label="Favori · Maison, Travail ou autre"
                      value={fav}
                      set={setFav}
                    />
                    {button(
                      'Enregistrer le favori',
                      () =>
                        run(
                          async () =>
                            save(
                              await call<Saved>('/places', {
                                ...f.p,
                                name: fav.trim(),
                              }),
                            ),
                          'Favori enregistré',
                        ),
                      false,
                      !fav.trim() || fav === '_recent',
                    )}
                  </>
                </Fold>}
                {button('Fermer la recherche',()=>{setIndex(-1);setPick(false)})}
              </>
            )}
            {!!hint && <T>{hint}</T>}
            {!pick && hint && hint !== 'Recherche…'
              ? button('Réessayer', () => retrySearch(retry + 1))
              : null}
          </>
        )}
        {stop && (
          <Box kind="row">
            {button('Retirer', () => {
              change(fields.filter((_, j) => i !== j))
              setIndex(-1)
            })}
            {fields.length === 4 &&
              button('Inverser les étapes', () => {
                change([fields[0], fields[2], fields[1], fields[3]])
                setIndex(-1)
              })}
          </Box>
        )}
      </Box>
    )
  }
  const [prices, setPrices] = useState<Record<string, number> | null>()
  useEffect(() => {
    setPrices(undefined)
    if (!confirmed || pool || live || driver || history || help || quote) return
    const ctrl = new AbortController()
    call<Record<string, number>>('/quotes/compare', route, ctrl.signal)
      .then((data) => { if (!ctrl.signal.aborted) setPrices(data) })
      .catch(() => { if (!ctrl.signal.aborted) setPrices(null) })
    return () => ctrl.abort()
  }, [fields, confirmed, pool, live, driver, history, help, quote])
  const valid = points.length === fields.length
  useEffect(() => {
    if (!valid || driver || history || help || live || (pool && !publish))
      return
    const c = new AbortController()
    const timer = setTimeout(() => {
      call<{ geometry: { coordinates: number[][] } }>('/route', route, c.signal)
        .then((r) => {
          if (!c.signal.aborted) setLine(r.geometry.coordinates)
        })
        .catch((e) => {
          if (!c.signal.aborted) msg(apiErrorMessage(e))
        })
    }, 450)
    return () => {
      clearTimeout(timer)
      c.abort()
    }
  }, [fields, driver, history, help, live, pool, publish])
  async function locate(i:number){
    const id=++geoId.current
    try {
      const pos=await kit.locate()
      if(id===geoId.current)await reverse(i,pos.latitude,pos.longitude,false)
    } catch(e){
      if(id!==geoId.current)return
      setIndex(i)
      setPick(true)
      collapse(false)
      throw e
    }
  }
  const locateStart = !fields[0].text && index === -1 && (
    <B variant="locate" on={() => run(()=>locate(0))}>Utiliser ma position</B>
  )
  const vehicleList = cars.map((v) => cars.length === 1 && vehicle === v.id ? (
    <T key={v.id} kind="strong">{v.make} {v.model} · {v.plate} · {v.seats} pl.</T>
  ) : (
    <B key={v.id} primary={vehicle === v.id} on={() => setVehicle(v.id)}>
      {v.make} {v.model} · {v.plate} · {v.seats} pl.
    </B>
  ))
  const schedule = kit.native && pool ? <DeparturePicker kit={kit} value={when} set={setWhen}/> : (
    <I
      label={!kit.native ? 'Date et heure de départ' : 'Départ · AAAA-MM-JJ HH:mm'}
      type="datetime-local"
      value={when}
      set={(s) => setWhen(s.replace(' ', 'T'))}
    />
  )
  const cancelAction = (title:string,path:string) => <Fold kit={kit} title={title}>
    <I label="Motif de l’annulation (3 caractères minimum)" value={reason} set={setReason}/>
    {button('Confirmer l’annulation',()=>run(async()=>{await call(path,{reason:reason.trim()});setReason('')},'Annulation enregistrée'),false,reason.trim().length<3)}
  </Fold>
  const car = current?.tracking
  const positionAge = car ? Math.max(0,Math.floor((now-Date.parse(car.at))/1000)) : 0
  const stale = car && positionAge>=60
  const positionWrite=useRef<Promise<unknown>|null>(null)
  useEffect(() => {
    setGps(false)
  }, [current?.id, live, driver])
  useEffect(() => {
    setCode('')
    setApproach(undefined)
    if (
      live &&
      !driver &&
      ['accepted', 'driver_arrived'].includes(current.status)
    ) {
      let ok = true
      call<{ pin: string }>('/rides/' + current.id + '/pin')
        .then((d) => {
          if (ok) setCode(d.pin)
        })
        .catch((e) => msg(apiErrorMessage(e)))
      return () => {
        ok = false
      }
    }
  }, [current?.id, current?.status, live, driver])
  useEffect(() => {
    if (!gps || !driver || !live) return
    const rideId=current.id
    let ok = true
    let sending = false
    async function update() {
      if (sending) return
      sending = true
      try {
        const p = await kit.locate()
        if (ok) {
          positionWrite.current=call('/rides/' + rideId + '/position', {
            ...p,
            label: 'Conducteur',
            source: 'manual',
          })
          await positionWrite.current
        }
      } catch (e) {
        if (ok) {
          msg(apiErrorMessage(e))
          setGps(false)
        }
      } finally {
        positionWrite.current=null
        sending = false
      }
    }
    void update()
    const t = setInterval(update, user.private_pilot ? 10000 : 20000)
    return () => {
      ok = false
      clearInterval(t)
    }
  }, [gps, current?.id, live, driver])
  useEffect(() => {
    if (!live || !car || current.demo_motion || current.status !== 'accepted' || stale) {
      setApproach(undefined)
      return
    }
    let ok = true
    setApproach(undefined)
    call<NonNullable<typeof approach>>('/route', {
      origin: {
        label: car.label,
        latitude: car.latitude,
        longitude: car.longitude,
        source: car.source,
      },
      destination: current.quote.origin,
    })
      .then((a) => {
        if (ok) setApproach(a)
      })
      .catch(() => {
        if (ok) setApproach(undefined)
      })
    return () => {
      ok = false
    }
  }, [car?.at, live, current?.status, stale])
  const preview = (t: Trip) =>
    run(async () => {
      setPins([t.origin, ...t.stops, t.destination])
      setLine([])
      const result = await call<{ geometry: { coordinates: number[][] } }>(
        '/route',
        { origin: t.origin, destination: t.destination, stops: t.stops },
      )
      setLine(result.geometry.coordinates)
    })
  const block = (target:string) => <Fold kit={kit} title="Options de sécurité">{button(daily?.blocked?.includes(target)?'Débloquer ce compte':'Bloquer messages et futurs trajets',
    () => run(()=>call('/daily/block',{target,enabled:!daily?.blocked?.includes(target)}),'Préférence enregistrée'))}</Fold>
  function trip(t: Trip) {
    const mine = t.driver_id === user.id,
      path = '/carpools/' + t.id
    return (
      <Box kind="card" key={t.id}>
        {t.campus_match && <T kind="notice">Proche de votre demande · vérifiez le lieu et l’heure</T>}
        <T kind="caption">{date(t.departure_at)}{t.series?' · Chaque semaine':''}</T>
        <T kind="strong">{[t.origin,...t.stops,t.destination].map(p=>p.label.split(',')[0]).join(' → ')}</T>
        <T>{t.student_only?'Gratuit · Pass étudiant':t.cost_share.contribution_mad+' MAD par place'} · {t.seats_remaining} place{t.seats_remaining>1?'s':''} restante{t.seats_remaining>1?'s':''}</T>
        {user.private_pilot && <T>Essai sans paiement</T>}
        {t.driver_is_simulated && <T kind="caption">Conducteur simulé</T>}
        {t.status!=='published' && <T>{labels[t.status]}</T>}
        {!!t.conditions && <T>{t.conditions}</T>}
        <Fold kit={kit} title="Détails du trajet">
          <T>{[t.origin,...t.stops,t.destination].map(p=>p.label).join(' → ')}</T>
          <T>{t.driver_name} · {t.rating?t.rating.toFixed(1)+'/5 ('+t.reviews+' avis)':'Aucun avis'} · {t.vehicle.make} {t.vehicle.model}</T>
          {t.community && <T>Groupe vérifié · {t.community}</T>}
          {!mine && !!t.bookings.length && block(t.driver_id)}
        {!mine && pool && !campusMode && valid && results?.some(x=>x.id===t.id) && button('Calculer le détour routier',()=>run(async()=>{
          const id=revision.current
          const d=await call<{minutes:number;km:number;geometry:{coordinates:number[][]}}>(path+'/detour',{origin:route.origin,destination:route.destination})
          if(id!==revision.current)return
          setPins([t.origin,route.origin,...t.stops,route.destination,t.destination])
          setLine(d.geometry.coordinates)
          setDetour({id:t.id,text:'Écart estimé · '+d.minutes+' min · '+d.km+' km · prise en charge avant les étapes'})
        }))}
        {detour?.id===t.id && <T>{detour.text}</T>}
        {pool && button('Voir sur la carte', () => preview(t))}</Fold>
        {!mine &&
          pool &&
          !t.bookings.length &&
          t.status === 'published' &&
          button(
            t.student_only ? 'Demander ma place gratuite' : 'Réserver ' + count + (Number(count)>1?' places':' place'),
            () =>
              run(async () => {
                await call(path + '/bookings?quantity=' + (t.student_only?1:Number(count)), {})
                setResults(undefined);setPoolPage('mine')
              }, 'Demande envoyée'),
            true,
          )}
        {pool && !mine && t.series && !t.bookings.length && results?.some(x=>x.id===t.id) && <>
          {button(series?.id===t.id?'Masquer les dates':'Réserver plusieurs semaines',()=>series?.id===t.id?setSeries(undefined):
            run(async()=>{
              const dates=await call<DateChoice[]>(path+'/series')
              const available=dates.filter(d=>d.free>=Number(count))
              setSeries({id:t.id,dates:available,selected:available.map(d=>d.id)})
            }))}
          {series?.id===t.id && <Box kind="fare">
            <T kind="strong">Choisissez vos dates</T>
              <T>Touchez une date pour la retirer ou l’ajouter.</T>
              {series.dates.map(d=>{
                const checked=series.selected.includes(d.id)
                return <B key={d.id} variant="weekDate" primary={checked} disabled={busy}
                  on={()=>setSeries({...series,selected:checked?series.selected.filter(id=>id!==d.id):[...series.selected,d.id]})}>
                  {(checked?'✓ ':'')+date(d.departure_at)+' · '+d.free+' pl.'}
                </B>
              })}
              {!series.dates.length ? <T>Aucune place disponible. Actualisez la recherche.</T> : <>
                <T>{series.selected.length} sur {series.dates.length} · {t.student_only?'Gratuit':(Number(count)*t.cost_share.contribution_mad*series.selected.length).toFixed(2).replace('.',',')+' MAD au total'}</T>
                <T>Chaque date nécessite l’accord du conducteur.</T>
                {button(series.selected.length===1?'Envoyer une demande':'Envoyer '+series.selected.length+' demandes',()=>run(async()=>{
                  const first='/carpools/'+series.selected[0]
                  if(series.selected.length===1) await call(first+'/bookings?quantity='+Number(count),{})
                  else await call(first+'/series',{trips:series.selected,quantity:Number(count)})
                  setSeries(undefined)
                  setResults(undefined);setPoolPage('mine')
                },'Sélection envoyée · consultez Mes trajets'),true,!series.selected.length)}
              </>}
            </Box>}
        </>}
        {t.bookings.map((b) => (
          <Box key={b.id}>
            <T>
              {b.passenger_name} · {b.quantity} pl. ·{' '}
              {b.status === 'accepted' ? 'Acceptée' : labels[b.status]}
            </T>

            {mine && b.status === 'requested' && (
              <Box kind="row">
                {post(
                  'Accepter',
                  '/carpool-bookings/' + b.id + '/accept',
                  {},
                  true,
                )}
                {post('Refuser', '/carpool-bookings/' + b.id + '/refuse')}
              </Box>
            )}
            {mine && block(b.passenger_id)}
            {['requested', 'accepted'].includes(b.status) &&
              cancelAction('Annuler la réservation','/carpool-bookings/'+b.id+'/cancel')}
            {!user.private_pilot &&
              !t.student_only && b.status === 'completed' &&
              (b.paid ? (
                <T>Espèces reçues</T>
              ) : mine ? (
                post('Confirmer les espèces reçues', '/cash/carpool/' + b.id)
              ) : (
                <T>Paiement à confirmer</T>
              ))}
          </Box>
        ))}
        {mine &&
          t.status === 'published' &&
          (Date.parse(t.departure_at) <= Date.now()
            ? post('Terminer le trajet', path + '/complete')
            : cancelAction('Annuler le trajet', path + '/cancel'))}
      </Box>
    )
  }
  function detail(q: Q, reviewing=false) {
    const o = q.options
    const meter = o.formula === 'meter-demo-v1'
    const dh = (n?: number) => n == null ? '—' : n.toFixed(2).replace('.', ',') + ' DH'
    const source = o.fuel_kind === 'reference' ? 'Référence historique'
      : o.fuel_kind === 'simulated' ? 'Simulation' : o.fuel_kind === 'declared' ? 'Déclaration' : 'Relevé'
    return (
      <Box kind="fare">
        <T kind="caption">
          {(q.options.category || 'Voiture').toUpperCase()} ·{' '}
          {user.private_pilot ? 'ESSAI GRATUIT' : 'ESPÈCES'}
        </T>
        <T kind="amount">
          {q.pricing.total_mad.toFixed(2).replace('.', ',')} DH
        </T>
        {!reviewing && <T>
          {[q.origin, ...(q.options.stops || []), q.destination]
            .map((p) => p.label)
            .join(' → ')}
        </T>}
        <T>
          {(q.route.distance_m / 1000).toFixed(1)} km · trajet estimé{' '}
          {Math.ceil(q.route.duration_s / 60)} min
        </T>
        <T kind="caption">{meter ? 'Compteur simulé de jour · non officiel' : 'Prix estimé, non officiel'}</T>
        <Fold kit={kit} title="Détail du prix">
          {reviewing && <T>{[q.origin,...(o.stops || []),q.destination].map(p=>p.label).join(' → ')}</T>}
          <T>Prise en charge · {dh(q.pricing.base_mad)}</T>
          {meter ? <>
            <T>{o.ticks} tranches de {o.tick_m} m × {dh(o.tick_mad)}</T>
            <T>Minimum de {dh(o.minimum_mad)} · complément de {dh(o.minimum_adjustment_mad)}</T>
            <T>Attente et nuit exclues. Le montant réel dépend du compteur du taxi.</T>
            <T kind="strong">Coûts du conducteur, sans supplément</T>
          </> : <>
            <T>{o.travel_mad == null ? 'Distance et frais' : 'Distance'} · {dh(o.travel_mad ?? q.pricing.distance_mad)}</T>
            <T>Temps de trajet · {dh(q.pricing.duration_mad)}</T>
            {o.travel_mad == null && o.fuel_date && <T>Frais déjà inclus dans la distance</T>}
          </>}
          {o.fuel_date && <>
            <T>{o.fuel_type === 'diesel' ? 'Gasoil' : 'Essence'} · {dh(o.fuel_mad)}</T>
            <T>Entretien estimé · {dh(o.maintenance_mad)}</T>
            {!meter && <T>Service · {dh(o.service_mad)}</T>}
            {o.vehicle_reference && <T>Modèle de référence · {o.vehicle_reference}</T>}
            {o.fuel_litres != null && <T>Consommation indicative · {o.litres_per_100km?.replace('.', ',')} L/100 km, soit {o.fuel_litres.toFixed(3).replace('.', ',')} L à {o.price_per_litre?.replace('.', ',')} DH/L</T>}
            <T>{source} · {o.fuel_source} · {o.fuel_kind === 'reference' ? o.fuel_date.split('-').reverse().join('/') : date(o.fuel_date)}</T>
          </>}
          <T>Barème · {q.pricing.version} · {o.formula}</T>
        </Fold>
                    </Box>
    )
  }
  function ride(r: R, offer = false) {
    const path = '/rides/' + r.id,
      mine = r.passenger_id === user.id
    if (live && mine && r.demo_mode==='offers' && r.status==='requested') return offerDeck(r)
    const playing=live && mine && !!r.demo_motion
    const remaining = Math.max(0, Math.ceil((Date.parse(r.scheduled_at || r.created_at)+1200000-now)/1000))
    const nav = r.status==='in_progress' ? r.quote.destination : r.quote.origin
    const coords = nav.latitude+','+nav.longitude
    return (
      <Box key={r.id} kind={playing?'liveJourney':'card'}>
        {playing && r.demo_motion ? <>
          {r.status==='driver_arrived' ? <T kind="notice">{r.driver_name} vous attend au départ</T>
            : <T kind="title">{r.status==='accepted'?r.driver_name+' arrive':'En route'}</T>}
          <T>{(r.status==='in_progress'?r.quote.destination:r.quote.origin).label}</T>
          {r.status!=='driver_arrived' && <JourneyClock key={r.status} kit={kit} motion={r.demo_motion} pickup={r.status==='accepted'}/>}
          <Box kind="driverLine">
            {nearby[0] && <kit.Proof format="driver" value={nearby[0].avatar} label={r.driver_name||'Conducteur'}/>}
            <Box kind="driverInfo">
              <T kind="strong">{r.driver_name} · {r.vehicle?.make} {r.vehicle?.model}</T>
              <T>{r.vehicle?.plate} · simulation</T>
            </Box>
          </Box>
          {r.status==='driver_arrived' && button('Je suis à bord · Démarrer',()=>run(()=>call(path+'/demo/start',{})),true)}
          {r.status!=='in_progress' && <DemoContact kit={kit} ride={r}/>}
          <Fold kit={kit} title="Détails de la course" note={r.quote.pricing.total_mad.toFixed(2).replace('.',',')+' MAD'}>
            {detail(r.quote)}
          </Fold>
        </> : <>
        <T kind="strong">
          {r.demo_mode==='refused' && r.status==='requested'?'Demande sans conducteur':r.status === 'requested'
            ? r.scheduled_at
              ? 'Demande enregistrée · conducteur non garanti'
              : 'Recherche de conducteur…'
            : labels[r.status]}
        </T>
        <T>
          {date(r.scheduled_at || r.created_at)} {r.cancellation_reason}
        </T>
        {live && !offer && <Box kind="progress">
          {['requested','accepted','driver_arrived','in_progress'].map((stage,i)=>
            <Box key={stage} kind={i<=['requested','accepted','driver_arrived','in_progress'].indexOf(r.status)?'done':'next'}/>)}
        </Box>}
        {live && mine && !!r.demo_mode && <Box kind="fare">
              {r.demo_declined && <T>Nabil a décliné la course.</T>}
              {driverCards()}
              {!nearby.length && <T kind="caption">Simulation</T>}
              {r.status==='requested' && r.demo_mode==='refused' &&
                post('Chercher un autre conducteur',path+'/demo/retry',{},true)}
              {r.status==='accepted' && post('Simuler l’arrivée',path+'/demo/arrive',{},true)}
              {r.status==='driver_arrived' && post('Simuler le départ',path+'/demo/start',{},true)}
              {r.status==='in_progress' && post('Terminer la simulation',path+'/demo/complete',{},true)}
            </Box>}
        {live && !offer && !r.demo_mode && ['accepted','driver_arrived','in_progress'].includes(r.status) &&
          <RideProfile key={r.id} kit={kit} call={call} run={run} ride={r.id} passenger={mine}/>}
        {detail(r.quote)}
        </>}
        {!!r.quote.options.landmark && <T kind="strong">Rendez-vous · {r.quote.options.landmark}</T>}
        {offer && <T>Expiration dans {Math.floor(remaining/60)} min {remaining%60} s</T>}
        {!offer && r.driver_id && !live && block(mine?r.driver_id:r.passenger_id)}
        {offer ? (
          <Box kind="row">
            {post('Accepter', path + '/accept', {}, true)}
            {post('Refuser', path + '/decline')}
          </Box>
        ) : (
          <>
            {!!r.driver_name && !playing && !(live && r.demo_mode && nearby.length) && (
              <T>
                {r.driver_name}
                {r.driver_is_simulated ? ' · simulé' : ''} · {r.vehicle?.make}{' '}
                {r.vehicle?.model} · {r.vehicle?.plate}
              </T>
            )}
            {r.status === 'requested' && mine && r.scheduled_at && (
              <>
                {schedule}
                {post('Modifier l’heure', path + '/schedule', {
                  departure_local: when,
                })}
              </>
            )}
            {mine &&
              r.status === 'requested' &&
              !r.demo_mode && !fleet.some((v) => v.category === r.quote.options.category) && (
                <T>Aucun conducteur disponible actuellement</T>
              )}
            {['accepted', 'driver_arrived', 'in_progress'].includes(
              r.status,
            ) && (
              <>
                {live && (
                  <>
                    {!r.demo_mode && <Box kind="fare">
                      <T kind="strong">{stale?'Position expirée':car?
                        (car.source==='simulated'?'Position simulée':'Dernière position')+' · il y a '+positionAge+' s'
                        : gps?'Localisation en cours…':'Position non partagée'}</T>
                      {!mine && <>
                        <T>Le passager et les personnes qui suivent ce trajet peuvent voir votre position. Gardez cet écran ouvert.</T>
                        {gps || car ? button('Arrêter le partage de position',()=>{
                          setGps(false)
                          return run(async()=>{
                            await positionWrite.current?.catch(()=>undefined)
                            await call(path+'/position/stop',{})
                          },'Position retirée')
                        }) : button('Partager ma position',()=>setGps(true))}
                      </>}
                    </Box>}
                    {approach && !stale && r.status === 'accepted' && (
                      <T>
                        Prise en charge dans environ{' '}
                        {Math.ceil(approach.duration_s / 60)} min
                      </T>
                    )}
                    {!!daily?.phone && button('Appeler mon contact',()=>kit.open('tel:'+daily.phone))}
<Fold kit={kit} title="Aide et sécurité" >
                    <I label="Signaler un incident · assistance non urgente" value={incident} set={setIncident}/>
                    {button('Envoyer le signalement',()=>run(async()=>{
                      await call('/daily/incident',{ride:r.id,detail:incident})
                      setIncident('')
                    },'Signalement transmis'),false,incident.trim().length<4)}
                    {!!r.driver_id && block(mine?r.driver_id:r.passenger_id)}
</Fold>
                    {mine ? (
                      <>
                        {!r.demo_mode && r.status==='driver_arrived' && <ShowQR key={r.id} kit={kit} call={call} run={run} purpose="pickup" ride={r.id}/>}
                        {!!code && !r.demo_mode && <T kind="strong">PIN de départ · {code}</T>}
                        {!!r.trusted_tracking && <T kind="notice">Suivi activé pour votre proche.</T>}
                        {!!r.link_until && Date.parse(r.link_until)>now && <T kind="notice">Lien de suivi actif jusqu’au {date(r.link_until)}</T>}
                        {(!!r.trusted_tracking || (!!r.link_until && Date.parse(r.link_until)>now)) &&
                          post('Arrêter le suivi des proches',path+'/sharing/revoke')}
                        <Fold kit={kit} title="Partage du suivi">
                        <T>Le lien expire après 2 h ou à la fin du trajet. Un nouveau lien remplace le précédent.</T>
                        {button('Partager le suivi · 2 h', () =>
                          run(async () => {
                            const d = await call<{ token: string }>(
                              path + '/sharing/share',
                              {},
                            )
                            await kit.share(kit.web + '/#suivi=' + d.token)
                          }, 'Lien de suivi créé'),
                        )}
                        </Fold>
                      </>
                    ) : (
                      <>
<Fold kit={kit} title="Ouvrir la navigation" >
                    <Box kind="row">
                          {button('Google Maps',()=>kit.open('https://www.google.com/maps/dir/?api=1&destination='+coords))}
                          {button('Waze',()=>kit.open('https://waze.com/ul?ll='+coords+'&navigate=yes'))}
                        </Box>
                        <T>Navigation vers {nav.label} · vérifiez les étapes séparément</T>
                        <T>Manipulez le téléphone uniquement à l’arrêt.</T>
                        </Fold>
                    {r.status === 'accepted' &&
                          post('Je suis arrivé', path + '/arrive', {}, true)}
                        {r.status === 'driver_arrived' && (
                          <>
                            <Reader key={r.id} kit={kit} call={call} run={run} ride={r.id}/>
                            <I
                              label="PIN du passager"
                              value={code}
                              set={setCode}
                            />
                            {post(
                              'Démarrer',
                              path + '/start',
                              { pin: code },
                              true,
                            )}
                          </>
                        )}
                        {r.status === 'in_progress' &&
                          post(
                            'Terminer la course',
                            path + '/complete',
                            {},
                            true,
                          )}
                      </>
                    )}
                  </>
                )}
              </>
            )}
            {['accepted', 'driver_arrived', 'requested'].includes(r.status) && (
              cancelAction('Annuler la course', path+'/cancel')
            )}
            {!user.private_pilot &&
              r.status === 'completed' &&
              (r.paid ? (
                <T>Espèces reçues</T>
              ) : mine ? (
                <T>Paiement à confirmer</T>
              ) : (
                post('Confirmer les espèces reçues', '/cash/ride/' + r.id)
              ))}
            {history &&
              mine &&
              button('Refaire ce trajet', () => {
                change(
                  [
                    r.quote.origin,
                    ...(r.quote.options.stops || []),
                    r.quote.destination,
                  ].map(resolved),
                )
                setLater(false)
                go('Réserver')
              })}
            {history && r.status==='completed' && <TripSummary kit={kit} ride={r} viewer={user.id} call={call}/>}
            {history && r.driver_id && button('Ouvrir la conversation', () => go('Messages',r.id))}
          </>
        )}
      </Box>
    )
  }
  const q = live ? current.quote : quote
  const mapData: MapData = {
    expanded:collapsed,
    pick,
    pending,
    points: motion?.approach ? [q!.origin] : live
      ? [q!.origin, ...(q!.options.stops || []), q!.destination]
      : pins.length
        ? pins
        : fields.map((f) => f.p || null),
    heat: driver && !live ? heat : undefined,
    motion: motion && current ? {key:current.id+current.status,seconds:motion.seconds,end:motion.end,category:current.quote.options.category} : undefined,
    car: live && !motion && !stale ? car : undefined,
    nearby: !motion && nearby.length ? live && current.status==='in_progress' ? [] :
      live && current.status==='driver_arrived' ? [{...current.quote.origin,label:nearby[0].name}] :
      matching==='offers' ? [nearby[Math.min(slide,nearby.length-1)].position] : nearby.map(d=>d.position) : undefined,
    line: motion?.approach || (
      live && approach && !stale && current.status === 'accepted'
        ? approach.geometry.coordinates
        : q?.route.geometry.coordinates || line),
  }
  const dates = (pool && publish) || later
  function search() {
    return run(async () => {
      const id = revision.current
      setSeries(undefined)
      setDetour(undefined)
      const found = (await session((token) =>
        api.searchCarpools(
          {
            origin_latitude: route.origin.latitude,
            origin_longitude: route.origin.longitude,
            destination_latitude: route.destination.latitude,
            destination_longitude: route.destination.longitude,
            radius_m: 3000,
            ...(day ? { departure_day: day } : {}),
          },
          token,
        ),
      )) as Trip[]
      if (id === revision.current) {
        setCampusMode(false);setResults(found);setPoolPage('results')
        setPins(found.flatMap((t) => [t.origin, t.destination]))
        setLine([])
      }
    })
  }
  const matched = results?.filter(
    (t) => (!campusMode || (!t.bookings.length && t.status==="published")) && (!t.student_only || Number(count)===1) && /^\d+$/.test(count) && Number(count)>0 && t.seats_remaining >= Number(count) && t.driver_id !== user.id,
  )
  const landingMap = !live && !finished && !confirmed && !pool && index===-1 && !valid && !online
  const compactMap = !(landingMap || pick || live || pins.length || heat || (valid && !confirmed) || collapsed)
  const routeMap = valid && !confirmed && !pick && !live && !pool && !collapsed
  const choosing = index >= 0 && !confirmed && !driver
  function switchView(next:PoolView, offer:boolean, from?:CampusGroup) {
    showPoolMenu(false)
    setPoolPage(next)
    selectCircle(undefined)
    setPublish(offer)
    setCampusMode(false)
    setAnswering(!!from)
    setGroup(false)
    setSolidarity(!!from)
    setWeeks(1)
    setWhen(from?.local || '')
    setDay('')
    setSeats('1')
    setCount('1')
    setConditions('')
    setPrice('')
    setCost('')
    agree(false)
    setSeries(undefined)
    setIndex(-1)
    setPick(false)
    collapse(false)
    msg('')
    change(from ? [resolved(from.origin),resolved(from.destination)] : [empty(), empty()])
  }
  const campusRequest = poolPage==='campus' && <>
    <T kind="title">Mon campus</T>
    {!daily ? <T>Chargement du pass…</T> : !approved ?
      <>
        <T>Avec un pass validé, demandez une place gratuite vers votre campus.</T>
        {button(pass?.status==='pending'?'Suivre ma demande de pass':'Demander mon pass étudiant',()=>go('Profil','pass'),true)}
      </> :
      <>
        <T kind="strong">{pass?.campus.label}</T>
        {!choosing && button('Voir les places gratuites',openCampus)}
        {!choosing && <B variant="menu" note="Un trajet chaque semaine" on={openCircles}>Cercles campus</B>}
        {request===undefined ? <T>Chargement…</T> : request ?
          <Box kind="card">
            <T kind="strong">Ma demande en ligne</T>
            <T>{request.origin.label} · {date(request.at)}</T>
            <T>Vous recevrez une notification si une offre correspond. La place reste à réserver.</T>
            {button('Retirer ma demande',()=>run(async()=>{
              await call('/carpools/campus-request/'+request.id+'/withdraw',{})
              setRequest(null)
              change([empty(),empty()])
              agree(false)
            },'Demande retirée'))}
          </Box> :
          <>
            <T kind="strong">Demander un trajet gratuit</T>
            <T>Choisissez un lieu public, par exemple une gare. Évitez votre adresse personnelle.</T>
            <Box kind="journey">{place(fields[0],0)}</Box>
            {!choosing && <>
              {schedule}
              <T>Départ sous 14 jours. Alerte si une nouvelle offre part à moins de 500 m et à 15 min près, vers votre campus.</T>
              <B primary={consent} on={()=>agree(!consent)}>
                {consent?'✓ Partage autorisé · annuler':'Autoriser le partage du lieu, du campus et de l’heure avec les conducteurs'}
              </B>
              {button('Publier ma demande',()=>run(async()=>{
                const active=await call<CampusRequest>('/carpools/campus-request',{origin:fields[0].p,departure_local:when})
                setRequest(active)
              },'Demande publiée · aucune place réservée'),true,!consent || !fields[0].p || !when)}
            </>}
          </>}
      </>}
  </>
  const boardView = poolPage==='board' && <>
    <T kind="title">Demandes étudiantes</T>
    <B variant="menu" note="Proposer des départs chaque semaine" on={openCircles}>Cercles campus</B>
    <T>Vous allez dans la même direction ? Proposez une place gratuite. Les étudiants choisissent ensuite de la réserver.</T>
    {board===undefined ? <T>Chargement…</T> : !board.length ?
      <Box kind="card">
        <T>Aucune demande pour le moment.</T>
        {button('Proposer un départ gratuit',()=>{switchView('form',true);setSolidarity(true)})}
      </Box> : board.map((g,i)=>
        <Box kind="card" key={g.at+'-'+i}>
          <T kind="caption">{date(g.at)}{g.simulated?' · Démo':''}</T>
          <T kind="strong">{g.origin.label} → {g.destination.label}</T>
          <T>{g.count===1?'1 étudiant cherche une place':g.count+' étudiants cherchent une place'}</T>
          {button('Proposer ce trajet',()=>switchView('form',true,g),true)}
        </Box>)}
  </>
  function openCircles(){
    switchView('circles',!user.roles.includes('passenger'))
  }
  function circleCard(c:Circle) {
    const next=c.dates[0]
    const weekday = new Intl.DateTimeFormat('fr-FR',{weekday:'long',timeZone:moroccoZone(next.at)}).format(new Date(next.at))
    const free=c.dates.findIndex(d=>!d.posted)
    return <Box kind="card" key={c.id}>
      <T kind="caption">{c.simulated?'Démo · ':''}Chaque {weekday} à {next.local.slice(11)}</T>
      <T kind="strong">{c.origin.label.split(',')[0]} → {c.destination.label.split(',')[0]}</T>
      <T>{c.students} {c.students===1?'étudiant':'étudiants'} · {c.volunteers} {c.volunteers===1?'volontaire':'volontaires'}</T>
      <T>Prochain départ souhaité · {date(next.at)}</T>
      <Fold kit={kit} title="Calendrier" note={c.dates.length+' dates restantes sur '+c.total}>
        {c.dates.map(d=><T key={d.at}>{date(d.at)}{d.posted?' · Offre publiée':''}</T>)}
      </Fold>
      {!c.membership && <>
        {c.can_study && button('Rejoindre comme étudiant',()=>run(()=>call('/circles/'+c.id+'/join',{}),'Cercle rejoint · pensez à réserver vos dates'),true)}
        {user.roles.includes('driver') && button('Devenir conducteur volontaire',()=>run(()=>call('/circles/'+c.id+'/join?volunteer=true',{}),'Vous pouvez maintenant proposer vos dates'),!c.can_study)}
      </>}
      {c.membership==='student' && button('Voir les départs du cercle',()=>run(async()=>{
        const offered=await call<Trip[]>('/circles/'+c.id+'/offers')
        setCount('1')
        setCampusMode(true)
        selectCircle(c)
        setResults(offered)
        setPoolPage('results')
      }),true)}
      {c.membership==='driver' && !!c.students && (free<0?<T>Toutes vos dates sont publiées.</T>:
        button('Proposer mes dates',()=>{
          const first=c.dates[free]
          switchView('form',true,{...c,...first,count:c.students})
          selectCircle(c)
        },true))}
      {c.membership && <Fold kit={kit} title="Quitter le cercle">
        <T>Vos offres et vos réservations restent dans Mes trajets.</T>
        {button('Confirmer mon départ du cercle',()=>run(()=>call('/circles/'+c.id+'/leave',{}),'Vous avez quitté le cercle'))}
      </Fold>}
    </Box>
  }
  const circleView = poolPage==='circles' && <>
    <T kind="title">Cercles campus</T>
    <T>Un rendez-vous par semaine. Rejoignez un groupe, puis réservez les dates qui vous conviennent.</T>
    {user.roles.includes('passenger') && (approved ?
      button('Créer un cercle',()=>switchView('newCircle',false),true)
      : button('Voir mon pass étudiant',()=>go('Profil','pass')))}
    {!circles ? <T>Chargement…</T> : !circles.length ?
      <T>Aucun cercle disponible pour le moment.</T> : circles.map(circleCard)}
  </>
  const createCircle = poolPage==='newCircle' && <>
    <B variant="back" on={openCircles}>Cercles campus</B>
    <T kind="title">Créer un cercle</T>
    <T kind="strong">Vers {pass?.campus.label}</T>
    <T>Choisissez un point de rencontre public. Les conducteurs et les étudiants éligibles verront le lieu, le campus et le calendrier.</T>
    <Box kind="journey">{place(fields[0],0)}</Box>
    {!choosing && <>
      <T>Premier départ dans les 28 jours</T>
      {schedule}
      <Box kind="row">{[4,8,16].map(n=>button(n+' semaines',()=>setTerm(n),term===n))}</Box>
      <T>Le pass doit rester valable jusqu’au dernier départ. Aucune réservation automatique.</T>
      {button('Publier ce rendez-vous hebdomadaire',()=>run(async()=>{
        await call('/circles?weeks='+term,{origin:fields[0].p,departure_local:when})
        openCircles()
      },'Cercle rejoint'),true,!when || !fields[0].p || !approved)}
    </>}
  </>
  const startDate=selectedCircle?.dates.findIndex(d=>d.local===when)??-1
  const availableWeeks=selectedCircle && startDate>=0 ?
    selectedCircle.dates.slice(startDate,startDate+8).findIndex(d=>d.posted) : -1
  const maxWeeks=selectedCircle ? (availableWeeks<0?Math.min(8,selectedCircle.dates.length-startDate):availableWeeks) : 8
  const mode = poolPage==='circles'||poolPage==='newCircle'||selectedCircle?'Cercles campus':poolPage==='mine'?'Mes trajets':poolPage==='board'?'Demandes étudiantes':
    poolPage==='campus'||(poolPage==='results' && campusMode)?'Mon campus':publish?'Publier une offre':'Trouver une place'
  const poolNavigation = pool && !choosing && <Box kind="poolSwitch">
    <B variant="disclosure" expanded={poolMenu} disabled={busy} on={()=>showPoolMenu(!poolMenu)}
      note={mode}>Covoiturage</B>
    {poolMenu && <Box kind="revealed">
      {button('Cercles campus',openCircles)}
      {user.roles.includes('passenger') && <>
        {button('Trouver une place',()=>switchView('form',false))}
        {button('Mon campus · demander un trajet',()=>switchView('campus',false))}
      </>}
      {user.roles.includes('driver') && <>
        {button('Publier une offre',()=>switchView('form',true))}
        {button('Demandes étudiantes',()=>switchView('board',true))}
      </>}
      {button('Mes trajets',()=>switchView('mine',publish))}
    </Box>}
  </Box>
  const totalCost=cost.replace(',','.')
  const perSeat=price.replace(',','.')
  const capacity=cars.find(v=>v.id===vehicle)?.seats
  const seatCount=Number(seats)
  const seatOK=Number.isInteger(seatCount) && seatCount>0 && seatCount<=(capacity??8)
  const costOK=/^\d{1,8}(?:\.\d{1,2})?$/.test(totalCost) && Number(totalCost)>0
  const ceiling=Math.floor(Math.round(Number(totalCost)*100)/(seatCount+1))/100
  const priceOK=/^\d{1,8}(?:\.\d{1,2})?$/.test(perSeat) && Number(perSeat)<=ceiling
  const form = (
    <>
      <T kind="title">
        {pool
          ? publish
            ? 'Publier une offre'
            : 'Trouver une place'
          : confirmed
            ? quote
              ? 'Votre devis'
              : 'Choisir un véhicule'
            : 'Où va-t-on ?'}
      </T>
      {pool && !choosing && !publish && <B variant="menu" note="Demander un trajet ou voir les places gratuites"
        on={()=>switchView('campus',false)}>Mon campus</B>}
      {pool && !choosing && publish && !answering && <B variant="menu"
        note="Proposer un départ gratuit à partir d’une demande" on={()=>switchView('board',true)}>Demandes étudiantes</B>}
      {pool && answering && <T kind="notice">Offre gratuite préremplie · vérifiez le départ, le véhicule et les places avant publication.</T>}
      {confirmed && !pool ? (
        <B
          variant="edit"
          on={() => {
            confirm(false)
            setQuote(undefined)
            revision.current++
          }}
          note={fields.map((f) => f.text.split(',')[0]).join(' → ')}
        >
          Modifier le trajet
        </B>
      ) : (
        <>
          {selectedCircle && startDate>=0 && poolPage==='form' ? <Box kind="card">
            <T kind="strong">{selectedCircle.origin.label} → {selectedCircle.destination.label}</T>
            <Fold kit={kit} key={when} title="Premier départ" note={date(selectedCircle.dates[startDate].at)}>
              {selectedCircle.dates.filter(d=>!d.posted).map(d=>button(date(d.at),()=>{setWhen(d.local);setWeeks(1)},when===d.local))}
            </Fold>
          </Box> : <Box kind="journey">{fields.map(place)}</Box>}
          {!pool && !choosing && (later || !!fields[0].p) && (
              <B variant="schedule" expanded={later} on={()=>setLater(!later)}>
                {later ? 'Partir maintenant' : 'Programmer pour plus tard'}
              </B>
            )}
            {!pool && later && !choosing && schedule}
          {!pool && !choosing && valid && button(
              'Voir les prix',
              () => {
                setIndex(-1)
                setPick(false)
                confirm(true)
              },
              true,
              !valid || (later && !when),
            )}
          {index===-1 && !valid && daily?.journeys?.filter(j=>!pool || publish || j.points.length===2).map(j=>
            <B key={j.name} variant="favorite" note={j.points.map(p=>p.label.split(',')[0]).join(' → ')}
              on={()=>{change(j.points.map(resolved));setIndex(-1)}}>{j.name}</B>)}
          {index===-1 && valid && !pool && <Fold kit={kit} title="Enregistrer ce trajet">
            <I label="Nom du trajet fréquent" value={journey} set={setJourney}/>
            {button('Mémoriser ce trajet',()=>run(async()=>{
              await call('/daily/journey',{name:journey,points})
              setJourney('')
            },'Trajet enregistré'),false,journey.trim().length<2)}
          </Fold>}
          {!selectedCircle && !choosing && !!fields[0].p && (!pool || publish) && fields.length < 4 && (
            <B
              variant="add"
              on={() => {
                change([
                  ...fields.slice(0, -1),
                  empty(),
                  fields[fields.length - 1],
                ])
                setIndex(fields.length - 1)
                setPick(false)
              }}
            >
              Ajouter une étape
            </B>
          )}
          {!pool && locateStart}
          {!pool && index === -1 && !fields[fields.length - 1].text && (
            <>
              {Object.keys(saved).some((k) => k !== '_recent') && (
                <Box kind="row">
                  {Object.entries(saved)
                    .filter(([name]) => name !== '_recent')
                    .map(([name, p]) => (
                      <B
                        key={name}
                        variant="favorite"
                        on={() => choose(fields.length - 1, p as P)}
                      >
                        {name}
                      </B>
                    ))}
                </Box>
              )}
              {!!saved._recent?.length && (
                <Box kind="recents">
                  <T kind="caption">Destinations récentes</T>
                  {saved._recent
                    .filter((p) => p.label !== fields[0].text)
                    .slice(0, 2)
                    .map((p, n) => (
                      <B
                        key={n}
                        variant="recent"
                        note={p.label.split(', ').slice(-2,-1).join('')}
                        on={() => choose(fields.length - 1, p)}
                      >
                        {p.label.split(', ')[0]}
                      </B>
                    ))}
                </Box>
              )}
            </>
          )}
        </>
      )}
      {!choosing && <>
      {pool && dates && !selectedCircle && schedule}
      {pool ? (
        publish ? (
          <>
            {vehicleList}
            {!vehicleList.length &&
              button('Gérer mes véhicules', () => go('Conducteur'))}
            <Fold kit={kit} title="Fréquence" note={weeks===1?'Un seul départ':weeks+' semaines'}>
            <Box kind="weekChoices">{[1,2,4,8].filter(n=>n<=maxWeeks).map(n=>button(n===1?'Une fois':n+' semaines',()=>setWeeks(n),weeks===n))}</Box>
            {weeks>1 && <T>Même jour et même heure pendant {weeks} semaines. Chaque départ se réserve et s’annule séparément.</T>}
            </Fold>
            <Box kind="fare">
              <T kind="strong">Covoiturage solidaire</T>
              <T>Offrez toutes les places de ce départ aux étudiants validés qui rejoignent leur campus à moins de 500 m de l’arrivée. Aucun paiement.</T>
              {!answering && button(solidarity?'Places offertes · désactiver':'Offrir mes places aux étudiants',()=>{
                setSolidarity(!solidarity);setGroup(false)
              },solidarity)}
            </Box>
            {!solidarity && daily?.community && button(group?'Réservé à '+daily.community:'Ouvert à tous · restreindre au groupe',()=>setGroup(!group),group)}
            <I label="Nombre de places" value={seats} set={setSeats} />
            {!!capacity && !seatOK && <T>Choisissez entre 1 et {capacity} places.</T>}
            <I label="Coût estimé en DH" value={cost} set={setCost} />
            {!!cost && !costOK && <T>Indiquez un coût positif avec deux décimales au maximum.</T>}
            {solidarity && <T>Coût à votre charge, sans paiement de l’étudiant.</T>}
            {!solidarity && costOK && seatOK && <>
              <T>Part maximale par passager · {ceiling.toFixed(2).replace('.',',')} MAD, conducteur inclus dans le partage.</T>
              {button('Appliquer cette part',()=>setPrice(ceiling.toFixed(2).replace('.',',')))}
              {!!price && !priceOK && <T>Vérifiez le montant et le plafond par place.</T>}
            </>}
            {solidarity?<T kind="strong">Contribution · 0 MAD par étudiant</T>:<I
              label="Contribution par place en DH"
              value={price}
              set={setPrice}
            />}
            <I
              label="Rendez-vous et conditions"
              value={conditions}
              set={setConditions}
            />
            {button(
              solidarity?'Publier mon offre gratuite':'Publier mon offre',
              () =>
                run(
                  async () => {
                    await call('/carpools', {
                      ...route,
                      weeks, circle_id:selectedCircle?.id, community_only:group, student_only:solidarity,
                      vehicle_id: vehicle,
                      departure_local: when,
                      seats: Number(seats),
                      estimated_cost_mad: totalCost,
                      contribution_mad: solidarity?0:perSeat,
                      conditions,
                    });setPoolPage('mine')},
                  weeks===1?'Trajet publié':weeks+' départs hebdomadaires publiés',
                ),
              true,
              !valid || !vehicle || !when || !costOK || !seatOK || (!solidarity && !priceOK),
            )}
          </>
        ) : (
          valid && <>
            <Fold kit={kit} title="Date et nombre de places" note={(day||"Toutes les dates")+" · "+count+(Number(count)>1?" places":" place")}><I
              label="Date du départ (facultatif)"
              type="date"
              value={day}
              set={(s) => {
                setDay(s)
                setResults(undefined)
              }}
            />
            <I label="Passagers" value={count} set={s=>{setCount(s);setSeries(undefined)}} />
            </Fold><T>Départ et arrivée à moins de 3 km des lieux choisis.</T>
            {button(
              'Chercher une place',
              search,
              true,
              !valid || !/^\d+$/.test(count) || Number(count) < 1,
            )}

          </>
        )
      ) : (
        <>
          {!confirmed ? null : (
            <>
              {!quote && (
                <>
                <T>{quickRequest ? 'Demandez la course, puis choisissez parmi les offres reçues. Prix estimés · démo.' :
                  prices === null ? 'Comparaison indisponible · demandez un devis' :
                  !prices ? 'Comparaison des prix…' :
                  fleet.length || later ? 'Prix estimés. Vous confirmerez à l’étape suivante.' :
                  user.is_simulated && !user.private_pilot && demo ? 'Les conducteurs proches du départ apparaîtront sur le devis · simulation.' :
                  'Aucun conducteur en ligne. Vous pouvez consulter les prix estimés.'}</T>
                <Box kind="vehicles">
                  {categories.map((c) => {
                    const list = fleet.filter((v) => v.category === c)
                    const count = list.length
                    return (
                      <B
                        key={c}
                        variant={c}
                        primary={category === c}
                        disabled={busy}
                        note={quickRequest ? undefined :
                          count
                            ? count +
                              ' en ligne · ' +
                              Math.max(...list.map((v) => v.seats)) +
                              ' pl. max' +
                              (list.some((v) => v.demo)
                                ? ' · simulation incluse'
                                : '')
                            : fleet.length ? 'Aucun en ligne' : undefined
                        }
                        on={() => {
                          revision.current++
                          setCategory(c)
                          setQuote(undefined)
                        }}
                      >
                        {(c === 'taxi' ? 'Taxi (simulation jour)' : c === 'moto' ? 'Moto 50 cm³' : c[0].toUpperCase() + c.slice(1)) +
                         (prices?.[c] != null ? ' · ' + prices[c].toFixed(2).replace('.', ',') + ' MAD' : '')}
                      </B>
                    )
                  })}
                </Box>
                </>
              )}
              {quickRequest && !quote && button('Demander une course',()=>run(async()=>{
                const id=revision.current
                const result=await call<Q>('/quotes',{...route,category})
                if(id!==revision.current)return
                const r=await call<R>('/rides',{quote_id:result.id,landmark,demo_mode:'offers'})
                setFocus(r.id)
                change([empty(),empty()])
              }),true)}
              {(!quote || Date.parse(quote.valid_until) <= Date.now()) &&
                button(
                  quote ? 'Renouveler le devis' : quickRequest ? 'Détail du devis et options' : 'Calculer le devis',
                  () =>
                    run(async () => {
                      const id = revision.current
                      const result = await call<Q>('/quotes', {
                        ...route,
                        category,
                      })
                      if (id === revision.current) setQuote(result)
                    }),
                  !quickRequest,
                )}
              {quote && (
                <>
                  {detail(quote,true)}

                  <T>
                    Valable jusqu’au {date(quote.valid_until)}
                    {later ? ' · départ ' + when.replace('T', ' ') : ''}
                  </T>
                  {button(
                    user.private_pilot
                      ? 'Réserver sans paiement'
                      : 'Réserver · ' +
                          quote.pricing.total_mad.toFixed(2).replace('.', ',') +
                          ' DH',
                    () =>
                      run(async () => {
                        const r = await call<R>('/rides', {
                          quote_id: quote.id, landmark,
                          ...(demo && !later && user.is_simulated && !user.private_pilot ? {demo_mode:demo}:{}),
                          ...(later ? { departure_local: when } : {}),
                        })
                        setDemo('offers')
                        setFocus(r.id)
                        change([empty(), empty()])
                      }),
                    true,
                    Date.parse(quote.valid_until) <= Date.now() ||
                      (later && !when),
                  )}
                  {user.is_simulated && !user.private_pilot && !later && <Fold kit={kit}
                    title="Mode de réservation" note={demo==='offers'?'Choisir parmi les offres':demo ? 'Réponse automatique · simulation' : 'Conducteur manuel'}>
                    {Object.entries({offers:'Choisir parmi les offres',retry:'Refus puis acceptation',accept:'Acceptation directe',decline:'Refus uniquement','':'Conducteur manuel'}).map(
                      ([mode,label])=>button(label,()=>setDemo(mode),demo===mode))}
                  </Fold>}
                  <Fold kit={kit} title="Ajouter un repère ou prévoir l’arrivée"><I label="Lieu précis, porte ou entrée" value={landmark} set={setLandmark}/>
                    <I type="datetime-local" label="Arrivée souhaitée" value={arrival} set={s=>{setArrival(s.replace(' ','T'));setRecommend('')}}/>
                  {!!arrival && button('Estimer quand partir',()=>run(async()=>{
                    const result=await call<{departure:string}>('/daily/leave',{arrival_local:arrival,quote:quote.id})
                    setRecommend(date(result.departure))
                  }))}
                  {!!recommend && <T>Départ conseillé · {recommend} · marge de 10 min, hors circulation et approche. Horaire de réservation inchangé.</T>}
</Fold>
              {quote && (
                <B variant="back" on={() => setQuote(undefined)}>
                  Changer de véhicule
                </B>
              )}

                </>
              )}
            </>
          )}
        </>
      )}
      </>}
    </>
  )
  // Show trips nearest to today first. Within each side of today, the
  // nearest departure takes priority over later recurring departures.
  const referenceTime = Date.now()
  const distanceInTime = (at:string) => Math.abs(Date.parse(at)-referenceTime)
  const visible = (status: string) =>
    filter === 'Tout' ||
    (filter === 'À venir' &&
      ['published', 'requested', 'accepted'].includes(status)) ||
    (filter === 'En cours' &&
      ['driver_arrived', 'in_progress'].includes(status)) ||
    labels[status] === filter
  return (
    <Box kind={history || help ? 'simple' : (collapsed ? 'workspace fullMap' : compactMap ? 'quietWorkspace' : routeMap ? 'workspace routeMap' : 'workspace')}>
      {!history && !help && (
        <Map compact={compactMap}
          data={mapData}
          event={(e) => {
            if(e.tap && landingMap && !pick && !collapsed){
              const target=fields[0].p && !driver ? fields.length-1 : 0
              setIndex(target);setPick(true)
              void reverse(target,e.tap.lat,e.tap.lng)
            }
            if (e.center)
              center.current = { lat: e.center.lat, lon: e.center.lng }
            if (e.tap && pick) void reverse(index, e.tap.lat, e.tap.lng)
            if (e.error) msg('Fond de carte indisponible')
          }}
        />
      )}
      <Box kind="panel">
        {!history && !help && !live && !finished && (
          <Handle closed={collapsed} toggle={() => collapse(!collapsed)} />
        )}
        {!!network && <T>{network}</T>}
        {busy && <T>En cours…</T>}
        {network==='Chargement…' && <Box kind="skeleton"><Box/><Box/></Box>}
        {!!message && <T kind="notice">{message}</T>}
        {(!collapsed || help || history || live) && (
          <>
            {help ? (
              <>
                {page==='Administration' && quality && <Box kind="card">
                  <T kind="strong">Qualité des données</T>
                  <T>Courses admissibles pour l’étude locale · {quality.eligible}</T>
                  <T>Groupes de 5 demandes ou plus par compte et heure sur 24 h · {quality.bursts}. À examiner, sans sanction automatique.</T>
                </Box>}
                {page==='Profil' && (!section ? <Box kind="menuList">
                  {user.roles.includes('passenger') && <B variant="menu" on={()=>setSection('pass')}
                    note={approved?'Valide · '+pass?.campus.label:pass?.status==='pending'?'En attente de validation':'Demander une place gratuite vers le campus'}>Pass étudiant</B>}
                  <B variant="menu" on={()=>setSection('qr')} note="Ajouter une photo ou vérifier un code">Photo et codes QR</B>
                  <B variant="menu" on={()=>setSection('settings')} note="Contacts, trajets et confidentialité">Préférences et sécurité</B>
                  <B variant="menu" on={()=>setSection('help')}>Aide et signalement</B>
                </Box> : <B variant="back" on={()=>setSection('')}>Retour au profil</B>)}
                {page==='Profil' && section==='qr' && <ProfileCard kit={kit} user={user} call={call} run={run}/>}
                {page==='Profil' && section==='pass' && user.roles.includes('passenger') && <Box kind="card">
                  <T kind="title">Pass étudiant</T>
                  <T>Une place gratuite vers votre campus sur les covoiturages solidaires. Le conducteur confirme chaque demande.</T>
                  {pass && <T kind="strong">{pass.campus.label} · {approved?'Valide jusqu’au '+date(pass.until!):pass.status==='pending'?'En attente de validation':pass.status==='refused'?'Refusé · vérifiez le justificatif et le campus':'Expiré'}</T>}
                  {pass?.status==='pending' && <T>Votre dossier a été envoyé. Vous pourrez présenter le pass après validation.</T>}
                  {approved && <ShowQR kit={kit} call={call} run={run} purpose="student"/>}
                  {approved ? button('Trouver un départ solidaire',()=>go('Covoiturage','campus'),true) : pass?.status!=='pending' && <>
                    <T kind="strong">1 · Choisissez votre campus</T>
                    <I label="Université ou faculté et ville" value={university} set={s=>{setUniversity(s);setCampus(undefined);setProof('');setCampuses([])}}/>
                    {button('Rechercher mon campus',()=>run(async()=>{
                      const options=await call<P[]>('/geo',{q:university.trim(),lat:34.02,lon:-6.84})
                      setCampuses(options)
                      if(!options.length)throw Error('Aucun campus trouvé')
                    }),false,university.trim().length<3)}
                    {campuses.map((p,i)=><B key={i} on={()=>setCampus(p)} primary={campus===p}>{p.label}</B>)}
                    {user.is_simulated && button('Campus de démo · Agdal (simulé)',()=>setCampus({label:'Campus démo Agdal',latitude:33.985,longitude:-6.86,source:'simulated'}))}
                    {campus && <T kind="strong">Campus choisi · {campus.label}</T>}
                    {campus && <>
                    <T kind="strong">2 · Ajoutez votre justificatif</T>
                    <T>Photo de carte étudiante ou attestation en cours de validité. Masquez les numéros privés. Seule l’administration consulte la photo, supprimée du dossier après décision. Pass valable 180 jours.</T>
                    {user.is_simulated && <T>Démo · utilisez uniquement une image fictive.</T>}
                    {button(proof?'Remplacer la photo':'Joindre un justificatif',()=>run(async()=>{
                      const photo=await kit.pickProof()
                      if(photo && photo.length>2800000)throw Error('Photo trop grande · maximum 2 Mo')
                      if(photo)setProof(photo)
                    }))}
                    {proof && <kit.Proof value={proof}/>}
                    {button('Envoyer mon dossier',()=>run(async()=>{
                      await call('/daily/student',{campus,proof});setProof('')
                    },'Dossier transmis'),true,!campus||!proof)}
                    </>}
                  </>}
                </Box>}
                {page==='Administration' && <Box kind="card">
                  <T kind="strong">Pass étudiants à vérifier · {queue.length}</T>
                  {queue.map(r=><Box key={r.id}>
                    <T>{r.name}{r.simulated?' · simulé':''} · {r.campus.label}</T>
                    <B on={()=>kit.open('https://www.openstreetmap.org/?mlat='+r.campus.latitude+'&mlon='+r.campus.longitude+'&zoom=17')}>Vérifier le campus sur la carte</B>
                    {reviewPhoto?.id===r.id ? <>
                      <kit.Proof value={reviewPhoto.proof}/>
                      <T>Contrôlez le nom, la validité et la correspondance du campus.</T>
                      {[true,false].map(approve=><B key={String(approve)} primary={approve} disabled={busy}
                        on={()=>run(async()=>{await call('/daily/students/'+r.user,{request:r.id,approve});setReviewPhoto(undefined)},'Dossier traité')}>
                        {approve?'Approuver le pass':'Refuser le dossier'}</B>)}
                      {button('Masquer la photo',()=>setReviewPhoto(undefined))}
                    </>:<B on={()=>run(async()=>setReviewPhoto(await call<{id:string;proof:string}>('/daily/students/'+r.user+'/proof')))}>Examiner le justificatif</B>}
                  </Box>)}
                </Box>}
                {page==='Profil' && section==='settings' && daily?.solidarity && (user.roles.includes('driver')||user.roles.includes('passenger')) && <Box kind="fare">
                  <T kind="strong">Mon bilan solidaire{user.is_simulated?' · simulation':''}</T>
                  {user.roles.includes('passenger') && <T>Trajets gratuits terminés · {daily.solidarity.received}</T>}
                  {user.roles.includes('driver') && <>
                    <T>{daily.solidarity.journeys} départ(s) terminé(s) · {daily.solidarity.students} étudiant(s) distinct(s)</T>
                    {daily.solidarity.badge && <T kind="strong">{daily.solidarity.badge}</T>}
                    {daily.solidarity.remaining>0 && <T>Prochain badge dans {daily.solidarity.remaining} trajet(s) solidaire(s).</T>}
                  </>}
                </Box>}
                {(page==='Administration' || section==='settings') && daily && <DailySettings kit={kit} user={user} cars={cars} daily={daily} closed={closed}
                  reviews={page==='Administration'?reviews:undefined}
                  submit={(path,payload,done)=>void run(async()=>{
                    const data = path==='/push' && (payload as {token:string|null}).token===null
                      ? {token:await kit.pushToken!()} : payload
                    await call('/daily'+path,data)
                    done?.()
                  },'Enregistré')}/>}
                {page==='Profil' && section==='settings' && daily?.journeys?.map(j=>post('Retirer le trajet · '+j.name,'/daily/forget',{name:j.name}))}
                {(page==='Administration' || section==='help') && <Fold kit={kit} initial={section==='help'} title="Besoin d’aide ?">
                <I
                  label="Votre demande ou réponse"
                  value={body}
                  set={setBody}
                />
                {['Assistance', 'Signalement'].map((subject) =>
                  button(subject, () =>
                    run(async () => {
                      await call('/tickets', { subject, body })
                      setBody('')
                    }, 'Demande enregistrée'),
                  ),
                )}
                {tickets.map((t) => (
                  <Box key={t.id} kind="card">
                    <T>
                      {t.subject} · {t.body}
                    </T>
                    <T>{t.answer || 'En attente'}</T>
                    {page === 'Administration' &&
                      post('Répondre', '/tickets/' + t.id, {
                        subject: 'Assistance',
                        body,
                      })}
                  </Box>
                ))}
</Fold>}
                {page === 'Administration' && (
                  <>
                    {button('Journal des actions',()=>toggleAudit(!showAudit),showAudit)}
                    {showAudit && audit.slice(0, 10).map((a, i) => (
                      <T key={i}>{a}</T>
                    ))}
                  </>
                )}
              </>
            ) : history ? (
              <>
                <T kind="title">Mes trajets</T>
<Fold kit={kit} title="Filtrer les trajets" note={filter}>
                    <Box kind="row">
                  {[
                    'Tout',
                    'À venir',
                    'En cours',
                    'Terminé',
                    'Annulé',
                    'Courses',
                    'Covoiturages',
                  ].map((s) => button(s, () => {setFilter(s);setHistoryLimit(5)}, filter === s))}
                </Box>
</Fold>
                    {!rides.some(r=>filter==='Courses'||visible(r.status)) && !trips.some(t=>filter==='Covoiturages'||visible(t.bookings.find(b=>b.passenger_id===user.id)?.status||t.status)) && <T>Aucun trajet à afficher.</T>}
                {[
                  ...rides.filter(r=>filter==='Courses'||visible(r.status)).map(r=>({
                    at:r.scheduled_at||r.created_at,
                    row:<Fold kit={kit} key={'ride'+r.id} title={r.quote.destination.label.split(',')[0]} note={date(r.scheduled_at||r.created_at)+' · '+labels[r.status]+' · '+r.quote.pricing.total_mad.toFixed(2)+' MAD'}>{ride(r)}</Fold>
                  })),
                  ...trips.filter(t=>filter==='Covoiturages'||visible(t.bookings.find(b=>b.passenger_id===user.id)?.status||t.status)).map(t=>({
                    at:t.departure_at,
                    row:<Fold kit={kit} key={'pool'+t.id} title={t.destination.label.split(',')[0]} note={date(t.departure_at)+' · Covoiturage · '+(t.student_only?'Gratuit':t.cost_share.contribution_mad+' MAD par place')}>{trip(t)}</Fold>
                  })),
                ].sort((a,b)=>distanceInTime(a.at)-distanceInTime(b.at)).slice(0,historyLimit+1).map(({row},i)=>
                  i===historyLimit ? <B key="more" on={()=>setHistoryLimit(n=>n+5)}>Voir plus de trajets</B> : row
                )}
              </>
            ) : finished ? (
              <Box kind="liveJourney">
                <T kind="title">Vous êtes à destination</T>
                <T>{finished.quote.destination.label}</T>
                <T kind="strong">{finished.driver_name} · {date(finished.completed_at!)}</T>
                <TripSummary key={finished.id} kit={kit} ride={finished} viewer={user.id} call={call}/>
                {button('Nouvelle course',()=>{setFocus('');msg('')})}
                {button('Voir mes trajets',()=>{setFocus('');go('Activité')})}
              </Box>
            ) : live ? (
              <>
                {active.length > 1 &&
                  active.map((r) =>
                    button(
                      r.quote.destination.label +
                        ' · ' +
                        date(r.scheduled_at || r.created_at),
                      () => setFocus(r.id),
                    ),
                  )}
                {ride(current)}
              </>
            ) : driver ? (
              <>
                <T kind="title">{online ? 'Vous êtes en ligne' : 'Prêt à conduire ?'}</T>
                {online ? (
                  button('Passer hors ligne', () =>
                    run(() =>
                      session((a) =>
                        api.setAvailability(
                          {
                            is_available: false,
                            vehicle_id: null,
                            latitude: null,
                            longitude: null,
                            position_source: null,
                          },
                          a,
                        ),
                      ),
                    ),
                  )
                ) : (
                  <>
                    {vehicleList}
                    {!!cars.length && !points.length && <T>Indiquez votre position pour passer en ligne.</T>}
                    {place(fields[0], 0)}
                    {locateStart}
                    {cars.length > 1 && !vehicle && <T>Choisissez votre véhicule pour passer en ligne.</T>}
                    {!!points.length && !!vehicle && button(
                      'Passer en ligne',
                      () =>
                        run(() =>
                          session((a) =>
                            api.setAvailability(
                              {
                                is_available: true,
                                vehicle_id: vehicle,
                                latitude: points[0].latitude,
                                longitude: points[0].longitude,
                                position_source: points[0].source,
                              },
                              a,
                            ),
                          ),
                        ),
                      true,
                      !vehicle || !points.length,
                    )}
                  </>
                )}
                {user.private_pilot && online && (
                  <T>
                    Gardez cet écran ouvert. Après une minute sans connexion,
                    vous repasserez hors ligne.
                  </T>
                )}
                {online && !offers.length && (
                  <Box kind="fare"><T kind="strong">En attente d’une course</T><T>Les demandes apparaîtront ici. Gardez cette page ouverte.</T></Box>
                )}
                {offers.map((r) => ride(r, true))}
                <Fold kit={kit} title="Mes revenus et la demande">
                {earnings && <EarningsPanel kit={kit} data={earnings}/>}
                <Box kind="row">
                  {button('Demande sur 28 jours',()=>run(async()=>{setHeat(await call<Heat[]>('/daily/demand'));setForecast('')}))}
                  {button('Prochaine heure',()=>run(async()=>{
                    const result=await call<{start:string;cells:Heat[]}>('/daily/forecast')
                    setForecast(date(result.start));setHeat(result.cells)
                  }))}
                  {heat && button('Masquer la demande',()=>{setHeat(undefined);setForecast('')})}
                </Box>
                {!!forecast && <T>{forecast} · moyenne des quatre mêmes créneaux hebdomadaires, estimation expérimentale sans validation prédictive.</T>}
                {heat && <T>{heat.length?'Demandes par zone · au moins 5 passagers distincts':'Aucune zone avec suffisamment de réservations non simulées.'}</T>}
                </Fold>
                <Fold key={cars.length ? 'existing' : 'empty'} kit={kit} title="Ajouter un véhicule"  initial={!cars.length && !online}>
                <Box kind="row">
                  {categories.map((c) =>
                    button(
                      c,
                      () => {
                        setCategory(c)
                        if (c === 'moto') setSeats('1')
                      },
                      category === c,
                    ),
                  )}
                </Box>
                <I label="Marque" value={make} set={setMake} />
                <I label="Modèle" value={model} set={setModel} />
                <I label="Immatriculation" value={plate} set={setPlate} />
                <I label="Places passager" value={seats} set={setSeats} />
                {button('Ajouter le véhicule', () =>
                  run(async () => {
                    const v = await call<Vehicle>('/vehicles', {
                      category,
                      make,
                      model,
                      plate,
                      seats: Number(seats),
                    })
                    setVehicle(v.id)
                    setPlate('')
                  }, 'Véhicule ajouté'),
                )}</Fold>
              </>
            ) : pool ? (
              <>
                {poolNavigation}
                {!choosing && !poolMenu && poolPage==='form' && !answering && <B variant="menu" on={()=>switchView('mine',publish)}>Mes trajets</B>}
                {poolMenu ? null : poolPage==='circles' ? circleView : poolPage==='newCircle' ? createCircle : poolPage==='campus' ? campusRequest : poolPage==='board' ? boardView : poolPage==='mine' ? <>
                  <B variant="back" on={()=>switchView('form',publish)}>{publish?'Publier une offre':'Trouver une place'}</B>
                  <T kind="title">Mes covoiturages</T>
                  {trips.length===0 && <T>Aucun covoiturage pour le moment.</T>}
                  {[...trips].sort((a,b)=>Number(b.bookings.some(x=>x.status==='requested'))-Number(a.bookings.some(x=>x.status==='requested'))).map(trip)}
                </> : poolPage==='results' ? <>
                  <T kind="title">{selectedCircle?'Départs du cercle':campusMode?'Vers mon campus':'Départs disponibles'}</T>
                  {campusMode && <T>{pass?.campus.label} · Une place gratuite par étudiant, après accord du conducteur.</T>}
                  {selectedCircle ? button('Cercles campus',openCircles) : campusMode ? button('Mon campus',()=>switchView('campus',false)) : button('Modifier la recherche',()=>{setPoolPage('form');setSeries(undefined);setResults(undefined);setPins([]);setLine([])})}
                  {!matched?.length && <T>{campusMode
                    ? 'Aucun nouveau départ solidaire. Retrouvez vos demandes dans Mes trajets.'
                    : 'Aucune place trouvée. Essayez une autre date ou un autre lieu.'}</T>}
                  {matched?.map(trip)}
                </> : form}
              </>
            ) : form}
          </>
        )}
      </Box>
    </Box>
  )
}
