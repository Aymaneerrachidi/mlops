import {moroccoZone} from '../../packages/contracts/src/moroccoTime'
import { useEffect, useState } from 'react'
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native'
import { apiErrorMessage, createApi, type Availability, type Position, type Quote, type Ride, type User, type Vehicle } from '@dini/contracts'

const api = createApi(process.env.EXPO_PUBLIC_API_URL || '')
type Authed = <T>(operation: (access: string) => Promise<T>) => Promise<T>
type PlaceForm = { label: string; latitude: string; longitude: string; source: 'manual' | 'simulated' }
const emptyPlace = (): PlaceForm => ({ label: '', latitude: '', longitude: '', source: 'manual' })
const money = (value: number) => `${value.toFixed(2)} MAD`
const statusLabel: Record<Ride['status'], string> = { requested: 'Demandée', accepted: 'Acceptée', driver_arrived: 'Conducteur arrivé', in_progress: 'En cours', completed: 'Terminée', cancelled: 'Annulée' }
const sourceLabel = (source: Position['source']) => source === 'simulated' ? 'simulée' : 'saisie manuellement'
const date = (iso: string) => new Intl.DateTimeFormat('fr-MA', { timeZone: moroccoZone(iso), dateStyle: 'short', timeStyle: 'short' }).format(new Date(iso))

