import {moroccoZone} from '../../packages/contracts/src/moroccoTime'
import { countsByStatus, labels } from '../../packages/contracts/src/Mobility'
import { useEffect, useState } from 'react'
import {
  ActivityIndicator,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native'
import {
  ApiError,
  createApi,
  type AdminIndicators,
  reservationRows,
  type AdminReservations,
  type FuelReading,
  type Pricing,
  type Vehicle,
} from '@dini/contracts'

const api = createApi(process.env.EXPO_PUBLIC_API_URL || '')
type Authed = <T>(operation: (access: string) => Promise<T>) => Promise<T>
const date = (v: string) =>
  new Intl.DateTimeFormat('fr-MA', {
    timeZone: moroccoZone(v),
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(new Date(v))
const errorText = (e: unknown) =>
  e instanceof ApiError
    ? e.status === 0
      ? 'Réseau indisponible.'
      : e.status === 403
        ? 'Permission refusée.'
        : e.status === 401
          ? 'Session expirée. Reconnectez-vous.'
          : e.message
    : 'Erreur.'

export function AdminPanel({ withSession }: { withSession: Authed }) {
  const [activeOnly,showActive]=useState(false)
  const [maxRows,setMaxRows]=useState(6)
  const [section, chooseSection] = useState("Réservations")
  const [pricing, setPricing] = useState<Pricing[] | null>(null)
  const [fuel, setFuel] = useState<FuelReading[] | null>(null)
  const [vehicles, setVehicles] = useState<Vehicle[] | null>(null)
  const [reservations, setReservations] = useState<AdminReservations | null>(
    null,
  )
  const rows=reservations ? reservationRows(reservations,activeOnly) : []
  const [indicators, setIndicators] = useState<AdminIndicators | null>(null)
  const [version, setVersion] = useState('')
  const [base, setBase] = useState('8')
  const [km, setKm] = useState('2')
  const [minute, setMinute] = useState('0.5')
  const [validity, setValidity] = useState('10')
  const [fuelType, setFuelType] = useState<'diesel' | 'essence' | 'autre'>(
    'diesel',
  )
  const [fuelPrice, setFuelPrice] = useState('')
  const [fuelDate, setFuelDate] = useState('')
  const [fuelSource, setFuelSource] = useState('')
  const [fuelUrl, setFuelUrl] = useState('')
  const [evidence, setEvidence] = useState<
    'observed' | 'declared' | 'simulated'
  >('declared')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const loading = error ? (
    <Text>Chargement impossible. Actualisez pour réessayer.</Text>
  ) : (
    <ActivityIndicator />
  )
  async function reload() {
    const [p, f, v, r, i] = await Promise.all([
      withSession(api.adminPricing),
      withSession(api.adminFuel),
      withSession(api.adminVehicles),
      withSession(api.adminReservations),
      withSession(api.adminIndicators),
    ])
    setPricing(p)
    setFuel(f)
    setVehicles(v)
    setReservations(r)
    setIndicators(i)
  }
  useEffect(() => {
    const timer = setTimeout(() => {
      void reload().catch((e) => setError(errorText(e)))
    }, 0)
    return () => clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  async function act(operation: () => Promise<unknown>) {
    setBusy(true)
    setError('')
    try {
      await operation()
      await reload()
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }
  function button(label: string, onPress: () => void, disabled = false) {
    return (
      <Pressable
        accessibilityRole="button"
        disabled={busy || disabled}
        onPress={onPress}
        style={[styles.button, (busy || disabled) && styles.disabled]}
      >
        <Text style={styles.buttonText}>{label}</Text>
      </Pressable>
    )
  }
  function field(
    label: string,
    value: string,
    setter: (v: string) => void,
    numeric = false,
  ) {
    return (
      <View>
        <Text style={styles.label}>{label}</Text>
        <TextInput
          style={styles.input}
          value={value}
          onChangeText={setter}
          keyboardType={numeric ? 'decimal-pad' : 'default'}
        />
      </View>
    )
  }
  return (
    <View style={styles.section}>
      <Text style={styles.eyebrow}>ADMINISTRATION</Text>
      <Text style={styles.title}>Tableau de bord</Text>
      {button(busy ? 'Chargement…' : 'Actualiser', () => act(reload))}
      {!!error && (
        <Text accessibilityRole="alert" style={styles.error}>
          {error}
        </Text>
      )}
      <View style={styles.card}>
        <Text style={styles.heading}>Indicateurs</Text>
        {!indicators ? (
          loading
        ) : (
          <>
            <View style={styles.row}>
              {Object.entries({
                Comptes: indicators.users,
                ...(indicators.study ? {
                  'Courses consenties admissibles': indicators.study.rides + ' / ' + indicators.study.min_rides,
                  'Jours de collecte': indicators.study.days + ' / ' + indicators.study.min_days,
                } : {}),
                Véhicules: indicators.vehicles,
                Covoiturages: indicators.carpool_trips,
                'Relevés carburant': indicators.fuel_readings,
              }).map(([label, value]) => (
                <View
                  key={label}
                  style={[styles.inner, { flexBasis: '46%', flexGrow: 1 }]}
                >
                  <Text style={styles.heading}>{value}</Text>
                  <Text>{label}</Text>
                </View>
              ))}
            </View>
            <Text>Courses : {countsByStatus(indicators.rides_by_status)}</Text>
            <Text>
              Réservations :{' '}
              {countsByStatus(indicators.carpool_bookings_by_status, true)}
            </Text>
            <Text style={styles.note}>
              Comptages en base, aucun chiffre d’affaires.
            </Text>
          </>
        )}
      </View>
      <View style={styles.row}>{['Réservations','Véhicules','Tarifs','Carburant'].map(label=>
        <Pressable key={label} accessibilityRole="button" accessibilityState={{selected:section===label}} onPress={()=>chooseSection(label)} style={{padding:12,borderRadius:12,backgroundColor:section===label?'#D6F36A':'white'}}><Text>{label}</Text></Pressable>)}</View>
      {section==="Tarifs" && (
      <View style={styles.card}>
        <Text style={styles.heading}>Tarifs de démonstration</Text>
        <Text style={styles.note}>Versions immuables, non officielles.</Text>
        {pricing === null ? (
          loading
        ) : pricing.length === 0 ? (
          <Text>Aucune version.</Text>
        ) : (
          pricing.map((item) => (
            <View style={styles.inner} key={item.version}>
              <Text>
                {item.version} · {item.base_mad} + {item.per_km_mad}/km +{' '}
                {item.per_minute_mad}/min MAD ·{' '}
                {item.is_active ? 'active' : 'inactive'}
              </Text>
              {!item.is_active &&
                button('Activer', () =>
                  act(() =>
                    withSession((access) =>
                      api.activatePricing(item.version, access),
                    ),
                  ),
                )}
            </View>
          ))
        )}
        {field('Nouvelle version', version, setVersion)}
        {field('Base MAD', base, setBase, true)}
        {field('MAD/km', km, setKm, true)}
        {field('MAD/min', minute, setMinute, true)}
        {field('Validité en minutes', validity, setValidity, true)}
        {button(
          'Créer la version inactive',
          () =>
            act(() =>
              withSession((access) =>
                api.createPricing(
                  {
                    version,
                    base_mad: Number(base),
                    per_km_mad: Number(km),
                    per_minute_mad: Number(minute),
                    quote_valid_minutes: Number(validity),
                  },
                  access,
                ),
              ),
            ),
          !version,
        )}
      </View>
      )}
      {section==="Carburant" && (
      <View style={styles.card}>
        <Text style={styles.heading}>Relevés carburant</Text>
        {fuel === null ? (
          loading
        ) : fuel.length === 0 ? (
          <Text>Aucun relevé.</Text>
        ) : (
          fuel.map((item) => (
            <Text key={item.id}>
              {date(item.observed_at)} · {item.fuel_type} ·{' '}
              {item.price_mad_per_litre.toFixed(3)} MAD/L · {item.source_name} ·{' '}
              {item.evidence_kind}
            </Text>
          ))
        )}
        <Text>Carburant : {fuelType}</Text>
        <View style={styles.row}>
          {(['diesel', 'essence', 'autre'] as const).map((t) => (
            <Pressable
              key={t}
              onPress={() => setFuelType(t)}
              style={styles.choice}
            >
              <Text>{t}</Text>
            </Pressable>
          ))}
        </View>
        {field('Prix MAD/L', fuelPrice, setFuelPrice, true)}
        {field('Date UTC ISO, ex. 2026-12-14T10:00:00Z', fuelDate, setFuelDate)}
        {field('Producteur ou source', fuelSource, setFuelSource)}
        {field('URL source facultative', fuelUrl, setFuelUrl)}
        <Text>Nature : {evidence}</Text>
        <View style={styles.row}>
          {(['observed', 'declared', 'simulated'] as const).map((t) => (
            <Pressable
              key={t}
              onPress={() => setEvidence(t)}
              style={styles.choice}
            >
              <Text>{t}</Text>
            </Pressable>
          ))}
        </View>
        {button(
          'Enregistrer le relevé',
          () =>
            act(() =>
              withSession((access) =>
                api.createFuel(
                  {
                    fuel_type: fuelType,
                    price_mad_per_litre: Number(fuelPrice),
                    observed_at: new Date(fuelDate).toISOString(),
                    source_name: fuelSource,
                    source_url: fuelUrl || null,
                    evidence_kind: evidence,
                  },
                  access,
                ),
              ),
            ),
          !fuelDate || !fuelPrice || !fuelSource,
        )}
      </View>
      )}
      {section==="Véhicules" && (
      <View style={styles.card}>
        <Text style={styles.heading}>Véhicules</Text>
        {vehicles === null ? (
          loading
        ) : vehicles.length === 0 ? (
          <Text>Aucun véhicule.</Text>
        ) : (
          vehicles.map((item) => (
            <View style={styles.inner} key={item.id}>
              <Text>
                {item.make} {item.model} · {item.plate} · {item.seats} places ·{' '}
                {item.is_active ? 'actif' : 'inactif'}
              </Text>
              {button(item.is_active ? 'Désactiver' : 'Activer', () =>
                act(() =>
                  withSession((access) =>
                    api.setVehicleActive(item.id, !item.is_active, access),
                  ),
                ),
              )}
            </View>
          ))
        )}
      </View>
      )}
      {section==="Réservations" && (
      <View style={styles.card}>
        <Text style={styles.heading}>Réservations</Text>
        {!reservations ? (
          loading
        ) : (
          <>
            <Pressable accessibilityRole="button" style={styles.button} onPress={()=>{showActive(!activeOnly);setMaxRows(6)}}>
              <Text>{activeOnly?'Toutes les réservations':'En attente et en cours'}</Text>
            </Pressable>
            {!rows.length && <Text>Aucune réservation dans cette vue.</Text>}
            {rows.slice(0,maxRows).map(r=><View key={r.id} style={styles.inner}>
              <Text>{r.kind} · {r.id.slice(0,8)} · {labels[r.status]||r.status}</Text>
              <Text>{date(r.created_at)}</Text>
            </View>)}
            {rows.length>maxRows && <Pressable accessibilityRole="button" style={styles.button} onPress={()=>setMaxRows(n=>n+6)}><Text>Voir plus de réservations</Text></Pressable>}
          </>
        )}
      </View>
      )}
    </View>
  )
}

const styles = StyleSheet.create({
  section: { marginTop: 36, gap: 12 },
  eyebrow: {
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 2,
    color: '#56806a',
  },
  title: { fontSize: 31, fontWeight: '800', letterSpacing: -1 },
  card: {
    backgroundColor: '#fff',
    borderRadius: 22,
    padding: 20,
    borderWidth: 1,
    borderColor: '#e3e8de',
    gap: 12,
    marginTop: 14,
  },
  inner: {
    backgroundColor: '#fbfcf8',
    borderRadius: 14,
    padding: 14,
    borderWidth: 1,
    borderColor: '#dce6d9',
    gap: 8,
  },
  heading: { fontSize: 19, fontWeight: '800' },
  button: {
    padding: 12,
    borderRadius: 11,
    borderWidth: 1,
    borderColor: '#b8c9b8',
    alignItems: 'center',
    marginTop: 6,
  },
  buttonText: { fontWeight: '700', color: '#173c2a' },
  disabled: { opacity: 0.5 },
  input: {
    borderWidth: 1,
    borderColor: '#c8d5c8',
    backgroundColor: '#fbfcf8',
    borderRadius: 10,
    padding: 12,
    fontSize: 16,
  },
  error: {
    color: '#982d2d',
    backgroundColor: '#fff0ef',
    padding: 12,
    borderRadius: 10,
  },
  label: { fontSize: 14, fontWeight: '700', marginTop: 8 },
  note: { fontSize: 12, color: '#607166' },
  row: { flexDirection: 'row', gap: 5, flexWrap: 'wrap' },
  choice: {
    padding: 10,
    borderWidth: 1,
    borderColor: '#c8d5c8',
    borderRadius: 8,
  },
})
