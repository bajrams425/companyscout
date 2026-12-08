// Actual authenticated production runs; no fixture transport or expected facts.
import fs from 'node:fs';
const input=JSON.parse(fs.readFileSync(0,'utf8'));
const base=input.base||'http://localhost:3100';
const folder='data/coverage-validation';fs.mkdirSync(folder,{recursive:true});
let cookie='',csrf='';
async function api(path,body){
  const r=await fetch(base+'/api'+path,{method:body?'POST':'GET',headers:{'content-type':'application/json',cookie,'x-csrf-token':csrf},body:body?JSON.stringify(body):undefined});
  const sc=r.headers.get('set-cookie');if(sc)cookie=sc.split(';')[0];
  const j=await r.json();if(!r.ok)throw Error(JSON.stringify(j));return j;
}
csrf=(await api('/auth/login',{username:input.username,password:input.password})).csrf;
const berlin=(await api('/areas?q=Berlin&kind=municipality')).find(a=>a.name==='Berlin');
const profile=(await api('/profiles')).find(p=>p.name==='IT consulting');
if(!berlin||!profile)throw Error('Imported Berlin and IT consulting profile required');
for(const source of input.sources||['overture','osm','both']){
  if(!['overture','osm','both','field-controls'].includes(source))throw Error('Invalid source');
  const fields=source==='field-controls',limit=fields?3:50,sites=fields?3:20;
  let run;
  const checkpoint=`${folder}/${source}-run.json`;
  if(input.resume&&fs.existsSync(checkpoint))run=await api('/runs/'+JSON.parse(fs.readFileSync(checkpoint)).id);
  else {
    run=await api('/runs',{title:`Berlin IT coverage validation · ${source}`,country:'DE',geography_mode:'municipality',area_ids:[berlin.id],profile_ids:[profile.id],legal_forms:['GmbH','UG (haftungsbeschränkt)','AG','OHG','KG','GmbH & Co. KG','e.K.'],max_candidates:limit,target_results:limit,max_pages:6,max_websites:sites,include_review:true,refresh:true,source:fields?'csv':source,...(fields?{csv_text:'name,website\nONE Business & Technology GmbH,https://www.one-bt.de/\nBederov GmbH,https://bederov.de/\nmindsquare,https://mindsquare.de/\n'}:{})});
    fs.writeFileSync(checkpoint,JSON.stringify({id:run.id},null,2));
  }
  console.log(JSON.stringify({source,run_id:run.id,limits:{selected:limit,websites:sites,pages:6},refresh:true}));
  for(let i=0;i<2100;i++){
    run=await api('/runs/'+run.id);
    if(i%15===0)console.log(JSON.stringify({source,status:run.status,phase:run.phase,counters:run.counters,error:run.error}));
    if(!['queued','running'].includes(run.status))break;
    await new Promise(r=>setTimeout(r,2000));
  }
  const rows=[],candidates=[];
  for(const outcome of ['qualified','needs_review','excluded'])for(let offset=0;offset<1000;offset+=10){const page=await api(`/runs/${run.id}/results?outcome=${outcome}&offset=${offset}`);rows.push(...page);if(page.length<10)break;}
  for(let offset=0;offset<=2000;offset+=50){const page=await api(`/runs/${run.id}/candidates?offset=${offset}`);candidates.push(...page);if(page.length<50)break;}
  let exp=await api('/runs/'+run.id+'/export',{});
  for(let i=0;i<60&&exp.status!=='ready';i++){await new Promise(r=>setTimeout(r,1000));exp=await api('/runs/'+run.id+'/export',{});}
  let workbook;
  if(exp.url){
    const r=await fetch(base+exp.url,{headers:{cookie}});const bytes=Buffer.from(await r.arrayBuffer());
    workbook={status:r.status,bytes:bytes.length,zip_header:bytes.subarray(0,2).toString()};
    if(!r.ok||workbook.zip_header!=='PK')throw Error('Workbook download invalid');
    fs.writeFileSync(`${folder}/${source}.xlsx`,bytes);
  }
  fs.writeFileSync(`${folder}/${source}.json`,JSON.stringify({run,rows,candidates,workbook},null,2));
  console.log(JSON.stringify({source,id:run.id,status:run.status,counters:run.counters,workbook}));
  if(!['completed','completed_with_warnings'].includes(run.status))throw Error('Validation did not complete: '+run.status+' '+run.error);
}
