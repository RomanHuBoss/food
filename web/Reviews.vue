<script setup>
import {computed,ref,watch} from 'vue'
import {Check,Send,RefreshCw,MessageCircle,EyeOff} from '@lucide/vue'
import {db,api,recipes,auth,toast} from './store'

const props=defineProps({queue:Boolean,recipe:Number})
const endpoint=props.queue?'moderation':'reviews/'+props.recipe
const items=ref([]),busy=ref(false),more=ref(false),draft=ref(''),err=ref('')
const waiting=computed(()=>items.value.some(r=>r.mine&&r.state==='pending'))
const date=value=>new Date(value).toLocaleDateString('ru-RU',{day:'numeric',month:'long',year:'numeric'})
let generation=0
async function refresh(append=false){
  const turn=++generation
  if(!append){items.value=[];more.value=false}
  if(props.queue&&!db.moderator)return
  err.value=''
  try{
    const suffix=append?'?before='+items.value.at(-1).id:''
    const result=await api(endpoint+suffix)
    if(turn!==generation)return
    items.value.push(...result.items)
    more.value=result.more
    if(props.queue&&!result.more)db.pendingReviews=items.value.length
  }catch(e){if(turn===generation)err.value=e.message}
}
watch(()=>db.user,()=>{draft.value='';refresh()},{immediate:true})
async function submit(item,state){
  if(busy.value)return
  busy.value=true
  try{
    if(item){
      await api('moderation',{id:item.id,state})
      if(item.state==='pending')db.pendingReviews=Math.max(0,db.pendingReviews-1)
      toast(state==='approved'?'Отзыв опубликован':item.state==='approved'?'Отзыв снят с публикации':'Отзыв отклонён')
    }else{
      await api(endpoint,{body:draft.value})
      draft.value=''
      if(db.moderator)db.pendingReviews++
      toast('Отзыв отправлен на модерацию')
    }
    await refresh()
  }catch(e){err.value=e.message}finally{busy.value=false}
}
</script>
<template>
<section class="reviews" :class="{queue}">
  <h1 v-if="queue" class="pageTitle">Модерация отзывов</h1>
  <h2 v-else>Отзывы о блюде</h2>
  <template v-if="queue&&!db.moderator">
    <p>Очередь доступна только модератору.</p>
    <button v-if="!db.user" class="outline" @click="auth()">Войти</button>
  </template>
  <template v-else>
    <div v-if="queue" class="between"><span>На проверке · {{db.pendingReviews}}</span><button class="link" @click="refresh()"><RefreshCw/>Обновить</button></div>
    <template v-else>
      <form v-if="db.user&&!waiting" @submit.prevent="submit()">
        <textarea v-model.trim="draft" rows="3" placeholder="Как получилось блюдо? Что понравилось семье?" aria-label="Ваш отзыв" maxlength="1800" required></textarea>
        <div class="between"><small>После проверки отзыв появится под вашим логином.</small>
          <button :disabled="busy||!draft" class="solid"><Send/> Отправить отзыв</button></div>
      </form>
      <button v-else-if="!db.user" class="outline" @click="auth()"><MessageCircle/> Войти и оставить отзыв</button>
      <a v-if="db.moderator" class="detailLink" href="#/moderation">Модерация отзывов · {{db.pendingReviews}}</a>
    </template>
    <p v-if="err" role="alert" class="err">{{err}}</p>
    <p v-else-if="!items.length" class="muted">{{queue?'Все отзывы проверены.':'Пока никто не поделился впечатлениями.'}}</p>
    <article v-for="r in items" :key="r.id">
      <a v-if="queue" :href="'#/recipe/'+r.recipe">{{recipes[r.recipe]?.name}}</a>
      <div class="author"><b>{{r.author}}</b> <small>{{date(r.created)}}</small>
        <span v-if="r.state!=='approved'">{{r.state==='pending'?'На проверке':'Отклонён'}}</span>
      </div>
      <p>{{r.body}}</p>
      <div v-if="queue" class="row"><button class="solid" @click="submit(r,'approved')" :disabled="busy"><Check/>Опубликовать</button>
        <button class="outline" @click="submit(r,'rejected')" :disabled="busy">Отклонить</button></div>
      <button v-else-if="db.moderator&&r.state==='approved'" class="link" @click="submit(r,'rejected')" :disabled="busy"><EyeOff/> Снять с публикации</button>
    </article>
    <button v-if="more" class="outline" @click="refresh(true)">Показать ещё</button>
  </template>
</section>
</template>
