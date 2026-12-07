const BASE=window.PRINTMANAGER_API||'http://localhost:5000/api/v1';
export async function api(path,options={}){const r=await fetch(BASE+path,{credentials:'include',headers:{'Content-Type':'application/json',...(options.headers||{})},...options});const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(data?.error?.message||`API request failed (${r.status})`);return data;}
