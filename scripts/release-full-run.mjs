// One real Both-source city run; checkpoints prevent accidental duplicate crawling.
import fs from 'node:fs';
const input=JSON.parse(fs.readFileSync(0,'utf8')),base=input.base;
const folder='data/release-acceptance';fs.mkdirSync(folder,{recursive:true});
let cookie='',csrf='';
async function api(path,body){
  const r=await fetch(base+'/api'+path,{method:body?'POST':'GET',headers:{'content-type':'application/json',cookie,'x-csrf-token':csrf},body:body?JSON.stringify(body):undefined});
  const sc=r.headers.get('set-cookie');if(sc)cookie=sc.split(';')[0];
  const j=await r.json();if(!r.ok)throw Error(JSON.stringify(j));return j;
}
csrf=(await api('/auth/login',{username:input.username,password:input.password})).csrf;
const key=input.revalidate?'full-run-corrected':'full-run';
const checkpoint=`${folder}/${key}-id.json`;let run;
if(input.revalidate&&!fs.existsSync(checkpoint))throw Error('Missing frozen-cohort correction checkpoint; refusing fresh discovery.');
if(fs.existsSync(checkpoint)){
  if(!input.resume&&!input.revalidate)throw Error('A full-run checkpoint exists; use -Resume. Refusing duplicate research.');
  run=await api('/runs/'+JSON.parse(fs.readFileSync(checkpoint,'utf8').replace(/^\uFEFF/,'')).id);
}else{
  if(input.resume)throw Error('No full-run checkpoint exists.');
  const active=(await api('/runs')).filter(r=>['running','queued'].includes(r.status));
  if(active.length)throw Error('A research job is active; no concurrent full run will be started.');
  const profile=(await api('/profiles')).find(p=>p.name==='IT consulting');
  const area=(await api('/areas?q=Berlin&kind=municipality')).find(a=>a.name==='Berlin');
  if(!profile||!area)throw Error('Existing consulting profile and Berlin geometry required.');
  run=await api('/runs',{title:'Release acceptance · Berlin · 500 / 200',country:'DE',geography_mode:'municipality',area_ids:[area.id],profile_ids:[profile.id],
    legal_forms:['GmbH','UG (haftungsbeschränkt)','AG','OHG','KG','GmbH & Co. KG','e.K.'],max_candidates:500,target_results:500,max_pages:6,max_websites:200,include_review:true,refresh:false,source:'both'});
  fs.writeFileSync(checkpoint,JSON.stringify({id:run.id},null,2));
}
console.log(JSON.stringify({id:run.id,config:run.config,checkpoint},null,2));
for(let i=0;i<7500;i++){
  run=await api('/runs/'+run.id);
  if(i%20===0)console.log(JSON.stringify({status:run.status,phase:run.phase,counters:run.counters,error:run.error}));
  fs.writeFileSync(`${folder}/${key}-progress.json`,JSON.stringify(run,null,2));
  if(!['queued','running'].includes(run.status))break;
  await new Promise(r=>setTimeout(r,1500));
}
if(['queued','running'].includes(run.status))throw Error('Polling deadline reached; use -Resume, do not launch a new run.');
const rows=[],candidates=[];
for(const outcome of ['qualified','needs_review','excluded'])for(let offset=0;offset<=1000;offset+=10){const page=await api(`/runs/${run.id}/results?outcome=${outcome}&offset=${offset}`);rows.push(...page);if(page.length<10)break;}
for(let offset=0;offset<=2000;offset+=50){const page=await api(`/runs/${run.id}/candidates?offset=${offset}`);candidates.push(...page);if(page.length<50)break;}
let exp=await api('/runs/'+run.id+'/export',{});
for(let i=0;i<90&&exp.status!=='ready';i++){await new Promise(r=>setTimeout(r,1000));exp=await api('/runs/'+run.id+'/export',{});}
let workbook;
if(exp.url){const r=await fetch(base+exp.url,{headers:{cookie}});const bytes=Buffer.from(await r.arrayBuffer());
  workbook={status:r.status,bytes:bytes.length,zip_header:bytes.subarray(0,2).toString()};
  if(!r.ok||workbook.zip_header!=='PK')throw Error('Workbook download failed.');
  fs.writeFileSync(`${folder}/${key}.xlsx`,bytes);
}else throw Error('Export did not become ready.');
fs.writeFileSync(`${folder}/${key}.json`,JSON.stringify({run,rows,candidates,workbook},null,2));
console.log(JSON.stringify({id:run.id,status:run.status,counters:run.counters,quality:run.quality,assessments:run.assessments},null,2));
if(!['completed','completed_with_warnings'].includes(run.status))process.exitCode=1;
