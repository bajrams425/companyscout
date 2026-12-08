// Explicit, bounded real-data smoke test. Credentials enter through stdin only.
// At most 10 candidates, 5 website attempts, 3 pages per website.
import fs from 'node:fs'
const input=JSON.parse(fs.readFileSync(0,'utf8'))
const base=input.base||'http://localhost:3000'
let cookie='',csrf=''
async function api(path,body){const r=await fetch(base+'/api'+path,{method:body?'POST':'GET',headers:{'content-type':'application/json',cookie,'x-csrf-token':csrf},body:body?JSON.stringify(body):undefined});const sc=r.headers.get('set-cookie');if(sc)cookie=sc.split(';')[0];const j=await r.json();if(!r.ok)throw Error(JSON.stringify(j));return j}
const login=await api('/auth/login',{username:input.username,password:input.password});csrf=login.csrf
const profiles=await api('/profiles')
const selected=profiles.filter(p=>['IT consulting','Business & management consulting','Marketing consulting','Industrial & engineering consulting'].includes(p.name))
if(!selected.length)throw Error('Seed validated profiles first.')
const run=await api('/runs',{title:'Bounded LIVE smoke · Berlin Mitte',country:'DE',geography_mode:'bbox',area_ids:[],bbox:input.bbox||[13.36,52.49,13.43,52.55],profile_ids:selected.map(p=>p.id),legal_forms:['GmbH','UG (haftungsbeschränkt)','AG','OHG','KG','GmbH & Co. KG','e.K.'],max_candidates:10,target_results:10,max_pages:3,max_websites:5,include_review:true,refresh:true,source:'overture'})
console.log('Created live run',run.id)
let status
for(let i=0;i<480;i++){status=await api('/runs/'+run.id);if(i%6===0)console.log(JSON.stringify({status:status.status,phase:status.phase,counters:status.counters}));if(!['queued','running'].includes(status.status))break;await new Promise(r=>setTimeout(r,2500))}
const qualified=await api(`/runs/${run.id}/results?outcome=qualified`),review=await api(`/runs/${run.id}/results?outcome=needs_review`),excluded=await api(`/runs/${run.id}/results?outcome=excluded`)
let exportResult=await api('/runs/'+run.id+'/export',{})
for(let i=0;i<60&&exportResult.status!=='ready';i++){await new Promise(r=>setTimeout(r,1000));exportResult=await api('/runs/'+run.id+'/export',{})}
let workbook=null
if(exportResult.url){const response=await fetch(base+exportResult.url,{headers:{cookie}});const bytes=Buffer.from(await response.arrayBuffer());workbook={http_status:response.status,bytes:bytes.length,zip_header:bytes.subarray(0,2).toString()};fs.mkdirSync('data',{recursive:true});fs.writeFileSync('data/live-smoke.xlsx',bytes)}
const report={run:status,qualified:qualified.map(r=>r.data),needs_review:review.map(r=>r.data),excluded:excluded.map(r=>r.data),export:workbook}
fs.mkdirSync('data',{recursive:true});fs.writeFileSync('data/live-smoke.json',JSON.stringify(report,null,2));console.log(JSON.stringify({run_id:run.id,status:status.status,counters:status.counters,error:status.error,release:status.dataset.release,metrics:status.dataset.metrics,export:workbook},null,2))
