import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ApiError, createApi, type Role, type Tokens, type User } from '@dini/contracts'
import { RidePanel } from './RidePanel'
import { CarpoolPanel } from './CarpoolPanel'
import { ActivityPanel } from './ActivityPanel'
import { AdminPanel } from './AdminPanel'

const api = createApi(import.meta.env.VITE_API_URL || 'http://localhost:8000')
const key = 'dini-meak-session'

export function App() {
  const [tokens, setTokens] = useState<Tokens | null>(() => { try { return JSON.parse(localStorage.getItem(key) || 'null') as Tokens | null } catch { return null } })
  const tokensRef = useRef<Tokens | null>(tokens)
  const refreshing = useRef<Promise<Tokens> | null>(null)
  const [user, setUser] = useState<User | null>(tokens?.user || null)
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState(tokens?.user.full_name || '')
  const [phone, setPhone] = useState('')
  const [driver, setDriver] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [adminUsers, setAdminUsers] = useState<User[] | null>(null)

  function save(value: Tokens | null) {
    tokensRef.current = value
    setTokens(value); setUser(value?.user || null)
    if (value) localStorage.setItem(key, JSON.stringify(value)); else localStorage.removeItem(key)
  }

  useEffect(() => {
    if (!tokens) return
    let live = true
    api.me(tokens.access_token).then(value => { if (live) setUser(value) }).catch(async error => {
      if (!(error instanceof ApiError) || error.status !== 401) return
      try { const next = await api.refresh(tokens.refresh_token); if (live) save(next) }
      catch { if (live) { save(null); setMessage('Session expirée. Reconnectez-vous.') } }
    })
    return () => { live = false }
  }, [])

  async function withSession<T>(operation: (access: string) => Promise<T>): Promise<T> {
    const current = tokensRef.current
    if (!current) throw new ApiError(401, 'Session expirée. Reconnectez-vous.')
    try { return await operation(current.access_token) }
    catch (error) {
      if (!(error instanceof ApiError) || error.status !== 401) throw error
      const latest = tokensRef.current
      if (!latest) throw new ApiError(401, 'Session expirée. Reconnectez-vous.')
      let next = latest
      if (latest.refresh_token === current.refresh_token) {
        if (!refreshing.current) refreshing.current = api.refresh(latest.refresh_token).then(value => { save(value); return value }).finally(() => { refreshing.current = null })
        try { next = await refreshing.current }
        catch { save(null); throw new ApiError(401, 'Session expirée. Reconnectez-vous.') }
      }
      return operation(next.access_token)
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setMessage('')
    try {
      const next = mode === 'login' ? await api.login({ email, password })
        : await api.register({ email, password, full_name: name, roles: driver ? ['passenger', 'driver'] as Role[] : ['passenger'] })
      save(next); setPassword(''); setName(next.user.full_name); setPhone(next.user.phone || '')
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Erreur') }
    finally { setBusy(false) }
  }

  async function updateProfile(event: FormEvent) {
    event.preventDefault(); setBusy(true); setMessage('')
    try { const updated = await withSession(access => api.profile({ full_name: name || user?.full_name, phone }, access)); setUser(updated); setMessage('Profil enregistré') }
    catch (error) { setMessage(error instanceof Error ? error.message : 'Erreur') }
    finally { setBusy(false) }
  }

  async function signOut() {
    setBusy(true)
    try {
      if (tokens) {
        try { await api.logout(tokens.refresh_token, tokens.access_token) }
        catch (error) {
          if (!(error instanceof ApiError) || error.status !== 401) throw error
          const next = await api.refresh(tokens.refresh_token)
          await api.logout(next.refresh_token, next.access_token)
        }
      }
      save(null); setAdminUsers(null)
    }
    catch (error) { setMessage(error instanceof Error ? error.message : 'Erreur de déconnexion') }
    finally { setBusy(false) }
  }

  async function checkDriver() {
    setBusy(true); setMessage('')
    try { setMessage((await withSession(api.driver)).message) }
    catch (error) { setMessage(error instanceof Error ? error.message : 'Erreur') }
    finally { setBusy(false) }
  }

  async function loadAdmin() {
    setBusy(true); setMessage('')
    try { setAdminUsers(await withSession(api.adminUsers)) }
    catch (error) { setMessage(error instanceof Error ? error.message : 'Erreur') }
    finally { setBusy(false) }
  }

  async function markSimulation(target: User) {
    setBusy(true); setMessage('')
    try {
      await withSession(access => api.markSimulated(target.id, !target.is_simulated, access))
      setAdminUsers(await withSession(api.adminUsers))
      setMessage('Marquage de simulation mis à jour')
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Erreur') }
    finally { setBusy(false) }
  }

  return <main className="shell">
    <header><strong className="brand">Dini <span>Meak</span></strong><small>Rabat · Salé</small></header>
    <section className="hero"><p className="eyebrow">DINI MEAK</p><h1>Votre espace de mobilité.</h1><p>Courses immédiates et covoiturages autour de Rabat–Salé, depuis un compte commun passager et conducteur.</p></section>
    <section className="card">
      {!user ? <>
        <div className="tabs"><button className={mode === 'login' ? 'selected' : ''} onClick={() => setMode('login')}>Connexion</button><button className={mode === 'register' ? 'selected' : ''} onClick={() => setMode('register')}>Inscription</button></div>
        <form onSubmit={submit}>
          {mode === 'register' && <label>Nom complet<input required minLength={2} value={name} onChange={e => setName(e.target.value)} /></label>}
          <label>Adresse e-mail<input type="email" required value={email} onChange={e => setEmail(e.target.value)} /></label>
          <label>Mot de passe<input type="password" required minLength={mode === 'register' ? 12 : undefined} value={password} onChange={e => setPassword(e.target.value)} /></label>
          {mode === 'register' && <label className="check"><input type="checkbox" checked={driver} onChange={e => setDriver(e.target.checked)} />Je souhaite aussi être conducteur</label>}
          <button className="primary" disabled={busy}>{busy ? 'Patientez…' : mode === 'login' ? 'Se connecter' : 'Créer mon compte'}</button>
        </form>
      </> : <>
        <div className="identity"><div><p className="eyebrow">SESSION ACTIVE</p><h2>Bonjour, {user.full_name}</h2><p>{user.email}</p><p className="roles">{user.roles.join(' · ')}</p></div><button onClick={signOut} disabled={busy}>Déconnexion</button></div>
        <form onSubmit={updateProfile}><h3>Mon profil</h3><label>Nom complet<input required minLength={2} value={name} placeholder={user.full_name} onChange={e => setName(e.target.value)} /></label><label>Téléphone<input value={phone} onChange={e => setPhone(e.target.value)} /></label><button className="primary" disabled={busy}>Enregistrer</button></form>
        {user.roles.includes('driver') && <button onClick={checkDriver} disabled={busy}>Vérifier l'accès conducteur</button>}
        {user.roles.includes('admin') && <><button onClick={loadAdmin} disabled={busy}>Afficher les comptes</button>{adminUsers && <ul>{adminUsers.map(item => <li key={item.id}>{item.full_name} · {item.email} · {item.roles.join(', ')} {item.is_simulated && <b>· SIMULÉ</b>} {item.roles.includes('driver') && <button disabled={busy} onClick={() => markSimulation(item)}>{item.is_simulated ? 'Retirer le marquage' : 'Marquer simulé'}</button>}</li>)}</ul>}</>}
      </>}
      {message && <p role="status" className="message">{message}</p>}
    </section>
    {user && <><RidePanel user={user} withSession={withSession} /><CarpoolPanel user={user} withSession={withSession} /><ActivityPanel user={user} withSession={withSession} />{user.roles.includes('admin') && <AdminPanel withSession={withSession} />}</>}
    <footer>API partagée · Données stockées en UTC · Affichage Africa/Casablanca</footer>
  </main>
}
