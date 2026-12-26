import{put,get,list}from'@vercel/blob';import{readFile,writeFile,mkdir}from'node:fs/promises';import{dirname}from'node:path';
const [,,action,...args]=process.argv;const pub=process.env.BLOB_READ_WRITE_TOKEN,priv=process.env.PRIVATE_READ_WRITE_TOKEN;
if(!pub||!priv)throw new Error('Both Blob tokens are required');
async function download(path,file,token,access){const blob=await get(path,{access,token,useCache:false});if(!blob)return false;await mkdir(dirname(file),{recursive:true});await writeFile(file,Buffer.from(await new Response(blob.stream).arrayBuffer()));return true}
if(action==='pull'){for(const [remote,local] of [['private/bdl_nba.sqlite','bdl_nba.sqlite'],['private/minutes_model.pkl','minutes_model.pkl']])await download(remote,local,priv,'private')}
else if(action==='pull-history'){await download('results/history.json','publish/results/history.json',pub,'public');if(args[0])await download(`slates/${args[0]}/predictions.json`,`publish/slates/${args[0]}/predictions.json`,pub,'public')}
else if(action==='pull-meta'){const [date]=args;await download(`slates/${date}/meta.json`,`publish/slates/${date}/meta.json`,pub,'public')}
else if(action==='pull-board'){
  const [date]=args;
  for(const name of ['predictions','players','games']){
    const path=`slates/${date}/${name}.json`;
    await download(path,`publish/${path}`,pub,'public');
  }
}
else if(action==='pull-slate'){const [date]=args;await download(`slates/${date}/predictions.json`,`publish/slates/${date}/predictions.json`,pub,'public')}
else if(action==='pull-calibration'){
  const [date]=args;
  if(!/^\d{4}-\d{2}-\d{2}$/.test(date))throw new Error('Expected a calibration date');
  let cursor;
  do{
    const page=await list({prefix:`private/out/calibration/${date}_`,token:priv,cursor});
    for(const {pathname} of page.blobs)await download(pathname,pathname.replace(/^private\//,''),priv,'private');
    if(!page.hasMore)break;
    cursor=page.cursor;
  }while(cursor);
}
else if(action==='pull-price-snapshots'){
  const [date]=args;
  if(!/^\d{4}-\d{2}-\d{2}$/.test(date))throw new Error('Expected a snapshot date');
  let cursor;
  do{
    const page=await list({prefix:`private/out/price-snapshots/${date}_`,token:priv,cursor});
    for(const {pathname} of page.blobs)await download(pathname,pathname.replace(/^private\//,''),priv,'private');
    if(!page.hasMore)break;
    cursor=page.cursor;
  }while(cursor);
}
else if(action==='push-private'){for(const file of args)await put(`private/${file}`,await readFile(file),{access:'private',allowOverwrite:true,addRandomSuffix:false,token:priv});}
else if(action==='push-public'){for(const file of args)await put(file.replace(/^publish\//,''),await readFile(file),{access:'public',allowOverwrite:true,addRandomSuffix:false,token:pub,contentType:'application/json'});}
else throw new Error('Unknown action');
