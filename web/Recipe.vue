<script setup>
import {computed,ref,nextTick} from 'vue'
import Reviews from './Reviews.vue'
import BunFold from './BunFold.vue'
import {Pencil,RotateCcw,Snowflake,Microwave,Heater,CookingPot} from '@lucide/vue'
import {recipeVariant,recipeLink} from './variants'
import {ArrowLeft,Printer,Heart,Star,UsersRound,Clock3,Flame,Minus,Plus,ScanLine,Info,Check,Timer,ChefHat} from '@lucide/vue'
import {db,products,go,fav,photo,round,rate,units,safeTemp,eggWeight,openPackage,load,toast,ui} from './store'
const props=defineProps({dish:Object})
const hasBlue=!!props.dish.ingredients.bb
const canJam=!!props.dish.berries?.jam
const pots=props.dish.kind==='В горшочках'
const crepes=props.dish.kind==='Блины'||props.dish.id===125
const whippedCream=props.dish.ingredients.cream&&!pots&&![171,174].includes(props.dish.id)
const blue=ref(hasBlue&&['bbf','bbh'].includes(ui.blue)?ui.blue:'bb')
const rasp=ref(props.dish.berries&&(['ras','rasf','rash'].includes(ui.rasp)||(canJam&&ui.rasp==='jam'))?ui.rasp:'')
const microwave=ref(!!(props.dish.microwave&&ui.microwave))
const r=computed(()=>recipeVariant(props.dish,blue.value,rasp.value,microwave.value))
const frozenBlue=computed(()=>blue.value!=='bb')
const frozenRasp=computed(()=>['rasf','rash'].includes(rasp.value))
const frozen=computed(()=>frozenBlue.value||frozenRasp.value)
const homeFrozen=computed(()=>blue.value==='bbh'||rasp.value==='rash')
const count=ref(4),hover=ref(0)
const portions=['порция','порции','порций']
const checked=ref([])
const anchor=ref(''),amount=ref(''),split=ref(0)
const number=v=>Number(v.replace(',','.'))
const valid=computed(()=>!anchor.value||(/^\d{0,6}([.,]\d{0,3})?$/.test(amount.value)&&number(amount.value)>0))
const factor=computed(()=>anchor.value&&valid.value?number(amount.value)/r.value.ingredients[anchor.value]:count.value/4)
const standard=computed(()=>factor.value*4)
const potCount=computed(()=>Math.ceil(standard.value))
const potName=computed(()=>units(potCount.value,['горшочек','горшочка','горшочков']))
const servings=computed(()=>split.value||standard.value)
const perPlate=computed(()=>r.value.values.map(v=>v*factor.value/servings.value))
const unitsCount=computed(()=>servings.value%1?'порции':units(servings.value,portions))
const format=n=>n>0&&n<0.005?'< 0,005':n.toLocaleString('ru-RU',{maximumFractionDigits:n<1?3:2})
const weight=n=>n>=10?Math.round(n*10)/10:n
const weights=computed(()=>Object.entries(r.value.ingredients).map(([k,g])=>({...products.value[k],
  name:k==='bb'&&blue.value==='bbh'?'Голубика домашней заморозки':k==='ras'&&rasp.value==='rash'?'Малина домашней заморозки':products.value[k].name,
  grams:format(k===anchor.value?g*factor.value:weight(g*factor.value))})))
const densePrint=computed(()=>weights.value.length>=10||pots||!!r.value.ingredients.yeast||
  (!!(r.value.ingredients.fl||r.value.ingredients.qe)&&!!(microwave.value||frozen.value||rasp.value||split.value)))
