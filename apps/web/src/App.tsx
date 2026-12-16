import {languages, choices, preference, useConnection, interruption} from '../../../packages/contracts/src/appearance'
import {displayName, useKit, translate, type Language} from '../../../packages/contracts/src/locale'
import {
  pilotNotice,
  pilotConsent,
} from '../../../packages/contracts/src/pilot'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import {
  ApiError,
  createApi,
  type Role,
  type Tokens,
  type User,
} from '@dini/contracts'
import { ArrowRight, MapPin, Eye, EyeOff } from 'lucide-react'
import { kit, Shared, glyph } from './kit'
import { Mobility } from '../../../packages/contracts/src/Mobility'
import { ActivityPanel } from './ActivityPanel'
import { AdminPanel } from './AdminPanel'

import {backendUrl} from './backend'
const api = createApi(backendUrl)
const pilot = import.meta.env.VITE_PRIVATE_PILOT === 'true'
const key = pilot ? 'dini-meak-pilot-session' : 'dini-meak-session'

export function App() {
  const [moderation,setModeration]=useState(false)
  const [language,setLanguage]=useState<Language>(()=>preference(localStorage.getItem('dm-language')))
  const lost=useConnection(backendUrl)
  const [tokens, setTokens] = useState<Tokens | null>(() => {
    try {
      return JSON.parse(localStorage.getItem(key) || 'null') as Tokens | null
    } catch {
      return null
    }
  })
  const tokensRef = useRef<Tokens | null>(tokens)
  const refreshing = useRef<Promise<Tokens> | null>(null)
  const [user, setUser] = useState<User | null>(tokens?.user || null)
  const localized=useKit(kit,language,!!user?.is_simulated && !user.private_pilot)
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [recovering, recover] = useState(false)
  const [resetCode, setResetCode] = useState('')
  async function recovery() {
    setBusy(true)
    try {
      if (resetCode) {
        await api.request('/auth/reset', 'POST', {
          email,
          code: resetCode.trim(),
          password,
        })
        setMessage('Mot de passe remplacé. Reconnectez-vous.')
        recover(false)
        setPassword('')
        setResetCode('')
      } else {
        await api.request('/auth/recover', 'POST', { email })
        setMessage('Si le compte existe, consultez votre boîte de réception.')
      }
    } catch (e) {
      setMessage(e instanceof Error ? e.message : 'Envoi impossible')
    } finally {
      setBusy(false)
    }
  }
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState(tokens?.user.full_name || '')
  const [phone, setPhone] = useState('')
  const [invitation, setInvitation] = useState('')
  const [consent, setConsent] = useState(false)
  const [driver, setDriver] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [adminUsers, setAdminUsers] = useState<User[] | null>(null)

  function save(value: Tokens | null) {
    tokensRef.current = value
    setTokens(value)
    setUser(value?.user || null)
    if (value) localStorage.setItem(key, JSON.stringify(value))
    else localStorage.removeItem(key)
  }

  useEffect(() => {
    if (!tokens) return
    let live = true
    withSession((token) => api.me(token))
      .then((value) => {
        if (live && tokensRef.current) setUser(value)
      })
      .catch((error) => {
        if (live)
          setMessage(
            error instanceof Error ? error.message : 'Connexion indisponible',
          )
      })
    return () => {
      live = false
    }
  }, [])

  async function withSession<T>(
    operation: (access: string) => Promise<T>,
  ): Promise<T> {
    const current = tokensRef.current
    if (!current) throw new ApiError(401, 'Session expirée. Reconnectez-vous.')
    try {
      return await operation(current.access_token)
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 401) throw error
      const latest = tokensRef.current
      if (!latest) throw new ApiError(401, 'Session expirée. Reconnectez-vous.')
      let next = latest
      if (latest.refresh_token === current.refresh_token) {
        if (!refreshing.current)
          refreshing.current = api
            .refresh(latest.refresh_token)
            .then((value) => {
              if (tokensRef.current?.refresh_token !== latest.refresh_token)
                throw new ApiError(401, 'Session modifiée')
              save(value)
              return value
            })
            .finally(() => {
              refreshing.current = null
            })
        try {
          next = await refreshing.current
        } catch (e) {
          if (
            e instanceof ApiError &&
            e.status === 401 &&
            tokensRef.current?.refresh_token === latest.refresh_token
          )
            save(null)
          throw e
        }
      }
      return operation(next.access_token)
    }
  }

  const resetForm = (
    <>
      <kit.B
        on={() => {
          recover(!recovering)
          setResetCode('')
          setPassword('')
        }}
      >
        {recovering ? 'Retour' : 'Mot de passe oublié ?'}
      </kit.B>
      {recovering && (
        <>
          <kit.I
            label="Code reçu par e-mail"
            value={resetCode}
            set={setResetCode}
          />
          <kit.B disabled={busy} on={recovery}>
            {resetCode
              ? 'Utiliser le nouveau mot de passe saisi plus haut'
              : 'Demander un code par e-mail'}
          </kit.B>
        </>
      )}
    </>
  )
  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setMessage('')
    try {
      const next =
        mode === 'login'
          ? await api.login({ email, password })
          : await api.register({
              email,
              password,
              full_name: name,
              ...(pilot
                ? { invitation: invitation.trim(), pilot_consent: consent }
                : {}),
              roles: driver
                ? (['passenger', 'driver'] as Role[])
                : ['passenger'],
            })
      save(next)
      setPassword('')
      setInvitation('')
      setConsent(false)
      setDriver(false)
      setName(next.user.full_name)
      setPhone(next.user.phone || '')
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Erreur')
    } finally {
      setBusy(false)
    }
  }

  async function updateProfile(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setMessage('')
    try {
      const updated = await withSession((access) =>
        api.profile({ full_name: name || user?.full_name, phone }, access),
      )
      setUser(updated)
      setMessage('Profil enregistré')
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Erreur')
    } finally {
      setBusy(false)
    }
  }

  async function signOut() {
    setBusy(true)
    try {
      if (tokens) {
        try {
          await api.logout(tokens.refresh_token, tokens.access_token)
        } catch (error) {
          if (!(error instanceof ApiError) || error.status !== 401) throw error
          const next = await api.refresh(tokens.refresh_token)
          await api.logout(next.refresh_token, next.access_token)
        }
      }
      save(null)
      setAdminUsers(null)
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : 'Erreur de déconnexion',
      )
    } finally {
      setBusy(false)
    }
  }

  async function loadAdmin() {
    setBusy(true)
    setMessage('')
    try {
      setAdminUsers(await withSession(api.adminUsers))
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Erreur')
    } finally {
      setBusy(false)
    }
  }

  async function markSimulation(target: User) {
    setBusy(true)
    setMessage('')
    try {
      await withSession((access) =>
        api.markSimulated(target.id, !target.is_simulated, access),
      )
      setAdminUsers(await withSession(api.adminUsers))
      setMessage('Marquage de simulation mis à jour')
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Erreur')
    } finally {
      setBusy(false)
    }
  }

  const [large,setLarge] = useState(()=>localStorage.getItem('dm-large')==='yes')
  const [visible, show] = useState(false)
  const [selected, selectPage] = useState('')
  const [entry,setEntry] = useState('')
  const go = (next:string, target='') => {
    setEntry(target)
    selectPage(next)
  }
  useEffect(()=>{window.scrollTo(0,0)},[selected])
  if (location.hash.startsWith('#suivi='))
    return <Shared token={location.hash.slice(7)} />
  const pages = user
    ? [
        ...(user.roles.includes('passenger') ? ['Réserver'] : []),
        ...(user.roles.includes('driver') ? ['Conducteur'] : []),
        ...(user.roles.includes('driver') || user.roles.includes('passenger')
          ? ['Covoiturage', 'Activité', 'Messages']
          : []),
        ...(user.roles.includes('admin') ? ['Administration'] : []),
        'Profil',
      ]
    : []
  const page = selected && pages.includes(selected) ? selected : pages[0]
  const content = user && (
    <>
      {page==='Administration' && user.roles.includes('admin') && <kit.Box kind="row">
        <kit.B primary={!moderation} on={()=>setModeration(false)}>Tableau de bord</kit.B>
        <kit.B primary={moderation} on={()=>setModeration(true)}>Contrôles et assistance</kit.B>
      </kit.Box>}
      {page==='Administration' && !moderation && user.roles.includes('admin') ? <AdminPanel withSession={withSession}/> : page === 'Messages' ? (
        <ActivityPanel user={user} withSession={withSession} initialRide={entry} />
      ) : (
        <Mobility
          key={
            user.id +
            (page === 'Activité' || page === 'Réserver' ? 'ride' : page)
          }
          kit={localized}
          closed={()=>{void save(null);setAdminUsers(null)}}
          user={user}
          api={api}
          session={withSession}
          page={page}
          entry={entry}
          go={go}
        />
      )}

    </>
  )
  return (
    <main lang={user && language!=='fr'?'ar':'fr'} className={(user ? 'shell account' : 'shell welcome') + (large?' large':'')}>
      <a href="#principal" className="skip">
        Aller au contenu
      </a>
      <header>
        <strong className="brand">
          <img src="/dini.svg" width="44" alt="" />
          Dini Meak
        </strong>
        <button className="textSize" aria-label="Agrandir le texte" title="Agrandir le texte" aria-pressed={large}
          onClick={()=>{localStorage.setItem('dm-large',large?'no':'yes');setLarge(!large)}}>
          <span aria-hidden="true">A</span><b aria-hidden="true">A</b>
        </button>
        {user ? (
          <>
          <select className="language" aria-label="Langue" value={language} onChange={event=>{
            const code=preference(event.target.value)
            localStorage.setItem('dm-language',code)
            setLanguage(code)
          }}>{choices.map(code=><option key={code} value={code}>{languages[code]}</option>)}</select>
          <nav aria-label="Navigation principale">
            {pages.map((p) => {
              const Icon = glyph(p)
              return (
                <button
                  key={p}
                  aria-current={page === p ? 'page' : undefined}
                  onClick={() => go(p)}
                >
                  {Icon && <Icon size={18} aria-hidden />}
                  <span>{translate(language,p)}</span>
                </button>
              )
            })}
          </nav></>
        ) : (
          <small>
            <MapPin size={16} /> Rabat · Salé
          </small>
        )}
      </header>
      {lost && <div role="alert" className="connection">{interruption}</div>}
      {!user && (
        <section className="hero">
          <p className="eyebrow">Ton trajet. En confiance.</p>
          <h1>
            On y va <br />
            ensemble<span>.</span>
          </h1>
          <p>
            Une course maintenant, un départ prévu ou une place à partager entre
            Rabat et Salé.
          </p>
          <img className="scene" src="/rabat.svg" alt="" />
        </section>
      )}
      <div id="principal" tabIndex={-1}>
        {pilot && <p className="message">{pilotNotice}</p>}
        {(!user || page === 'Profil') && (
          <section className="card">
            {!user ? (
              <>
                <h2>
                  {mode === 'login' ? 'Bon retour !' : 'Créer mon compte'}
                </h2>
                <p className="subtitle">
                  {mode === 'login'
                    ? 'Connectez-vous pour préparer votre trajet.'
                    : 'Rejoignez Dini Meak pour réserver ou conduire.'}
                </p>
                <div className="tabs">
                  <button
                    className={mode === 'login' ? 'selected' : ''}
                    onClick={() => setMode('login')}
                  >
                    Connexion
                  </button>
                  <button
                    className={mode === 'register' ? 'selected' : ''}
                    onClick={() => setMode('register')}
                  >
                    Inscription
                  </button>
                </div>
                <form onSubmit={submit}>
                  {mode === 'register' && (
                    <label>
                      Nom complet
                      <input
                        required
                        minLength={2}
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                      />
                    </label>
                  )}
                  <label>
                    Adresse e-mail
                    <input
                      type="email"
                      autoComplete="email"
                      placeholder="vous@exemple.ma"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                    />
                  </label>
                  <label>
                    Mot de passe
                    <span className="passfield">
                      <input
                        type={visible ? 'text' : 'password'}
                        autoComplete={
                          mode === 'login' && !recovering
                            ? 'current-password'
                            : 'new-password'
                        }
                        placeholder={
                          mode === 'login'
                            ? 'Votre mot de passe'
                            : '12 caractères minimum'
                        }
                        required
                        minLength={mode === 'register' ? 12 : undefined}
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                      />
                      <button
                        type="button"
                        aria-label={
                          visible
                            ? 'Masquer le mot de passe'
                            : 'Afficher le mot de passe'
                        }
                        onClick={() => show(!visible)}
                      >
                        {visible ? <EyeOff size={18} /> : <Eye size={18} />}
                      </button>
                    </span>
                  </label>
                  {mode === 'register' && (
                    <label className="check">
                      <input
                        type="checkbox"
                        checked={driver}
                        onChange={(e) => setDriver(e.target.checked)}
                      />
                      Je souhaite aussi être conducteur
                    </label>
                  )}
                  {pilot && mode === 'register' && (
                    <>
                      <label>
                        Code d’invitation
                        <input
                          autoComplete="one-time-code"
                          type="password"
                          required
                          value={invitation}
                          onChange={(e) => setInvitation(e.target.value)}
                        />
                      </label>
                      <small>{pilotConsent}</small>
                      <label className="check">
                        <input
                          required
                          type="checkbox"
                          checked={consent}
                          onChange={(e) => setConsent(e.target.checked)}
                        />
                        J’accepte de participer
                      </label>
                    </>
                  )}
                  <button className="primary" disabled={busy}>
                    {busy
                      ? 'Patientez…'
                      : mode === 'login'
                        ? 'Se connecter'
                        : 'Créer mon compte'}{' '}
                    <ArrowRight size={19} />
                  </button>
                </form>
                {mode === 'login' && resetForm}
              </>
            ) : (
              <>
                <div className="identity">
                  <div>
                    <h2>{user.is_simulated ? displayName(user.full_name) : user.full_name}</h2>

                  </div>
                  <button onClick={signOut} disabled={busy}>
                    Déconnexion
                  </button>
                </div>
                <details className="accountEdit"><summary>Modifier mes coordonnées</summary>{!user.is_simulated && <p>{user.email}</p>}
                <form onSubmit={updateProfile}>
                  <label>
                    Nom complet
                    <input
                      required
                      minLength={2}
                      value={user.is_simulated && name===user.full_name ? displayName(name) : name}
                      placeholder={user.is_simulated ? displayName(user.full_name) : user.full_name}
                      onChange={(e) => setName(e.target.value)}
                    />
                  </label>
                  <label>
                    Téléphone
                    <input
                      value={phone}
                      onChange={(e) => setPhone(e.target.value)}
                    />
                  </label>
                  <button className="primary" disabled={busy}>
                    Enregistrer
                  </button>
                </form></details>
                {user.roles.includes('admin') && (
                  <>
                    <button onClick={loadAdmin} disabled={busy}>
                      Afficher les comptes
                    </button>
                    {adminUsers && (
                      <ul>
                        {adminUsers.map((item) => (
                          <li key={item.id}>
                            {item.full_name} · {item.email} ·{' '}
                            {item.roles.join(', ')}{' '}
                            {item.is_simulated && <b>· SIMULÉ</b>}{' '}
                            {item.roles.includes('driver') && (
                              <button
                                disabled={busy}
                                onClick={() => markSimulation(item)}
                              >
                                {item.is_simulated
                                  ? 'Retirer le marquage'
                                  : 'Marquer simulé'}
                              </button>
                            )}
                          </li>
                        ))}
                      </ul>
                    )}
                  </>
                )}
              </>
            )}
            {message && (
              <p role="status" className="message">
                {message}
              </p>
            )}
          </section>
        )}
        {content}
      </div>
    </main>
  )
}
