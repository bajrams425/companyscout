// Real generic city queries. Known-company lookups happen only in the report.
import fs from 'node:fs';
const input=JSON.parse(fs.readFileSync(0,'utf8')),base=input.base,folder='data/discovery-optimisation';
fs.mkdirSync(folder,{recursive:true});let cookie='',csrf='';
async function api(path,body){
  const response=await fetch(base+'/api'+path,{method:body?'POST':'GET',headers:{'content-type':'application/json',cookie,'x-csrf-token':csrf},body:body?JSON.stringify(body):undefined});
  const sc=response.headers.get('set-cookie');if(sc)cookie=sc.split(';')[0];const value=await response.json();
  if(!response.ok)throw Error(response.status+': '+JSON.stringify(value));return value;
}
csrf=(await api('/auth/login',{username:input.username,password:input.password})).csrf;
const frozen=JSON.parse(fs.readFileSync(folder+'/frozen-cohorts.json','utf8'));
const original=frozen.find(r=>r.id===(input.city==='Berlin'?'16df207a-5350-424e-a4d3-2dfc2ed53896':'b96ee598-87dc-41ed-915a-45142faa94e7'));
if(!original)throw Error('Frozen generic city config required.');
const key=input.city==='Berlin'?'berlin-both':'hannover-both',checkpoint=`${folder}/${key}-run.json`;
let run;
if(fs.existsSync(checkpoint)){
  run=await api('/runs/'+JSON.parse(fs.readFileSync(checkpoint,'utf8')).id);
  if(['interrupted','failed','cancelled'].includes(run.status))run=await api(`/runs/${run.id}/retry`,{});
}
else{
  if((await api('/runs')).some(r=>['queued','running'].includes(r.status)))throw Error('Another research job is active.');
  const config=original.config;
  run=await api('/runs',{title:'Discovery optimisation · '+input.city+' · both',country:'DE',source:'both',geography_mode:config.geography_mode,area_ids:config.area_ids,
    profile_ids:config.profiles.map(p=>p.id),legal_forms:config.legal_forms,max_candidates:1000,target_results:1000,max_websites:20,max_pages:6,include_review:true,refresh:false});
  fs.writeFileSync(checkpoint,JSON.stringify({id:run.id},null,2));
}
async function wait(){
  for(let i=0;i<10000;i++){
    run=await api('/runs/'+run.id);
    if(i%30===0)console.log(JSON.stringify({key,id:run.id,status:run.status,counters:run.counters,progress:run.progress,error:run.error}));
    if(!['queued','running'].includes(run.status))break;await new Promise(r=>setTimeout(r,2000));
  }
  if(!['completed','completed_with_warnings'].includes(run.status))throw Error('Run stopped: '+JSON.stringify(run));
}
async function save(){
  const candidates=[],rows=[];
  for(let offset=0;offset<=2000;offset+=50){const batch=await api(`/runs/${run.id}/candidates?offset=${offset}`);candidates.push(...batch);if(batch.length<50)break;}
  for(const outcome of ['qualified','needs_review','excluded'])for(let offset=0;offset<=1000;offset+=10){const batch=await api(`/runs/${run.id}/results?outcome=${outcome}&offset=${offset}`);rows.push(...batch);if(batch.length<10)break;}
  const preview=await api(`/runs/${run.id}/results`);let exp=await api(`/runs/${run.id}/export`,{});
  for(let i=0;i<90&&exp.status!=='ready';i++){await new Promise(r=>setTimeout(r,1000));exp=await api(`/runs/${run.id}/export`,{});}
  if(!exp.url)throw Error('No actual workbook ready.');
  const response=await fetch(base+exp.url,{headers:{cookie}}),bytes=Buffer.from(await response.arrayBuffer());
  if(!response.ok||bytes.subarray(0,2).toString()!=='PK')throw Error('Workbook download failed.');
  const stem=`${key}-${run.counters.websites_attempted||0}`;
  fs.writeFileSync(`${folder}/${stem}.xlsx`,bytes);
  fs.writeFileSync(`${folder}/${stem}.json`,JSON.stringify({run,candidates,rows,preview,workbook:{status:response.status,bytes:bytes.length}},null,2));
  fs.writeFileSync(`${folder}/${key}-latest.json`,JSON.stringify({stem,id:run.id},null,2));
  console.log(JSON.stringify({saved:stem,qualified:run.counters.qualified,remaining:run.progress.remaining}));
}
await wait();await save();
// Cumulative budgets, never overlapping jobs; cache reuse does not consume a
// website attempt. Request ceilings and saved discovery order stay unchanged.
for(const ceiling of (input.city==='Berlin'?[]:[50,100,200,250])){
  if(run.counters.websites_attempted>=ceiling||!run.progress.can_continue)continue;
  run=await api(`/runs/${run.id}/continue`,{additional_candidates:1000,additional_websites:ceiling-(run.counters.websites_attempted||0)});
  await wait();await save();
}
