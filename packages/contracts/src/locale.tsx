import {useMemo} from 'react'
import type { Kit } from './Mobility'
export type Language = 'fr'|'ar'|'darija'
const labels:Record<string,[string,string]>={
  'Programmer pour plus tard':['تحديد موعد لاحق','حدد الوقت من بعد'],
  'Partir maintenant':['المغادرة الآن','نمشي دابا'],
  'Photo et codes QR':['الصورة ورموز QR','التصويرة ورموز QR'],
  'Préférences et sécurité':['التفضيلات والأمان','الإعدادات والأمان'],
  'Aide et signalement':['المساعدة والإبلاغ','المساعدة والتبليغ'],
  'Retour au profil':['العودة إلى الملف الشخصي','رجع للملف الشخصي'],
  'Voir plus de trajets':['عرض المزيد من الرحلات','شوف رحلات أخرى'],
  'Voir les prix':['عرض الأسعار','شوف الثمن'],'Choisir un véhicule':['اختر مركبة','اختار وسيلة النقل'],
  'Destinations récentes':['وجهات سابقة','فين مشيتي من قبل'],'Détail du prix':['تفاصيل السعر','تفاصيل الثمن'],
  'Enregistrer ce trajet':['حفظ الرحلة','سجل الرحلة'],'Fermer la recherche':['إغلاق البحث','سد البحث'],
  'Chercher':['بحث','قلب'],'Proposer':['نشر','عرض'],'Pass étudiant':['بطاقة الطالب','بطاقة الطالب'],
  '1 sur 3 · Trajet':['١ من ٣ · المسار','١ من ٣ · الطريق'],'2 sur 3 · Véhicule':['٢ من ٣ · المركبة','٢ من ٣ · النقل'],
  '3 sur 3 · Confirmation':['٣ من ٣ · التأكيد','٣ من ٣ · التأكيد'],
  'Accueil':['الرئيسية','الرئيسية'],'Réserver':['احجز','حجز'],'Conducteur':['السائق','الشفور'],
  'Covoiturage':['تقاسم الرحلة','نتشاركو الطريق'],'Administration':['الإدارة','الإدارة'],
  'Messages':['الرسائل','الميساجات'],'Activité':['الرحلات','الرحلات ديالي'],'Profil':['حسابي','حسابي'],
  'Où va-t-on ?':['ما وجهتك؟','فين غادي؟'],'Maintenant':['الآن','دابا'],'Programmer':['لاحقاً','من بعد'],
  'Départ':['الانطلاق','منين؟'],'Destination':['الوجهة','لفين؟'],'Adresse de départ':['عنوان الانطلاق','منين غادي تخرج؟'],
  'Où souhaitez-vous aller ?':['إلى أين تريد الذهاب؟','فين بغيتي تمشي؟'],
  'Utiliser ma position':['استخدم موقعي','استعمل بلاصتي'],'Choisir sur la carte':['اختر على الخريطة','اختار فالخريطة'],
  'Ajouter une étape':['أضف محطة','زيد محطة'],'Confirmer ce départ':['تأكيد نقطة الانطلاق','أكد بلاصة الانطلاق'],
  'Votre véhicule':['اختر المركبة','اختار الطوموبيل'],'Modifier le trajet':['تعديل الرحلة','بدل الطريق'],
  'Voiture':['سيارة','طوموبيل'],'Taxi':['سيارة أجرة','طاكسي'],'Moto':['دراجة نارية','موطور'],
  'Calculer le devis':['حساب التكلفة','حسب الثمن'],'Votre devis':['التكلفة التقديرية','الثمن التقريبي'],
  'Changer de véhicule':['تغيير المركبة','بدل الطوموبيل'],'Renouveler le devis':['تحديث السعر','عاود حسب الثمن'],
  'Nom du trajet fréquent':['اسم الرحلة المتكررة','سمية الطريق المعتادة'],'Mémoriser ce trajet':['حفظ الرحلة','سجّل هاد الطريق'],
  'Repère de prise en charge · entrée, porte…':['علامة مميزة في نقطة الانطلاق','علامة باش يلقاك الشفور'],
  'Lieux récents':['الأماكن الأخيرة','البلايص الأخيرة'],'Voyager ensemble':['رحلة مشتركة','نمشيوا مجموعين'],
  'Trouver une place':['ابحث عن مقعد','قلب على بلاصة'],'Chercher une place':['ابحث عن مقعد','قلب على بلاصة'],
  'Publier un trajet':['نشر رحلة','نشر رحلة'],'Passagers':['المسافرون','الركاب'],'Aucun trajet trouvé':['لا توجد رحلات','ما كايناش رحلات'],
  'Accepter':['قبول','قبل'],'Refuser':['رفض','رفض'],'Je suis arrivé':['وصلت','وصلت'],'Démarrer':['ابدأ','بدا'],
  'Terminer la course':['إنهاء الرحلة','سالي الرحلة'],'En cours…':['جارٍ التنفيذ…','كنوجدو…'],
  'Mes trajets':['رحلاتي','الرحلات ديالي'],'Mes contacts et mon suivi':['جهات الاتصال والتتبع','الناس ديالي والتتبع'],
  'En ligne':['متصل','متصل'],'Espace conducteur':['فضاء السائق','فضاء الشفور'],'Passer hors ligne':['قطع الاتصال','خرج'],
  'Aucun lieu trouvé':['لم يتم العثور على مكان','ما لقينا حتى بلاصة'],'Recherche…':['جارٍ البحث…','كنقلبو…'],
  'Réserver sans paiement':['حجز دون دفع','حجز بلا خلاص'],'Une fois':['مرة واحدة','مرة وحدة'],
  'Calculer le détour routier':['حساب المسافة الإضافية','حسب شحال غادي نزيدو فالطريق'],
  'Places proposées':['المقاعد المتاحة','البلايص المتاحة'],'Contribution par place en DH':['المساهمة لكل مقعد بالدرهم','نصيب كل بلاصة بالدرهم'],
  'Rendez-vous et conditions':['نقطة اللقاء والشروط','فين نتلاقاو والشروط'],'Coût estimé en DH':['التكلفة المقدرة بالدرهم','الثمن التقريبي بالدرهم'],
  'Voir sur la carte':['اعرض الخريطة','شوف فالخريطة'],'Aucun en ligne actuellement':['لا أحد متصل الآن','ما كاين حد دابا'],
  'Aujourd’hui':['اليوم','اليوم'],'Depuis lundi':['منذ الاثنين','من نهار التنين'],
}
export function translate(language:Language,text:string){
  if(language==='fr')return text
  const [head,...tail]=text.split(' · ')
  const translated=labels[text] || labels[head]
  if(!Array.isArray(translated)) return text
  return translated[language==='ar'?0:1]+(!labels[text]&&tail.length?' · '+tail.join(' · '):'')
}

