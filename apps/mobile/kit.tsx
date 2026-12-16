import {palette} from '../../packages/contracts/src/appearance'
import {illustration} from '../../packages/contracts/src/art'
import {SvgXml} from 'react-native-svg'
import {
  Phone,
  CarFront,
  CarTaxiFront,
  Motorbike,
  UsersRound,
  History,
  MessageCircle,
  UserRound,
  Gauge,
  Navigation,
  Clock3,
  CalendarDays,
  Star,
  Plus,
  PencilLine,
  MapPin,
  MapPinned,
  LocateFixed,
  ChevronDown,
  ChevronUp,
  ChevronRight,
  ChevronLeft,
  CheckCircle2,
  ArrowRight,
  Home,
  Circle,
  Square,
} from 'lucide-react-native'
export const glyph = (key: string) =>
  (
    ({
      phone: Phone,
      back: ChevronLeft,
      schedule: CalendarDays,
      Réserver: Navigation,
      Accueil: Home,
      Conducteur: CarFront,
      Covoiturage: UsersRound,
      Activité: History,
      Messages: MessageCircle,
      Profil: UserRound,
      Administration: Gauge,
      voiture: CarFront,
      taxi: CarTaxiFront,
      moto: Motorbike,
      locate: LocateFixed,
      recent: History,
      suggestion: MapPin,
      favorite: Star,
      edit: PencilLine,
      add: Plus,
      Maintenant: Clock3,
      Programmer: CalendarDays,
      'Choisir sur la carte': MapPinned,
      'Utiliser ma position': LocateFixed,
    }) as Record<string, typeof CarFront>
  )[key]
export const locationHint = (label: string) =>
  label === 'Départ'
    ? 'Adresse de départ'
    : label === 'Destination'
      ? 'Où souhaitez-vous aller ?'
      : label.startsWith('Étape') || label === 'Position du conducteur'
        ? 'Rechercher un lieu…'
        : undefined
import { useRef, useState, useEffect, createContext, useContext } from 'react'
import {
  View,
  Text,
  Pressable,
  TextInput,
  Share,
  Keyboard,
  Linking,
  Platform,
  Alert,
  ScrollView,
  PanResponder,
  Animated,
  useWindowDimensions,
} from 'react-native'
import { WebView } from 'react-native-webview'
import * as Location from 'expo-location'
import { html } from '../../packages/contracts/src/map'
import type { Kit } from '../../packages/contracts/src/Mobility'
const green = palette.ink,
  lime = palette.soft,
  line = palette.border
const source = { html, baseUrl: 'https://dini-meak.local/' }
export const Night = createContext(false)
const SheetMotion = createContext<Animated.Value | null>(null)
function usePalette(){
  const dark=useContext(Night)
  return {dark, ink:dark?'#E8F6ED':green, muted:dark?palette.border:palette.muted,
    card:dark?'#15233D':'white', border:dark?palette.muted:line}
}
import {Image as ProofImage} from 'react-native'
import * as DocumentPhoto from 'expo-image-picker'

