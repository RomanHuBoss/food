<script setup>
import {computed,ref,watch} from 'vue'
import {ArrowRight,ChevronLeft,ChevronRight,Clock3,Flame,UsersRound,Heart,SlidersHorizontal,Search,LayoutGrid,Soup,CookingPot,Salad,CakeSlice,Coffee,Utensils,Carrot,Cherry,X,Star,ScanLine,ArrowDown,BookHeart,Croissant} from '@lucide/vue'
import {db,ui,recipes,products,filters as f,photo,units,fav,clear,go,auth,pageSize,matches,norm} from './store'
import Products from './Products.vue'
import {recipeVariant,recipeLink} from './variants'
const groups=[['Все',LayoutGrid],['Завтраки',Coffee],['Супы',Soup],['Горячее',CookingPot],['Каши',Utensils],['Гарниры',Carrot],['Салаты',Salad],['Закуски',Cherry],['Десерты',CakeSlice],['Выпечка',Croissant]]
const special={'На дрожжах':'yeast','С перепелиными яйцами':'qe','На муке Garnec':'fl','Со сливками':'cream','С Dr.Korner':'crumb'}
const kinds={
  Горячее:['Все виды','В горшочках'],
  Завтраки:['Все виды','Омлеты','С перепелиными яйцами','На муке Garnec'],
  Десерты:['Все виды','Печёные яблоки','Кремы','С Dr.Korner'],
  Выпечка:['Все виды','С перепелиными яйцами','На муке Garnec','На дрожжах','Без добавления дрожжей','Сочники','Тарты','Торты','Печенье','Оладьи','Блины','Пончики','Вафли','Запеканки','Со сливками','Булочки и кексы']
}
function choose(name){
  f.category=name;f.kind='Все виды'
  if(location.hash==='#/omelets'||location.hash==='#/pots'||(location.hash==='#/baking'&&name!=='Выпечка')){
    history.replaceState(null,'','#/home')
    ui.currentHash=location.hash
  }
}
const slides=[[6,'Тыквенный суп','с кукурузой','/hero.webp'],[1,'Нежный лосось','с брокколи','/salmon.webp'],[3,'Печёные яблоки','с голубикой','/apple.webp']]
const slide=ref(0)
const hero=computed(()=>slides[slide.value])
const dish=computed(()=>recipes.value[hero.value[0]])
const favorites=ui.page==='favorites'
const sorted=computed(()=>{
  const search=norm(f.search)
  const frozen=search.includes('заморож')
  const blue=f.items.includes('bbf')||(frozen&&!search.includes('малин'))?'bbf':'bb'
  const jam=f.items.includes('jam')||search.includes('варень')
  const rasp=f.items.includes('rasf')||(frozen&&search.includes('малин'))?'rasf':
    f.items.includes('ras')||(!jam&&search.includes('малин'))?'ras':''
  const microwave=f.microwave||['свч','микроволновка','яблоки в свч'].includes(search)
  const list=db.recipes.filter(r=>favorites||!microwave||r.microwave)
    .map(r=>favorites?r:recipeVariant(r,blue,jam&&r.berries?.jam?'jam':rasp,microwave)).filter(r=>{
    if(favorites)return db.favorites.includes(r.id)
    if(f.category!=='Все'&&r.category!==f.category||f.quick&&r.minutes>30||f.ready&&r.missing.length)return false
    const keys=Object.keys(r.ingredients)
    if(f.kind==='Печёные яблоки'){
      if(!r.microwave?.whole||!norm(r.name).includes('яблоки'))return false
    }else if(f.kind==='Без добавления дрожжей'){
      if(keys.includes('yeast'))return false
    }else if(f.kind!=='Все виды' && (special[f.kind]?!keys.includes(special[f.kind]):r.kind!==f.kind))return false
    const terms=[r.name,r.category,r.kind||'',r.inMicrowave?'яблоки в свч микроволновка':'',
      r.kind==='В горшочках'?'горшочки горшочек в горшочке в духовке':'',
      r.ingredients.ap&&r.ingredients.tvorog?'яблоки с творогом':'']
    if(search&&!norm(terms.join(' ')).includes(search)&&!keys.some(k=>matches(products.value[k],search)))return false
    return !f.items.length||f.items[f.mode==='all'?'every':'some'](k=>keys.includes(k))
  })
  if(favorites)return list
  const compare={time:(a,b)=>a.minutes-b.minutes,kcal:(a,b)=>a.values[0]-b.values[0],rating:(a,b)=>b.rating-a.rating}
  const byDefault=(a,b)=>microwave?Number(b.microwave.whole)-Number(a.microwave.whole)||a.id-b.id:a.id-b.id
  return list.sort(compare[f.sort]||byDefault)
})
const extra=computed(()=>f.items.length+Number(f.microwave)+Number(f.quick)+Number(f.ready)+Number(f.sort!=='default'))
watch(f,()=>pageSize.value=12)
function change(i){slide.value=(slide.value+i+slides.length)%slides.length}
</script>
<template>
<template v-if="favorites">
  <h1 class="pageTitle">Избранное</h1>
  <div class="seg">
    <button @click="ui.sections='recipes'" :class="{chosen:ui.sections==='recipes'}">Рецепты · {{db.favorites.length}}</button>
    <button @click="ui.sections='products'" :class="{chosen:ui.sections==='products'}">Продукты · {{db.pantry.length}}</button>
  </div>
