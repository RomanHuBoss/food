import { chromium } from 'playwright'
import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
const url=process.argv[2]||'http://127.0.0.1:8000/'
await mkdir('tmp/pdfs',{recursive:true})
const b=await chromium.launch({channel:'chrome',headless:true})
const p=await b.newPage({viewport:{width:390,height:844}})
p.setDefaultTimeout(7500)
const errors=[]
p.on('pageerror',e=>errors.push(e.message))
p.on('response',r=>{if(r.status()>399)errors.push([r.url(),r.status()])})
const $=s=>p.locator(s)
try {
 await p.goto(url+'#/baking')
 await $('.categories').waitFor()
 await p.evaluate(()=>document.fonts.ready)
 assert.equal(await $('.counter').textContent(),'28')
 await $('.categories').getByText('Пончики').click()
 assert.equal(await $('.counter').textContent(),'3')
 await p.waitForTimeout(600)
 await p.screenshot({path:'tmp/krug.png'})
 for(const w of [320,330,350,375,390,420,480,500,600,700,701,720,750,768,950,1024,1180,1240,1260,1261,1280,1300,1320,1366,1440,1600]){
  await p.setViewportSize({width:w,height:820})
  const grid=await p.evaluate(()=>{
    let a=[...document.querySelectorAll('.chip')]
    return [document.body.scrollWidth-innerWidth,...[...new Set(a.map(el=>el.offsetTop))].map(y=>a.filter(el=>el.offsetTop===y).length),Math.max(...a.map(el=>el.scrollWidth-el.clientWidth))]
  })
  assert.ok(grid[0]<=0&&grid.at(-1)===0&&[10,5].includes(grid[1]),'Ширина '+w+', сетка '+grid)
 }
 await p.goto(url+'#/recipe/1')
 await $('.weight').first().click()
 await $('#grams').fill('370')
 await $('#grams').blur()
 assert.equal(await $('.stepper strong').textContent(),'2,18')
 assert.equal(await $('.weight strong').first().textContent(),'326,5 г')
 assert.ok((await $('.nutrition').innerText()).includes('884 ккал'))
 console.log('370g',await $('.ribbon').innerText(),await $('.ingredients .weight').allTextContents(),await $('.nutrition').innerText())
 await p.pdf({path:'tmp/pdfs/scale.pdf',format:'A4',printBackground:true})
 await p.setViewportSize({width:355,height:830})
 await $('.components').scrollIntoViewIfNeeded()
 await p.screenshot({path:'tmp/scaled.png'})
 for(let i=0;i<2;i++)await p.getByRole('button',{name:'Увеличить число порций'}).click()
 assert.equal(await $('.nutrients b').first().textContent(),'221')
 await p.pdf({path:'tmp/pdfs/split.pdf',format:'A4',printBackground:true})
 console.log('4',await $('.ribbon').innerText(),await $('.nutrition').innerText())
 for (const id of [21,118,123,136,146,149,150,151,152]){
  await p.goto(url+'#/recipe/'+id)
  await $('.recipeHead img[src="/dishes/'+id+'.webp"]').waitFor()
  await p.evaluate(()=>document.querySelector('.recipeHead img').decode())
  console.log(id,await $('.recipeHead h1').innerText(),await $('.ribbon span').last().innerText())
  if(id===21)assert.ok((await $('.ingredients').innerText()).includes('Соль'))
  if(id===149)assert.ok(await $('.crumb .solid').isEnabled())
  if(id===150)assert.ok(await $('.crumb .solid').isDisabled())
 }
 assert.deepEqual(errors,[])
} finally{await b.close()}
