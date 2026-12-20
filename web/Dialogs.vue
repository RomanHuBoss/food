<script setup>
import {computed,ref,reactive} from 'vue'
import {RefreshCw,Search,Check,ArrowRight,LogOut,Eye,EyeOff} from '@lucide/vue'
import {ui,db,api,load,filters as f,matches,clear,close,products,enter,toast,go} from './store'
const busy=ref(false),err=ref(''),search=ref(''),register=ref(false),show=ref(false)
const fields=reactive({name:'',password:'',answer:'',key:''})
const draft=reactive({...f,items:[...f.items]})
const choices=computed(()=>db.products.filter(p=>matches(p,search.value)))
const info=computed(()=>db.labels[ui.packageId])
const editing=ref(!info.value)
async function challenge(){
  try{fields.key=(await api('challenge')).key;fields.answer=''}catch(e){err.value=e.message}
}
function switchForm(){register.value=!register.value;err.value='';if(register.value)challenge()}
async function handle(fn){
  if(busy.value)return
  busy.value=true
  err.value=''
  try{await fn()}catch(e){err.value=e.message;if(register.value)await challenge()}finally{busy.value=false}
}
function submit(){
  handle(async()=>{
    await api('action',{...fields,type:register.value?'register':'login'})
    await load()
    enter()
  })
}
function signout(){handle(async()=>{await api('action',{type:'logout'});await load();close();go()})}
function storePackage(form){
  handle(async()=>{
    await api('package/'+ui.packageId,form?new FormData(form):undefined,form?'POST':'DELETE')
    await load()
    close()
    toast(form?'Упаковка сохранена для вашего профиля':'Подтверждение удалено')
  })
}
</script>
<template>
<form v-if="ui.modal==='filters'" @submit.prevent="Object.assign(f,draft);close()">
  <h2>Фильтры</h2>
  <div class="between"><strong>Ингредиенты</strong><div class="seg small"><button v-for="[key,l] in [['all','И'],['some','ИЛИ']]" type="button" @click="draft.mode=key" :class="{chosen:draft.mode===key}">{{l}}</button></div></div>
  <small>{{draft.mode==='all'?'Все выбранные продукты в одном блюде':'Достаточно одного выбранного продукта'}}</small>
  <label class="search"><Search/><input placeholder="Найти ингредиент" v-model="search"></label>
  <div class="pick"><label v-for="p in choices" :key="p.id" class="check"><input type="checkbox" v-model="draft.items" :value="p.id">{{p.name}}</label><small v-if="!choices.length">Ничего не найдено</small></div>
  <label class="check"><input type="checkbox" v-model="draft.quick">До 30 минут</label>
  <label class="check"><input type="checkbox" v-model="draft.ready">Только доступные для меню</label>
  <label>Сортировка<select v-model="draft.sort"><option value="default">По умолчанию</option><option value="time">Сначала быстрые</option><option value="kcal">Меньше калорий</option><option value="rating">Выше рейтинг</option></select></label>
  <div class="between"><button type="button" @click="clear();close()">Сбросить всё</button><button class="solid">Применить {{draft.items.length?'· '+draft.items.length:''}} <Check/></button></div>
</form>
<form v-else-if="ui.modal==='login'" @submit.prevent="submit">
  <h2>{{register?'Регистрация':'Вход'}}</h2>
  <p>Сохраняйте рецепты, продукты и меню на день в своей учётной записи.</p>
  <label>Логин<input required autocomplete="username" minlength="3" maxlength="48" v-model.trim="fields.name" placeholder="Ваш логин"></label>
  <label>Пароль<div class="field"><input required :type="show?'text':'password'" :autocomplete="register?'new-password':'current-password'" :minlength="register?8:1" maxlength="128" v-model="fields.password" :placeholder="register?'Не меньше 8 знаков':'Ваш пароль'"><button type="button" aria-label="Показать или скрыть пароль" @click="show=!show"><EyeOff v-if="show"/><Eye v-else/></button></div></label>
  <template v-if="register">
    <div class="row"><img v-if="fields.key" :src="'/api/image/'+fields.key+'/'" alt="Проверочный код"><button type="button" @click="challenge" aria-label="Обновить код"><RefreshCw/></button></div>
    <label>Код с картинки<input required autocomplete="off" v-model="fields.answer" maxlength="12"></label>
  </template>
  <p class="err" role="alert" v-if="err">{{err}}</p>
  <button class="solid" :disabled="busy">{{register?'Создать аккаунт':'Войти'}} <ArrowRight/></button>
  <button type="button" class="link" @click="switchForm">{{register?'Уже есть аккаунт? Войти':'Зарегистрироваться'}}</button>
