// Validation inputs only. Expected identity/contact fields are never injected.
import fs from 'node:fs';
const input=JSON.parse(fs.readFileSync(0,'utf8')),base=input.base,folder='data/poleposition-validation';
fs.mkdirSync(folder,{recursive:true});let cookie='',csrf='';
async function api(path,body,optional=false){
  const response=await fetch(base+'/api'+path,{method:body?'POST':'GET',headers:{'content-type':'application/json',cookie,'x-csrf-token':csrf},body:body?JSON.stringify(body):undefined});
  const sc=response.headers.get('set-cookie');if(sc)cookie=sc.split(';')[0];const value=await response.json();
  if(!response.ok){if(optional)return {http_status:response.status,response:value};throw Error(JSON.stringify(value));}return value;
}
csrf=(await api('/auth/login',{username:input.username,password:input.password})).csrf;
const area=(await api('/areas?q=Hannover&kind=municipality')).find(a=>a.name==='Hannover');
if(!area)throw Error('Imported Hannover municipality required.');
let profiles=await api('/profiles');
const specs=[
 {name:'Validation · Marketing agencies',keywords:['Marketingagentur','Marketing-Agentur','Marketingberatung','marketing agency','Online-Marketing','Suchmaschinenoptimierung','SEO','CorporateDesign'],exclusions:[],taxonomy:['marketing_agency','advertising_agency','internet_marketing_service','b2b_marketing_consultant']},
 {name:'Validation · Process automation',keywords:['Prozessautomatisierung','process automation','workflow automation','Automatisierungsberatung','Digitalisierungsberatung','IT-Beratung','IT consulting'],exclusions:[],taxonomy:['automation_service','it_consultant']},
];
const selected=[];
for(const spec of specs){let p=profiles.find(p=>p.name===spec.name);if(!p)p=await api('/profiles',spec);selected.push(p.id);}
fs.writeFileSync(folder+'/profiles.json',JSON.stringify({profiles:specs,area},null,2));
const forms=['GmbH','UG (haftungsbeschränkt)','AG','OHG','KG','GmbH & Co. KG','e.K.'];
async function execute(key,body){
  const checkpoint=`${folder}/${key}-run.json`;let run;
  if(fs.existsSync(checkpoint))run=await api('/runs/'+JSON.parse(fs.readFileSync(checkpoint,'utf8').replace(/^\uFEFF/,'')).id);
  else{run=await api('/runs',{title:'PolePosition validation · '+key,country:'DE',geography_mode:'municipality',area_ids:[area.id],profile_ids:selected,legal_forms:forms,include_review:true,refresh:true,...body});fs.writeFileSync(checkpoint,JSON.stringify({id:run.id},null,2));}
  for(let i=0;i<5000;i++){
    run=await api('/runs/'+run.id);if(i%20===0)console.log(JSON.stringify({key,id:run.id,status:run.status,phase:run.phase,counters:run.counters,error:run.error}));
    if(!['queued','running'].includes(run.status))break;await new Promise(r=>setTimeout(r,1500));
  }
  if(['queued','running'].includes(run.status))throw Error('Run still active; checkpoint retained.');
  const rows=[],candidates=[];
  for(const outcome of ['qualified','needs_review','excluded'])for(let offset=0;offset<=1000;offset+=10){let page=await api(`/runs/${run.id}/results?outcome=${outcome}&offset=${offset}`);rows.push(...page);if(page.length<10)break;}
  for(let offset=0;offset<=2000;offset+=50){let page=await api(`/runs/${run.id}/candidates?offset=${offset}`);candidates.push(...page);if(page.length<50)break;}
  let exp=await api('/runs/'+run.id+'/export',{});
  for(let i=0;i<90&&exp.status!=='ready';i++){await new Promise(r=>setTimeout(r,1000));exp=await api('/runs/'+run.id+'/export',{});}
  let workbook;
  if(exp.url){const response=await fetch(base+exp.url,{headers:{cookie}}),bytes=Buffer.from(await response.arrayBuffer());
    if(!response.ok||bytes.subarray(0,2).toString()!=='PK')throw Error('Workbook download failed.');
    fs.writeFileSync(`${folder}/${key}.xlsx`,bytes);workbook={status:response.status,bytes:bytes.length};}
  const preview=await api('/runs/'+run.id+'/results');
  fs.writeFileSync(`${folder}/${key}.json`,JSON.stringify({run,rows,candidates,preview,workbook},null,2));
  console.log(JSON.stringify({key,status:run.status,counters:run.counters,target_candidates:candidates.filter(c=>/pole.?position/i.test(c.name||'')||c.websites.some(u=>/poleposition/i.test(u))).map(c=>({name:c.name,websites:c.websites,status:c.status,decision:c.processing_decision,source_id:c.source_id}))}));
  if(!['completed','completed_with_warnings'].includes(run.status))throw Error(key+': '+run.status+' '+run.error);
}
if(input.phase==='combined'){
  await execute('final-combined',{source:'csv',csv_text:'name,website\nPolePosition Automation,https://poleposition-automation.de/\nPolePosition Marketing,https://poleposition-marketing.de/\n',max_candidates:2,target_results:2,max_websites:2,max_pages:8});
}else if(input.phase==='impressum'){
  await execute('fixed-supplied-impressum',{source:'csv',csv_text:'name,website\nPolePosition Solutions GmbH,https://polepositionsolutions.de/en/impressum/\n',max_candidates:1,target_results:1,max_websites:1,max_pages:8});
}else if(input.phase==='discovery'){
  // This phase must run before CSV ingestion. No name/domain is in the request.
  const existing=await api('/runs');if(existing.some(r=>['queued','running'].includes(r.status)))throw Error('Another research job is active.');
  const osmProfiles=profiles.filter(p=>['IT consulting','Marketing consulting'].includes(p.name)).map(p=>p.id);
  const osm=await api('/runs',{title:'PolePosition validation · unseeded-osm',country:'DE',source:'osm',geography_mode:'municipality',area_ids:[area.id],profile_ids:osmProfiles,legal_forms:forms,max_candidates:500,target_results:500,max_websites:20,max_pages:6,refresh:true},true);
  fs.writeFileSync(folder+'/osm-preflight.json',JSON.stringify(osm,null,2));
  if(osm.id)throw Error('OSM preflight unexpectedly created a run; inspect it before proceeding.');
  await execute('unseeded-overture',{source:'overture',max_candidates:500,target_results:500,max_websites:20,max_pages:6});
}else if(input.phase==='baseline'||input.phase==='fixed'){
  if(!fs.existsSync(folder+'/unseeded-overture.json'))throw Error('Freeze independent discovery before CSV ingestion.');
  for(const [key,name,url] of [
    ['primary','PolePosition Solutions GmbH','https://polepositionsolutions.de/'],
    ['automation','PolePosition Automation','https://poleposition-automation.de/'],
    ['marketing','PolePosition Marketing','https://poleposition-marketing.de/'],
  ])await execute(input.phase+'-'+key,{source:'csv',csv_text:`name,website\n${name},${url}\n`,max_candidates:1,target_results:1,max_websites:1,max_pages:8});
  await execute(input.phase+'-combined',{source:'csv',csv_text:'name,website\nPolePosition Automation,https://poleposition-automation.de/\nPolePosition Marketing,https://poleposition-marketing.de/\n',max_candidates:2,target_results:2,max_websites:2,max_pages:8});
}else throw Error('Choose discovery, baseline or fixed phase.');
