import {moroccoZone} from '../../../packages/contracts/src/moroccoTime'
import { useEffect, useState, type FormEvent } from 'react'
import { apiErrorMessage, createApi, type Availability, type Position, type Quote, type Ride, type User, type Vehicle } from '@dini/contracts'

const api = createApi(import.meta.env.VITE_API_URL || 'http://localhost:8000')
type Authed = <T>(operation: (access: string) => Promise<T>) => Promise<T>
const date = (iso: string) => new Intl.DateTimeFormat('fr-MA', { timeZone: moroccoZone(iso), dateStyle: 'short', timeStyle: 'short' }).format(new Date(iso))
const money = (value: number) => `${value.toFixed(2)} MAD`
const statusLabel: Record<Ride['status'], string> = { requested: 'Demandée', accepted: 'Acceptée', driver_arrived: 'Conducteur arrivé', in_progress: 'En cours', completed: 'Terminée', cancelled: 'Annulée' }
const sourceLabel = (source: Position['source']) => source === 'simulated' ? 'simulée' : 'saisie manuellement'
const sampleOrigin: Position = { label: 'Point exemple Rabat (simulé)', latitude: 34.02088, longitude: -6.84165, source: 'simulated' }
const sampleDestination: Position = { label: 'Point exemple Salé (simulé)', latitude: 34.04380, longitude: -6.79834, source: 'simulated' }

