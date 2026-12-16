// Shared original side profiles, in a 96 × 52 viewBox.
export function illustration(kind:string){
  const tyres='<g fill="#142f30" stroke="#ecf3ec" stroke-width="1.5"><circle cx="22" cy="38" r="10"/><circle cx="75" cy="38" r="10"/></g><g fill="#c7d6cd"><circle cx="22" cy="38" r="4"/><circle cx="75" cy="38" r="4"/></g>'
  const cab=kind==='taxi'
  const body=kind==='moto' ? tyres+'<path d="M8 19h21l9 7 9-9h14l4 12-17 12H31L17 25Z" fill="#138673"/><path d="M74 38 61 10H51M20 38l18-9 10 8M63 13l9-4" fill="none" stroke="#163b35" stroke-width="4" stroke-linecap="round"/><path d="M41 23q5-13 18-6l2 8Z" fill="#f5ae45"/>' :
   (cab?'<rect x="36" y="3" width="18" height="7" rx="2" fill="#ffb84a"/>':'')+
   '<path d="M4 33 8 19l11-1 14-9q3-2 8-2h15q7 0 21 14l12 3 4 7v7H4Z" fill="'+(cab?'#2773ac':'#178773')+'"/><path d="m24 19 12-8h9v8Zm25 0v-8h7q4 0 14 9Z" fill="#e5f6ee"/><path d="M6 29h85" stroke="'+(cab?'#f8c255':'#94d7c1')+'" stroke-width="3"/><path d="M82 26h7l2 5h-8Z" fill="#fff5bb"/>'+tyres
  return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 52"><ellipse cx="48" cy="47" rx="43" ry="3" fill="#163b35" opacity=".13"/>'+body+'</svg>'
}
