import {useEffect,useState} from 'react'
import type {Language} from './locale'

export const palette = {
  ink:'#141D32', blue:'#244EDB', paper:'#F5F7FC', soft:'#EAF0FF',
  border:'#DBE1EE', muted:'#556179', white:'#FFFFFF'
}
export const brandMark = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="100" height="100" rx="26" fill="#244EDB"/><path d="M26 72V25h23a25 25 0 1 1 0 50h-4V49" stroke="#FFFFFF" stroke-width="10" fill="none" stroke-linecap="round"/><circle cx="45" cy="47" r="8" fill="#BFD4FF"/></svg>`
export const languages:Record<Language,string> = {fr:'Français',ar:'العربية',darija:'الدارجة'}
export const choices=Object.keys(languages) as Language[]
export function preference(value:string|null):Language {
  return choices.find(code=>code===value) ?? 'fr'
}

// Probe health only. Never retry a booking or rotate a token from a timer.
export function useConnection(base:string) {
  const [lost,setLost]=useState(false)
  useEffect(()=>{
    if (!base) return
    let alive=true
    let timer:ReturnType<typeof setTimeout>
    let request:AbortController
    async function check(){
      request=new AbortController()
      const timeout=setTimeout(()=>request.abort(),4500)
      let ok=false
      try {
        const res=await fetch(base.replace(/\/$/,'')+'/health',{signal:request.signal})
        ok=res.ok && (await res.json()).database==='ok'
      } catch { /* The next probe detects recovery. */ }
      finally {clearTimeout(timeout)}
      if(alive){
        setLost(!ok)
        timer=setTimeout(check,ok?12000:3000)
      }
    }
    void check()
    return ()=>{alive=false;clearTimeout(timer);request.abort()}
  },[base])
  return lost
}
export const interruption='Connexion interrompue. Vérifiez vos trajets avant de renvoyer une demande.'
