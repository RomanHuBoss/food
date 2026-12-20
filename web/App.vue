<script setup>
import {onMounted,watch,ref,nextTick} from 'vue'
import {BookOpen,CalendarDays,Heart,UserRound,Carrot,ArrowUp,X,Info,LoaderCircle} from '@lucide/vue'
import {ui,db,start,route,go,resetHome,close,auth,recipes} from './store'
import Catalog from './Catalog.vue'
import Recipe from './Recipe.vue'
import Planner from './Planner.vue'
import Products from './Products.vue'
import Dialogs from './Dialogs.vue'
import Reviews from './Reviews.vue'
import Notes from './Notes.vue'
const nav=[['home','Рецепты',BookOpen],['planner','Меню на день',CalendarDays],['products','Продукты',Carrot],['favorites','Избранное',Heart]]
const dialog=ref()
onMounted(()=>{
  history.scrollRestoration='manual'
  window.addEventListener('hashchange',route)
  start()
})
watch(()=>ui.modal,async (m)=>{
  await nextTick()
  if(m && !dialog.value.open)dialog.value.showModal()
  if(!m)dialog.value.close()
  document.body.style.overflow=m?'hidden':''
})
function navigate(key){
  if(key==='home')resetHome()
  else {ui.sections='recipes';go(key)}
}
function up(){window.scrollTo({top:0,behavior:'smooth'})}
</script>
<template>
<header><div class="wrap head">
  <a class="brand" href="#/home" @click.prevent="resetHome"><img src="/mark.svg" alt="" width="47">Семейный стол</a>
  <nav aria-label="Основное меню">
    <a v-for="[key,title,icon] in nav" :key="key" :href="'#/'+key" @click.prevent="navigate(key)" :class="{active:key===ui.page||key==='home'&&ui.page==='recipe'}"><component :is="icon"/>{{title}}<sup v-if="key==='favorites'&&db.favorites.length+db.pantry.length">{{db.favorites.length+db.pantry.length}}</sup></a>
  </nav>
  <button class="login solid" :disabled="!ui.ready" @click="db.user?ui.modal='account':auth()"><UserRound/><span>{{db.user||'Войти'}}</span><sup v-if="db.moderator&&db.pendingReviews">{{db.pendingReviews}}</sup></button>
</div></header>
<main class="wrap">
  <div v-if="ui.error" class="empty"><h2>Не удалось открыть каталог</h2><p>{{ui.error}}</p><button class="solid" @click="start">Обновить</button></div>
  <div v-else-if="!ui.ready" class="empty"><LoaderCircle class="spin"/> Загружаем рецепты…</div>
  <Catalog v-else-if="ui.page==='home'||ui.page==='favorites'" :key="ui.page"/>
  <Recipe v-else-if="ui.page==='recipe'&&recipes[ui.id]" :key="[ui.id,ui.blue,ui.rasp,ui.microwave].join('/')" :dish="recipes[ui.id]"/>
  <Planner v-else-if="ui.page==='planner'"/>
  <Products v-else-if="ui.page==='products'"/>
  <Reviews v-else-if="ui.page==='moderation'" queue/>
  <Notes v-else-if="ui.page==='info'"/>
  <div v-else class="empty"><h2>Рецепт не найден</h2><button class="solid" @click="resetHome">Все рецепты</button></div>
</main>
<footer><div class="wrap foot"><a class="brand" href="#/home" @click.prevent="resetHome"><img src="/mark.svg" alt="" width="36">Семейный стол</a>
<a href="#/info"><Info/> Правила выбора продуктов и расчёт калорий</a>
<button @click="up">Наверх <ArrowUp/></button></div></footer>
<dialog ref="dialog" @cancel.prevent="close" @click.self="close">
  <div class="dialogBody" v-if="ui.modal"><button class="circle dismiss" @click="close" aria-label="Закрыть"><X/></button><Dialogs/></div>
</dialog>
<div v-if="ui.notice" class="toast" role="status">{{ui.notice}}</div>
</template>