function changeBerry(choice,value){
  const keep=factor.value
  if(choice==='blue')blue.value=value
  else rasp.value=value
  if(anchor.value&&!(anchor.value in r.value.ingredients)){
    const topping=rasp.value==='rash'?'ras':rasp.value
    if(anchor.value.startsWith('ras')||anchor.value==='jam'){
      anchor.value=topping||(hasBlue?(blue.value==='bbf'?'bbf':'bb'):'ap')
    }else anchor.value=blue.value==='bbf'?'bbf':'bb'
    amount.value=String(Math.round(keep*r.value.ingredients[anchor.value]*1000)/1000).replace('.',',')
  }
  updateVariant()
}
function chooseMethod(value){
  if(microwave.value===value)return
  microwave.value=value
  updateVariant()
}
function updateVariant(){
  checked.value=[]
  history.replaceState(null,'',recipeLink(r.value))
}
const eggCount=computed(()=>r.value.ingredients.qe*factor.value/eggWeight)
const partialEgg=computed(()=>valid.value&&r.value.ingredients.fl&&Math.abs(eggCount.value-Math.round(eggCount.value))>0.001)
async function editEggs(){
  await editWeight({id:'qe'})
  await nextTick()
  const input=document.getElementById('eggs')
  input.focus()
  input.select()
}
function enterEggs(value){
  amount.value=/^\d{1,5}$/.test(value)?String(Number(value)*eggWeight):''
}
function reset(){
  count.value=4;anchor.value='';split.value=0;amount.value=''
}
async function editWeight(p){
  const current=r.value.ingredients[p.id]*factor.value
  amount.value=String(Math.max(.001,Math.round(current*1000)/1000)).replace('.',',')
  anchor.value=p.id
  await nextTick()
  const input=document.getElementById('grams')
  input.focus()
  input.select()
}
function adjust(delta){
  if(anchor.value)split.value=Math.max(1,Math.min(99,delta>0?Math.floor(servings.value)+1:Math.ceil(servings.value)-1))
  else count.value+=delta
}
const packed=computed(()=>weights.value.filter(p=>p.packaged))
function back(){if(ui.origin)history.back();else go()}
async function printRecipe(){
  if(!valid.value)return
  if(packed.value.length){
    try{await load()}catch(e){toast(e.message);return}
    if(r.value.missing.length){toast('Проверьте актуальные упаковки');return}
  }
  window.print()
}
function toggle(i){checked.value=checked.value.includes(i)?checked.value.filter(v=>v!==i):[...checked.value,i]}
</script>
<template>
<div class="recipePage" :class="{blocked:r.missing.length||!valid, densePrint}">
<div class="crumb"><button @click="back"><ArrowLeft/>{{ui.origin==='planner'?'К меню':ui.origin==='favorites'?'В избранное':'К рецептам'}}</button>
  <div class="row"><button class="outline" aria-label="Сохранить рецепт" :aria-pressed="db.favorites.includes(r.id)" @click="fav(r.id)"><Heart/><span>{{db.favorites.includes(r.id)?'В избранном':'В избранное'}}</span></button>
    <button class="solid" @click="printRecipe" :disabled="!!r.missing.length||!valid" title="Чёрно-белая печать"><Printer/>Печать</button></div>
</div>
<section class="recipeHead">
  <div>
    <div class="eyebrow"><ChefHat/>{{r.kind||r.category}}</div>
    <h1>{{r.name}}</h1>
    <div class="stars" @mouseleave="hover=0">
      <button v-for="i in 5" :key="i" :class="{filled:i<=(hover||db.ratings[r.id]||Math.round(r.rating))}" :aria-label="'Оценить на '+i" @mouseenter="hover=i" @click="rate(r.id,i)"><Star/></button>
      <span>{{r.votes?r.rating.toFixed(1)+' · '+r.votes+' '+units(r.votes,['оценка','оценки','оценок']):'Оцените рецепт'}}</span>
    </div>
  </div>
  <img :src="photo(r.image||r.id)" :alt="r.name" :class="{filledApple:[175,176,177].includes(r.id)}">
</section>
<div class="ribbon">
  <span><UsersRound/>{{valid?format(servings)+' '+unitsCount:'Уточните вес'}}</span><span><Clock3/>{{r.minutes}} мин всего</span>
  <span><Timer/>{{r.active}} мин работы</span><span><Flame/>{{valid?Math.round(perPlate[0]):'—'}} ккал на порцию</span>
