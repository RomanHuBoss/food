<script setup>
import {ref,computed} from 'vue'
import {Search,Heart,ArrowRight,ScanLine,ShieldCheck,ArrowUpRight,BookOpen} from '@lucide/vue'
import {db,auth,fav,openPackage,matches,clear,go,filters,units} from './store'
const props=defineProps({favorites:Boolean})
const query=ref(''),filter=ref('')
const list=computed(()=>db.products.filter(p=>(!props.favorites||db.pantry.includes(p.id))&&matches(p,query.value)&&
 (!filter.value||filter.value==='pack'&&p.packaged||filter.value==='fresh'&&!p.packaged||filter.value==='mine'&&db.labels[p.id])))
function useProduct(id){clear();filters.items=[id];go();setTimeout(()=>document.getElementById('list')?.scrollIntoView(),100)}
const counts=computed(()=>Object.fromEntries(db.products.map(p=>[p.id,db.recipes.filter(r=>p.id in r.ingredients||r.berries&&['bbf','ras','rasf'].includes(p.id)).length])))
</script>
<template>
<template v-if="!favorites">
  <h1 class="pageTitle">Продукты</h1>
  <p class="lead">Справочник ингредиентов для семейных рецептов. Семья разрешила без проверки этикетки соль, сахар, цельные перепелиные яйца в скорлупе, универсальную муку без глютена Garnec и рисовые хлебцы Dr.Korner с молочным шоколадом. Для остальных фасованных продуктов сохраните подтверждение по каждой упаковке.</p>
  <a class="detailLink" href="#/info"><BookOpen/>Производители и проверка маркировки <ArrowRight/></a>
</template>
<div class="tools productTools"><label class="search"><Search/><input placeholder="Найти продукт" v-model="query" aria-label="Поиск продуктов"></label>
<select v-model="filter" aria-label="Тип продукта"><option value="">Все продукты</option><option value="fresh">Без проверки этикетки</option><option value="pack">Требуют маркировки</option><option value="mine">Мои упаковки</option></select></div>
<div class="productRows" v-if="list.length">
  <article v-for="p in list" :key="p.id">
    <button class="mini" :aria-label="'В избранное — '+p.name" :aria-pressed="db.pantry.includes(p.id)" @click="fav(p.id,'pantry')"><Heart/></button>
    <div><small>{{p.category}}</small><h4>{{p.name}}</h4><small v-if="p.id.startsWith('ras')" class="berryCaution">С осторожностью · только по выбору</small></div>
    <div><b>{{p.values[0]}} ккал</b><small>на 100 г</small></div>
    <div class="productStatus">
      <button v-if="p.packaged" class="link" @click="openPackage(p.id)"><component :is="db.labels[p.id]?ShieldCheck:ScanLine"/>{{db.labels[p.id]?.product||'Проверить этикетку'}}</button>
      <small v-else>{{['salt','sug','pow','crumb','qe','fl'].includes(p.id)?'Семейное исключение':p.id==='w'?'Негазированная':p.id==='ap'?'Только после запекания':p.id==='be'?'Только после варки':'Свежий продукт без добавок'}}</small>
    </div>
    <button class="link" @click="useProduct(p.id)">{{counts[p.id]}} {{units(counts[p.id])}} <ArrowUpRight/></button>
  </article>
</div>
<div class="empty" v-else><h2>{{favorites&&!db.pantry.length?'Здесь будут любимые продукты':'Продукты не найдены'}}</h2>
<button class="solid" @click="favorites?db.user?go('products'):auth():(query=filter='')">{{favorites?db.user?'К продуктам':'Войти':'Сбросить'}}</button></div>
</template>