export const kit: Kit = {
  CarArt:({category,alternate})=><SvgXml width={64} height={40}
    xml={illustration(category).replace(palette.blue,alternate?'#476493':palette.blue)}/>,
  Slides:function OfferSlides({pages,index,select}){
    const [width,setWidth]=useState(0)
    const ref=useRef<React.ComponentRef<typeof ScrollView>>(null)
    useEffect(()=>{ref.current?.scrollTo({x:width*index,animated:false})},[width,index])
    return <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false} ref={ref}
      onLayout={e=>setWidth(e.nativeEvent.layout.width)}
      onMomentumScrollEnd={e=>{
        if(width)select(Math.max(0,Math.min(pages.length-1,Math.round(e.nativeEvent.contentOffset.x/width))))
      }}>
      {width>0 && pages.map((page,i)=><View key={i} style={{width}} accessibilityElementsHidden={index!==i}
        importantForAccessibility={index===i?'auto':'no-hide-descendants'}>{page}</View>)}
    </ScrollView>
  },
  native:true,
  Proof:({value,label,format})=><ProofImage source={{uri:'data:image/jpeg;base64,'+value}} accessibilityLabel={label||'Justificatif étudiant'} resizeMode={format==='avatar'?'cover':'contain'} style={format==='driver'?{width:58,height:58,borderRadius:29,alignSelf:'center'}:format==='avatar'?{width:108,height:108,borderRadius:54,alignSelf:'center'}:{width:'100%',height:300}}/>,
  pickProof:async(camera=false)=>{
    if(camera && !(await DocumentPhoto.requestCameraPermissionsAsync()).granted)
      throw Error('Caméra refusée. Importez une image ou entrez le code.')
    const launch=camera?DocumentPhoto.launchCameraAsync:DocumentPhoto.launchImageLibraryAsync
    const photo=await launch({mediaTypes:['images'],quality:0.5,base64:true})
    if(photo.canceled)return
    const value=photo.assets[0].base64
    if(!value)throw Error('Photo indisponible')
    return value
  },
  Handle: function SheetHandle({ closed, toggle }) {
    const {ink:green}=usePalette()
    const offset=useContext(SheetMotion)
    const reset=()=>{if(offset)Animated.spring(offset,{toValue:0,overshootClamping:true,useNativeDriver:true}).start()}
    const gesture = PanResponder.create({
      onPanResponderMove: (_, {dy}) => offset?.setValue(closed?Math.max(-80,Math.min(0,dy)):Math.min(130,Math.max(0,dy))),
      onPanResponderTerminate:reset,
      onMoveShouldSetPanResponderCapture: (_, { dx, dy }) =>
        Math.abs(dy) > 8 && Math.abs(dy) > Math.abs(dx),
      onPanResponderRelease: (_, { dy }) => {
        reset()
        if (closed ? dy < -32 : dy > 32) {
          Keyboard.dismiss()
          toggle()
        }
      },
    })
    return (
    <View {...gesture.panHandlers}>
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ expanded: !closed }}
      accessibilityLabel={closed ? 'Afficher le panneau' : 'Réduire le panneau'}
      onPress={() => {
        Keyboard.dismiss()
        toggle()
      }}
      style={{
        minHeight: 48,
        marginVertical: -12,
        alignItems: 'center',
        justifyContent: 'center',
        flexDirection: 'row',
        gap: 8,
      }}
    >
      {closed ? (
        <>
          <ChevronUp color={green} size={18} />
          <Text style={{ color: green, fontWeight: '700' }}>
            Afficher le panneau
          </Text>
        </>
      ) : (
        <ChevronDown color={green} size={22} />
      )}
    </Pressable>
    </View>
    )
  },
  Box: function Container({children,kind}){
    const {dark,card,border:line}=usePalette()
    const offset=useRef<Animated.Value | null>(null)
    if (kind==='panel' && !offset.current) offset.current=new Animated.Value(0)
    const body=(
    <View
      style={[
        { gap: 12 },
        kind === 'offerNav' && {flexDirection:'row',alignItems:'center',justifyContent:'space-between',gap:3},
        kind === 'offerCard' && {borderWidth:1,borderColor:line,padding:14,borderRadius:18,gap:16},
        kind === 'journeyClock' && {backgroundColor:dark?palette.ink:palette.soft,borderRadius:15,padding:13,gap:4},
        kind === 'driverLine' && {flexDirection:'row',gap:14,alignItems:'center'},
        kind === 'driverInfo' && {flex:1,gap:2},
        kind === 'ratingRow' && {flexDirection:'row',gap:1},
        kind === 'row' && { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
        kind === 'timing' && {
          flexDirection: 'row',
          gap: 4,
          padding: 4,
          borderRadius: 16,
          backgroundColor: palette.paper,
        },
        kind === 'journey' && {
          gap: 2,
          backgroundColor: line,
          borderRadius: 16,
          padding: 1,
        },
        kind === 'place' && {
          backgroundColor: palette.paper,
          borderRadius: 15,
          gap: 6,
        },
        kind === 'panel' && {
          backgroundColor: 'white',
          borderRadius: 24,
          padding: 18,
          gap: 16,
        },
        kind === 'card' && {
          borderRadius: 16,
          borderWidth: 1,
          borderColor: line,
          padding: 14,
        },
        kind === 'fare' && {
          backgroundColor: palette.paper,
          borderRadius: 16,
          padding: 16,
        },
        kind === 'steps' && {gap:7,paddingHorizontal:3},
        kind === 'fold' && {gap:8},
        kind === 'revealed' && {gap:12,paddingHorizontal:4},
        kind === 'recents' && { gap: 4 },
        kind === 'progress' && { flexDirection:'row',gap:5 },
        (kind === 'done'||kind==='next') && {height:6,borderRadius:6,flex:1,backgroundColor:kind==='done'?palette.blue:line},
        dark && ['panel','card'].includes(kind||'') && {backgroundColor:card},
        dark && ['fare','timing','place','journey'].includes(kind||'') && {backgroundColor:'#15233D'},
        kind === 'skeleton' && {height:58,backgroundColor:palette.soft,borderRadius:15},
      ]}
    >
      {children}
    </View>
    )
    return kind==='panel' && offset.current ? (
      <SheetMotion.Provider value={offset.current}>
        <Animated.View style={{transform:[{translateY:offset.current}]}}>{body}</Animated.View>
      </SheetMotion.Provider>
    ) : body
  },
  T: function Copy({children,kind}){
    const {ink:green,muted,dark}=usePalette()
    return (
    <Text
      selectable
      accessibilityRole={kind === 'title' ? 'header' : undefined}
      accessibilityLiveRegion={kind === 'notice' ? 'polite' : 'none'}
      style={{
        fontSize:
          kind === 'amount'
            ? 34
            : kind === 'title'
              ? 28
              : kind === 'strong'
                ? 19
                : kind === 'caption'
                  ? 14
                  : 16,
        letterSpacing: kind === 'title' || kind === 'amount' ? -1 : 0,
        fontVariant: ['tabular-nums'],
        fontWeight: kind ? '800' : '400',
        color: kind === 'caption' ? muted : green,
        ...(kind === 'notice'
          ? { padding: 12, backgroundColor: dark?'#15233D':palette.paper, borderRadius: 12 }
          : {}),
      }}
    >
      {children}
    </Text>
    )
  },
  B: function Action({ children, on, disabled, primary, variant = '', note, expanded }) {
    const {ink,muted,dark,card}=usePalette()
    if(variant==='star')return <Pressable accessibilityRole="button" accessibilityLabel={String(children)+' sur 5'}
      disabled={disabled} onPress={on} style={{flex:1,minHeight:48,alignItems:'center',justifyContent:'center'}}>
      <Star size={28} color={ink} fill={primary?ink:'none'}/>
    </Pressable>
    const Icon = glyph(variant || String(children))
    const timing = ['Maintenant','Programmer'].includes(String(variant || children))
    const vehicle = ['voiture', 'taxi', 'moto'].includes(variant)
    const quiet = ['prevOffer','nextOffer','recent', 'add', 'suggestion', 'menu', 'back', 'schedule', 'disclosure'].includes(variant)
    const main = (primary && !Icon) || variant==='locate'
    const color = main || (dark && primary) ? 'white' : primary ? palette.blue : ink
    return (
      <Pressable
        accessibilityRole="button"
        disabled={disabled}
        accessibilityState={{
          disabled,
          expanded,
          selected: variant==='weekDate' || vehicle || timing ? !!primary : undefined,
        }}
        onPress={() => {
          Keyboard.dismiss()
          on()
        }}
        style={({ pressed }) => ({
          minHeight: 54,
          borderCurve: 'continuous',
          flexDirection: 'row',
          alignItems: 'center',
          gap: 8,
          ...(timing ? { flex: 1 } : {}),
          justifyContent: quiet || vehicle ? 'flex-start' : 'center',
          paddingVertical: 12,
          paddingHorizontal: timing || quiet ? 5 : 12,
          borderRadius: quiet ? 5 : 14,
          borderWidth: timing || quiet ? 0 : 1,
          borderBottomWidth: quiet ? 1 : timing ? 0 : 1,
          borderColor: dark ? (primary?lime:palette.muted) : main ? palette.blue : primary ? palette.blue : line,
          opacity: disabled ? 0.5 : pressed ? 0.7 : 1,
          transform: [{ scale: pressed ? 0.98 : 1 }],
          backgroundColor: dark ? (main || primary?palette.blue:card) : main
            ? palette.blue
            : timing
              ? primary
                ? 'white'
                : 'transparent'
              : primary
                ? palette.soft
                : 'white',
        })}
      >
        {vehicle ? <SvgXml xml={illustration(variant)} width={64} height={36}/> : Icon && <Icon size={timing ? 16 : 19} color={color} />}
        <View
          style={{
            flexShrink: 1,
            ...(vehicle || quiet ? { flexGrow: 1 } : {}),
          }}
        >
          <Text
            style={{
              color,
              fontWeight: '700',
              fontSize: timing ? 15 : 17,
            }}
          >
            {children}
          </Text>
          {!!note && (
            <Text style={{ color: main ? 'white' : muted, fontSize: 15, marginTop: 3 }}>
              {note}
            </Text>
          )}
        </View>
        {variant==="menu" && <ChevronRight size={20} color={ink}/>}
        {expanded !== undefined && (expanded?<ChevronUp color={ink} size={22}/>:<ChevronDown color={ink} size={22}/>)}
        {main && <ArrowRight size={18} color={lime} />}
        {vehicle && primary && <CheckCircle2 color={ink} size={21} />}
      </Pressable>
    )
  },
  I: function Input({ label, value, set, focus, type, presentation, translateHint }) {
    const {ink:green,muted,border:line}=usePalette()
    const hint = locationHint(label)
    return (
      <View
        style={{
          flexDirection: 'row',
          alignItems: 'center',
          gap: 12,
          padding: hint ? 12 : 0,
        }}
      >
        {hint &&
          (label === 'Destination' ? (
            <Square size={13} fill={green} color={green} />
          ) : (
            <Circle size={15} color="#244EDB" strokeWidth={4} />
          ))}
        <View style={{ flex: 1 }}>
          <Text style={{ fontWeight: '700', color: muted, fontSize: 15 }}>
            {presentation || label}
          </Text>
          <TextInput
            secureTextEntry={type==='password'}
            accessibilityLabel={presentation || label}
            value={value}
            onFocus={focus}
            onPressIn={focus}
            onChangeText={set}
            placeholder={hint && translateHint ? translateHint(hint) : hint}
            placeholderTextColor={muted}
            style={{
              borderWidth: hint ? 0 : 1,
              borderColor: line,
              borderRadius: 12,
              padding: hint ? 0 : 12,
              fontSize: 16,
              minHeight: hint ? 44 : 52,
              color: green,
            }}
          />
        </View>
      </View>
    )
  },
  Map: function City({ data, event, compact }) {
    const { height } = useWindowDimensions()
    const ref = useRef<WebView<object>>(null)
    const send = () =>
      ref.current?.injectJavaScript(
        'if(typeof draw==="function")draw(' + JSON.stringify(data) + ');true;',
      )
    useEffect(() => {
      send()
    })
    return (
      <View
        style={{
          height: compact ? 0 : data.expanded ? height*0.58 : Math.max(172, Math.min(height * 0.29, 310)),
          borderRadius: 20,
          overflow: 'hidden',
        }}
      >
        <WebView<object>
          ref={ref}
          source={source}
          originWhitelist={['*']}
          onShouldStartLoadWithRequest={({ url }) =>
            url === 'about:blank' ||
            url === source.baseUrl ||
            url.startsWith('data:text/html')
          }
          applicationNameForUserAgent="DiniMeak/1.0"
          onMessage={(e) => {
            const v = JSON.parse(e.nativeEvent.data)
            if (v.ready) send()
            else event(v)
          }}
        />
      </View>
    )
  },
  locate: async () => {
    if (!(await Location.requestForegroundPermissionsAsync()).granted)
      throw Error('Position refusée. Saisissez une adresse ou choisissez un point sur la carte.')
    let timer: ReturnType<typeof setTimeout> | undefined
    const {coords}=await Promise.race([
      Location.getCurrentPositionAsync({accuracy: Location.Accuracy.High}),
      new Promise<never>((_,reject)=>{
        timer=setTimeout(()=>reject(new Error('GPS trop lent. Choisissez un point sur la carte.')),12000)
      })
    ]).finally(()=>clearTimeout(timer))
    if ((coords.accuracy ?? Infinity) > 200)
      throw Error('Position imprécise. Choisissez sur la carte.')
    return { latitude: coords.latitude, longitude: coords.longitude }
  },
  open: (url) => { void Linking.openURL(url).catch(()=>Alert.alert('Application indisponible')) },
  pushToken: async () => {
    const projectId = process.env.EXPO_PUBLIC_EAS_PROJECT_ID
    if (!projectId) throw Error('Identifiant de projet Expo manquant')
    const n = await import('expo-notifications')
    if (Platform.OS==='android') await n.setNotificationChannelAsync('default',{name:'Trajets',importance:n.AndroidImportance.HIGH})
    if (!(await n.requestPermissionsAsync()).granted) throw Error('Notifications refusées')
    return (await n.getExpoPushTokenAsync({projectId})).data
  },
  web: (process.env.EXPO_PUBLIC_API_URL || '')
    .replace(/\/api\/?$/, '')
    .replace(':8000', ':5173'),
  share: async (message) => {
    await Share.share({ message })
  },
}