</div>
<aside class="ingredientNotice" v-if="r.ingredients.qe||r.ingredients.fl">
  <p v-if="r.ingredients.qe"><b>Только перепелиные яйца в скорлупе.</b> При аллергии на куриное яйцо возможна перекрёстная реакция. Давайте ребёнку только при подтверждённой переносимости перепелиных яиц.</p>
  <p v-if="r.ingredients.fl"><b>Мука Garnec «Универсальная без глютена».</b> В смеси есть рисовая мука и тапиоковый крахмал. Семейное исключение действует только для этой смеси.</p>
</aside>
<aside v-if="pots" class="potGuide">
  <div class="potTitle">
    <b><CookingPot aria-hidden="true"/><span>Духовка · {{valid?potCount+' '+potName+' ':''}}<span class="potVolume">{{valid?'по ':''}}600–650 мл</span></span></b>
    <a class="link" href="#/pots">Все блюда в горшочках</a>
  </div>
  <p>Используйте керамику с крышками для нагрева вместе с духовкой. Продукты разделите поровну, до края оставьте 2–3 см. Время считайте от включения духовки.<template v-if="safeTemp(r)"> Проверьте температуру термометром в каждом горшочке.</template> Горячую керамику ставьте на сухую подставку. Детские порции переложите на тарелки и остудите.</p>
</aside>
<section v-if="dish.microwave" class="appleMethod" aria-label="Как запечь яблоки">
  <div class="methodBar">
    <h3>Как запечь яблоки</h3>
    <div class="seg">
      <button :aria-pressed="!microwave" :class="{chosen:!microwave}" @click="chooseMethod(false)"><Heater/>Духовка</button>
      <button :aria-pressed="microwave" :class="{chosen:microwave}" @click="chooseMethod(true)"><Microwave/>СВЧ</button>
    </div>
    <small aria-live="polite">В СВЧ примерно на {{dish.minutes-dish.microwave.minutes}} мин быстрее</small>
  </div>
  <div v-if="microwave" class="microwaveHelp">
    <b>СВЧ · {{dish.microwave.whole?'целые яблоки':'яблоки кусочками'}}</b>
    <p v-if="dish.microwave.whole">Удалите сердцевины и снимите полоску кожуры шириной 2–3 см по окружности. При 700–800 Вт начните с 3 минут для одного среднего яблока или 5 минут для двух. Готовьте партиями по 1–2 плода.</p>
    <p>Используйте посуду для СВЧ без металла, накройте с зазором для пара. Дайте постоять 2 минуты. Откройте от себя. Если вилка входит с трудом, догревайте по 30 секунд до полной мягкости. Проверьте температуру внутри перед подачей.</p>
  </div>
</section>
<div v-if="r.id===172||r.id===173" class="velvetLink">
  <p v-if="r.id===172">Светлый бисквит, розовая пропитка из варёной свёклы и кефира, сливочный крем и крошка с молочным шоколадом. Отдельный какао-порошок не нужен.</p>
  <p v-else>В этой версии три шоколадных коржа и крем из творожного сыра. Варёная свёкла даст бордовый оттенок. Яркость зависит от сорта.</p>
  <a class="link" :href="r.id===172?'#/recipe/173':'#/recipe/172'">{{r.id===172?'Вариант с какао и крем-чизом':'Вариант со сливками и Dr.Korner'}}</a>
