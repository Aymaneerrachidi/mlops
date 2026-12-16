import {moroccoZone} from './moroccoTime'
import {useEffect, useState} from 'react'
import type {Kit} from './Mobility'
import {apiErrorMessage, type User} from './index'

type Actions = {
  kit: Kit
  call: <T>(path:string, data?:unknown)=>Promise<T>
  run: (fn:()=>Promise<unknown>, notice?:string)=>Promise<void>
}
type Identity = {name:string; avatar?:string; roles:string[]; simulated:boolean; campus?:string; until?:string}
type Ticket = {code:string; image:string; expires:string}
const names:Record<string,string> = {passenger:'Passager',driver:'Conducteur',admin:'Administration'}

export function ShowQR({kit,call,run,purpose,ride}:Actions & {purpose:'student'|'profile'|'pickup';ride?:string}) {
  const {T,B,Proof,Box}=kit
  const [ticket,setTicket]=useState<Ticket>()
  const [expired,setExpired]=useState(false)
  useEffect(()=>{
    if (!ticket) return
    const timer=setTimeout(()=>{setTicket(undefined);setExpired(true)},Math.max(0,Date.parse(ticket.expires)-Date.now()))
    return ()=>clearTimeout(timer)
  },[ticket])
  const label = {profile:'Mon QR de profil',student:'Présenter mon pass étudiant',pickup:'Afficher le QR pour démarrer'}[purpose]
  return <>
    {expired && <T>Code expiré. Créez-en un nouveau.</T>}
    {ticket && <Box kind="fare">
      <T kind="strong">{purpose==='pickup'?'Le scan démarrera la course.':purpose==='student'?'Contrôle du pass étudiant':'Partage du nom, de la photo et des rôles'}</T>
      <Proof value={ticket.image} label={label} format="qr"/>
      <T kind="strong">{ticket.code.match(/.{4}/g)?.join(' ')}</T>
      <T>Usage unique · 3 minutes maximum. Présentez ce code uniquement à la personne concernée.</T>
      <B on={()=>run(async()=>{await call('/cards/revoke',{purpose});setTicket(undefined)})}>Fermer et désactiver</B>
    </Box>}
    {!ticket && <B on={()=>run(async()=>{
      setTicket(await call<Ticket>('/cards/issue',{purpose,ride}));setExpired(false)
    })}>{label}</B>}
  </>
}

export function Reader({kit,call,run,ride}:Actions & {ride?:string}) {
  const {T,B,Box,I,Proof}=kit
  const [open,toggle]=useState(false)
  const [code,setCode]=useState('')
  const [result,show]=useState<Identity>()
  const [error,setError]=useState('')
  const scan=(method:'camera'|'file'|'code')=>run(async()=>{
    show(undefined);setError('')
    try {
      const photo=method!=='code'?await kit.pickProof(method==='camera'):undefined
      if (method!=='code' && !photo) return
      if (photo && photo.length>2800000) throw Error('Image trop grande. Utilisez le code écrit.')
      const value=await call<Identity>('/cards/verify',{ride,...(photo?{photo}:{code})})
      if(!ride)show(value)
      setCode('')
    } catch(e){setError(apiErrorMessage(e))}
  })
  return <>
    <B expanded={open} on={()=>{toggle(!open);show(undefined);setCode('');setError('')}}>{open?'Fermer le lecteur':ride?'Démarrer avec le QR du passager':'Vérifier un QR'}</B>
    {open && <Box kind="fare">
      {!result && <>
      <T>{ride?'La vérification du QR de départ démarre la course.':'Demandez le QR de profil ou le pass étudiant. La photo du QR est lue sans être conservée.'}</T>
      {kit.native && <B primary on={()=>scan('camera')}>Photographier le QR</B>}
      <B on={()=>scan('file')}>{kit.native?'Importer une image':'Choisir une photo du QR'}</B>
      <I label="Ou saisir les 16 caractères" value={code} set={setCode}/>
      <B primary disabled={code.replace(/\s/g,'').length!==16} on={()=>scan('code')}>Vérifier le code</B>
      {!!error && <T kind="notice">{error}</T>}
      </>}
      {result && <>
        <T kind="strong">{result.campus?'Pass valide':'Profil vérifié'} · {result.name}{result.simulated?' · démo':''}</T>
        {result.avatar && <Proof value={result.avatar} label="Photo du profil" format="avatar"/>}
        <T>{result.roles.map(r=>names[r]).join(' · ')}</T>
        {result.until && <T>{result.campus} · jusqu’au {new Date(result.until).toLocaleDateString('fr-FR',{timeZone:moroccoZone(result.until)})}</T>}
        <T>Contrôle effectué. Ce code ne peut plus être utilisé.</T>
        <B on={()=>show(undefined)}>Vérifier un autre code</B>
      </>}
    </Box>}
  </>
}

export function ProfileCard({user,...actions}:Actions & {user:User}) {
  const {kit,call,run}=actions
  const {Box,T,B,Proof}=kit
  const [profile,set]=useState<Identity>()
  const [error,fail]=useState('')
  const [confirm,ask]=useState(false)
  useEffect(()=>{
    let active=true
    call<Identity>('/cards/me').then(p=>{if(active)set(p)}).catch(e=>{if(active)fail(apiErrorMessage(e))})
    return ()=>{active=false}
  },[user.id])
  const change=(remove=false)=>run(async()=>{
    const photo=remove?null:await kit.pickProof()
    if(photo===undefined)return
    if(photo && photo.length>2800000)throw Error('Photo trop grande · maximum 2 Mo')
    set(await call<Identity>('/cards/photo',{photo}));ask(false)
  },'')
  return <Box kind="card">
    <T kind="strong">Photo et codes QR</T>
    <T>{user.roles.map(r=>names[r]).join(' · ')}</T>
    {error?<B on={()=>run(async()=>{set(await call<Identity>('/cards/me'));fail('')})}>{error+' · Réessayer'}</B>
      : !profile?<T>Chargement du profil…</T>:<>
        {profile.avatar && <Proof value={profile.avatar} label="Ma photo" format="avatar"/>}
        {!profile.avatar && <T>Photo facultative, visible pendant vos courses et avec votre QR.</T>}
        <B on={()=>change()}>{profile.avatar?'Changer ma photo':'Ajouter ma photo'}</B>
        {profile.avatar && !confirm && <B on={()=>ask(true)}>Retirer la photo</B>}
        {confirm && <><B on={()=>change(true)}>Confirmer la suppression</B><B on={()=>ask(false)}>Conserver ma photo</B></>}
        <ShowQR {...actions} key={profile.avatar?.slice(-30)} purpose="profile"/>
        <Reader {...actions}/>
      </>}
  </Box>
}

export function RideProfile({kit,call,run,ride,passenger}:Actions & {ride:string;passenger:boolean}) {
  const {T,B,Proof,Box}=kit
  const [person,show]=useState<Pick<Identity,'name'|'avatar'|'simulated'>>()
  if(!person)return <B on={()=>run(async()=>show(await call('/cards/ride/'+ride)))}>
    {passenger?'Voir le profil du conducteur':'Voir le profil du passager'}
  </B>
  return <Box kind="fare">
    {person.avatar && <Proof value={person.avatar} label="Photo de profil" format="avatar"/>}
    <T kind="strong">{person.name}{person.simulated?' · simulation':''}</T>
    {!person.avatar && <T>Photo non renseignée</T>}
    <B on={()=>show(undefined)}>Masquer le profil</B>
  </Box>
}