</template>
<section v-else class="hero" aria-roledescription="Карусель" aria-label="Подборка блюд" @keydown.left="change(-1)" @keydown.right="change(1)">
  <img class="backdrop" :src="hero[3]" alt="" fetchpriority="high" :key="hero[0]">
  <div class="heroCopy" aria-live="polite">
    <div class="eyebrow"><svg viewBox="0 0 46 25" class="twig" fill="currentColor"><path d="M1 22Q29 19 41 5Q24 22 1 23M35 10Q32 0 44 1Q44 8 35 10M30 13Q18 14 29 1Q36 4 30 13M23 17Q12 17 13 6Q24 8 23 17M15 19Q7 22 3 13Q14 12 15 19M25 17Q34 10 41 16Q36 21 25 17M13 21Q22 15 28 24Q18 26 13 21"/></svg>{{slide===0?'Рецепт дня':slide===1?'Семейный ужин':'На десерт'}}</div>
    <h1>{{hero[1]}}<em>{{hero[2]}}</em></h1>
    <div class="meta"><span><Clock3/>{{dish.minutes}} мин</span><span><Flame/>{{Math.round(dish.values[0]/4)}} ккал</span><span><UsersRound/>4 порции</span></div>
    <div class="heroActions"><a class="gold" :href="'#/recipe/'+dish.id">Открыть рецепт <ArrowRight/></a><button class="heroHeart circle" :aria-pressed="db.favorites.includes(dish.id)" aria-label="В избранное" @click="fav(dish.id)"><Heart/></button></div>
  </div>
  <div class="slider"><button class="circle" aria-label="Предыдущий рецепт" @click="change(-1)"><ChevronLeft/></button>
    <button class="dot" v-for="(_,i) in slides" :class="{current:i===slide}" :aria-label="'Рецепт '+(i+1)" @click="slide=i"><i/></button>
    <button class="circle" aria-label="Следующий рецепт" @click="change(1)"><ChevronRight/></button>
  </div>