</div>
<section v-if="dish.berries" class="berryBox" aria-label="Варианты с ягодами">
  <div class="berryChoices" :class="{toppingOnly:!hasBlue}">
    <div v-if="hasBlue"><h3>Свежие или замороженные?</h3><small>Выберите ягоды, чтобы обновить шаги и расчёт.</small></div>
    <div v-else><h3>Что добавить к сметане?</h3><small>Варенье разрешено семьёй. Свежая и замороженная малина — с осторожностью.</small></div>
    <label v-if="hasBlue">Голубика
      <select :value="blue" @change="changeBerry('blue',$event.target.value)">
        <option value="bb">Свежая</option>
        <option value="bbh">Заморожена дома</option>
        <option value="bbf">Замороженная из магазина</option>
      </select>
    </label>
    <label>{{canJam?'Добавка':'Малина · с осторожностью'}}
      <select :value="rasp" @change="changeBerry('rasp',$event.target.value)">
        <option value="">{{canJam?'Только сметана':'Не добавлять'}}</option>
        <option v-if="canJam" value="jam">Малиновое варенье</option>
        <option value="ras">{{canJam?'Свежая малина':'Свежая'}}</option>
        <option value="rash">{{canJam?'Малина домашней заморозки':'Заморожена дома'}}</option>
        <option value="rasf">{{canJam?'Замороженная малина из магазина':'Замороженная из магазина'}}</option>
      </select>
    </label>
  </div>
  <div v-if="frozen||rasp" class="berryDetails" aria-live="polite">
    <div v-if="frozen" class="berryHeat">
      <Snowflake/>
      <div>
        <b>Как подготовить замороженные ягоды</b>
        <p>Взвесьте ягоды без наледи<span v-if="valid"> — {{frozenBlue?format(weight(dish.ingredients.bb*factor))+' г голубики':''}}{{frozenBlue&&frozenRasp?' и ':''}}{{frozenRasp?format(weight(dish.berries.raspberry*factor))+' г малины':''}}</span>. Без разморозки переложите в сотейник. {{frozenBlue&&frozenRasp?'Готовьте каждый вид отдельно. ':''}}Прогрейте на слабом огне до появления сока. Помешивая, доведите всю массу до кипения и кипятите не менее 1 минуты. Сок сохраните.</p>
        <small v-if="homeFrozen">Для домашней заморозки берите разрешённые ягоды, замороженные без добавок.</small>
        <small v-if="blue==='bbf'||rasp==='rasf'">Ягоды без добавок не требуют подтверждения упаковки. Соблюдайте более длительное время нагрева, если оно указано на пачке.</small>
      </div>
    </div>
    <p v-if="rasp==='jam'"><b>Малиновое варенье</b> — домашнее или покупное.<template v-if="valid"> На одно яблоко приходится {{format(dish.berries.jam/dish.pieces)}} г.</template> Сахар добавлять не нужно.</p>
    <p v-else-if="rasp" class="berryCaution"><b>Малина — по выбору.</b> {{frozenRasp?'Проваренную малину протрите через мелкое сито и остудите.':'Промойте малину, обсушите и протрите через мелкое сито.'}} Добавьте пюре только в порции тех, кому можно малину. КБЖУ указаны в среднем на порцию.</p>
  </div>
</section>
<section v-if="r.missing.length" class="warning">
  <h3><ScanLine/> До готовки проверьте упаковки</h3>
  <p>Пока нет подтверждения производителя, блюдо недоступно для меню и печати. Добавьте фото и сведения о каждой упаковке.</p>
  <div class="facets"><button v-for="key in r.missing" @click="openPackage(key)">{{products[key].name}} <Plus/></button></div>
