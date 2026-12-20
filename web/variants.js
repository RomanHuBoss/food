import {db,products} from './store'

// Method selection changes timing and instructions only. Apply berry choices afterwards.
export function recipeVariant(dish,blue='bb',rasp='',microwave=false){
  if(microwave && dish.microwave){
    const {steps,minutes,active,frozen}=dish.microwave
    dish={...dish,steps,minutes,active,inMicrowave:true,
      berries:dish.berries?{...dish.berries,overrides:frozen}:undefined}
  }
  return berryVariant(dish,blue,rasp)
}

export function recipeLink(dish){
  const suffix=dish.blue&& (dish.blue!=='bb'||dish.rasp)?'/'+dish.blue+(dish.rasp?'/'+dish.rasp:''):''
  return '#/recipe/'+dish.id+suffix+(dish.inMicrowave?'/mw':'')
}

// Keep the original recipe intact. Home-frozen berries use the original fresh fruit
// mass and nutrients. Store-bought berries get their own label and nutrition data.
function berryVariant(dish,blue='bb',rasp=''){
  if(!dish.berries || (blue==='bb'&&!rasp))return dish
  const pack=blue==='bbf'
  const raspberry=rasp==='rash'?'ras':rasp
  const frozen=blue!=='bb'||['rasf','rash'].includes(rasp)
  const ingredients={}
  for(const [id,g] of Object.entries(dish.ingredients)){
    if(id!=='bb'){ingredients[id]=g;continue}
    ingredients[pack?'bbf':'bb']=g
    if(raspberry)ingredients[raspberry]=dish.berries.raspberry
  }
  const prod=products.value
  const missing=Object.keys(ingredients).filter(id=>prod[id].packaged&&!db.labels[id])
  const values=dish.values.map((n,j)=>{
    if(pack)n+=(prod.bbf.values[j]-prod.bb.values[j])*dish.ingredients.bb/100
    if(raspberry)n+=prod[raspberry].values[j]*dish.berries.raspberry/100
    return Math.round(n*100)/100
  })
  const steps=dish.steps.map((step,i)=>blue==='bb'?step:dish.berries.overrides[i+1]||step)
  if(rasp)steps.push(dish.berries.finish)
  const extra=(frozen?8:0)+(rasp?3:0)
  const cooling=blue!=='bb'&&dish.id===8?30:frozen&&[94,95,97,116,146].includes(dish.id)?12:0
  return {...dish,ingredients,missing,values,steps,blue,rasp,
    active:dish.active+(frozen?3:0)+(rasp?2:0),minutes:dish.minutes+extra+cooling}
}
