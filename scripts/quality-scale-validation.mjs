// Actual authenticated production research. Cities run sequentially.
import fs from 'node:fs';
const input=JSON.parse(fs.readFileSync(0,'utf8')),base=input.base||'http://localhost:3100';
const folder='data/quality-scale-validation';fs.mkdirSync(folder,{recursive:true});
let cookie='',csrf='';
async function api(path,body){
  const r=await fetch(base+'/api'+path,{method:body?'POST':'GET',headers:{'content-type':'application/json',cookie,'x-csrf-token':csrf},body:body?JSON.stringify(body):undefined});
  const sc=r.headers.get('set-cookie');if(sc)cookie=sc.split(';')[0];const j=await r.json();if(!r.ok)throw Error(JSON.stringify(j));return j;
}
csrf=(await api('/auth/login',{username:input.username,password:input.password})).csrf;
const profile=(await api('/profiles')).find(p=>p.name==='IT consulting');if(!profile)throw Error('Saved IT consulting profile required');
for(const [key,name] of [['berlin','Berlin'],['hamburg','Hamburg'],['munich','München']]){
  try {
    const area=(await api('/areas?q='+encodeURIComponent(name)+'&kind=municipality')).find(a=>a.name===name);if(!area)throw Error('Imported municipality missing: '+name);
    const outputKey=key+(input.revalidate?'-corrected':'');
    const checkpoint=`${folder}/${outputKey}-run.json`;let run;
    if(input.revalidate&&!fs.existsSync(checkpoint))throw Error('Missing frozen-cohort revalidation checkpoint; refusing to create a fresh crawl.');
    if((input.resume||input.revalidate)&&fs.existsSync(checkpoint))run=await api('/runs/'+JSON.parse(fs.readFileSync(checkpoint)).id);
    else {
      run=await api('/runs',{title:`Quality and scale · ${name}`,country:'DE',geography_mode:'municipality',area_ids:[area.id],profile_ids:[profile.id],legal_forms:['GmbH','UG (haftungsbeschränkt)','AG','OHG','KG','GmbH & Co. KG','e.K.'],max_candidates:200,target_results:200,max_pages:6,max_websites:80,include_review:true,refresh:true,source:'both'});
      fs.writeFileSync(checkpoint,JSON.stringify({id:run.id},null,2));
    }
    console.log(JSON.stringify({city:name,id:run.id,limits:{processing:200,websites:80,pages:6},refresh:run.config.refresh,retained_evidence_only:!!input.revalidate}));
    for(let i=0;i<3700;i++){
      run=await api('/runs/'+run.id);
      if(i%15===0)console.log(JSON.stringify({city:name,status:run.status,phase:run.phase,counters:run.counters,error:run.error}));
      if(!['queued','running'].includes(run.status))break;
      await new Promise(r=>setTimeout(r,2000));
    }
    const rows=[],candidates=[];
    for(const outcome of ['qualified','needs_review','excluded'])for(let offset=0;offset<1000;offset+=10){const page=await api(`/runs/${run.id}/results?outcome=${outcome}&offset=${offset}`);rows.push(...page);if(page.length<10)break;}
    for(let offset=0;offset<=2000;offset+=50){const page=await api(`/runs/${run.id}/candidates?offset=${offset}`);candidates.push(...page);if(page.length<50)break;}
    let exp=await api('/runs/'+run.id+'/export',{});
    for(let i=0;i<60&&exp.status!=='ready';i++){await new Promise(r=>setTimeout(r,1000));exp=await api('/runs/'+run.id+'/export',{});}
    let workbook;
    if(exp.url){const r=await fetch(base+exp.url,{headers:{cookie}});const bytes=Buffer.from(await r.arrayBuffer());workbook={status:r.status,bytes:bytes.length,zip_header:bytes.subarray(0,2).toString()};if(!r.ok||workbook.zip_header!=='PK')throw Error('Invalid XLSX');fs.writeFileSync(`${folder}/${outputKey}.xlsx`,bytes);}
    fs.writeFileSync(`${folder}/${outputKey}.json`,JSON.stringify({run,rows,candidates,workbook},null,2));
    console.log(JSON.stringify({city:name,id:run.id,status:run.status,counters:run.counters,quality:run.quality}));
    if(!['completed','completed_with_warnings'].includes(run.status))process.exitCode=1;
  } catch(e){
    fs.writeFileSync(`${folder}/${key}-failure.json`,JSON.stringify({city:name,error:e.message},null,2));console.log(JSON.stringify({city:name,error:e.message}));process.exitCode=1;
  }
}
