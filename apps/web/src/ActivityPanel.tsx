import {moroccoZone} from '../../../packages/contracts/src/moroccoTime'
import {backendUrl} from './backend'
import { useEffect, useState, type FormEvent } from 'react'
import {
  ApiError,
  createApi,
  type BookingKind,
  type BookingMessage,
  type History,
  notificationTitle,
  type Notification,
  type Rating,
  type Receipt,
  type Ride,
  type User,
} from '@dini/contracts'

const api = createApi(backendUrl)
type Authed = <T>(operation: (access: string) => Promise<T>) => Promise<T>
const date = (value: string) =>
  new Intl.DateTimeFormat('fr-MA', {
    timeZone: moroccoZone(value),
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(new Date(value))
const errorText = (error: unknown) =>
  error instanceof ApiError
    ? error.status === 0
      ? 'Réseau indisponible. Réessayez.'
      : error.status === 403
        ? 'Permission refusée.'
        : error.status === 401
          ? 'Session expirée. Reconnectez-vous.'
          : error.message
    : 'Une erreur est survenue.'

export function ActivityPanel({
  initialRide,
  user,
  withSession,
}: {
  user: User
  initialRide?: string
  withSession: Authed
}) {
  const [history, setHistory] = useState<History | null>(null)
  const [limit,setLimit] = useState(5)
  const [alerts,showAlerts]=useState(false)
  const [notifications, setNotifications] = useState<Notification[] | null>(
    null,
  )
  const [rides, setRides] = useState<Ride[]>([])
  const [thread, setThread] = useState<{
    kind: BookingKind
    id: string
  } | null>(null)
  const [messages, setMessages] = useState<BookingMessage[] | null>(null)
  const [ratings, setRatings] = useState<Rating[]>([])
  const [receipt, setReceipt] = useState<Receipt | null>(null)
  const [body, updateBody] = useState('')
  const [nonce, setNonce] = useState('')
  function setBody(value: string) {
    updateBody(value)
    setNonce(Date.now().toString(36) + Math.random().toString(36).slice(2))
  }
  useEffect(() => {
    let active = true
    const timer = setInterval(async () => {
      try {
        if (thread) {
          const data = await withSession((access) =>
            api.messages(thread.kind, thread.id, access),
          )
          if (active) setMessages(data)
        }
        if (active) await reload()
      } catch (e) {
        if (active) setError(errorText(e))
      }
    }, 7000)
    return () => {
      active = false
      clearInterval(timer)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [thread, user.id])
  const [score, setScore] = useState(5)
  const [comment, setComment] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function reload() {
    const [h, n, r] = await Promise.all([
      withSession(api.history),
      withSession(api.notifications),
      withSession(api.rides),
    ])
    setHistory(h)
    setNotifications(n)
    setRides(
      r.filter(
        (item) => item.passenger_id === user.id || item.driver_id === user.id,
      ),
    )
  }
  useEffect(() => {
    void reload().catch((e) => setError(errorText(e)))
  }, [user.id])
  async function act(operation: () => Promise<void>) {
    setBusy(true)
    setError('')
    try {
      await operation()
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }
  useEffect(()=>{
    if(!initialRide)return
    const timer=setTimeout(()=>void openThread('ride',initialRide),0)
    return ()=>clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  },[initialRide])
  async function openThread(kind: BookingKind, id: string, notification?: Notification) {
    await act(async () => {
      const loadedMessages = await withSession((access) =>
        api.messages(kind, id, access),
      )
      const loadedRatings =
        kind === 'ride'
          ? await withSession((access) => api.ratings(id, access))
          : await withSession((access) => api.carpoolRatings(id, access))
      setReceipt(null)
      setBody('')
      setThread({ kind, id })
      showAlerts(false)
      if(notification && !notification.read_at){
        const updated=await withSession(access=>api.readNotification(notification.id,access))
        setNotifications(previous=>previous?.map(n=>n.id===notification.id?updated:n)??null)
      }
      setMessages(loadedMessages)
      setRatings(loadedRatings)
    })
  }
  async function send(event: FormEvent) {
    event.preventDefault()
    if (!thread || !body.trim()) return
    await act(async () => {
      await withSession((access) =>
        api.sendMessage(thread.kind, thread.id, body, access, nonce),
      )
      setBody('')
      setMessages(
        await withSession((access) =>
          api.messages(thread.kind, thread.id, access),
        ),
      )
      await reload()
    })
  }
  async function rate(event: FormEvent) {
    event.preventDefault()
    if (!thread) return
    await act(async () => {
      await withSession((access) =>
        thread.kind === 'ride'
          ? api.rateRide(thread.id, score, comment, access)
          : api.rateCarpool(thread.id, score, comment, access),
      )
      setRatings(
        await withSession((access) =>
          thread.kind === 'ride'
            ? api.ratings(thread.id, access)
            : api.carpoolRatings(thread.id, access),
        ),
      )
      setComment('')
    })
  }
  const selectedRide =
    thread?.kind === 'ride' ? rides.find((r) => r.id === thread.id) : undefined
  const selectedBooking =
    thread?.kind === 'carpool'
      ? history?.carpool_bookings.find((b) => b.id === thread.id)
      : undefined
  const canRate =
    selectedRide?.status === 'completed' ||
    selectedBooking?.status === 'completed'
  const ownRating = ratings.some((r) => r.author_id === user.id)
  const loading = (
    <p>
      {error
        ? 'Chargement impossible. Actualisez pour réessayer.'
        : 'Chargement…'}
    </p>
  )
  const conversationIds = new Map<
    string,
    { kind: BookingKind; id: string; label: string }
  >()
  for (const ride of rides)
    if (ride.driver_id)
      conversationIds.set(`ride-${ride.id}`, {
        kind: 'ride',
        id: ride.id,
        label: `${ride.quote.origin.label.split(",")[0]} → ${ride.quote.destination.label.split(",")[0]} · ${date(ride.created_at)}`,
      })
  for (const booking of history?.carpool_bookings || [])
    conversationIds.set(`carpool-${booking.id}`, {
      kind: 'carpool',
      id: booking.id,
      label: `Covoiturage · ${({requested:'En attente',accepted:'Accepté',refused:'Refusé',completed:'Terminé',cancelled:'Annulé'} as Record<string,string>)[booking.status] || 'Réservation'} · ${date(booking.created_at)}`,
    })
  return (
    <section className="ride-section">
      <div className="section-head">
        <div>
          <h2>Messages</h2>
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
      <button className="action" aria-pressed={alerts} onClick={()=>showAlerts(!alerts)}>
        {alerts?'Retour aux messages':'Notifications ('+(notifications?.filter(n=>!n.read_at).length||0)+')'}
      </button>
      {alerts ? (
      <div className="ride-box">
        <h3>Notifications</h3>
        {notifications === null ? (
          loading
        ) : notifications.length === 0 ? (
          <p>Aucune notification.</p>
        ) : (
          notifications.map((item) => (
            <div className="activity-row" key={item.id}>
              <span>
                {notificationTitle(item)} · {date(item.created_at)}{' '}
                {item.read_at ? '' : '· Nouveau'}
              </span>
              {item.target_type && item.target_id && conversationIds.has(item.target_type+'-'+item.target_id)
                ? <button disabled={busy} onClick={()=>openThread(item.target_type!,item.target_id!,item)}>Ouvrir la conversation</button> :
                !item.read_at && (
                <button
                  disabled={busy}
                  onClick={() =>
                    act(async () => {
                      await withSession((access) =>
                        api.readNotification(item.id, access),
                      )
                      await reload()
                    })
                  }
                >
                  Marquer comme lue
                </button>
              )}
            </div>
          ))
        )}
      </div>
      ) : !thread ? (
      <div className="ride-box">
        <h3>Conversations</h3>
        {history===null? loading : <>
        {conversationIds.size === 0 && (
          <p>
            Aucune conversation disponible. Une course doit être acceptée pour
            ouvrir sa messagerie.
          </p>
        )}
        {[...conversationIds.values()].slice(0,limit).map((item) => (
          <button
            className="activity-choice"
            key={`${item.kind}-${item.id}`}
            disabled={busy}
            onClick={() => openThread(item.kind, item.id)}
          >
            {item.label.split(' · ').slice(0,-1).join(' · ') || item.label}
            {item.label.includes(' · ') && <small>{item.label.split(' · ').pop()}</small>}
          </button>
        ))}
        {conversationIds.size>limit && <button onClick={()=>setLimit(n=>n+5)}>Voir plus de conversations</button>}
        </>}
      </div>
      ) : <>
      <button onClick={()=>setThread(null)}>Toutes les conversations</button>
      </>}
      {!alerts && thread && (
        <div className="ride-box">
          <h3>
            Conversation {thread.kind === 'ride' ? 'course' : 'covoiturage'}
          </h3>
          {messages === null ? (
            loading
          ) : messages.length === 0 ? (
            <p>Aucun message.</p>
          ) : (
            messages.map((item) => (
              <p
                className={
                  item.sender_id === user.id
                    ? 'activity-message own'
                    : 'activity-message'
                }
                key={item.id}
              >
                <b>
                  {item.sender_id === user.id ? 'Vous' : 'Autre participant'}
                </b>{' '}
                · {date(item.created_at)}
                <br />
                {item.body}
              </p>
            ))
          )}
          <form onSubmit={send}>
            <label>
              Votre message
              <textarea
                required
                minLength={1}
                maxLength={2000}
                value={body}
                onChange={(e) => setBody(e.target.value)}
              />
            </label>
            <button className="primary" disabled={busy || !body.trim()}>
              Envoyer
            </button>
          </form>
          {canRate && (
            <>
              <h4>Évaluations</h4>
              {ratings.length === 0 && <p>Aucune évaluation.</p>}
              {ratings.map((item) => (
                <p key={item.id}>
                  {item.score}/5 · {item.comment || 'Sans commentaire'} ·{' '}
                  {date(item.created_at)}
                </p>
              ))}
              {!ownRating && (
                <form onSubmit={rate}>
                  <label>
                    Note
                    <select
                      value={score}
                      onChange={(e) => setScore(Number(e.target.value))}
                    >
                      {[1, 2, 3, 4, 5].map((n) => (
                        <option key={n} value={n}>
                          {n}/5
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Commentaire
                    <textarea
                      maxLength={1000}
                      value={comment}
                      onChange={(e) => setComment(e.target.value)}
                    />
                  </label>
                  <button disabled={busy} className="primary">
                    Publier mon évaluation
                  </button>
                </form>
              )}
            </>
          )}
          {selectedRide?.status === 'completed' && (
            <button
              disabled={busy}
              onClick={() =>
                act(async () =>
                  setReceipt(
                    await withSession((access) =>
                      api.rideReceipt(thread.id, access),
                    ),
                  ),
                )
              }
            >
              Voir le récapitulatif
            </button>
          )}
          {thread.kind === 'carpool' &&
            ['accepted', 'completed'].includes(
              selectedBooking?.status || '',
            ) && (
              <button
                disabled={busy}
                onClick={() =>
                  act(async () =>
                    setReceipt(
                      await withSession((access) =>
                        api.carpoolReceipt(thread.id, access),
                      ),
                    ),
                  )
                }
              >
                Voir le récapitulatif de réservation
              </button>
            )}
          {receipt && (
            <article className="receipt">
              <h4>Récapitulatif · {receipt.reference}</h4>
              <p>
                {receipt.origin} → {receipt.destination}
              </p>
              <p>
                {receipt.total_estimated_mad !== undefined
                  ? `Devis : ${receipt.total_estimated_mad.toFixed(2)} MAD`
                  : `Contribution proposée : ${receipt.contribution_mad?.toFixed(2)} MAD`}
              </p>
              <p>{receipt.note}</p>
              <button onClick={() => window.print()}>Imprimer</button>
            </article>
          )}
        </div>
      )}
    </section>
  )
}