</form>
<div v-else-if="ui.modal==='account'" class="stack"><h2>{{db.user}}</h2><p>В избранном {{db.favorites.length}} блюд и {{db.pantry.length}} продуктов.</p>
<button v-if="db.moderator" class="solid" @click="go('moderation')">Модерация отзывов · {{db.pendingReviews}}</button>
<button class="outline" @click="go('favorites')">Перейти в избранное</button><button class="solid" @click="signout"><LogOut/> Выйти</button><p v-if="err" class="err">{{err}}</p></div>
<div v-else-if="ui.modal==='package'" class="stack">
  <h2>{{products[ui.packageId].name}}</h2>
  <template v-if="info&&!editing"><h3>{{info.product}}</h3>
    <p>{{info.maker}} · партия {{info.lot}} · до {{info.expires}}<br>Перечёркнутый колос {{info.mark}}</p>
    <p>«{{info.quote}}»</p><img class="proof" :src="'/api/package/'+ui.packageId" alt="Этикетка упаковки">
    <p>Эту запись вы подтвердили самостоятельно {{info.checked}}. Сверяйте партию перед каждым использованием.</p>
    <button class="solid" @click="editing=true">Заменить упаковку</button>
    <button class="link" @click="storePackage(null)">Отозвать подтверждение</button>
  </template>
  <form v-else @submit.prevent="storePackage($event.target)">
    <p>Сверьте этикетку сами. Сайт хранит ваше подтверждение и не проверяет достоверность фото или лицензии. При любой неопределённости не используйте продукт.</p>
    <label>Производитель<input name="maker" maxlength="120" required></label>
    <label>Полное название продукта<input name="product" maxlength="150" required></label>
    <div class="row"><label>Партия<input name="lot" maxlength="80" required></label><label>Годен до<input name="expires" type="date" required></label></div>
    <label>Номер знака «Перечёркнутый колос»<input name="mark" placeholder="RU-000-000" maxlength="40" required></label>
    <label>Дословный текст производителя о следах<textarea name="quote" rows="3" maxlength="900" required></textarea></label>
    <p v-if="ui.packageId==='crumb'" class="err">Семейное исключение для молочного шоколада касается только этого Dr.Korner. Сверьте вариант, все предупреждения и остальные ограничения. Обязательны марка, вкус и КБЖУ с упаковки.</p>
    <strong>На 100 г по этикетке</strong>
    <small v-if="ui.packageId!=='crumb'">Можно оставить все четыре поля пустыми для справочного расчёта.</small>
    <div class="macroFields"><label v-for="[key,title] in [['cal','Ккал'],['protein','Белки'],['fat','Жиры'],['carb','Углеводы']]">{{title}}<input :name="key" type="number" step="any" min="0" :required="ui.packageId==='crumb'"></label></div>
    <label>Фото маркировки до 6 МБ<input type="file" name="photo" accept="image/jpeg,image/png,image/webp" required></label>
    <label class="check"><input type="checkbox" name="egg" value="yes" required>Производитель исключает даже следы куриных яиц, белка, желтка и производных.</label>
    <label class="check"><input type="checkbox" name="gluten" value="yes" required>Производитель прямо исключает следы глютена. Код знака сверен с реестром.</label>
    <label class="check"><input type="checkbox" name="ingredients" value="yes" required>Состав и все предупреждения проверены. Других запрещённых компонентов нет.</label>
    <p class="err" role="alert" v-if="err">{{err}}</p>
    <button class="solid" :disabled="busy">Сохранить упаковку</button>
  </form>
  <p class="err" v-if="err&&!editing">{{err}}</p>
</div>
</template>