</section>
<div class="recipeBody">
  <section class="components" :class="{invalid:!valid}">
    <h2>Ингредиенты</h2>
    <div class="portionControls">
      <div class="between"><b>{{anchor?'Разделить на порции':'Количество порций'}}</b>
        <div class="stepper">
          <button @click="adjust(-1)" :disabled="!valid||servings<=1" aria-label="Уменьшить число порций"><Minus/></button>
          <strong>{{format(servings)}}</strong>
          <button @click="adjust(1)" :disabled="!valid||servings>=(anchor?99:24)" aria-label="Увеличить число порций"><Plus/></button>
        </div>
      </div>
      <small v-if="!anchor">Нажмите на вес любого продукта, чтобы пересчитать весь рецепт по нему.</small>
      <template v-else>
        <small v-if="!valid" class="err" role="alert">Укажите вес больше нуля, до трёх знаков после запятой.</small>
        <small v-else aria-live="polite">По весу продукта получается {{format(standard)}} {{standard%1?'стандартной порции':units(standard,['стандартная порция','стандартные порции','стандартных порций'])}}. Кнопки − и + делят это количество без изменения веса.</small>
      </template>
      <button v-if="anchor||count!==4" class="link" @click="reset"><RotateCcw/> Вернуть исходный рецепт</button>
    </div>
    <p v-if="pots&&valid" class="yield">На {{potCount}} {{potName}} · по {{Math.round(r.values[0]*factor/potCount)}} ккал</p>
    <p v-else-if="r.pieces&&valid" class="yield">Выход {{r.pieces*factor%1?'≈':'·'}} {{format(r.pieces*factor)}} шт. по {{Math.round(r.values[0]/r.pieces)}} ккал</p>
    <ul class="ingredients">
      <li v-for="p in weights" :key="p.id">
        <span>{{p.name}}<template v-if="p.id==='qe'">
          <button v-if="anchor!=='qe'" class="link editEggs" @click="editEggs">≈ {{format(eggCount)}} шт. <Pencil/></button>
          <label v-else class="gramEdit eggEdit"><input id="eggs" inputmode="numeric" autocomplete="off" type="number" step="1" min="1" max="99999" aria-label="Количество перепелиных яиц" :value="valid?Math.round(number(amount)/eggWeight*100)/100:''" @input="enterEggs($event.target.value)" @keydown.enter="$event.target.blur()" @keydown.esc="reset"> шт.</label>
          <small class="eggEquivalent"><span class="printWeight">≈ {{format(eggCount)}} шт. · </span>Вес без скорлупы, около {{eggWeight}} г за штуку.<template v-if="partialEgg"> Размешайте яйца вилкой и отмерьте нужный вес.</template></small>
        </template>
        <small v-if="pots&&valid" class="eggEquivalent">На горшочек {{format(weight(r.ingredients[p.id]*factor/potCount))}} {{p.id==='w'?'мл':'г'}}</small>
        <small v-if="valid&&r.id===175&&p.id==='sour'" class="eggEquivalent">В начинку и для подачи по {{format(weight(r.ingredients.sour*factor/2))}} г</small>
        <small v-if="crepes&&p.id==='olive'" class="eggEquivalent">Всё в тесто. Сковороду не смазывайте.</small>
        <small v-if="valid&&whippedCream&&r.pieces&&p.id==='cream'" class="eggEquivalent">{{crepes?'На блин':'На 1 шт.'}} {{format(r.ingredients.cream/r.pieces)}} г до взбивания</small>
        <small v-if="valid&&r.id===133&&(p.id==='bb'||p.id==='bbf')" class="eggEquivalent">На блин {{format(r.ingredients[p.id]/r.pieces)}} г ягод</small>
        <small v-if="valid&&r.ingredients.yeast&&p.id==='cream'" class="eggEquivalent">В тесто {{format(r.ingredients.cream*2/3*factor)}} г, для слоёв {{format(r.ingredients.cream/3*factor)}} г</small>
        <small v-if="valid&&r.ingredients.yeast&&p.id==='sug'" class="eggEquivalent">В тесто и для посыпки по {{format(r.ingredients.sug/2*factor)}} г</small>
        <small v-if="valid&&(r.id===172||r.id===173)&&p.id==='sug'" class="eggEquivalent">В бисквит {{format(r.ingredients.sug*4/5*factor)}} г, в пропитку {{format(r.ingredients.sug/5*factor)}} г</small>
        </span><i></i>
        <label v-if="anchor===p.id" class="gramEdit"><input id="grams" v-model="amount" :aria-label="'Количество — '+p.name" :aria-invalid="!valid" type="text" inputmode="decimal" maxlength="10" @keydown.enter="$event.target.blur()" @keydown.esc="reset">{{p.id==='w'?'мл':'г'}}</label>
        <button v-else class="weight" :aria-label="'Пересчитать по весу — '+p.name" @click="editWeight(p)"><strong>{{valid?p.grams:'—'}} {{p.id==='w'?'мл':'г'}}</strong><Pencil/></button>
        <strong class="printWeight">{{valid?p.grams:'—'}} {{p.id==='w'?'мл':'г'}}</strong>
        <button class="mini" :aria-label="'Любимый продукт — '+p.name" :aria-pressed="db.pantry.includes(p.id)" @click="fav(p.id,'pantry')"><Heart/></button>
      </li>
    </ul>
    <div v-if="valid" class="nutrition">
      <div class="smallType">На одну порцию</div>
      <div class="nutrients"><span v-for="(n,j) in ['ккал','белки, г','жиры, г','углеводы, г']"><b>{{j?format(round(perPlate[j])):Math.round(perPlate[0])}}</b>{{n}}</span></div>
      <div class="bars"><span v-for="(n,i) in r.values.slice(1)" :style="{flex:n}"/></div>
      <small>На {{format(servings)}} {{unitsCount}} — около {{Math.round(r.values[0]*factor)}} ккал</small>
      <small v-if="split" class="splitNote">Размер одной порции — {{format(standard/split*100)}}% от исходной.</small>
    </div>
  </section>
  <section class="instructions">
    <h2>Приготовление</h2>
    <p v-if="frozen" class="scaledHint">Сначала подготовьте замороженные ягоды по инструкции выше.</p>
    <p v-if="factor!==1" class="scaledHint">Время указано для исходного объёма. Сохраняйте толщину слоя и размер кусочков. При необходимости готовьте в несколько заходов.</p>
    <ol><li v-for="(s,i) in r.steps" :key="i" :class="{done:checked.includes(i)}">
    <button @click="toggle(i)" :aria-pressed="checked.includes(i)" :aria-label="'Шаг '+(i+1)"><Check v-if="checked.includes(i)"/><span v-else>{{i+1}}</span></button><span>{{s}}<BunFold v-if="r.id===171&&i===3"/></span></li></ol>
    <div v-if="whippedCream" class="tip"><Info/>Охладите сливки, посуду и венчик. Небольшую порцию удобно взбить вручную в узком стакане. Как только след от венчика держит форму, остановитесь. Наносите крем на остывшую основу. Храните десерт в холодильнике.</div>
    <div v-if="safeTemp(r)&&!pots" class="tip"><Info/>{{safeTemp(r)}}</div>
    <div v-if="r.category==='Салаты'" class="tip"><Info/>Для ребёнка начните с четверти порции, примерно {{Math.round(perPlate[0]/4)}} ккал в дополнение к горячему.</div>
  </section>