// Presentation names for seeded fixtures. IDs, permissions and stored records stay intact.
export function displayName(value:string) {
  return value.replace(/Démo passenger/g,'Salma Amrani').replace(/Démo driver/g,'Yassine Bennani')
    .replace(/Démo dual/g,'Imane Alaoui').replace(/Démo admin/g,'Nour Idrissi')
}
function seededLabel(value:string) {
  return displayName(value)
    .replace(/Campus démo Agdal/g,'Campus Agdal')
    .replace(/Démo solidaire/g,'Trajet solidaire')
    .replace(/Démo simulée · rendez-vous devant la gare/g,'Rendez-vous devant la gare')
    .replace(/Démo simulée/g,'Trajet partagé')
    .replace(/(Rabat|Salé) centre \(simulé\)/g,'$1 centre')
    .replace(/Essai simulé/g,'Trajet partagé')
    .replace(/^ · (simulation|démo|simulé)$/,'')
    .replace(/DEMO-RS-001/g,'RS 001')
    .replace(/de démonstration/g,'familial')
    .replace(/Démonstration uniquement/g,'Rendez-vous au départ')
    .replace(/^Démo$/,'Citadine')
}
export function useKit(base:Kit, language:Language, fixture=false){
  return useMemo<Kit>(()=> {
    if(language==='fr' && !fixture) return base
    const t=(s:string)=>translate(language,fixture ? seededLabel(s) : s)
    const label=(child:import('react').ReactNode)=>fixture && typeof child==='string'? seededLabel(child) : child
    return {...base,
      T:({children,...props})=><base.T {...props}>{typeof children==='string'?t(children):fixture && Array.isArray(children)?children.map(label):children}</base.T>,
      B:({children,...props})=><base.B {...props} note={props.note?t(props.note):undefined}
        variant={props.variant || (typeof children==='string'&&['Maintenant','Programmer','Utiliser ma position','Choisir sur la carte'].includes(children)?children:'')}>{typeof children==='string'&&!['favorite','suggestion','recent'].includes(props.variant||'')?t(children):fixture && Array.isArray(children)?children.map(label):children}</base.B>,
      I:props=><base.I {...props} presentation={t(props.label)} translateHint={t}/>
    }
  },[base,language,fixture])
}
