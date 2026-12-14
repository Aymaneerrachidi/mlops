/* eslint-disable react-hooks/refs -- session refs are read only when an action runs */
import { useEffect, useRef, useState } from 'react'
import { ActivityIndicator, Alert, KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Switch, Text, TextInput, View } from 'react-native'
import { StatusBar } from 'expo-status-bar'
import * as SecureStore from 'expo-secure-store'
import { ApiError, createApi, type Role, type Tokens, type User } from '@dini/contracts'
import { RidePanel } from './RidePanel'
import { CarpoolPanel } from './CarpoolPanel'
import { ActivityPanel } from './ActivityPanel'
import { AdminPanel } from './AdminPanel'

const url = process.env.EXPO_PUBLIC_API_URL || ''
const api = createApi(url)
const key = 'dini-meak-session'

export default function App() {
  const [tokens, setTokens] = useState<Tokens | null>(null)
  const tokensRef = useRef<Tokens | null>(null)
  const refreshing = useRef<Promise<Tokens> | null>(null)
  const [user, setUser] = useState<User | null>(null)
  const [booting, setBooting] = useState(true)
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [driver, setDriver] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [adminUsers, setAdminUsers] = useState<User[] | null>(null)

  async function save(value: Tokens | null) {
    tokensRef.current = value
    setTokens(value); setUser(value?.user || null)
    if (value) await SecureStore.setItemAsync(key, JSON.stringify(value))
    else await SecureStore.deleteItemAsync(key)
  }

  useEffect(() => {
    let live = true
    async function restore() {
      try {
        const raw = await SecureStore.getItemAsync(key)
        if (!raw || !url) return
        const stored = JSON.parse(raw) as Tokens
        try {
          const current = await api.me(stored.access_token)
          if (live) { tokensRef.current = stored; setTokens(stored); setUser(current); setName(current.full_name); setPhone(current.phone || '') }
        } catch (error) {
          if (!(error instanceof ApiError) || error.status !== 401) throw error
          const next = await api.refresh(stored.refresh_token)
          if (live) { await save(next); setName(next.user.full_name); setPhone(next.user.phone || '') }
        }
      } catch (error) {
        if (error instanceof ApiError && error.status === 0) setMessage(error.message)
        else if (live) { await save(null); setMessage('Session expirée. Reconnectez-vous.') }
      } finally { if (live) setBooting(false) }
    }
    restore()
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
        if (!refreshing.current) refreshing.current = api.refresh(latest.refresh_token).then(async value => { await save(value); return value }).finally(() => { refreshing.current = null })
        try { next = await refreshing.current }
        catch { await save(null); throw new ApiError(401, 'Session expirée. Reconnectez-vous.') }
      }
      return operation(next.access_token)
    }
  }

  async function submit() {
    setBusy(true); setMessage('')
    try {
      const next = mode === 'login' ? await api.login({ email, password })
        : await api.register({ email, password, full_name: name, roles: driver ? ['passenger', 'driver'] as Role[] : ['passenger'] })
      await save(next); setName(next.user.full_name); setPhone(next.user.phone || ''); setPassword('')
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Erreur') }
    finally { setBusy(false) }
  }

  async function updateProfile() {
    setBusy(true); setMessage('')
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
      await save(null); setAdminUsers(null)
    }
    catch (error) { Alert.alert('Déconnexion', error instanceof Error ? error.message : 'Erreur') }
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

  function action(label: string, onPress: () => void, primary = false) {
    return <Pressable accessibilityRole="button" disabled={busy} onPress={onPress} style={[styles.button, primary && styles.primary, busy && styles.disabled]}><Text style={[styles.buttonText, primary && styles.primaryText]}>{label}</Text></Pressable>
  }

  return <KeyboardAvoidingView style={styles.screen} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
    <StatusBar style="dark" />
    <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
      <View style={styles.header}><Text style={styles.brand}>Dini <Text style={styles.accent}>Meak</Text></Text><Text style={styles.muted}>Rabat · Salé</Text></View>
      <Text style={styles.eyebrow}>DINI MEAK</Text><Text style={styles.title}>Votre espace de mobilité.</Text>
      <Text style={styles.intro}>Un compte pour voyager, conduire et gérer votre profil.</Text>
      {!url && <Text style={styles.error}>Configurez EXPO_PUBLIC_API_URL avec l’adresse IP locale du PC.</Text>}
      {booting ? <ActivityIndicator color="#1d6e45" /> : !user ? <View style={styles.card}>
        <View style={styles.row}>{action('Connexion', () => setMode('login'), mode === 'login')}{action('Inscription', () => setMode('register'), mode === 'register')}</View>
        {mode === 'register' && <><Text style={styles.label}>Nom complet</Text><TextInput style={styles.input} value={name} onChangeText={setName} autoCapitalize="words" /></>}
        <Text style={styles.label}>Adresse e-mail</Text><TextInput style={styles.input} value={email} onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none" autoComplete="email" />
        <Text style={styles.label}>Mot de passe</Text><TextInput style={styles.input} value={password} onChangeText={setPassword} secureTextEntry autoComplete={mode === 'login' ? 'current-password' : 'new-password'} />
        {mode === 'register' && <View style={styles.switchRow}><Text style={styles.label}>Je souhaite aussi être conducteur</Text><Switch value={driver} onValueChange={setDriver} trackColor={{ true: '#1d6e45' }} /></View>}
        {action(busy ? 'Patientez…' : mode === 'login' ? 'Se connecter' : 'Créer mon compte', submit, true)}
      </View> : <View style={styles.card}>
        <Text style={styles.eyebrow}>SESSION ACTIVE</Text><Text style={styles.heading}>Bonjour, {user.full_name}</Text><Text>{user.email}</Text><Text style={styles.roles}>{user.roles.join(' · ')}</Text>
        <Text style={styles.label}>Nom complet</Text><TextInput style={styles.input} value={name} onChangeText={setName} placeholder={user.full_name} />
        <Text style={styles.label}>Téléphone</Text><TextInput style={styles.input} value={phone} onChangeText={setPhone} keyboardType="phone-pad" />
        {action('Enregistrer le profil', updateProfile, true)}
        {user.roles.includes('driver') && action("Vérifier l'accès conducteur", checkDriver)}
        {user.roles.includes('admin') && <>{action('Afficher les comptes', loadAdmin)}{adminUsers?.map(item => <View key={item.id}><Text style={styles.list}>{item.full_name} · {item.email} {item.is_simulated ? '· SIMULÉ' : ''}</Text>{item.roles.includes('driver') && action(item.is_simulated ? 'Retirer le marquage' : 'Marquer simulé', () => markSimulation(item))}</View>)}</>}
        {action('Déconnexion', signOut)}
      </View>}
      {user && <><RidePanel user={user} withSession={withSession} /><CarpoolPanel user={user} withSession={withSession} /><ActivityPanel user={user} withSession={withSession} />{user.roles.includes('admin') && <AdminPanel withSession={withSession} />}</>}
      {!!message && <Text accessibilityRole="alert" style={styles.message}>{message}</Text>}
      <Text style={styles.footer}>API partagée · UTC · Africa/Casablanca</Text>
    </ScrollView>
  </KeyboardAvoidingView>
}

