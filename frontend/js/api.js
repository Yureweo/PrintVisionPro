const BASE=window.PRINTMANAGER_API||'http://localhost:5000/api/v1';
let csrfToken=null;
export async function api(path,options={}){
 const method=(options.method||'GET').toUpperCase();
 const headers={'Content-Type':'application/json',...(options.headers||{})};
 if(!['GET','HEAD','OPTIONS'].includes(method)){
  if(!csrfToken){const t=await fetch(BASE+'/csrf-token',{credentials:'include'});if(!t.ok)throw new Error('Could not obtain CSRF token');csrfToken=(await t.json()).csrf_token;}
  headers['X-CSRFToken']=csrfToken;
 }
 const r=await fetch(BASE+path,{credentials:'include',...options,method,headers});
 const data=await r.json().catch(()=>({}));
 if(!r.ok)throw new Error(data?.error?.message||`API request failed (${r.status})`);
 return data;
}
