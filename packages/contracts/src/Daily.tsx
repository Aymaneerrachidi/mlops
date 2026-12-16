import { useState } from 'react'
import type { Position, Vehicle, User } from './index'
import type { Kit } from './Mobility'

export type Daily = {
  solidarity?: {journeys:number;students:number;received:number;badge:string|null;remaining:number}
  student_pass?: {id:string;status:string;campus:Position;until?:string}
  study_since?:string
  phone?: string
  trusted?: string
  following?: {name: string; position: (Position & {at:string}) | null; simulated:boolean}[]
  blocked?: string[]
  journeys?: {name:string;points:Position[]}[]
  community?: string
  approved_vehicle?: string
  review?: {id:string}
  push?:boolean
  push_enabled?:boolean
}
export type Review = {id:string; user:string; name:string; email:string; plate?:string; community?:string}
type Summary = {count:number;gross:number;paid:number;fuel:number|null;after_fuel:number|null;maintenance?:number|null;paid_after_costs?:number|null}
export type Earnings = {day:Summary;week:Summary}
export type Heat = {latitude:number;longitude:number;requests:number}

export function DailySettings({kit, user, cars, daily, reviews, submit, closed}:{
  kit:Kit; user:User; cars:Vehicle[]; daily:Daily; reviews?:Review[]
  submit:(path:string,data:unknown,done?:()=>void)=>void; closed:()=>void
}) {
  const {Box,T,B,I} = kit
  const [phone,setPhone] = useState(daily.phone || '')
  const [trusted,setTrusted] = useState(daily.trusted || '')
  const [community,setCommunity] = useState('')
  const [vehicle,setVehicle] = useState('')
  const [password,setPassword] = useState('')
  const [confirm,setConfirm] = useState('')
  const [panel,setPanel] = useState('')
  const toggle = (title:string) => <B variant="edit" primary={panel===title} on={()=>setPanel(panel===title?'':title)}>{title}</B>
  if (reviews) return <Box kind="card">
    <T kind="strong">Dossiers à vérifier · {reviews.length}</T>
    <T>Contrôlez en personne l’identité, la carte universitaire ou professionnelle et, si nécessaire, le permis et les papiers du véhicule.</T>
    {reviews.map(r=><Box key={r.id}>
      <T>{r.name} · {r.email} · {r.community} {r.plate}</T>
      <Box kind="row">{[true,false].map(approve=><B key={String(approve)} on={()=>submit('/decision',{user:r.user,request:r.id,approve})}>{approve?'Justificatifs vérifiés':'Refuser'}</B>)}</Box>
    </Box>)}
  </Box>
  return <Box kind="card">
    <T kind="strong">Sécurité et préférences</T>
    {toggle('Mes contacts et mon suivi')}
    {panel==='Mes contacts et mon suivi' && <>
      <T>Mon identifiant à transmettre en privé · {user.id}</T>
      <I label="Téléphone d’urgence avec indicatif" value={phone} set={setPhone}/>
      <I label="Identifiant du proche de confiance" value={trusted} set={setTrusted}/>
      <T>Pour les prochaines courses acceptées, ce compte verra automatiquement la position partagée du conducteur dans son profil. Videz le champ pour retirer cet accès. Aucun appel automatique.</T>
      <B on={()=>submit('/contacts',{phone:phone.trim(), trusted:trusted.trim()||null})}>Enregistrer mes contacts</B>
      {daily.blocked?.map(target=><B key={target} on={()=>submit('/block',{target,enabled:false})}>Débloquer · {target.slice(0,8)}</B>)}
    </>}
    {daily.following?.map((f,i)=><Box key={i}>
      <T kind="strong">{f.name} · suivi {f.simulated?'simulé':''}</T>
      {f.position?<kit.Map data={{points:[],car:f.position,line:[],pick:false}} event={()=>{}}/>:<T>Aucune position récente</T>}
    </Box>)}
    {toggle('Communauté et vérification')}
    {panel==='Communauté et vérification' && <>
      <T>{daily.community?'Groupe validé · '+daily.community:'Aucune communauté validée'}</T>
      {daily.review && <T>Demande en attente de contrôle en personne</T>}
      <I label="Université ou entreprise" value={community} set={setCommunity}/>
      {cars.map(c=><B key={c.id} primary={vehicle===c.id} on={()=>setVehicle(vehicle===c.id?'':c.id)}>{c.plate}{daily.approved_vehicle===c.id?' · vérifié':''}</B>)}
      <T>Présentez les originaux à l’administrateur. Aucune copie ne doit être envoyée dans la messagerie.</T>
      <B disabled={!community.trim()&&!vehicle} on={()=>submit('/review',{community,vehicle:vehicle||null})}>Demander la vérification</B>
    </>}
    {toggle('Étude des temps de trajet')}
    {panel==='Étude des temps de trajet' && <>
      <T>Participation facultative. Si les deux personnes acceptent, les prochaines courses clôturées de la zone pilote pourront servir à une évaluation locale. Durée entre les boutons départ et fin, heure, jour, distance et durée calculées. Retrait possible pour les futures analyses.</T>
      <B on={()=>submit('/study',{enabled:!daily.study_since})}>{daily.study_since?'Retirer ma participation':'Accepter de participer'}</B>
    </>}
    {kit.pushToken && (daily.push_enabled || daily.push) && <B on={()=>submit('/push',{token:daily.push?'':null})}>{daily.push?'Désactiver les notifications push':'Activer les notifications push'}</B>}
    {!user.roles.includes('admin') && toggle('Fermer mon compte')}
    {panel==='Fermer mon compte' && <>
      <T>Action irréversible. Le profil, les favoris, les sessions, vos messages envoyés et tickets seront effacés. L’historique des trajets, les lieux, les avis, les journaux et les sauvegardes peuvent subsister.</T>
      <I label="Mot de passe actuel" type="password" value={password} set={setPassword}/>
      <I label="Tapez SUPPRIMER" value={confirm} set={setConfirm}/>
      <B disabled={confirm!=='SUPPRIMER'||!password} on={()=>submit('/close',{password,confirm},closed)}>Confirmer la fermeture</B>
    </>}
  </Box>
}

export function EarningsPanel({kit,data}:{kit:Kit;data:Earnings}){
  const {Box,T,B}=kit
  const [week,setWeek]=useState(false)
  const v=week?data.week:data.day
  return <Box kind="card">
    <Box kind="row"><B primary={!week} on={()=>setWeek(false)}>Aujourd’hui</B><B primary={week} on={()=>setWeek(true)}>Depuis lundi</B></Box>
    <T kind="strong">{v.gross.toFixed(2)} MAD · {v.count} courses terminées</T>
    <T>Déclaré payé · {v.paid.toFixed(2)} MAD</T>
    {v.paid_after_costs == null || v.fuel == null || v.maintenance == null
      ? <T>Solde indisponible. Des frais manquent sur un ancien devis.</T>
      : <>
          <T>Carburant estimé · {v.fuel.toFixed(2)} MAD</T>
          <T>Entretien estimé · {v.maintenance.toFixed(2)} MAD</T>
          <T kind="strong">Reste sur les paiements déclarés · {v.paid_after_costs.toFixed(2)} MAD</T>
        </>}
    <T>Frais estimés sur toutes les courses terminées, même impayées. Hors assurance, amortissement, autres charges et covoiturage.</T>
  </Box>
}
