import {moroccoZone} from '../../packages/contracts/src/moroccoTime'
import { useEffect, useState } from 'react'
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native'
import { apiErrorMessage, createApi, type CarpoolBooking, type CarpoolTrip, type Position, type User, type Vehicle } from '@dini/contracts'

const api = createApi(process.env.EXPO_PUBLIC_API_URL || '')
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
  const [departureDay, setDepartureDay] = useState('')
  const [departureTime, setDepartureTime] = useState('')
  const [searchDay, setSearchDay] = useState('')
  const [searchTime, setSearchTime] = useState('')
  const [radius, setRadius] = useState('3000')
  const [seats, setSeats] = useState('1')
  const [estimatedCost, setEstimatedCost] = useState('')
  const [contribution, setContribution] = useState('')
  const [conditions, setConditions] = useState('')
  const [vehicles, setVehicles] = useState<Vehicle[]>([])
  const [vehicleId, setVehicleId] = useState('')
  const [ownTrips, setOwnTrips] = useState<CarpoolTrip[]>([])
  const [myBookings, setMyBookings] = useState<CarpoolTrip[]>([])
  const [results, setResults] = useState<CarpoolTrip[]>([])
  const [searched, setSearched] = useState(false)
  const [reasons, setReasons] = useState<Record<string, string>>({})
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
  useEffect(() => {
    const timer = setTimeout(() => { void reload().catch(error => { setLoaded(true); setLoadFailed(true); setMessage(apiErrorMessage(error)) }) }, 0)
    return () => clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user.id])

  async function act(operation: () => Promise<unknown>, success: string) {
    setBusy(true); setMessage('')
    try { await operation(); await reload(); setMessage(success) }
    catch (error) { setMessage(apiErrorMessage(error)) }
    finally { setBusy(false) }
  }
  function button(label: string, onPress: () => void, disabled = false, primary = false) {
    return <Pressable accessibilityRole="button" disabled={busy || disabled} onPress={onPress} style={[styles.button, primary && styles.primary, (busy || disabled) && styles.disabled]}><Text style={[styles.buttonText, primary && styles.primaryText]}>{label}</Text></Pressable>
  }
  function input(label: string, value: string, onChange: (text: string) => void, numeric = false) {
    return <View style={styles.field}><Text style={styles.label}>{label}</Text><TextInput style={styles.input} value={value} onChangeText={onChange} keyboardType={numeric ? 'decimal-pad' : 'default'} /></View>
  }
  function place(title: string, value: Place, update: (place: Place) => void) {
    return <View style={styles.place}><Text style={styles.heading}>{title}</Text>
      {input('Lieu', value.label, text => update({ ...value, label: text }))}
      {input('Latitude', value.latitude, text => update({ ...value, latitude: text, source: 'manual' }), true)}
      {input('Longitude', value.longitude, text => update({ ...value, longitude: text, source: 'manual' }), true)}
      <Text style={styles.note}>Position {value.source === 'simulated' ? 'simulée' : 'saisie manuellement, sans vérification GPS'}</Text>
    </View>
  }
  function reasonField(id: string) {
    return input('Motif d’annulation (3 caractères minimum)', reasons[id] || '', value => setReasons(previous => ({ ...previous, [id]: value })))
  }
  async function search() {
    await act(async () => {
      const found = await withSession(access => api.searchCarpools({ origin_latitude: Number(searchOrigin.latitude), origin_longitude: Number(searchOrigin.longitude),
        destination_latitude: Number(searchDestination.latitude), destination_longitude: Number(searchDestination.longitude),
        radius_m: Number(radius), ...(searchDay ? { departure_day: searchDay } : {}),
        ...(searchDay && searchTime ? { departure_after_local: `${searchDay}T${searchTime}` } : {}) }, access))
      setResults(found); setSearched(true)
    }, 'Recherche actualisée')
  }
  async function bookingAction(booking: CarpoolBooking, action: 'accept' | 'refuse' | 'cancel') {
    const methods = { accept: api.acceptCarpoolBooking, refuse: api.refuseCarpoolBooking }
    await act(() => withSession(access => action === 'cancel'
      ? api.cancelCarpoolBooking(booking.id, (reasons[booking.id] || '').trim(), access) : methods[action](booking.id, access)), 'Réservation mise à jour')
  }
  function tripCard(trip: CarpoolTrip, context: 'search' | 'driver' | 'passenger') {
    const mine = trip.bookings.find(item => item.passenger_id === user.id)
    return <View style={styles.inner} key={`${context}-${trip.id}`}>
      <Text style={styles.strong}>{trip.origin.label} → {trip.destination.label}</Text><Text>{localDate(trip.departure_at)}</Text>
      <Text>{trip.vehicle.make} {trip.vehicle.model} · {trip.vehicle.plate} · {trip.seats_remaining}/{trip.seats_total} place(s)</Text>
      <Text>Contribution : {money(trip.cost_share.contribution_mad)} par passager</Text>
      <Text style={styles.note}>Coût estimé déclaré : {money(trip.cost_share.estimated_cost_mad)} · plafond {money(trip.cost_share.maximum_contribution_mad)} · règle {trip.cost_share.version}. Montant non officiel, coût non vérifié.</Text>
      <Text>Conducteur : {trip.driver_name}{trip.driver_is_simulated ? ' · SIMULÉ' : ''}</Text>
      <Text style={styles.note}>Départ {trip.origin.source === 'simulated' ? 'simulé' : 'saisi manuellement'} · destination {trip.destination.source === 'simulated' ? 'simulée' : 'saisie manuellement'}. Proximité des points, sans calcul de détour.</Text>
      {!!trip.conditions && <Text>Conditions : {trip.conditions}</Text>}
      <Text style={styles.note}>{trip.status === 'cancelled' ? 'Trajet annulé' : trip.status === 'completed' ? 'Trajet déclaré terminé' : 'Trajet publié'}</Text>
      {context === 'search' && trip.driver_id !== user.id && !mine && button('Demander une place', () => act(() => withSession(access => api.requestCarpool(trip.id, access)), 'Demande envoyée'))}
      {context === 'search' && mine && <Text>Votre réservation : {bookingStatus[mine.status]}</Text>}
      {context === 'driver' && trip.status === 'published' && new Date(trip.departure_at).getTime() > now && <>{reasonField(trip.id)}{button('Annuler le trajet', () => act(() => withSession(access => api.cancelCarpool(trip.id, (reasons[trip.id] || '').trim(), access)), 'Trajet annulé'), (reasons[trip.id] || '').trim().length < 3)}</>}
      {context === 'driver' && trip.status === 'published' && new Date(trip.departure_at).getTime() <= now && button('Déclarer le trajet terminé', () => act(() => withSession(access => api.completeCarpool(trip.id, access)), 'Trajet déclaré terminé'))}
      {trip.bookings.map(booking => <View key={booking.id} style={styles.booking}><Text style={styles.strong}>{context === 'driver' ? booking.passenger_name : 'Ma réservation'} · {bookingStatus[booking.status]}</Text>
        {context === 'driver' && trip.status === 'published' && new Date(trip.departure_at).getTime() > now && booking.status === 'requested' && <>{button('Accepter', () => bookingAction(booking, 'accept'), trip.seats_remaining < 1)}{button('Refuser', () => bookingAction(booking, 'refuse'))}</>}
        {trip.status === 'published' && new Date(trip.departure_at).getTime() > now && ['requested', 'accepted'].includes(booking.status) && <>{reasonField(booking.id)}{button('Annuler la réservation', () => bookingAction(booking, 'cancel'), (reasons[booking.id] || '').trim().length < 3)}</>}
        <Text style={styles.note}>Historique : {booking.events.map(event => `${localDate(event.created_at)} ${eventLabel[event.action] || event.action}${event.reason ? ` (${event.reason})` : ''}`).join(' · ')}</Text>
      </View>)}
      <Text style={styles.note}>Historique du trajet : {trip.events.map(event => `${localDate(event.created_at)} ${eventLabel[event.action] || event.action}${event.reason ? ` (${event.reason})` : ''}`).join(' · ')}</Text>
    </View>
  }

  return <View style={styles.section}><Text style={styles.eyebrow}>COVOITURAGE</Text><Text style={styles.title}>Partager un trajet</Text>
    {button('Actualiser', () => act(reload, 'Données actualisées'))}
    {user.roles.includes('driver') && <View style={styles.box}><Text style={styles.heading}>Publier un trajet</Text>
      <Text style={styles.note}>Partage des frais distinct du prix des courses immédiates. Le coût total est une estimation que vous déclarez.</Text>
      {button('Charger des positions simulées Rabat–Salé', () => { setOrigin(sampleOrigin); setDestination(sampleDestination) })}
      {place('Départ', origin, setOrigin)}{place('Destination', destination, setDestination)}
      {input('Date de départ à Casablanca (AAAA-MM-JJ)', departureDay, setDepartureDay)}
      {input('Heure de départ à Casablanca (HH:MM)', departureTime, setDepartureTime)}
      <Text style={styles.label}>Véhicule</Text>{vehicles.map(vehicle => <Pressable key={vehicle.id} onPress={() => setVehicleId(vehicle.id)} style={[styles.choice, vehicleId === vehicle.id && styles.chosen]}><Text>{vehicle.make} {vehicle.model} · {vehicle.plate} {vehicleId === vehicle.id ? '✓' : ''}</Text></Pressable>)}
      {input('Places proposées', seats, setSeats, true)}{input('Coût total estimé déclaré (MAD)', estimatedCost, setEstimatedCost, true)}
      {input('Contribution par passager (MAD)', contribution, setContribution, true)}
      <Text style={styles.note}>Plafond : coût estimé ÷ (places + conducteur), arrondi à la baisse. Les places libres restent à la charge du conducteur.</Text>
      {input('Conditions', conditions, setConditions)}
      {button('Publier', () => act(() => withSession(access => api.publishCarpool({ origin: toPosition(origin), destination: toPosition(destination),
        departure_local: `${departureDay}T${departureTime}`, seats: Number(seats), vehicle_id: vehicleId,
        estimated_cost_mad: Number(estimatedCost), contribution_mad: Number(contribution), conditions }, access)), 'Covoiturage publié'),
        !origin.label || !origin.latitude || !origin.longitude || !destination.label || !destination.latitude || !destination.longitude || !departureDay || !departureTime || !vehicleId || !estimatedCost || !contribution, true)}
      <Text style={styles.heading}>Mes trajets</Text>{!loaded ? <Text>Chargement…</Text> : !loadFailed && ownTrips.length === 0 && <Text>Aucun trajet publié.</Text>}{ownTrips.map(trip => tripCard(trip, 'driver'))}
    </View>}
    {user.roles.includes('passenger') && <View style={styles.box}><Text style={styles.heading}>Rechercher</Text>
      <Text style={styles.note}>Les deux points doivent se trouver dans le rayon choisi. Aucun détour routier n’est calculé.</Text>
      {button('Charger des positions simulées Rabat–Salé', () => { setSearchOrigin(sampleOrigin); setSearchDestination(sampleDestination) })}
      {place('Départ souhaité', searchOrigin, setSearchOrigin)}{place('Destination souhaitée', searchDestination, setSearchDestination)}
      {input('Date à Casablanca (AAAA-MM-JJ, facultatif)', searchDay, setSearchDay)}
      {input('À partir de l’heure (HH:MM, facultatif)', searchTime, setSearchTime)}
      {input('Rayon autour de chaque point (m)', radius, setRadius, true)}
      {button('Rechercher', () => { void search() }, !searchOrigin.latitude || !searchOrigin.longitude || !searchDestination.latitude || !searchDestination.longitude || !radius, true)}
      {searched && <><Text style={styles.heading}>Résultats</Text>{results.length === 0 && <Text>Aucun trajet trouvé.</Text>}{results.map(trip => tripCard(trip, 'search'))}</>}
      <Text style={styles.heading}>Mes réservations</Text>{!loaded ? <Text>Chargement…</Text> : !loadFailed && myBookings.length === 0 && <Text>Aucune réservation.</Text>}{myBookings.map(trip => tripCard(trip, 'passenger'))}
    </View>}
    {!!message && <Text accessibilityRole="alert" style={styles.message}>{message}</Text>}
  </View>
}

