import {SvgXml} from 'react-native-svg'
import {ChevronDown} from 'lucide-react-native'
import {languages, choices, preference, useConnection, interruption, brandMark, palette} from '../../packages/contracts/src/appearance'
import {displayName, useKit, translate, type Language} from '../../packages/contracts/src/locale'
/* eslint-disable react-hooks/refs -- session refs are read only when an action runs */
import { pilotNotice, pilotConsent } from '../../packages/contracts/src/pilot'
import { useEffect, useRef, useState } from 'react'
import {
  ActivityIndicator, Modal,
  Alert,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  View,
} from 'react-native'
import { StatusBar } from 'expo-status-bar'
import * as SecureStore from 'expo-secure-store'
import {
  ApiError,
  createApi,
  type Role,
  type Tokens,
  type User,
} from '@dini/contracts'
import { Image, BackHandler } from 'react-native'
import { SafeAreaView } from 'react-native-safe-area-context'
import { router, useLocalSearchParams } from 'expo-router'
import { kit, glyph, Night } from './kit'
import { Mobility } from '../../packages/contracts/src/Mobility'
import { ActivityPanel } from './ActivityPanel'
import { AdminPanel } from './AdminPanel'

const url = process.env.EXPO_PUBLIC_API_URL || ''
const api = createApi(url)
const pilot = process.env.EXPO_PUBLIC_PRIVATE_PILOT === 'true'
const key = pilot ? 'dini-meak-pilot-session' : 'dini-meak-session'

