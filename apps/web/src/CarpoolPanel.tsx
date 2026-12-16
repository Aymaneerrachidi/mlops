import {moroccoZone} from '../../../packages/contracts/src/moroccoTime'
import {backendUrl} from './backend'
import { useEffect, useState, type FormEvent } from 'react'
import { apiErrorMessage, createApi, type CarpoolBooking, type CarpoolTrip, type Position, type User, type Vehicle } from '@dini/contracts'
import './carpool.css'

const api = createApi(backendUrl)
type Authed = <T>(operation: (access: string) => Promise<T>) => Promise<T>
type Place = { label: string; latitude: string; longitude: string; source: Position['source'] }
const blank = (): Place => ({ label: '', latitude: '', longitude: '', source: 'manual' })
const sampleOrigin: Place = { label: 'Point exemple Rabat (simulé)', latitude: '34.02088', longitude: '-6.84165', source: 'simulated' }
const sampleDestination: Place = { label: 'Point exemple Salé (simulé)', latitude: '34.04380', longitude: '-6.79834', source: 'simulated' }
const money = (value: number) => `${value.toFixed(2)} MAD`
const localDate = (value: string) => new Intl.DateTimeFormat('fr-MA', { timeZone: moroccoZone(value), dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
const bookingStatus: Record<CarpoolBooking['status'], string> = { requested: 'En attente', accepted: 'Acceptée', refused: 'Refusée', cancelled: 'Annulée', completed: 'Terminée' }
const eventLabel: Record<string, string> = { published: 'Trajet publié', trip_cancelled: 'Trajet annulé', trip_completed: 'Trajet terminé', completed: 'Réservation terminée', refused_at_departure: 'Demande non acceptée avant le départ', requested: 'Demande envoyée', accepted: 'Réservation acceptée', refused: 'Demande refusée', cancelled: 'Réservation annulée', cancelled_by_driver: 'Annulée par le conducteur' }
const toPosition = (place: Place): Position => ({ label: place.label.trim(), latitude: Number(place.latitude), longitude: Number(place.longitude), source: place.source })

export function CarpoolPanel({ user, withSession }: { user: User; withSession: Authed }) {
  const [origin, setOrigin] = useState<Place>(blank)
  const [destination, setDestination] = useState<Place>(blank)
  const [searchOrigin, setSearchOrigin] = useState<Place>(blank)
  const [searchDestination, setSearchDestination] = useState<Place>(blank)
  const [departureLocal, setDepartureLocal] = useState('')
  const [departureDay, setDepartureDay] = useState('')
  const [searchTime, setSearchTime] = useState('')
  const [radius, setRadius] = useState(3000)
  const [seats, setSeats] = useState(1)
  const [estimatedCost, setEstimatedCost] = useState('')
  const [contribution, setContribution] = useState('')
  const [conditions, setConditions] = useState('')
  const [vehicles, setVehicles] = useState<Vehicle[]>([])
  const [vehicleId, setVehicleId] = useState('')
  const [ownTrips, setOwnTrips] = useState<CarpoolTrip[]>([])
  const [myBookings, setMyBookings] = useState<CarpoolTrip[]>([])
  const [results, setResults] = useState<CarpoolTrip[]>([])
  const [searched, setSearched] = useState(false)
  const [busy, setBusy] = useState(false)
  const [now, setNow] = useState(() => Date.now())
  const [loaded, setLoaded] = useState(false)
  const [loadFailed, setLoadFailed] = useState(false)
  const [message, setMessage] = useState('')

  async function reload() {
    if (user.roles.includes('driver')) {
      const [fleet, trips] = await Promise.all([withSession(api.vehicles), withSession(api.myCarpools)])
      setVehicles(fleet); setOwnTrips(trips); setVehicleId(current => current || fleet[0]?.id || '')
    }
    if (user.roles.includes('passenger')) setMyBookings(await withSession(api.myCarpoolBookings))
    setNow(Date.now())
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

  function placeFields(title: string, value: Place, update: (place: Place) => void) {
    return <fieldset className="position"><legend>{title}</legend>
      <label>Lieu<input required value={value.label} onChange={e => update({ ...value, label: e.target.value })} /></label>
      <div className="two"><label>Latitude<input required type="number" step="any" value={value.latitude} onChange={e => update({ ...value, latitude: e.target.value, source: 'manual' })} /></label>
        <label>Longitude<input required type="number" step="any" value={value.longitude} onChange={e => update({ ...value, longitude: e.target.value, source: 'manual' })} /></label></div>
      <small>Position {value.source === 'simulated' ? 'simulée' : 'saisie manuellement, non vérifiée par GPS'}</small>
    </fieldset>
  }

  async function search(event?: FormEvent) {
    event?.preventDefault()
    await act(async () => {
      const found = await withSession(access => api.searchCarpools({ origin_latitude: Number(searchOrigin.latitude), origin_longitude: Number(searchOrigin.longitude),
        destination_latitude: Number(searchDestination.latitude), destination_longitude: Number(searchDestination.longitude),
        radius_m: radius, ...(departureDay ? { departure_day: departureDay } : {}),
        ...(departureDay && searchTime ? { departure_after_local: `${departureDay}T${searchTime}` } : {}) }, access))
      setResults(found); setSearched(true)
    }, 'Recherche actualisée')
  }

  async function bookingAction(booking: CarpoolBooking, action: 'accept' | 'refuse' | 'cancel') {
    const reason = action === 'cancel' ? window.prompt('Motif d’annulation (3 caractères minimum)') : null
    if (action === 'cancel' && (!reason || reason.trim().length < 3)) return
    const methods = { accept: api.acceptCarpoolBooking, refuse: api.refuseCarpoolBooking }
    await act(() => withSession(access => action === 'cancel'
      ? api.cancelCarpoolBooking(booking.id, reason!.trim(), access) : methods[action](booking.id, access)), 'Réservation mise à jour')
  }

  function tripCard(trip: CarpoolTrip, context: 'search' | 'driver' | 'passenger') {
    const mine = trip.bookings.find(item => item.passenger_id === user.id)
    return <article className="ride-item" key={`${context}-${trip.id}`}>
      <p><b>{trip.origin.label} → {trip.destination.label}</b> · {localDate(trip.departure_at)}</p>
      <p>{trip.vehicle.make} {trip.vehicle.model} · {trip.vehicle.plate} · {trip.seats_remaining}/{trip.seats_total} place(s) restantes</p>
      <p>Contribution par passager : <b>{money(trip.cost_share.contribution_mad)}</b> · coût estimé déclaré par le conducteur : {money(trip.cost_share.estimated_cost_mad)}</p>
      <p><small>Partage des frais {trip.cost_share.version} : plafond {money(trip.cost_share.maximum_contribution_mad)} par personne, conducteur compris. Ce montant déclaré n’est ni un tarif officiel ni un coût vérifié.</small></p>
      <p>Conducteur : {trip.driver_name} {trip.driver_is_simulated && <span className="tag">simulé</span>} · {trip.status === 'cancelled' ? 'Trajet annulé' : trip.status === 'completed' ? 'Trajet déclaré terminé' : 'Trajet publié'}</p>
      <p><small>Départ {trip.origin.source === 'simulated' ? 'simulé' : 'saisi manuellement'} · destination {trip.destination.source === 'simulated' ? 'simulée' : 'saisie manuellement'}. Correspondance par proximité des points, sans calcul de détour.</small></p>
      {trip.conditions && <p>Conditions : {trip.conditions}</p>}
      {context === 'search' && trip.driver_id !== user.id && !mine && <button disabled={busy} onClick={() => act(() => withSession(access => api.requestCarpool(trip.id, access)), 'Demande envoyée')}>Demander une place</button>}
      {context === 'search' && mine && <p>Votre réservation : {bookingStatus[mine.status]}</p>}
      {context === 'driver' && trip.status === 'published' && new Date(trip.departure_at).getTime() > now && <button disabled={busy} onClick={() => {
        const reason = window.prompt('Motif d’annulation du trajet (3 caractères minimum)')
        if (reason && reason.trim().length >= 3) void act(() => withSession(access => api.cancelCarpool(trip.id, reason.trim(), access)), 'Trajet annulé')
      }}>Annuler le trajet</button>}
      {context === 'driver' && trip.status === 'published' && new Date(trip.departure_at).getTime() <= now && <button disabled={busy} onClick={() => act(() => withSession(access => api.completeCarpool(trip.id, access)), 'Trajet déclaré terminé')}>Déclarer le trajet terminé</button>}
      {trip.bookings.map(booking => <div className="ride-item" key={booking.id}>
        <p>{context === 'driver' ? booking.passenger_name : 'Ma réservation'} · <b>{bookingStatus[booking.status]}</b></p>
        {context === 'driver' && trip.status === 'published' && new Date(trip.departure_at).getTime() > now && booking.status === 'requested' && <div className="ride-actions"><button disabled={busy || trip.seats_remaining < 1} onClick={() => bookingAction(booking, 'accept')}>Accepter</button><button disabled={busy} onClick={() => bookingAction(booking, 'refuse')}>Refuser</button></div>}
        {trip.status === 'published' && new Date(trip.departure_at).getTime() > now && ['requested', 'accepted'].includes(booking.status) && <button disabled={busy} onClick={() => bookingAction(booking, 'cancel')}>Annuler la réservation</button>}
        <details><summary>Historique de réservation</summary><ol>{booking.events.map((event, index) => <li key={index}>{localDate(event.created_at)} · {eventLabel[event.action] || event.action}{event.reason && ` · ${event.reason}`}</li>)}</ol></details>
      </div>)}
      <details><summary>Historique du trajet</summary><ol>{trip.events.map((event, index) => <li key={index}>{localDate(event.created_at)} · {eventLabel[event.action] || event.action}{event.reason && ` · ${event.reason}`}</li>)}</ol></details>
    </article>
  }

  return <section className="ride-section">
    <div className="section-head"><div><p className="eyebrow">COVOITURAGE</p><h2>Partager un trajet</h2></div><button disabled={busy} onClick={() => act(reload, 'Données actualisées')}>Actualiser</button></div>
    {user.roles.includes('driver') && <div className="ride-box"><h3>Publier un trajet</h3>
      <p>La contribution est une part du coût estimé que vous déclarez. Elle suit une règle distincte du devis des courses immédiates.</p>
      <button type="button" onClick={() => { setOrigin(sampleOrigin); setDestination(sampleDestination) }}>Charger deux positions simulées</button>
      <form onSubmit={event => { event.preventDefault(); void act(() => withSession(access => api.publishCarpool({ origin: toPosition(origin), destination: toPosition(destination), departure_local: departureLocal,
        seats, vehicle_id: vehicleId, estimated_cost_mad: Number(estimatedCost), contribution_mad: Number(contribution), conditions }, access)), 'Covoiturage publié') }}>
        {placeFields('Départ', origin, setOrigin)}{placeFields('Destination', destination, setDestination)}
        <label>Date et heure de départ à Casablanca<input type="datetime-local" required value={departureLocal} onChange={e => setDepartureLocal(e.target.value)} /></label>
        <label>Véhicule<select required value={vehicleId} onChange={e => setVehicleId(e.target.value)}><option value="">Choisir</option>{vehicles.map(vehicle => <option key={vehicle.id} value={vehicle.id}>{vehicle.make} {vehicle.model} · {vehicle.plate} ({vehicle.seats} places)</option>)}</select></label>
        <div className="two"><label>Places proposées<input required type="number" min={1} max={8} value={seats} onChange={e => setSeats(Number(e.target.value))} /></label><label>Coût total estimé et déclaré (MAD)<input required type="number" min="0.01" step="0.01" value={estimatedCost} onChange={e => setEstimatedCost(e.target.value)} /></label></div>
        <label>Contribution par passager (MAD)<input required type="number" min="0" step="0.01" value={contribution} onChange={e => setContribution(e.target.value)} /></label>
        <p><small>Plafond de démonstration : coût estimé ÷ (places proposées + conducteur), arrondi à la baisse. Les places non réservées restent à la charge du conducteur.</small></p>
        <label>Conditions<textarea maxLength={1000} value={conditions} onChange={e => setConditions(e.target.value)} /></label>
        <button className="primary" disabled={busy || !vehicleId}>Publier</button>
      </form>
      <h4>Mes trajets publiés</h4>{!loaded ? <p>Chargement…</p> : !loadFailed && ownTrips.length === 0 && <p>Aucun trajet publié.</p>}{ownTrips.map(trip => tripCard(trip, 'driver'))}
    </div>}
    {user.roles.includes('passenger') && <div className="ride-box"><h3>Rechercher un trajet</h3>
      <p>Recherche simple : départ et arrivée chacun dans le rayon choisi autour des points publiés. Aucun détour ni trajet routier compatible n’est calculé.</p>
      <button type="button" onClick={() => { setSearchOrigin(sampleOrigin); setSearchDestination(sampleDestination) }}>Charger deux positions simulées</button>
      <form onSubmit={search}>{placeFields('Départ souhaité', searchOrigin, setSearchOrigin)}{placeFields('Destination souhaitée', searchDestination, setSearchDestination)}
        <div className="two"><label>Date de départ à Casablanca (facultatif)<input type="date" value={departureDay} onChange={e => setDepartureDay(e.target.value)} /></label><label>À partir de l’heure (facultatif)<input type="time" disabled={!departureDay} value={searchTime} onChange={e => setSearchTime(e.target.value)} /></label></div>
        <label>Rayon autour de chaque point (m)<input required type="number" min={100} max={20000} value={radius} onChange={e => setRadius(Number(e.target.value))} /></label>
        <button className="primary" disabled={busy}>Rechercher</button></form>
      {searched && <><h4>Résultats</h4>{results.length === 0 && <p>Aucun trajet trouvé dans ce rayon.</p>}{results.map(trip => tripCard(trip, 'search'))}</>}
      <h4>Mes réservations</h4>{!loaded ? <p>Chargement…</p> : !loadFailed && myBookings.length === 0 && <p>Aucune réservation.</p>}{myBookings.map(trip => tripCard(trip, 'passenger'))}
    </div>}
    {message && <p role="status" className="message">{message}</p>}
  </section>
}