export function RidePanel({ user, withSession }: { user: User; withSession: Authed }) {
  const [origin, setOrigin] = useState<Position>({ label: '', latitude: 0, longitude: 0, source: 'manual' })
  const [destination, setDestination] = useState<Position>({ label: '', latitude: 0, longitude: 0, source: 'manual' })
  const [quote, setQuote] = useState<Quote | null>(null)
  const [rides, setRides] = useState<Ride[]>([])
  const [openRides, setOpenRides] = useState<Ride[]>([])
  const [vehicles, setVehicles] = useState<Vehicle[]>([])
  const [availability, setAvailability] = useState<Availability | null>(null)
  const [plate, setPlate] = useState('')
  const [make, setMake] = useState('')
  const [model, setModel] = useState('')
  const [seats, setSeats] = useState(4)
  const [vehicleId, setVehicleId] = useState('')
  const [driverLat, setDriverLat] = useState('')
  const [driverLon, setDriverLon] = useState('')
  const [driverSource, setDriverSource] = useState<'manual' | 'simulated'>('manual')
  const [busy, setBusy] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const [loadFailed, setLoadFailed] = useState(false)
  const [message, setMessage] = useState('')

  async function reload() {
    const own = await withSession(api.rides); setRides(own)
    if (user.roles.includes('driver')) {
      const [fleet, ready, available] = await Promise.all([withSession(api.vehicles), withSession(api.availability), withSession(api.availableRides)])
      setVehicles(fleet); setAvailability(ready); setOpenRides(available)
      setVehicleId(current => current || ready.vehicle_id || fleet[0]?.id || '')
      setDriverLat(current => current || (ready.latitude === null ? '' : String(ready.latitude)))
      setDriverLon(current => current || (ready.longitude === null ? '' : String(ready.longitude)))
      if (ready.position_source) setDriverSource(ready.position_source)
    }
    setLoaded(true)
    setLoadFailed(false)
  }
  useEffect(() => { void reload().catch(error => { setLoaded(true); setLoadFailed(true); setMessage(apiErrorMessage(error)) }) }, [user.id])

  async function act(operation: () => Promise<unknown>, success: string) {
    setBusy(true); setMessage('')
    try { await operation(); await reload(); setMessage(success) }
    catch (error) { setMessage(apiErrorMessage(error)) }
    finally { setBusy(false) }
  }

  function positionForm(label: string, value: Position, set: (value: Position) => void) {
    return <fieldset className="position"><legend>{label}</legend>
      <label>Lieu<input required value={value.label} onChange={event => set({ ...value, label: event.target.value })} /></label>
      <div className="two"><label>Latitude<input required type="number" step="any" value={value.latitude || ''} onChange={event => set({ ...value, latitude: Number(event.target.value), source: 'manual' })} /></label><label>Longitude<input required type="number" step="any" value={value.longitude || ''} onChange={event => set({ ...value, longitude: Number(event.target.value), source: 'manual' })} /></label></div>
      <small>Source : {value.source === 'simulated' ? 'position simulée' : 'coordonnées saisies manuellement'}</small>
    </fieldset>
  }

  function routeDetails(value: Quote) {
    return <><p><b>{value.origin.label}</b> → <b>{value.destination.label}</b></p>
      <p>{(value.route.distance_m / 1000).toFixed(2)} km · {(value.route.duration_s / 60).toFixed(1)} min calculées</p>
      <p><small>Itinéraire calculé par OSRM sur OpenStreetMap. © OpenStreetMap contributors (ODbL). {value.origin.source === 'simulated' || value.destination.source === 'simulated' ? 'Une ou plusieurs positions sont simulées.' : 'Positions saisies manuellement.'}</small></p>
      <ol className="steps">{value.route.steps.slice(0, 12).map((step, index) => <li key={`${step.road}-${index}`}>{step.road} · {(step.distance_m / 1000).toFixed(2)} km</li>)}</ol></>
  }

  async function transition(ride: Ride, next: 'accept' | 'arrive' | 'start' | 'complete' | 'cancel') {
    if (next === 'cancel') {
      const reason = window.prompt('Motif de l’annulation (3 caractères minimum)')
      if (!reason || reason.trim().length < 3) return
      await act(() => withSession(access => api.cancelRide(ride.id, reason.trim(), access)), 'Course annulée')
      return
    }
    const methods = { accept: api.acceptRide, arrive: api.arriveRide, start: api.startRide, complete: api.completeRide }
    await act(() => withSession(access => methods[next](ride.id, access)), 'État de la course mis à jour')
  }

  return <section className="ride-section">
    <div className="section-head"><div><p className="eyebrow">COURSES IMMÉDIATES</p><h2>Demander ou conduire</h2></div><button type="button" disabled={busy} onClick={() => act(reload, 'Données actualisées')}>Actualiser</button></div>
    {user.roles.includes('passenger') && <div className="ride-box"><h3>Nouvelle course</h3>
      <p>Indiquez deux positions. Le devis est une estimation de démonstration en MAD, sans statut de tarif officiel.</p>
      <button type="button" onClick={() => { setOrigin(sampleOrigin); setDestination(sampleDestination) }}>Charger des positions simulées Rabat–Salé</button>
      <form onSubmit={(event: FormEvent) => { event.preventDefault(); act(async () => { setQuote(await withSession(access => api.createQuote({ origin, destination }, access))) }, 'Devis calculé') }}>
        {positionForm('Départ', origin, setOrigin)}{positionForm('Destination', destination, setDestination)}
        <button className="primary" disabled={busy}>Calculer l’itinéraire et le devis</button>
      </form>
      {quote && <div className="quote-card"><h4>Devis estimatif · {money(quote.pricing.total_mad)}</h4>{routeDetails(quote)}
        <p>Base {money(quote.pricing.base_mad)} + distance {money(quote.pricing.distance_mad)} + durée théorique {money(quote.pricing.duration_mad)}</p>
        <p><small>Paramètres {quote.pricing.version} · valable jusqu’au {date(quote.valid_until)} · estimation non officielle</small></p>
        <button className="primary" disabled={busy} onClick={() => act(async () => { await withSession(access => api.requestRide(quote.id, access)); setQuote(null) }, 'Demande envoyée')}>Demander cette course</button>
      </div>}
    </div>}

    {user.roles.includes('driver') && <div className="ride-box"><h3>Espace conducteur {user.is_simulated && <span className="tag">Conducteur simulé</span>}</h3>
      <form onSubmit={(event: FormEvent) => { event.preventDefault(); act(async () => { const vehicle = await withSession(access => api.createVehicle({ plate, make, model, seats }, access)); setVehicleId(vehicle.id); setPlate(''); setMake(''); setModel('') }, 'Véhicule ajouté') }}>
        <div className="two"><label>Immatriculation<input required value={plate} onChange={e => setPlate(e.target.value)} /></label><label>Marque<input required value={make} onChange={e => setMake(e.target.value)} /></label></div>
        <div className="two"><label>Modèle<input required value={model} onChange={e => setModel(e.target.value)} /></label><label>Places<input type="number" min={1} max={8} value={seats} onChange={e => setSeats(Number(e.target.value))} /></label></div>
        <button disabled={busy}>Ajouter le véhicule</button>
      </form>
      <div className="availability"><p>Disponibilité : <b>{availability?.is_available ? 'en ligne' : 'hors ligne'}</b></p>
        <label>Véhicule<select value={vehicleId} onChange={e => setVehicleId(e.target.value)}>{vehicles.map(vehicle => <option key={vehicle.id} value={vehicle.id}>{vehicle.make} {vehicle.model} · {vehicle.plate}</option>)}</select></label>
        <div className="two"><label>Latitude conducteur<input type="number" step="any" value={driverLat} onChange={e => { setDriverLat(e.target.value); setDriverSource('manual') }} /></label><label>Longitude conducteur<input type="number" step="any" value={driverLon} onChange={e => { setDriverLon(e.target.value); setDriverSource('manual') }} /></label></div>
        <button type="button" onClick={() => { setDriverLat('34.02088'); setDriverLon('-6.84165'); setDriverSource('simulated') }}>Utiliser une position simulée</button>
        <p><small>Position : {driverSource === 'simulated' ? 'simulée' : 'saisie manuellement'}. Aucun suivi GPS en direct.</small></p>
        <button disabled={busy || (!availability?.is_available && (!vehicleId || !driverLat || !driverLon))} onClick={() => act(() => withSession(access => api.setAvailability({ is_available: !availability?.is_available, vehicle_id: vehicleId || null, latitude: availability?.is_available ? null : Number(driverLat), longitude: availability?.is_available ? null : Number(driverLon), position_source: availability?.is_available ? null : driverSource }, access)), 'Disponibilité mise à jour')}>{availability?.is_available ? 'Passer hors ligne' : 'Se rendre disponible'}</button>
      </div>
      <h4>Demandes ouvertes</h4>{!loaded ? <p>Chargement…</p> : !loadFailed && openRides.length === 0 && <p>Aucune demande ouverte.</p>}
      {openRides.map(ride => <div className="ride-item" key={ride.id}>{routeDetails(ride.quote)}<p><b>{money(ride.quote.pricing.total_mad)}</b> · estimation non officielle</p><button disabled={busy || !availability?.is_available} onClick={() => transition(ride, 'accept')}>Accepter</button></div>)}
    </div>}

    <div className="ride-box"><h3>Mes courses</h3>{!loaded ? <p>Chargement…</p> : !loadFailed && rides.length === 0 && <p>Aucune course enregistrée.</p>}
      {rides.map(ride => <div className="ride-item" key={ride.id}><p><span className="tag">{statusLabel[ride.status]}</span> {ride.quote.origin.label} → {ride.quote.destination.label}</p>
        <p>{money(ride.quote.pricing.total_mad)} · {date(ride.created_at)}</p>
        {ride.driver_name && <p>Conducteur : {ride.driver_name} {ride.driver_is_simulated && <span className="tag">simulé</span>}</p>}
        <p><small>Positions : {sourceLabel(ride.quote.origin.source)} / {sourceLabel(ride.quote.destination.source)} · itinéraire OSRM calculé</small></p>
        <div className="ride-actions">{ride.driver_id === user.id && ride.status === 'accepted' && <button disabled={busy} onClick={() => transition(ride, 'arrive')}>Je suis arrivé</button>}
        {ride.driver_id === user.id && ride.status === 'driver_arrived' && <button disabled={busy} onClick={() => transition(ride, 'start')}>Démarrer</button>}
        {ride.driver_id === user.id && ride.status === 'in_progress' && <button disabled={busy} onClick={() => transition(ride, 'complete')}>Terminer</button>}
        {['requested', 'accepted', 'driver_arrived'].includes(ride.status) && <button disabled={busy} onClick={() => transition(ride, 'cancel')}>Annuler</button>}</div>
        <details><summary>Historique des états</summary><ol>{ride.events.map((item, index) => <li key={index}>{date(item.created_at)} · {statusLabel[item.to_status]}{item.reason && ` · ${item.reason}`}</li>)}</ol></details>
      </div>)}
    </div>{message && <p role="status" className="message">{message}</p>}
  </section>
}
