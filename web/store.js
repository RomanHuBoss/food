import {reactive, computed, ref} from 'vue'

export const db = reactive({recipes:[],products:[],favorites:[],pantry:[],ratings:{},labels:{},profiles:[],plans:{},moderator:false,pendingReviews:0,user:null})
export const ui = reactive({page:'home',id:null,modal:'',notice:'',error:'',ready:false,sections:'recipes',packageId:null})
export const filters = reactive({category:'Все',kind:'Все виды',search:'',items:[],mode:'all',quick:false,ready:false,microwave:false,sort:'default'})
export const products = computed(()=>Object.fromEntries(db.products.map(p=>[p.id,p])))
export const recipes = computed(()=>Object.fromEntries(db.recipes.map(r=>[r.id,r])))
export const pageSize=ref(12)
export const photo=id=>'/dishes/'+id+'.webp'
export const round=n=>Math.round(n*10)/10
export const units=(n,forms=['рецепт','рецепта','рецептов'])=>forms[(n%100>=11 && n%100<=14)?2:n%10===1?0:[2,3,4].includes(n%10)?1:2]
export const norm=s=>s.toLowerCase().replaceAll('ё','е').replace(/пат[ие]с+ьер/g,'патисьер').replace(/dr\.?\s*k[oö]rner|доктор корнер/g,'drkorner').trim()
export const categoryName=p=>['bf','bm'].includes(p.id)?'Говядина':['leg','ch','ct'].includes(p.id)?'курица мясо птица':p.id==='tu'?'индейка мясо птица':p.id==='ra'?'кролик мясо':p.category
const aliases={jam:'варенье малиновое малиновым вареньем варенья из малины',tvorog:'творог обычный творог 5% с творогом творожный крем',yeast:'дрожжи парфэ декор сухие быстродействующие хлебопекарные дрожжи парфе декор на дрожжах дрожжевые дрожжевое',cheese:'крем чиз крем-чиз сливочный сыр',qe:'яйца перепелиные перепелиных яиц яйцо перепелиное с перепелиными яйцами',fl:'гарнец универсальная мука garnec мука гарнец'}
export const matches=(p,q)=>norm(p.name+' '+(aliases[p.id]||'')+' '+categoryName(p)+' '+(p.id==='zu'?'кабачок':p.id==='crumb'?'печенье хлебцы корнер':p.id.startsWith('ras')?'малиной малину '+(p.id==='rasf'?'замороженная малина':''):p.id==='bbf'?'замороженная голубика':'')).includes(norm(q))
export function go(path='home'){
  const dest='#/'+path
  if(location.hash===dest) route()
  else location.hash=dest
}
let prev=0
export function route(){
  const parts=location.hash.replace(/^#\/?/,'').split('/')
  const microwave=parts[0]==='recipe'&&parts.at(-1)==='mw'
  if(microwave)parts.pop()
  const [page,id,berry,secondBerry]=parts
  const single=['ras','rasf','rash','jam'].includes(berry)
  const blue=single?undefined:berry,rasp=single?berry:secondBerry
  const next=['home','recipe','favorites','planner','products','info','moderation'].includes(page)?page:'home'
  const back=ui.page==='recipe' && next===ui.origin && location.hash===ui.originHash
  const collection=['baking','quail','garnec','omelets','apples','pots'].includes(page)&&!back
  if(collection){
    clear()
    if(page==='baking')filters.category='Выпечка'
    else if(page==='apples')filters.microwave=true
    else if(page==='pots'){filters.category='Горячее';filters.kind='В горшочках'}
    else if(page==='omelets'){filters.category='Завтраки';filters.kind='Омлеты'}
    else filters.items=[page==='quail'?'qe':'fl']
  }
  if(next==='recipe' && ui.page!=='recipe' && ui.routed){prev=window.scrollY;ui.origin=ui.page;ui.originHash=ui.currentHash}
  ui.routed=true
  Object.assign(ui,{page:next,id:Number(id),blue,rasp,microwave,currentHash:location.hash,modal:''})
  const title=recipes.value[id]?.name||({home:'Рецепты',products:'Продукты',planner:'Меню на день',favorites:'Избранное',info:'О продуктах',moderation:'Модерация отзывов'})[next]
  document.title=(title||'Рецепты')+' · Семейный стол'
  requestAnimationFrame(()=>collection?document.getElementById('list')?.scrollIntoView():window.scrollTo(0,back?prev:0))
}
export function clear(){
  Object.assign(filters,{category:'Все',kind:'Все виды',search:'',items:[],mode:'all',quick:false,ready:false,microwave:false,sort:'default'})
}
export function resetHome(){
  clear()
  go()
}
let timer
export function toast(text){
  ui.notice=text
  clearTimeout(timer)
  timer=setTimeout(()=>ui.notice='',3200)
}
export async function api(endpoint,data,method){
  const form=data instanceof FormData
  const headers={'X-CSRFToken':document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1]||''}
  if(!form && data) headers['Content-Type']='application/json'
  const res=await fetch('/api/'+endpoint,{method:method||(data?'POST':'GET'),headers,body:form?data:JSON.stringify(data)})
  const result=await res.json().catch(()=>({}))
  if(!res.ok) throw Error(result.error||'Сервис временно недоступен. Повторите попытку.')
  return result
}
export async function load(){
  const data=await api('catalog')
  Object.assign(db,data)
  ui.ready=true
  ui.error=''
}
export async function start(){
  try{await load();route()}catch(err){ui.error=err.message}
}
let pending
export function auth(callback){
  if(db.user) return callback()
  pending=callback
  ui.modal='login'
}
export function enter(){const cb=pending;pending=null;ui.modal='';if(cb)cb()}
export function close(){ui.modal='';pending=null}
export function fav(id,kind='favorite'){
  auth(async()=>{
    const list=kind==='pantry'?db.pantry:db.favorites
    const save=!list.includes(id)
    try{
      await api('action',{type:kind,id,save})
      if(save&&!list.includes(id))list.push(id)
      if(!save&&list.includes(id))list.splice(list.indexOf(id),1)
      toast(save?'Добавлено в избранное':'Удалено из избранного')
    }catch(err){toast(err.message)}
  })
}
export function openPackage(id){
  auth(()=>{ui.packageId=id;ui.modal='package'})
}
export async function rate(id,stars){
  auth(async()=>{
    try{
      const data=await api('action',{type:'rate',id,stars})
      Object.assign(recipes.value[id],data)
      db.ratings[id]=stars
      toast('Оценка сохранена')
    }catch(err){toast(err.message)}
  })
}
export const eggWeight=9
export function safeTemp(r){
  const has=(...keys)=>keys.some(k=>k in r.ingredients)
  if(has('qe')){
    if([158,159,160].includes(r.id))return 'Для яиц вкрутую опустите их ложкой в кипящую воду примерно на 4–5 минут. Охладите в холодной воде и очистите. Белок и желток должны полностью затвердеть.'
    if([153,154,155].includes(r.id))return 'Доведите омлет минимум до 71 °C в самой толстой части. В центре не должно оставаться жидкой яичной смеси.'
    return ''
  }
  if(has('ch','ct','leg','tu'))return 'Птица должна прогреться внутри до 74 °C. Проверяйте самую толстую часть, подальше от кости.'
  if(has('sa','co'))return 'Сначала удалите все кости. '+(r.id===59?'В центре котлет нужно 71 °C.':'Доведите рыбу до 63 °C в центре и сразу снимите с огня.')
  if(has('ra','bm','ve')||r.id===53)return r.id===49?'В центре запеканки нужно 74 °C.':'Прогрейте мясо в центре как минимум до 71 °C.'
  if(has('bf','lm'))return 'Для цельного куска проверьте 63 °C в центре и дайте ему отдохнуть не меньше 3 минут.'
  return ''
}