</div>
<div class="safety">
  <p><b>Перед приготовлением.</b> Исключите даже следы куриных яиц и глютена. Используйте чистую посуду. Берите свежие цельные овощи, фрукты, зелень, мясо и рыбу без добавок и упаковки. Вымойте свежие овощи, фрукты, ягоды и зелень. Фарш делайте дома. Указан вес съедобной части.</p>
  <p v-if="r.ingredients.jam">Любое малиновое варенье входит в семейные исключения. Для свежих и замороженных ягод действуют отдельные правила.</p>
  <p v-if="r.berries&&rasp!=='jam'"><a href="#/info">Рекомендации по обработке замороженных ягод</a></p>
  <p v-if="r.ingredients.yeast">Семейное исключение действует только для сухих безглютеновых дрожжей «Парфэ Декор». Прессованные дрожжи исключены.</p>
  <p v-if="r.ingredients.crumb">Семейное исключение действует только для рисовых хлебцев Dr.Korner с молочным шоколадом.</p>
  <p v-for="p in packed" :key="p.id"><button @click="openPackage(p.id)">{{p.name}}</button> · {{db.labels[p.id]?db.labels[p.id].maker+' — '+db.labels[p.id].product+', партия '+db.labels[p.id].lot+', до '+db.labels[p.id].expires:'упаковка не проверена'}}</p>
  <a href="#/info">Правила проверки упаковок и расчёта калорий</a>
</div>
<Reviews :recipe="r.id"/>
</div>
</template>