</section>
<section v-if="!favorites" id="list">
  <div class="tools">
    <div class="titleline"><h2>Каталог рецептов</h2><span class="counter">{{sorted.length}}</span></div>
    <div class="toolButtons">
      <label class="search"><Search/><input placeholder="Найти блюдо или продукт" aria-label="Поиск рецептов" v-model="f.search"><button v-if="f.search" @click="f.search=''" aria-label="Очистить поиск"><X/></button></label>
      <button class="outline" @click="ui.modal='filters'"><SlidersHorizontal/>Фильтры <b v-if="extra">{{extra}}</b></button>
    </div>
  </div>
  <div class="groups">
    <button v-for="[name,icon] in groups" :key="name" class="chip" :class="{chosen:f.category===name}" :aria-pressed="f.category===name" @click="choose(name)"><component :is="icon"/>{{name}}</button>
  </div>
  <div v-if="kinds[f.category]" class="categories" aria-label="Подкатегории">
    <button v-for="name in kinds[f.category]" :key="name" :class="{chosen:f.kind===name}" :aria-pressed="f.kind===name" @click="f.kind=name">{{name}}</button>
  </div>
  <div v-if="extra" class="facets">
    <strong v-if="f.items.length>1">{{f.mode==='all'?'Все из списка':'Любой из списка'}}</strong>
    <button v-for="id in f.items" @click="f.items=f.items.filter(k=>k!==id)">{{products[id].name}} <X/></button>
    <button v-if="f.microwave" @click="f.microwave=false">Яблоки в СВЧ <X/></button>
    <button v-if="f.quick" @click="f.quick=false">До 30 минут <X/></button>
    <button v-if="f.ready" @click="f.ready=false">Доступны для меню <X/></button>
    <button v-if="f.sort!=='default'" @click="f.sort='default'">{{ {time:'Сначала быстрые',rating:'По рейтингу',kcal:'По калориям'}[f.sort] }} <X/></button>
    <button @click="clear">Сбросить всё</button>
  </div>
</section>
<Products v-if="favorites&&ui.sections==='products'" favorites/>
<div v-else-if="sorted.length" class="cards">
  <article class="card" v-for="r in sorted.slice(0,favorites?Infinity:pageSize)" :key="r.id">
    <a :href="recipeLink(r)">
      <div class="pic"><img :src="photo(r.image||r.id)" :alt="r.name" :loading="r.id<5?'eager':'lazy'">
        <span v-if="r.missing.length" class="checkTag"><ScanLine/>Проверить упаковки</span>
      </div>
      <div class="cardText">
        <div class="smallType">{{r.kind||r.category}}<span v-if="r.votes" class="score"><Star/>{{r.rating.toFixed(1)}} · {{r.votes}}</span></div>
        <h3>{{r.name}}</h3>
        <small v-if="r.ingredients.qe" class="withEggs">Перепелиные яйца<template v-if="r.ingredients.yeast"> · на дрожжах</template></small>
        <small v-if="r.inMicrowave" class="withEggs">{{r.microwave.whole?'Яблоки целиком':'Яблоки кусочками'}} · СВЧ</small>
        <small v-if="r.rasp==='jam'" class="withEggs">С малиновым вареньем</small>
        <small v-else-if="r.rasp" class="berryCaution">С малиной · с осторожностью</small>
        <small v-else-if="r.blue==='bbf'">С замороженной голубикой</small>
        <div class="meta"><span><Clock3/>{{r.minutes}} мин</span><span><Flame/>{{Math.round(r.values[0]/4)}} ккал</span></div>
      </div>
    </a>
    <button class="circle save" :aria-label="'В избранное — '+r.name" :aria-pressed="db.favorites.includes(r.id)" @click="fav(r.id)"><Heart/></button>
  </article>
</div>
<div v-else-if="favorites" class="empty"><BookHeart/><h2>Сохраните любимые блюда</h2>
  <p>{{db.user?'Нажмите на сердце рядом с рецептом, и он появится здесь.':'Войдите, чтобы собрать свою книгу рецептов.'}}</p>
  <button class="solid" @click="db.user?go():auth()">{{db.user?'К рецептам':'Войти'}}</button>
</div>
<div v-else class="empty"><Search/><h2>Блюд с таким составом не нашлось</h2><p>Попробуйте выбрать меньше продуктов или переключить «И» на «ИЛИ».</p><button class="solid" @click="clear">Сбросить фильтры</button></div>
<div v-if="!favorites&&pageSize<sorted.length" class="more"><button class="outline" @click="pageSize+=12">Ещё {{Math.min(12,sorted.length-pageSize)}} {{units(Math.min(12,sorted.length-pageSize))}} <ArrowDown/></button><small>Показано {{pageSize}} из {{sorted.length}}</small></div>
</template>
