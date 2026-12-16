import {moroccoZone} from '../../../packages/contracts/src/moroccoTime'
import {backendUrl} from './backend'
import {
  countsByStatus,
  labels,
} from '../../../packages/contracts/src/Mobility'
import { useEffect, useState, type FormEvent } from 'react'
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

const api = createApi(backendUrl)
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
  const [fuelType, setFuelType] = useState('diesel')
  const [fuelPrice, setFuelPrice] = useState('')
  const [fuelDate, setFuelDate] = useState('')
  const [fuelSource, setFuelSource] = useState('')
  const [fuelUrl, setFuelUrl] = useState('')
  const [evidence, setEvidence] = useState<
    'observed' | 'declared' | 'simulated'
  >('declared')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const loading = (
    <p>
      {error
        ? 'Chargement impossible. Actualisez pour réessayer.'
        : 'Chargement…'}
    </p>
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
    void reload().catch((e) => setError(errorText(e)))
  }, [])
  async function act(action: () => Promise<unknown>) {
    setBusy(true)
    setError('')
    try {
      await action()
      await reload()
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }
  function submitPricing(e: FormEvent) {
    e.preventDefault()
    void act(() =>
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
    )
  }
  function submitFuel(e: FormEvent) {
    e.preventDefault()
    void act(() =>
      withSession((access) =>
        api.createFuel(
          {
            fuel_type: fuelType,
            price_mad_per_litre: Number(fuelPrice),
            observed_at: `${fuelDate}Z`,
            source_name: fuelSource,
            source_url: fuelUrl || null,
            evidence_kind: evidence,
          },
          access,
        ),
      ),
    )
  }
  return (
    <section className="ride-section">
      <div className="section-head">
        <div>
          <p className="eyebrow">ADMINISTRATION</p>
          <h2>Tableau de bord</h2>
        </div>
        <button disabled={busy} onClick={() => act(reload)}>
          {busy ? 'Chargement…' : 'Actualiser'}
        </button>
      </div>
      {error && (
        <p role="alert" className="state-error">
          {error}
        </p>
      )}
      <div className="ride-box">
        <h3>Indicateurs</h3>
        {!indicators ? (
          loading
        ) : (
          <>
            <dl className="metrics">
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
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
            <p>
              Courses : {countsByStatus(indicators.rides_by_status)} ·
              réservations :{' '}
              {countsByStatus(indicators.carpool_bookings_by_status, true)}
            </p>
            <small>Comptages en base, aucun chiffre d'affaires calculé.</small>
          </>
        )}
      </div>
      <div className="admin-switch">{['Réservations','Véhicules','Tarifs','Carburant'].map(label=>
        <button key={label} aria-pressed={section===label} onClick={()=>chooseSection(label)}>{label}</button>)}</div>
      {section==="Tarifs" && (
      <div className="ride-box">
        <h3>Tarifs de démonstration</h3>
        <p>
          Versions immuables. Seule la version active sert aux nouveaux devis ;
          aucune valeur n'est un tarif officiel.
        </p>
        {pricing === null ? (
          loading
        ) : pricing.length === 0 ? (
          <p>Aucune version.</p>
        ) : (
          pricing.map((item) => (
            <div className="activity-row" key={item.version}>
              <span>
                {item.version} · base {item.base_mad} + {item.per_km_mad}/km +{' '}
                {item.per_minute_mad}/min MAD ·{' '}
                {item.is_active ? 'active' : 'inactive'}
              </span>
              {!item.is_active && (
                <button
                  disabled={busy}
                  onClick={() =>
                    act(() =>
                      withSession((access) =>
                        api.activatePricing(item.version, access),
                      ),
                    )
                  }
                >
                  Activer
                </button>
              )}
            </div>
          ))
        )}
        <form onSubmit={submitPricing} className="admin-form">
          <label>
            Nouvelle version
            <input
              required
              value={version}
              onChange={(e) => setVersion(e.target.value)}
            />
          </label>
          <label>
            Base MAD
            <input
              required
              type="number"
              min="0"
              step="0.01"
              value={base}
              onChange={(e) => setBase(e.target.value)}
            />
          </label>
          <label>
            MAD/km
            <input
              required
              type="number"
              min="0"
              step="0.01"
              value={km}
              onChange={(e) => setKm(e.target.value)}
            />
          </label>
          <label>
            MAD/min
            <input
              required
              type="number"
              min="0"
              step="0.01"
              value={minute}
              onChange={(e) => setMinute(e.target.value)}
            />
          </label>
          <label>
            Validité en minutes
            <input
              required
              type="number"
              min="1"
              max="120"
              value={validity}
              onChange={(e) => setValidity(e.target.value)}
            />
          </label>
          <button className="primary" disabled={busy}>
            Créer la version inactive
          </button>
        </form>
      </div>
      )}
      {section==="Carburant" && (
      <div className="ride-box">
        <h3>Relevés carburant</h3>
        {fuel === null ? (
          loading
        ) : fuel.length === 0 ? (
          <p>Aucun relevé.</p>
        ) : (
          fuel.map((item) => (
            <p key={item.id}>
              {date(item.observed_at)} · {item.fuel_type} ·{' '}
              {item.price_mad_per_litre.toFixed(3)} MAD/L · {item.source_name} ·{' '}
              {item.evidence_kind}{' '}
              {item.source_url && (
                <a href={item.source_url} target="_blank" rel="noreferrer">
                  source
                </a>
              )}
            </p>
          ))
        )}
        <form onSubmit={submitFuel} className="admin-form">
          <label>
            Carburant
            <select
              value={fuelType}
              onChange={(e) => setFuelType(e.target.value)}
            >
              <option value="diesel">Diesel</option>
              <option value="essence">Essence</option>
              <option value="autre">Autre</option>
            </select>
          </label>
          <label>
            Prix MAD/L
            <input
              required
              type="number"
              min="0.001"
              step="0.001"
              value={fuelPrice}
              onChange={(e) => setFuelPrice(e.target.value)}
            />
          </label>
          <label>
            Date et heure UTC
            <input
              required
              type="datetime-local"
              value={fuelDate}
              onChange={(e) => setFuelDate(e.target.value)}
            />
          </label>
          <label>
            Producteur ou source
            <input
              required
              value={fuelSource}
              onChange={(e) => setFuelSource(e.target.value)}
            />
          </label>
          <label>
            URL source facultative
            <input
              type="url"
              value={fuelUrl}
              onChange={(e) => setFuelUrl(e.target.value)}
            />
          </label>
          <label>
            Nature
            <select
              value={evidence}
              onChange={(e) => setEvidence(e.target.value as typeof evidence)}
            >
              <option value="observed">Observé</option>
              <option value="declared">Déclaré</option>
              <option value="simulated">Simulé</option>
            </select>
          </label>
          <button className="primary" disabled={busy}>
            Enregistrer le relevé
          </button>
        </form>
      </div>
      )}
      {section==="Véhicules" && (
      <div className="ride-box">
        <h3>Véhicules</h3>
        {vehicles === null ? (
          loading
        ) : vehicles.length === 0 ? (
          <p>Aucun véhicule.</p>
        ) : (
          vehicles.map((item) => (
            <div className="activity-row" key={item.id}>
              <span>
                {item.make} {item.model} · {item.plate} · {item.seats} places ·{' '}
                {item.is_active ? 'actif' : 'inactif'}
              </span>
              <button
                disabled={busy}
                onClick={() =>
                  act(() =>
                    withSession((access) =>
                      api.setVehicleActive(item.id, !item.is_active, access),
                    ),
                  )
                }
              >
                {item.is_active ? 'Désactiver' : 'Activer'}
              </button>
            </div>
          ))
        )}
      </div>
      )}
      {section==="Réservations" && (
      <div className="ride-box">
        <h3>Réservations</h3>
        {!reservations ? (
          loading
        ) : (
          <>
            <button aria-pressed={activeOnly} onClick={()=>{showActive(!activeOnly);setMaxRows(6)}}>
              {activeOnly?'Toutes les réservations':'En attente et en cours'}
            </button>
            {!rows.length && <p>Aucune réservation dans cette vue.</p>}
            {rows.slice(0,maxRows).map(r=><div className="activity-row" key={r.id}>
              <span title={r.id}><strong>{r.kind} · {r.id.slice(0,8)}</strong><br/><small>{date(r.created_at)}</small></span>
              <strong>{labels[r.status]||r.status}</strong>
            </div>)}
            {rows.length>maxRows && <button onClick={()=>setMaxRows(n=>n+6)}>Voir plus de réservations</button>}
          </>
        )}
      </div>
      )}
    </section>
  )
}
