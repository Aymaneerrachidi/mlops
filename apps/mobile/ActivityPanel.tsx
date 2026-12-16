import {moroccoZone} from '../../packages/contracts/src/moroccoTime'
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

const api = createApi(process.env.EXPO_PUBLIC_API_URL || '')
type Authed = <T>(operation: (access: string) => Promise<T>) => Promise<T>
const date = (value: string) =>
  new Intl.DateTimeFormat('fr-MA', {
    timeZone: moroccoZone(value),
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(new Date(value))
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
  const loading = error ? (
    <Text>Chargement impossible. Actualisez pour réessayer.</Text>
  ) : (
    <ActivityIndicator />
  )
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
    const timer = setTimeout(() => {
      void reload().catch((e) => setError(errorText(e)))
    }, 0)
    return () => clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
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
      setBody('')
      setThread({ kind, id })
      showAlerts(false)
      if(notification && !notification.read_at){
        const updated=await withSession(access=>api.readNotification(notification.id,access))
        setNotifications(previous=>previous?.map(n=>n.id===notification.id?updated:n)??null)
      }
      setMessages(loadedMessages)
      setReceipt(null)
      setRatings(loadedRatings)
    })
  }
  const threads = new Map<
    string,
    { kind: BookingKind; id: string; label: string }
  >()
  for (const ride of rides)
    if (ride.driver_id)
      threads.set(`ride-${ride.id}`, {
        kind: 'ride',
        id: ride.id,
        label: `${ride.quote.origin.label.split(",")[0]} → ${ride.quote.destination.label.split(",")[0]} · ${date(ride.created_at)}`,
      })
  for (const booking of history?.carpool_bookings || [])
    threads.set(`carpool-${booking.id}`, {
      kind: 'carpool',
      id: booking.id,
      label: `Covoiturage · ${({requested:'En attente',accepted:'Accepté',refused:'Refusé',completed:'Terminé',cancelled:'Annulé'} as Record<string,string>)[booking.status] || 'Réservation'} · ${date(booking.created_at)}`,
    })
  const selectedRide =
    thread?.kind === 'ride' ? rides.find((r) => r.id === thread.id) : undefined
  const selectedBooking =
    thread?.kind === 'carpool'
      ? history?.carpool_bookings.find((b) => b.id === thread.id)
      : undefined
  const canRate =
    selectedRide?.status === 'completed' ||
    selectedBooking?.status === 'completed'
  return (
    <View style={styles.section}>
      <Text style={styles.title}>Messages</Text>
      {button(busy ? 'Chargement…' : 'Actualiser', () => act(reload))}
      {!!error && (
        <Text accessibilityRole="alert" style={styles.error}>
          {error}
        </Text>
      )}
      {button(alerts?'Retour aux messages':'Notifications ('+(notifications?.filter(n=>!n.read_at).length||0)+')',()=>showAlerts(!alerts))}
      {alerts ? (
      <View style={styles.card}>
        <Text style={styles.heading}>Notifications</Text>
        {notifications === null ? (
          loading
        ) : notifications.length === 0 ? (
          <Text>Aucune notification.</Text>
        ) : (
          notifications.map((item) => (
            <View style={styles.inner} key={item.id}>
              <Text>
                {notificationTitle(item)} · {date(item.created_at)}{' '}
                {item.read_at ? '' : '· Nouveau'}
              </Text>
              {item.target_type && item.target_id && threads.has(item.target_type+'-'+item.target_id)
                  ? button('Ouvrir la conversation',()=>void openThread(item.target_type!,item.target_id!,item)) :
                  !item.read_at &&
                button('Marquer comme lue', () =>
                  act(async () => {
                    await withSession((access) =>
                      api.readNotification(item.id, access),
                    )
                    await reload()
                  }),
                )}
            </View>
          ))
        )}
      </View>
      ) : !thread ? (
      <View style={styles.card}>
        <Text style={styles.heading}>Conversations</Text>
        {history===null? loading : <>
        {threads.size === 0 && (
          <Text>Aucune conversation. Une course doit être acceptée.</Text>
        )}
        {[...threads.values()].slice(0,limit).map((item) => (
          <View key={`${item.kind}-${item.id}`}>
            {button(item.label, () => openThread(item.kind, item.id))}
        {threads.size>limit && button('Voir plus de conversations',()=>setLimit(n=>n+5))}
          </View>
        ))}
        </>}
      </View>
      ) : <>
      {button('Toutes les conversations',()=>setThread(null))}
      </>}
      {!alerts && thread && (
        <View style={styles.card}>
          <Text style={styles.heading}>Conversation</Text>
          {messages === null ? (
            loading
          ) : messages.length === 0 ? (
            <Text>Aucun message.</Text>
          ) : (
            messages.map((item) => (
              <View
                style={[
                  styles.inner,
                  {
                    maxWidth: '88%',
                    alignSelf:
                      item.sender_id === user.id ? 'flex-end' : 'flex-start',
                    backgroundColor:
                      item.sender_id === user.id ? '#E3F1ED' : '#f1f5f1',
                  },
                ]}
                key={item.id}
              >
                <Text style={styles.strong}>
                  {item.sender_id === user.id ? 'Vous' : 'Autre participant'} ·{' '}
                  {date(item.created_at)}
                </Text>
                <Text>{item.body}</Text>
              </View>
            ))
          )}
          <TextInput
            style={styles.input}
            placeholder="Votre message"
            value={body}
            onChangeText={setBody}
            multiline
            maxLength={2000}
          />
          {button(
            'Envoyer',
            () =>
              act(async () => {
                if (!body.trim()) return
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
              }),
            !body.trim(),
          )}
          {canRate && (
            <>
              <Text style={styles.heading}>Évaluations</Text>
              {ratings.length === 0 && <Text>Aucune évaluation.</Text>}
              {ratings.map((item) => (
                <Text key={item.id}>
                  {item.score}/5 · {item.comment || 'Sans commentaire'}
                </Text>
              ))}
              {!ratings.some((r) => r.author_id === user.id) && (
                <>
                  <Text>Note : {score}/5</Text>
                  <View style={styles.row}>
                    {[1, 2, 3, 4, 5].map((n) => (
                      <Pressable
                        key={n}
                        onPress={() => setScore(n)}
                        style={[styles.score, score === n && styles.selected]}
                      >
                        <Text>{n}</Text>
                      </Pressable>
                    ))}
                  </View>
                  <TextInput
                    style={styles.input}
                    placeholder="Commentaire facultatif"
                    value={comment}
                    onChangeText={setComment}
                    maxLength={1000}
                  />
                  {button('Publier mon évaluation', () =>
                    act(async () => {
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
                    }),
                  )}
                </>
              )}
            </>
          )}
          {selectedRide?.status === 'completed' &&
            button('Voir le récapitulatif', () =>
              act(async () =>
                setReceipt(
                  await withSession((access) =>
                    api.rideReceipt(thread.id, access),
                  ),
                ),
              ),
            )}
          {thread.kind === 'carpool' &&
            ['accepted', 'completed'].includes(selectedBooking?.status || '') &&
            button('Récapitulatif de réservation', () =>
              act(async () =>
                setReceipt(
                  await withSession((access) =>
                    api.carpoolReceipt(thread.id, access),
                  ),
                ),
              ),
            )}
          {receipt && (
            <View style={styles.inner}>
              <Text style={styles.strong}>
                Récapitulatif {receipt.reference}
              </Text>
              <Text>
                {receipt.origin} → {receipt.destination}
              </Text>
              <Text>
                {receipt.total_estimated_mad !== undefined
                  ? `Devis : ${receipt.total_estimated_mad.toFixed(2)} MAD`
                  : `Contribution : ${receipt.contribution_mad?.toFixed(2)} MAD`}
              </Text>
              <Text>{receipt.note}</Text>
            </View>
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
    backgroundColor: '#F6F7F8',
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
    backgroundColor: '#F6F7F8',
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
  strong: { fontWeight: '700' },
  row: { flexDirection: 'row', gap: 8 },
  score: {
    padding: 12,
    borderWidth: 1,
    borderColor: '#c8d5c8',
    borderRadius: 8,
  },
  selected: { backgroundColor: '#e4f2e8', borderColor: '#1d6e45' },
})