export default function App() {
  const [editing,setEditing]=useState(false)
  const [moderation,setModeration]=useState(false)
  const [night,setNight]=useState(false)
  const [language,setLanguage]=useState<Language>('fr')
  const [menu,showMenu]=useState(false)
  useEffect(()=>{
    let active=true
    SecureStore.getItemAsync('dm-language').then(value=>{if(active)setLanguage(preference(value))}).catch(()=>{})
    return ()=>{active=false}
  },[])
  const lost=useConnection(url)
  const [tokens, setTokens] = useState<Tokens | null>(null)
  const tokensRef = useRef<Tokens | null>(null)
  const refreshing = useRef<Promise<Tokens> | null>(null)
  const [user, setUser] = useState<User | null>(null)
  const localized=useKit(kit,language,!!user?.is_simulated && !user.private_pilot)
  const [booting, setBooting] = useState(true)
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
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [invitation, setInvitation] = useState('')
  const [consent, setConsent] = useState(false)
  const [driver, setDriver] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [adminUsers, setAdminUsers] = useState<User[] | null>(null)

  async function save(value: Tokens | null) {
    tokensRef.current = value
    setTokens(value)
    setUser(value?.user || null)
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
          if (live) {
            tokensRef.current = stored
            setTokens(stored)
            setUser(current)
            setName(current.full_name)
            setPhone(current.phone || '')
          }
        } catch (error) {
          if (!(error instanceof ApiError) || error.status !== 401) throw error
          const next = await api.refresh(stored.refresh_token)
          if (live) {
            await save(next)
            setName(next.user.full_name)
            setPhone(next.user.phone || '')
          }
        }
      } catch (error) {
        if (error instanceof ApiError && error.status !== 401)
          setMessage(error.message)
        else if (live) {
          await save(null)
          setMessage('Session expirée. Reconnectez-vous.')
        }
      } finally {
        if (live) setBooting(false)
      }
    }
    restore()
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
            .then(async (value) => {
              if (tokensRef.current?.refresh_token !== latest.refresh_token)
                throw new ApiError(401,'Session modifiée')
              await save(value)
              return value
            })
            .finally(() => {
              refreshing.current = null
            })
        try {
          next = await refreshing.current
        } catch (error) {
          if (error instanceof ApiError && error.status===401 &&
              tokensRef.current?.refresh_token===latest.refresh_token) await save(null)
          throw error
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
  async function submit() {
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
      await save(next)
      setInvitation('')
      setConsent(false)
      setDriver(false)
      setName(next.user.full_name)
      setPhone(next.user.phone || '')
      setPassword('')
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Erreur')
    } finally {
      setBusy(false)
    }
  }

  async function updateProfile() {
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
      await save(null)
      setAdminUsers(null)
    } catch (error) {
      Alert.alert(
        'Déconnexion',
        error instanceof Error ? error.message : 'Erreur',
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

  function action(label: string, onPress: () => void, primary = false) {
    return (
      <Pressable
        accessibilityRole="button"
        disabled={busy}
        onPress={onPress}
        style={[
          styles.button,
          primary && styles.primary,
          busy && styles.disabled,
        ]}
      >
        <Text style={[styles.buttonText, primary && styles.primaryText]}>
          {label}
        </Text>
      </Pressable>
    )
  }

  const [showPassword, show] = useState(false)
  const scroll = useRef<React.ComponentRef<typeof ScrollView>>(null)
  const params = useLocalSearchParams<{ page?: string; entry?: string }>()
  const selected = params.page
  const go = (page: string, entry='') => router.setParams({ page, entry })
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
  useEffect(() => {
    if (!page || page === pages[0]) return
    const back = BackHandler.addEventListener('hardwareBackPress', () => {
      router.setParams({ page: pages[0], entry:'' })
      return true
    })
    return () => back.remove()
  }, [page, pages])
  useEffect(() => {
    scroll.current?.scrollTo({ y: 0, animated: false })
  }, [page, user?.id])
  const content = user && (
    <>
      {page==='Administration' && user.roles.includes('admin') && <kit.Box kind="row">
        <kit.B primary={!moderation} on={()=>setModeration(false)}>Tableau de bord</kit.B>
        <kit.B primary={moderation} on={()=>setModeration(true)}>Contrôles et assistance</kit.B>
      </kit.Box>}
      {page==='Administration' && !moderation && user.roles.includes('admin') ? <AdminPanel withSession={withSession}/> : page === 'Messages' ? (
        <ActivityPanel user={user} withSession={withSession} initialRide={params.entry} />
      ) : (
        <Night.Provider value={night}>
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
          entry={params.entry}
          go={go}
        />
        </Night.Provider>
      )}

    </>
  )
  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: palette.paper }}>
      <KeyboardAvoidingView
        style={styles.screen}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <StatusBar style="dark" />
        <ScrollView
          ref={scroll}
          automaticallyAdjustKeyboardInsets
          contentContainerStyle={styles.content}
          keyboardShouldPersistTaps="handled"
        >
          <View style={styles.header}>
            <SvgXml xml={brandMark} width={38} height={38}/>
            <Text style={styles.brand}>Dini Meak</Text>
            {user && <Pressable onPress={()=>setNight(!night)} accessibilityRole="button" accessibilityLabel="Mode sombre du panneau" style={{padding:10}}><Text style={styles.muted}>{night?'Clair':'Nuit'}</Text></Pressable>}
            {user ? <Pressable accessibilityRole="button" accessibilityLabel={'Langue, '+languages[language]}
              accessibilityState={{expanded:menu}} onPress={()=>showMenu(true)}
              style={styles.language}><Text style={styles.languageText}>{languages[language]}</Text>
              <ChevronDown size={16} color={palette.blue}/></Pressable> : <Text style={styles.muted}>Rabat · Salé</Text>}
          </View>
          {lost && <Text accessibilityRole="alert" style={styles.connection}>{interruption}</Text>}
          <Modal visible={menu} transparent animationType="fade" onRequestClose={()=>showMenu(false)}>
            <View style={styles.scrim}>
              <Pressable style={StyleSheet.absoluteFill} accessibilityLabel="Fermer" onPress={()=>showMenu(false)}/>
              <View style={styles.chooser} accessibilityViewIsModal>
                <Text style={styles.roles}>Langue · اللغة</Text>
                {choices.map(code=><Pressable key={code} accessibilityRole="radio"
                  accessibilityState={{checked:language===code}} style={[styles.choice,code===language && {backgroundColor:palette.soft}]}
                  onPress={()=>{setLanguage(code);showMenu(false);SecureStore.setItemAsync('dm-language',code).catch(()=>setMessage('Langue non enregistrée'))}}>
                  <Text style={styles.languageText}>{languages[code]}</Text>
                  {language===code && <Text style={styles.languageText}>✓</Text>}
                </Pressable>)}
                <Pressable style={styles.choice} accessibilityRole="button" onPress={()=>showMenu(false)}><Text style={styles.muted}>Fermer</Text></Pressable>
              </View>
            </View>
          </Modal>
          {!user ? (
            <>
              <View
                style={{
                  backgroundColor: palette.soft,
                  borderRadius: 24,
                  overflow: 'hidden',
                  marginBottom: 14,
                }}
              >
                <Text
                  style={{
                    marginTop: 20,
                    marginHorizontal: 20,
                    fontWeight: '700',
                    color: palette.blue,
                  }}
                >
                  Ton trajet. En confiance.
                </Text>
                <Text style={styles.title}>On y va{'\n'}ensemble.</Text>
                <Image
                  source={require('./assets/rabat.png')}
                  style={{
                    width: '100%',
                    height: undefined,
                    aspectRatio: 800 / 390,
                    marginTop: -12,
                  }}
                  resizeMode="contain"
                />
              </View>
            </>
          ) : (
            <View
              style={{
                flexDirection: 'row',
                flexWrap: 'wrap',
                gap: 6,
                marginBottom: 12,
              }}
            >
              {pages
                .filter((p) =>
                  [
                    'Réserver',
                    'Conducteur',
                    'Covoiturage',
                    'Administration',
                  ].includes(p),
                )
                .map((p) => (
                  <kit.B key={p} on={() => go(p)} primary={p === page}>
                    {translate(language,p)}
                  </kit.B>
                ))}
            </View>
          )}
          {pilot && <Text style={styles.message}>{pilotNotice}</Text>}
          {!url && (
            <Text style={styles.error}>
              Configurez EXPO_PUBLIC_API_URL avec l’adresse IP locale du PC.
            </Text>
          )}
          {booting ? (
            <ActivityIndicator color="#141D32" />
          ) : !user ? (
            <View style={styles.card}>
              <Text style={styles.heading}>
                {mode === 'login' ? 'Bon retour !' : 'Créer mon compte'}
              </Text>
              <View style={styles.row}>
                {action('Connexion', () => setMode('login'), mode === 'login')}
                {action(
                  'Inscription',
                  () => setMode('register'),
                  mode === 'register',
                )}
              </View>
              {mode === 'register' && (
                <>
                  <Text style={styles.label}>Nom complet</Text>
                  <TextInput
                    style={styles.input}
                    value={name}
                    onChangeText={setName}
                    autoCapitalize="words"
                  />
                </>
              )}
              <Text style={styles.label}>Adresse e-mail</Text>
              <TextInput
                style={styles.input}
                value={email}
                onChangeText={setEmail}
                accessibilityLabel="Adresse e-mail"
                placeholder="vous@exemple.ma"
                placeholderTextColor="#556179"
                keyboardType="email-address"
                autoCapitalize="none"
                autoComplete="email"
              />
              <Text style={styles.label}>Mot de passe</Text>
              <View style={{ flexDirection: 'row', alignItems: 'center' }}>
                <TextInput
                  style={[styles.input, { flex: 1 }]}
                  accessibilityLabel="Mot de passe"
                  value={password}
                  onChangeText={setPassword}
                  secureTextEntry={!showPassword}
                  autoComplete={
                    mode === 'login' ? 'current-password' : 'new-password'
                  }
                />
                <Pressable
                  onPress={() => show(!showPassword)}
                  accessibilityRole="button"
                  accessibilityLabel={
                    showPassword
                      ? 'Masquer le mot de passe'
                      : 'Afficher le mot de passe'
                  }
                  style={{ padding: 12 }}
                >
                  <Text style={{ fontWeight: '700', color: palette.ink }}>
                    {showPassword ? 'Masquer' : 'Voir'}
                  </Text>
                </Pressable>
              </View>
              {mode === 'register' && (
                <View style={styles.switchRow}>
                  <Text style={styles.label}>
                    Je souhaite aussi être conducteur
                  </Text>
                  <Switch
                    value={driver}
                    onValueChange={setDriver}
                    trackColor={{ true: palette.ink }}
                  />
                </View>
              )}
              {pilot && mode === 'register' && (
                <>
                  <Text style={styles.label}>Code d’invitation</Text>
                  <TextInput
                    accessibilityLabel="Code d’invitation"
                    style={styles.input}
                    autoCapitalize="none"
                    autoCorrect={false}
                    secureTextEntry
                    value={invitation}
                    onChangeText={setInvitation}
                  />
                  <Text>{pilotConsent}</Text>
                  <View style={styles.switchRow}>
                    <Text>J’accepte de participer</Text>
                    <Switch
                      accessibilityLabel="J’accepte de participer"
                      value={consent}
                      onValueChange={setConsent}
                    />
                  </View>
                </>
              )}
              {action(
                busy
                  ? 'Patientez…'
                  : mode === 'login'
                    ? 'Se connecter'
                    : 'Créer mon compte',
                submit,
                true,
              )}
              {mode === 'login' && resetForm}
            </View>
          ) : (
            page === 'Profil' && (
              <View style={styles.card}>
                <Text style={styles.heading}>{user.is_simulated ? displayName(user.full_name) : user.full_name}</Text>

                <kit.B expanded={editing} on={()=>setEditing(!editing)}>Modifier mes coordonnées</kit.B>
                {editing && <>
                  {!user.is_simulated && <Text>{user.email}</Text>}
                <Text style={styles.label}>Nom complet</Text>
                <TextInput
                  style={styles.input}
                  value={user.is_simulated && name===user.full_name ? displayName(name) : name}
                  onChangeText={setName}
                  placeholder={user.is_simulated ? displayName(user.full_name) : user.full_name}
                />
                <Text style={styles.label}>Téléphone</Text>
                <TextInput
                  style={styles.input}
                  value={phone}
                  onChangeText={setPhone}
                  keyboardType="phone-pad"
                />
                {action('Enregistrer le profil', updateProfile, true)}</>}
                {user.roles.includes('admin') && (
                  <>
                    {action('Afficher les comptes', loadAdmin)}
                    {adminUsers?.map((item) => (
                      <View key={item.id}>
                        <Text style={styles.list}>
                          {item.full_name} · {item.email}{' '}
                          {item.is_simulated ? '· SIMULÉ' : ''}
                        </Text>
                        {item.roles.includes('driver') &&
                          action(
                            item.is_simulated
                              ? 'Retirer le marquage'
                              : 'Marquer simulé',
                            () => markSimulation(item),
                          )}
                      </View>
                    ))}
                  </>
                )}
                {action('Déconnexion', signOut)}
              </View>
            )
          )}
          {content}
          {!!message && (
            <Text accessibilityRole="alert" style={styles.message}>
              {message}
            </Text>
          )}
        </ScrollView>
        {user && (
          <View style={{ flexDirection: 'row', backgroundColor: 'white' }}>
            {[
              pages[0],
              ...pages.filter(
                (p) =>
                  ['Activité', 'Messages', 'Profil'].includes(p) &&
                  p !== pages[0],
              ),
            ].map((p, i) => {
              const Icon = glyph(i ? p : 'Accueil')
              const active = i
                ? p === page
                : !['Activité', 'Messages', 'Profil'].includes(page)
              return (
                <Pressable
                  key={p}
                  accessibilityRole="tab"
                  accessibilityState={{ selected: active }}
                  onPress={() => go(p)}
                  style={{
                    flex: 1,
                    paddingVertical: 9,
                    alignItems: 'center',
                    gap: 4,
                    backgroundColor: 'white',
                  }}
                >
                  <View
                    style={{
                      paddingHorizontal: 14,
                      paddingVertical: 4,
                      borderRadius: 16,
                      backgroundColor: active ? palette.soft : 'transparent',
                    }}
                  >
                    <Icon size={21} color={active ? palette.blue : palette.muted} />
                  </View>
                  <Text
                    style={{
                      fontSize: 12,
                      textAlign: 'center',
                      fontWeight: '700',
                      color: palette.ink,
                    }}
                  >
                    {translate(language,i ? p : 'Accueil')}
                  </Text>
                </Pressable>
              )
            })}
          </View>
        )}
      </KeyboardAvoidingView>
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: palette.paper },
  content: { padding: 14, paddingTop: 12, paddingBottom: 60 },
  scrim:{flex:1,justifyContent:'center',padding:20,backgroundColor:'rgba(14,23,48,0.38)'},
  chooser:{backgroundColor:palette.white,borderRadius:20,padding:18,width:'100%',maxWidth:420,alignSelf:'center'},
  language:{flexDirection:'row',alignItems:'center',gap:5,minHeight:44,paddingHorizontal:10,borderRadius:12,backgroundColor:palette.soft},
  languageText:{color:palette.blue,fontWeight:'600',fontSize:15},
  choice:{flexDirection:'row',alignItems:'center',justifyContent:'space-between',minHeight:52,paddingHorizontal:12,borderRadius:12},
  connection:{color:palette.ink,backgroundColor:palette.soft,padding:12,marginBottom:10},
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingBottom: 12,
    borderBottomWidth: 1,
    borderColor: palette.border,
    marginBottom: 16,
  },
  brand: {
    fontSize: 24,
    fontWeight: '800',
    letterSpacing: -1,
    color: palette.ink,
    flex: 1,
    marginLeft: 8,
  },
  accent: { color: palette.blue },
  muted: { color: palette.muted },
  eyebrow: {
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 2,
    color: palette.muted,
  },
  title: {
    fontSize: 40,
    color: palette.ink,
    marginHorizontal: 20,
    lineHeight: 45,
    fontWeight: '800',
    letterSpacing: -2,
    marginTop: 12,
  },
  intro: {
    fontSize: 17,
    lineHeight: 25,
    color: palette.muted,
    marginTop: 15,
    marginBottom: 28,
  },
  card: {
    backgroundColor: '#fff',
    borderRadius: 22,
    padding: 22,
    borderWidth: 1,
    borderColor: palette.border,
    gap: 10,
  },
  row: { flexDirection: 'row', gap: 8, marginBottom: 12 },
  button: {
    padding: 13,
    borderRadius: 11,
    borderWidth: 1,
    borderColor: palette.border,
    alignItems: 'center',
    marginTop: 8,
  },
  primary: { backgroundColor: palette.blue, borderColor: palette.blue },
  buttonText: { fontWeight: '700', color: palette.ink },
  primaryText: { color: '#fff' },
  disabled: { opacity: 0.55 },
  label: { fontSize: 14, fontWeight: '700', marginTop: 8 },
  input: {
    borderWidth: 1,
    borderColor: palette.border,
    backgroundColor: palette.paper,
    padding: 12,
    borderRadius: 10,
    fontSize: 16,
  },
  switchRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  heading: { fontSize: 24, fontWeight: '800', marginTop: 5 },
  roles: { color: palette.ink, fontWeight: '800', marginBottom: 12 },
  list: { paddingVertical: 5 },
  message: {
    backgroundColor: palette.soft,
    padding: 12,
    borderRadius: 10,
    marginTop: 20,
  },
  error: { color: '#ab2b2b', marginBottom: 20 },
  footer: { fontSize: 12, color: palette.muted, marginTop: 32 },
})
