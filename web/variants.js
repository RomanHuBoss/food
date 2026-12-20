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
  const prefix=dish.blue && (dish.blue!=='bb'||dish.rasp)?'/'+dish.blue:''
  const suffix=prefix+(dish.rasp?'/'+dish.rasp:'')
  return '#/recipe/'+dish.id+suffix+(dish.inMicrowave?'/mw':'')
}

// Keep the original recipe intact. Home-frozen berries use the original fresh fruit
// mass and nutrients. Plain store-frozen berries use their own reference values.
function berryVariant(dish,blue='bb',rasp=''){
  if(!dish.berries)return dish
  const hasBlue=!!dish.ingredients.bb
  if(!hasBlue)blue='bb'
  const jam=rasp==='jam'&&!!dish.berries.jam
  if(!jam&&!['ras','rash','rasf'].includes(rasp))rasp=''
  if(blue==='bb'&&!rasp)return dish
  const pack=blue==='bbf'
  const topping=rasp==='rash'?'ras':rasp
  const grams=jam?dish.berries.jam:dish.berries.raspberry
  const frozen=blue!=='bb'||['rasf','rash'].includes(rasp)
  const ingredients={}
  for(const [id,g] of Object.entries(dish.ingredients)){
    ingredients[id==='bb'&&pack?'bbf':id]=g
    if(id==='bb'&&topping)ingredients[topping]=grams
  }
  if(!hasBlue&&topping)ingredients[topping]=grams
  const prod=products.value
  const missing=Object.keys(ingredients).filter(id=>prod[id].packaged&&!db.labels[id])
  const values=dish.values.map((n,j)=>{
    if(pack)n+=(prod.bbf.values[j]-prod.bb.values[j])*dish.ingredients.bb/100
    if(topping)n+=prod[topping].values[j]*grams/100
    return Math.round(n*100)/100
  })
  const steps=dish.steps.map((step,i)=>blue==='bb'?step:dish.berries.overrides[i+1]||step)
  if(rasp)steps.push(jam?dish.berries.jamFinish:dish.berries.finish)
  const extra=(frozen?8:0)+(jam?1:rasp?3:0)
  const cooling=blue!=='bb'&&dish.id===8?30:frozen&&[94,95,97,116,146].includes(dish.id)?12:0
  const result={...dish,ingredients,missing,values,steps,blue:hasBlue?blue:'',rasp,
    active:dish.active+(frozen?3:0)+(jam?1:rasp?2:0),minutes:dish.minutes+extra+cooling}
  if(dish.id===175&&topping){
    result.image='175-ras'
    result.name=jam?'Печёные яблоки с творогом и малиновым вареньем':'Печёные яблоки с творогом, сметаной и малиной'
  }
  return result
}