export function RidePanel({ user, withSession }: { user: User; withSession: Authed }) {
  const [origin, setOrigin] = useState<PlaceForm>(emptyPlace)
  const [destination, setDestination] = useState<PlaceForm>(emptyPlace)
  const [quote, setQuote] = useState<Quote | null>(null)
  const [rides, setRides] = useState<Ride[]>([])
  const [openRides, setOpenRides] = useState<Ride[]>([])
  const [vehicles, setVehicles] = useState<Vehicle[]>([])
  const [availability, setAvailability] = useState<Availability | null>(null)
  const [vehicleId, setVehicleId] = useState('')
  const [plate, setPlate] = useState('')
  const [make, setMake] = useState('')
  const [model, setModel] = useState('')
  const [seats, setSeats] = useState('4')
  const [driverLat, setDriverLat] = useState('')
  const [driverLon, setDriverLon] = useState('')
  const [driverSource, setDriverSource] = useState<'manual' | 'simulated'>('manual')
  const [cancelReason, setCancelReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const [loadFailed, setLoadFailed] = useState(false)
  const [message, setMessage] = useState('')

  async function reload() {
    setRides(await withSession(api.rides))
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

  function input(label: string, value: string, onChangeText: (text: string) => void, numeric = false) {
    return <View style={styles.field}><Text style={styles.label}>{label}</Text><TextInput style={styles.input} value={value} onChangeText={onChangeText} keyboardType={numeric ? 'decimal-pad' : 'default'} /></View>
  }

  function place(label: string, value: PlaceForm, set: (value: PlaceForm) => void) {
    return <View style={styles.place}><Text style={styles.heading}>{label}</Text>
      {input('Lieu', value.label, text => set({ ...value, label: text }))}
      {input('Latitude', value.latitude, text => set({ ...value, latitude: text, source: 'manual' }), true)}
      {input('Longitude', value.longitude, text => set({ ...value, longitude: text, source: 'manual' }), true)}
      <Text style={styles.note}>Source : {value.source === 'simulated' ? 'position simulée' : 'coordonnées saisies manuellement'}</Text>
    </View>
  }

  function position(value: PlaceForm): Position {
    return { label: value.label.trim(), latitude: Number(value.latitude), longitude: Number(value.longitude), source: value.source }
  }

  function route(value: Quote) {
    return <View><Text style={styles.strong}>{value.origin.label} → {value.destination.label}</Text>
      <Text>{(value.route.distance_m / 1000).toFixed(2)} km · {(value.route.duration_s / 60).toFixed(1)} min calculées</Text>
      <Text style={styles.note}>OSRM sur OpenStreetMap · © OpenStreetMap contributors · ODbL. {value.origin.source === 'simulated' || value.destination.source === 'simulated' ? 'Position(s) simulée(s).' : 'Positions saisies manuellement.'}</Text>
      {value.route.steps.slice(0, 8).map((step, index) => <Text key={`${step.road}-${index}`} style={styles.step}>• {step.road} · {(step.distance_m / 1000).toFixed(2)} km</Text>)}
    </View>
  }

  async function transition(ride: Ride, next: 'accept' | 'arrive' | 'start' | 'complete' | 'cancel') {
    if (next === 'cancel') {
      await act(() => withSession(access => api.cancelRide(ride.id, cancelReason.trim(), access)), 'Course annulée')
      setCancelReason('')
    } else {
      const methods = { accept: api.acceptRide, arrive: api.arriveRide, start: api.startRide, complete: api.completeRide }
      await act(() => withSession(access => methods[next](ride.id, access)), 'État mis à jour')
    }
  }

  return <View style={styles.section}>
    <Text style={styles.eyebrow}>COURSES IMMÉDIATES</Text><Text style={styles.title}>Demander ou conduire</Text>
    {button('Actualiser les courses', () => act(reload, 'Données actualisées'))}
    {user.roles.includes('passenger') && <View style={styles.box}><Text style={styles.heading}>Nouvelle course</Text>
      <Text style={styles.note}>L’itinéraire et le prix sont calculés sur le serveur. Le devis n’est pas un tarif officiel.</Text>
      {button('Charger des positions simulées Rabat–Salé', () => {
        setOrigin({ label: 'Point exemple Rabat (simulé)', latitude: '34.02088', longitude: '-6.84165', source: 'simulated' })
        setDestination({ label: 'Point exemple Salé (simulé)', latitude: '34.04380', longitude: '-6.79834', source: 'simulated' })
      })}
      {place('Départ', origin, setOrigin)}{place('Destination', destination, setDestination)}
      {button('Calculer itinéraire et devis', () => act(async () => { setQuote(await withSession(access => api.createQuote({ origin: position(origin), destination: position(destination) }, access))) }, 'Devis calculé'), !origin.label || !origin.latitude || !origin.longitude || !destination.label || !destination.latitude || !destination.longitude, true)}
      {quote && <View style={styles.inner}><Text style={styles.heading}>Devis · {money(quote.pricing.total_mad)}</Text>{route(quote)}
        <Text>Base {money(quote.pricing.base_mad)} + distance {money(quote.pricing.distance_mad)} + durée {money(quote.pricing.duration_mad)}</Text>
        <Text style={styles.note}>Paramètres {quote.pricing.version} · valable jusqu’au {date(quote.valid_until)} · estimation non officielle</Text>
        {button('Demander cette course', () => act(async () => { await withSession(access => api.requestRide(quote.id, access)); setQuote(null) }, 'Demande envoyée'), false, true)}
      </View>}
    </View>}

    {user.roles.includes('driver') && <View style={styles.box}><Text style={styles.heading}>Espace conducteur {user.is_simulated ? '· SIMULÉ' : ''}</Text>
      {input('Immatriculation', plate, setPlate)}{input('Marque', make, setMake)}{input('Modèle', model, setModel)}{input('Places', seats, setSeats, true)}
      {button('Ajouter le véhicule', () => act(async () => { const vehicle = await withSession(access => api.createVehicle({ plate, make, model, seats: Number(seats) }, access)); setVehicleId(vehicle.id); setPlate(''); setMake(''); setModel('') }, 'Véhicule ajouté'), !plate || !make || !model)}
      <Text style={styles.heading}>Disponibilité : {availability?.is_available ? 'en ligne' : 'hors ligne'}</Text>
      <Text style={styles.label}>Véhicule sélectionné</Text>{vehicles.map(vehicle => <Pressable key={vehicle.id} onPress={() => setVehicleId(vehicle.id)} style={[styles.choice, vehicleId === vehicle.id && styles.chosen]}><Text>{vehicle.make} {vehicle.model} · {vehicle.plate} {vehicleId === vehicle.id ? '✓' : ''}</Text></Pressable>)}
      {input('Latitude conducteur', driverLat, text => { setDriverLat(text); setDriverSource('manual') }, true)}
      {input('Longitude conducteur', driverLon, text => { setDriverLon(text); setDriverSource('manual') }, true)}
      {button('Utiliser une position simulée', () => { setDriverLat('34.02088'); setDriverLon('-6.84165'); setDriverSource('simulated') })}
      <Text style={styles.note}>Position : {driverSource === 'simulated' ? 'simulée' : 'saisie manuellement'}. Aucun GPS en direct.</Text>
      {button(availability?.is_available ? 'Passer hors ligne' : 'Se rendre disponible', () => act(() => withSession(access => api.setAvailability({ is_available: !availability?.is_available, vehicle_id: vehicleId || null, latitude: availability?.is_available ? null : Number(driverLat), longitude: availability?.is_available ? null : Number(driverLon), position_source: availability?.is_available ? null : driverSource }, access)), 'Disponibilité mise à jour'), !availability?.is_available && (!vehicleId || !driverLat || !driverLon), true)}
      <Text style={styles.heading}>Demandes ouvertes</Text>{!loaded ? <Text>Chargement…</Text> : !loadFailed && openRides.length === 0 && <Text>Aucune demande ouverte.</Text>}
      {openRides.map(ride => <View style={styles.inner} key={ride.id}>{route(ride.quote)}<Text style={styles.strong}>{money(ride.quote.pricing.total_mad)} · estimation non officielle</Text>{button('Accepter', () => transition(ride, 'accept'), !availability?.is_available)}</View>)}
    </View>}

    <View style={styles.box}><Text style={styles.heading}>Mes courses</Text>{!loaded ? <Text>Chargement…</Text> : !loadFailed && rides.length === 0 && <Text>Aucune course enregistrée.</Text>}
      {rides.map(ride => <View style={styles.inner} key={ride.id}><Text style={styles.strong}>{statusLabel[ride.status]} · {ride.quote.origin.label} → {ride.quote.destination.label}</Text>
        <Text>{money(ride.quote.pricing.total_mad)} · {date(ride.created_at)}</Text>
        {!!ride.driver_name && <Text>Conducteur : {ride.driver_name}{ride.driver_is_simulated ? ' · SIMULÉ' : ''}</Text>}
        <Text style={styles.note}>Positions {sourceLabel(ride.quote.origin.source)} / {sourceLabel(ride.quote.destination.source)} · itinéraire calculé</Text>
        {ride.driver_id === user.id && ride.status === 'accepted' && button('Je suis arrivé', () => transition(ride, 'arrive'))}
        {ride.driver_id === user.id && ride.status === 'driver_arrived' && button('Démarrer', () => transition(ride, 'start'))}
        {ride.driver_id === user.id && ride.status === 'in_progress' && button('Terminer', () => transition(ride, 'complete'))}
        {['requested', 'accepted', 'driver_arrived'].includes(ride.status) && <>{input("Motif d'annulation", cancelReason, setCancelReason)}{button('Annuler', () => transition(ride, 'cancel'), cancelReason.trim().length < 3)}</>}
        <Text style={styles.note}>États : {ride.events.map(item => statusLabel[item.to_status]).join(' → ')}</Text>
      </View>)}
    </View>{!!message && <Text accessibilityRole="alert" style={styles.message}>{message}</Text>}
  </View>
}

const styles = StyleSheet.create({ section:{marginTop:36,gap:12},eyebrow:{fontSize:11,fontWeight:'800',letterSpacing:2,color:'#56806a'},title:{fontSize:31,fontWeight:'800',letterSpacing:-1},box:{backgroundColor:'#fff',borderRadius:22,padding:20,borderWidth:1,borderColor:'#e3e8de',gap:12,marginTop:14},inner:{backgroundColor:'#fbfcf8',borderRadius:14,padding:14,borderWidth:1,borderColor:'#dce6d9',gap:8,marginTop:8},place:{borderWidth:1,borderColor:'#d9dfd3',borderRadius:14,padding:12,gap:8},heading:{fontSize:19,fontWeight:'800',marginTop:8},field:{gap:5,marginTop:5},label:{fontSize:14,fontWeight:'700'},input:{borderWidth:1,borderColor:'#c8d5c8',backgroundColor:'#fbfcf8',borderRadius:10,padding:12,fontSize:16},button:{padding:12,borderRadius:11,borderWidth:1,borderColor:'#b8c9b8',alignItems:'center',marginTop:6},primary:{backgroundColor:'#1d6e45',borderColor:'#1d6e45'},buttonText:{fontWeight:'700',color:'#173c2a'},primaryText:{color:'#fff'},disabled:{opacity:.5},note:{fontSize:12,color:'#607166',lineHeight:18},strong:{fontWeight:'700'},step:{fontSize:12,color:'#53655a'},choice:{padding:10,borderWidth:1,borderColor:'#c8d5c8',borderRadius:10},chosen:{backgroundColor:'#e4f2e8',borderColor:'#1d6e45'},message:{backgroundColor:'#eef7ee',padding:12,borderRadius:10,marginTop:12} })