const styles = StyleSheet.create({ section:{marginTop:36,gap:12},eyebrow:{fontSize:11,fontWeight:'800',letterSpacing:2,color:'#56806a'},title:{fontSize:31,fontWeight:'800'},box:{backgroundColor:'#fff',borderRadius:22,padding:20,borderWidth:1,borderColor:'#e3e8de',gap:12,marginTop:14},inner:{backgroundColor:'#fbfcf8',borderRadius:14,padding:14,borderWidth:1,borderColor:'#dce6d9',gap:8,marginTop:8},booking:{borderTopWidth:1,borderColor:'#dce6d9',paddingTop:12,gap:6},place:{borderWidth:1,borderColor:'#d9dfd3',borderRadius:14,padding:12,gap:8},heading:{fontSize:19,fontWeight:'800',marginTop:8},field:{gap:5,marginTop:5},label:{fontSize:14,fontWeight:'700'},input:{borderWidth:1,borderColor:'#c8d5c8',backgroundColor:'#fbfcf8',borderRadius:10,padding:12,fontSize:16},button:{padding:12,borderRadius:11,borderWidth:1,borderColor:'#b8c9b8',alignItems:'center',marginTop:6},primary:{backgroundColor:'#1d6e45',borderColor:'#1d6e45'},buttonText:{fontWeight:'700',color:'#173c2a'},primaryText:{color:'#fff'},disabled:{opacity:.5},note:{fontSize:12,color:'#607166',lineHeight:18},strong:{fontWeight:'700'},choice:{padding:10,borderWidth:1,borderColor:'#c8d5c8',borderRadius:10},chosen:{backgroundColor:'#e4f2e8',borderColor:'#1d6e45'},message:{backgroundColor:'#eef7ee',padding:12,borderRadius:10,marginTop:12} })