const styles = StyleSheet.create({ screen:{flex:1,backgroundColor:'#f4f4eb'},content:{padding:24,paddingTop:60,paddingBottom:60},header:{flexDirection:'row',justifyContent:'space-between',alignItems:'center',paddingBottom:28,borderBottomWidth:1,borderColor:'#d9dfd3',marginBottom:44},brand:{fontSize:24,fontWeight:'800',letterSpacing:-1},accent:{color:'#248a57'},muted:{color:'#56806a'},eyebrow:{fontSize:11,fontWeight:'800',letterSpacing:2,color:'#56806a'},title:{fontSize:42,lineHeight:45,fontWeight:'800',letterSpacing:-2,marginTop:12},intro:{fontSize:17,lineHeight:25,color:'#5a665c',marginTop:15,marginBottom:28},card:{backgroundColor:'#fff',borderRadius:22,padding:22,borderWidth:1,borderColor:'#e3e8de',gap:10},row:{flexDirection:'row',gap:8,marginBottom:12},button:{padding:13,borderRadius:11,borderWidth:1,borderColor:'#b8c9b8',alignItems:'center',marginTop:8},primary:{backgroundColor:'#1d6e45',borderColor:'#1d6e45'},buttonText:{fontWeight:'700',color:'#173c2a'},primaryText:{color:'#fff'},disabled:{opacity:.55},label:{fontSize:14,fontWeight:'700',marginTop:8},input:{borderWidth:1,borderColor:'#c8d5c8',backgroundColor:'#fbfcf8',padding:12,borderRadius:10,fontSize:16},switchRow:{flexDirection:'row',justifyContent:'space-between',alignItems:'center'},heading:{fontSize:24,fontWeight:'800',marginTop:5},roles:{color:'#1d6e45',fontWeight:'800',marginBottom:12},list:{paddingVertical:5},message:{backgroundColor:'#eef7ee',padding:12,borderRadius:10,marginTop:20},error:{color:'#ab2b2b',marginBottom:20},footer:{fontSize:12,color:'#69766b',marginTop:32} })
