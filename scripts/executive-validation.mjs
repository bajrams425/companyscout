// Authenticated bounded-run observations and download through the real API.
// Credentials arrive on stdin and are never written to an artifact or logged.
import fs from 'node:fs';
const input=JSON.parse(fs.readFileSync(0,'utf8'));
if(input.revision&&!/^[a-z][a-z0-9-]{1,30}$/.test(input.revision))throw Error('Invalid local validation revision.');
const base=input.base||'http://localhost:3100',folder='data/executive-validation'+(input.revision?'-'+input.revision:'');
fs.mkdirSync(folder,{recursive:true});
const {id}=JSON.parse(fs.readFileSync(folder+'/run.json','utf8'));
let cookie='',csrf='';
async function api(path,body){
  const response=await fetch(base+'/api'+path,{method:body?'POST':'GET',headers:{'content-type':'application/json',cookie,'x-csrf-token':csrf},body:body?JSON.stringify(body):undefined});
  const sc=response.headers.get('set-cookie');if(sc)cookie=sc.split(';')[0];
  const value=await response.json();if(!response.ok)throw Error(response.status+': '+JSON.stringify(value));return value;
}
csrf=(await api('/auth/login',{username:input.username,password:input.password})).csrf;
let run;
for(let i=0;i<600;i++){
  run=await api('/runs/'+id);
  if(i%10===0)console.log(JSON.stringify({id,status:run.status,phase:run.phase,counters:run.counters,error:run.error}));
  if(!['queued','running'].includes(run.status)&&run.phase!=='export')break;
  await new Promise(r=>setTimeout(r,2000));
}
if(!['completed','completed_with_warnings'].includes(run.status))throw Error('Bounded run did not complete: '+JSON.stringify(run));
const rows=[];
for(const outcome of ['qualified','needs_review','excluded']){
  for(let offset=0;offset<20;offset+=10){
    const batch=await api(`/runs/${id}/results?outcome=${outcome}&offset=${offset}`);rows.push(...batch);if(batch.length<10)break;
  }
}
const preview=await api(`/runs/${id}/results`),candidates=await api(`/runs/${id}/candidates`),filters={};
for(const key of ['attributed_email','ceo_director','senior_management'])filters[key]=await api(`/runs/${id}/results?contact_filter=${key}`);
const details=[];for(const row of rows)details.push(await api(`/companies/${row.company_id}?run_id=${id}`));
let exp=await api(`/runs/${id}/export`,{});
for(let i=0;i<60&&exp.status!=='ready';i++){await new Promise(r=>setTimeout(r,1000));exp=await api(`/runs/${id}/export`,{});}
if(!exp.url)throw Error('Actual workbook not ready.');
const response=await fetch(base+exp.url,{headers:{cookie}}),bytes=Buffer.from(await response.arrayBuffer());
if(!response.ok||bytes.subarray(0,2).toString()!=='PK')throw Error('Workbook download failed.');
fs.writeFileSync(folder+'/contacts.xlsx',bytes);
fs.writeFileSync(folder+'/observed.json',JSON.stringify({run,rows,preview,candidates,filters,details,workbook:{bytes:bytes.length,status:response.status}},null,2));
console.log(JSON.stringify({id,status:run.status,qualified:run.counters.qualified,review:run.counters.needs_review,contacts:run.quality,workbook_bytes:bytes.length}));
