<script setup>
import {computed,ref} from 'vue'
import {RefreshCw,CalendarDays,Bookmark,UsersRound,Clock3,ArrowRight,ChevronDown,Check} from '@lucide/vue'
import {db,recipes,api,toast,auth,round,photo,products,eggWeight} from './store'
const state=ref(Number(sessionStorage.getItem('meal-tab')||0))
const profile=computed(()=>db.profiles[state.value])
const current=computed(()=>db.plans[state.value])
const busy=ref(false),err=ref(''),quick=ref(current.value?.quick??true)
const salad=ref(current.value?.salad??false)
const slots=['Завтрак','Обед','Полдник','Ужин']
const totals=computed(()=>slots.map(slot=>current.value.items.filter(p=>p.meal===slot).reduce((a,p)=>a+p.kcal,0)))
const macros=computed(()=>[1,2,3].map(i=>round(current.value.items.reduce((n,p)=>n+recipes.value[p.id].values[i]*p.size/4,0))))
const whole=computed(()=>db.profiles.every((_,i)=>db.plans[i]&&db.plans[i].items.map(t=>t.id).join()===current.value?.items.map(t=>t.id).join()))
function select(i){
  state.value=i;sessionStorage.setItem('meal-tab',String(i));err.value=''
  if(current.value){quick.value=current.value.quick;salad.value=current.value.salad}
}
const ingredients=computed(()=>{
  const all={}
  const menus=whole.value?Object.values(db.plans):[current.value]
  for(const plan of menus)for(const choice of plan.items)for(const [id,g] of Object.entries(recipes.value[choice.id].ingredients)){
    all[id]=(all[id]||0)+choice.size*g/4
  }
  return all
})
function options(p){
  const cat=recipes.value[p.id].category
  const allowed=p.meal==='Обед'&&['Горячее','Гарниры'].includes(cat)?['Горячее','Гарниры']:['Завтраки','Каши'].includes(cat)?['Завтраки','Каши']:['Закуски','Десерты','Выпечка'].includes(cat)?['Закуски','Десерты','Выпечка']:[cat]
  return db.recipes.filter(r=>!r.missing.length&&allowed.includes(r.category)&&(!current.value.quick||r.minutes<=30)&&
    (r.id===p.id||!current.value.items.some(a=>a.id===r.id)))
}
function codes(){return current.value.items.map(p=>p.id)}
function request(i,fixed,save,params){
  const {low,high}=db.profiles[i]
  return api('menu',{profile:i,low,high,salad:params.salad,quick:params.quick,save,fixed})
}
function save(){
  // Retain a guest proposal while the login request reloads account data.
  if(db.user)return run('save')
  const snapshot=JSON.parse(JSON.stringify(db.plans))
  const isFamily=whole.value
  const i=state.value
  auth(()=>{
    for(const [j,plan] of Object.entries(snapshot)){
      if(isFamily||Number(j)===i){
        db.plans[j]=plan
        Object.assign(db.profiles[j],{low:plan.low,high:plan.high})
      }
    }
    run('save')
  })
}
async function run(mode,index,event){
  if(busy.value)return
  busy.value=true;err.value=''
  try{
    const i=state.value
    if(mode==='family'){
      const ids=codes()
      const sets=await Promise.all(db.profiles.map((_,j)=>request(j,ids,false,current.value)))
      sets.forEach((v,j)=>db.plans[j]=v)
      toast('Порции рассчитаны для всей семьи')
    }else{
      let ids=mode==='new'?undefined:codes()
      if(mode==='swap')ids[index]=Number(event.target.value)
      const save=mode==='save'
      const params=mode==='new'?{quick:quick.value,salad:salad.value}:current.value
      if(save&&whole.value){
        const sets=await Promise.all(db.profiles.map((_,j)=>request(j,ids,true,params)))
        sets.forEach((v,j)=>db.plans[j]=v)
        toast('Сохранены все четыре меню')
      }else{
        db.plans[i]=await request(i,ids,save,params)
        if(save)toast('Меню сохранено')
      }
    }
  }catch(e){err.value=e.message;if(event)event.target.value=current.value.items[index].id}
  finally{busy.value=false}
}
</script>
<template>
<h1 class="pageTitle">Меню на день</h1>
<p class="lead">Выберите члена семьи и укажите свой диапазон калорий. Блюда с непроверенными упаковками не участвуют в подборе.</p>
<div class="seg profiles"><button v-for="(person,i) in db.profiles" :disabled="busy" @click="select(i)" :class="{chosen:state===i}">{{person.name}}</button></div>
<div class="planGrid">
  <form class="planBox stack" @submit.prevent="run('new')">
    <h3>Калории за день</h3>
    <div class="row"><label>От, ккал<input type="number" min="1" max="9999" step="1" v-model.number="profile.low" required></label><label>До, ккал<input type="number" min="1" max="9999" step="1" v-model.number="profile.high" required></label></div>
    <label class="check"><input type="checkbox" v-model="quick">Блюда до 30 минут</label>
    <small v-if="!quick">Плюшки на дрожжах можно выбрать вручную, заменив блюдо на полдник.</small>
    <label class="check"><input type="checkbox" v-model="salad">Добавить {{state<2?'¼ порции салата':'небольшой салат'}}</label>
    <button class="solid" :disabled="busy"><RefreshCw v-if="current"/>{{current?'Собрать заново':'Составить меню'}}<ArrowRight v-if="!current"/></button>
    <button v-if="current" type="button" class="outline" :disabled="busy" @click="run('family')"><UsersRound/> Рассчитать на четверых</button>
    <small v-if="current">Для всей семьи можно оставить те же блюда и пересчитать порции по каждому профилю. Это изменит текущие черновики.</small>
    <p v-if="err" class="err" role="alert">{{err}}</p>
    <small>Это заданные вами ориентиры. Детские потребности в энергии стоит обсудить с педиатром.</small>
  </form>
  <div v-if="!current" class="empty planEmpty"><CalendarDays/><h2>Четыре приёма пищи</h2><p>Завтрак, обед, полдник и ужин с расчётом порций. Каждое блюдо можно заменить.</p></div>
  <div v-else class="day">
    <div class="dayTop">
      <div class="between"><div><h2>{{current.total}} ккал</h2><small>Цель {{current.low}}–{{current.high}} ккал</small></div>
      <button class="outline" :disabled="busy" @click="save"><Bookmark/>{{whole?'Сохранить все':'Сохранить'}}</button></div>
      <div class="bars"><span v-for="v in totals" :style="{flex:v}"></span></div>
      <div class="legend"><span v-for="(slot,i) in slots"><i/>{{slot}} · {{totals[i]}}</span></div>
      <p>Белки {{macros[0]}} г · Жиры {{macros[1]}} г · Углеводы {{macros[2]}} г</p>
    </div>
    <p v-if="ingredients.qe" class="ingredientNotice">Меню включает перепелиные яйца. При аллергии на куриное яйцо используйте их только при подтверждённой переносимости.</p>
    <p v-if="ingredients.fl" class="ingredientNotice">Универсальная мука Garnec содержит рисовую муку и тапиоковый крахмал. Семейное исключение касается готовой смеси.</p>
    <details class="shopping"><summary>Ингредиенты {{whole?'для всей семьи':'на день'}} <ChevronDown/></summary>
      <ul class="ingredients"><li v-for="(g,id) in ingredients"><span>{{products[id].name}}<small v-if="id==='qe'" class="eggEquivalent">Для покупки ≈ {{Math.ceil(g/eggWeight-1e-8)}} шт. Вес без скорлупы.</small></span><i></i><strong>{{round(g)}} {{id==='w'?'мл':'г'}}</strong></li></ul></details>
    <template v-for="slot in slots">
      <h3>{{slot}}</h3>
      <div class="mealRow" v-for="p in current.items.filter(v=>v.meal===slot)" :key="p.id">
        <a :href="'#/recipe/'+p.id"><img :src="photo(p.id)" alt=""></a>
        <div><a :href="'#/recipe/'+p.id"><h4>{{recipes[p.id].name}}</h4></a>
        <small>{{p.size.toFixed(2).replace('.',',')}} порц. · {{recipes[p.id].minutes}} мин · {{p.kcal}} ккал</small></div>
        <label class="swap" title="Заменить блюдо"><RefreshCw/><select :disabled="busy" :value="p.id" :aria-label="'Заменить '+recipes[p.id].name" @change="e=>run('swap',current.items.indexOf(p),e)">
          <option v-for="r in options(p)" :value="r.id">{{r.name}}</option>
        </select></label>
      </div>
    </template>
    <small>Одна порция — четверть базового рецепта. Калории и масса ингредиентов округлены.</small>
  </div>
</div>
</template>
