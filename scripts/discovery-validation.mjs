// Real authenticated runs only. Input credentials on stdin, never in arguments.
import fs from 'node:fs';
const input=JSON.parse(fs.readFileSync(0,'utf8'));
const phase=input.phase || 'control-baseline';
if(!['control-baseline','control-fixed','overture'].includes(phase))throw Error('Unknown validation phase');
let cookie='',csrf='';
const base=input.base||'http://localhost:3100';
async function api(path,body){
  const r=await fetch(base+'/api'+path,{method:body?'POST':'GET',headers:{'content-type':'application/json',cookie,'x-csrf-token':csrf},body:body?JSON.stringify(body):undefined});
  const sc=r.headers.get('set-cookie');if(sc)cookie=sc.split(';')[0];const j=await r.json();if(!r.ok)throw Error(JSON.stringify(j));return j;
}
csrf=(await api('/auth/login',{username:input.username,password:input.password})).csrf;
const controls=[
  {name:'Neofonie GmbH',website:'https://www.neofonie.de/'},
  {name:'inovex GmbH',website:'https://www.inovex.de/de/'},
  {name:'OPITZ CONSULTING Deutschland GmbH',website:'https://opitz-consulting.com/'},
  {name:'innoQ Deutschland GmbH',website:'https://www.innoq.com/de/'}
];
const names=phase==='overture'?['Berlin']:['Berlin','Karlsruhe','Gummersbach','Monheim am Rhein'];
const selected=[];
for(const name of names){const areas=await api('/areas?kind=municipality&q='+encodeURIComponent(name));const exact=areas.filter(a=>a.name===name);if(exact.length!==1)throw Error('Area ambiguous or missing: '+name);selected.push(exact[0]);}
const profile=(await api('/profiles')).find(p=>p.name==='IT consulting');
if(!profile)throw Error('IT consulting profile unavailable');
const legalForms=phase==='overture'?['GmbH','UG (haftungsbeschränkt)','AG','OHG','KG','GmbH & Co. KG','e.K.']:['GmbH'];
const run=await api('/runs',{title:phase==='overture'?'Controlled LIVE discovery · Berlin IT consulting':'Real GmbH extraction controls · '+phase,country:'DE',geography_mode:'municipality',area_ids:selected.map(a=>a.id),profile_ids:[profile.id],legal_forms:legalForms,max_candidates:phase==='overture'?50:4,target_results:phase==='overture'?50:4,max_pages:6,max_websites:phase==='overture'?20:4,include_review:true,refresh:true,source:phase==='overture'?'overture':'csv',csv_text:phase==='overture'?null:'name,website\n'+controls.map(c=>c.name+','+c.website).join('\n')});
fs.mkdirSync('data/discovery-validation',{recursive:true});
fs.writeFileSync('data/discovery-validation/'+phase+'-run.json',JSON.stringify({id:run.id,controls:phase==='overture'?undefined:controls},null,2));
console.log(JSON.stringify({phase,run_id:run.id,areas:selected.map(a=>a.name),profile:profile.name,limits:{candidates:run.config.max_candidates,websites:run.config.max_websites,pages_per_website:run.config.max_pages,refresh:true}}));
let status;
for(let i=0;i<1800;i++){
  status=await api('/runs/'+run.id);
  if(i%12===0)console.log(JSON.stringify({phase,status:status.status,counters:status.counters,error:status.error}));
  if(!['queued','running'].includes(status.status))break;
  await new Promise(r=>setTimeout(r,2000));
}
const rows=[];
for(const outcome of ['qualified','needs_review','excluded'])for(let offset=0;offset<1000;offset+=10){const page=await api(`/runs/${run.id}/results?outcome=${outcome}&offset=${offset}`);rows.push(...page);if(page.length<10)break;}
let exportResult=await api('/runs/'+run.id+'/export',{});
for(let i=0;i<60&&exportResult.status!=='ready';i++){await new Promise(r=>setTimeout(r,1000));exportResult=await api('/runs/'+run.id+'/export',{});}
let workbook;
if(exportResult.url){const response=await fetch(base+exportResult.url,{headers:{cookie}});const bytes=Buffer.from(await response.arrayBuffer());workbook={status:response.status,bytes:bytes.length,zip_header:bytes.subarray(0,2).toString()};if(!response.ok||workbook.zip_header!=='PK')throw Error('Workbook invalid');fs.writeFileSync(`data/discovery-validation/${phase}.xlsx`,bytes);}
fs.writeFileSync(`data/discovery-validation/${phase}.json`,JSON.stringify({run:status,rows,workbook},null,2));
console.log(JSON.stringify({phase,run_id:run.id,status:status.status,counters:status.counters,error:status.error,workbook},null,2));
if(['failed','interrupted','cancelled'].includes(status.status))process.exitCode=1;
