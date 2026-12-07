import {api} from "./api.js";
const root=()=>document.querySelector("#app-view");
const esc=v=>String(v??"—").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const toast=(m,kind="info")=>{const n=document.createElement("div");n.className="toast "+kind;n.textContent=m;document.querySelector("#toast-region")?.append(n);setTimeout(()=>n.remove(),4500);};
const table=(heads,rows)=>rows.length?'<div class="table-wrap"><table><thead><tr>'+heads.map(x=>'<th>'+esc(x)+'</th>').join("")+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+esc(x)+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>':'<p class="empty-inline">No records found.</p>';
const loading=()=>{root().innerHTML='<div class="panel loading">Loading data…</div>';};
async function users(query=""){
 loading();
 try{
  const x=await api.get("/users?per_page=100"+(query?"&q="+encodeURIComponent(query):""));
  root().innerHTML='<section class="panel"><div class="toolbar"><button class="primary" data-p4="new-user">＋ Create employee</button><input id="p4-user-q" placeholder="Search employees"><button data-p4="search-users">Search</button></div><div class="table-wrap"><table><thead><tr><th>EMPLOYEE</th><th>EMAIL</th><th>DEPARTMENT</th><th>ROLE</th><th>STATUS</th><th>PRINTERS</th><th>ACTIONS</th></tr></thead><tbody>'+
  x.data.map(u=>'<tr><td>'+esc(u.full_name)+'<small>'+esc(u.username)+'</small></td><td>'+esc(u.email)+'</td><td>'+esc(u.department)+'</td><td>'+esc(u.roles.join(", "))+'</td><td>'+ (u.is_active?"Active":"Inactive")+'</td><td>'+u.assigned_printers.length+'</td><td class="actions"><button data-p4="invite" data-id="'+u.id+'">Invite</button><button data-p4="permissions" data-id="'+u.id+'" data-value="'+esc(u.permissions.join(","))+'">Permissions</button><button data-p4="assign" data-id="'+u.id+'">Assign printer</button><button data-p4="unassign" data-id="'+u.id+'">Remove assignment</button><button data-p4="reset2fa" data-id="'+u.id+'">Reset 2FA</button><button data-p4="toggle" data-id="'+u.id+'" data-active="'+u.is_active+'">'+(u.is_active?"Disable":"Enable")+'</button></td></tr>').join("")+
  '</tbody></table></div><p>Invitation tokens are shown once; deliver them through a secure corporate channel.</p></section>';
 }catch(e){root().innerHTML='<section class="panel error-state">'+esc(e.message)+'</section>';}
}
async function notifications(){
 loading();
 try{
  const [x,p]=await Promise.all([api.get("/notifications?per_page=100"),api.get("/notifications/preferences")]);
  root().innerHTML='<section class="panel"><div class="panel-heading"><div><h2>Notifications · '+x.unread_count+' unread</h2></div></div><div class="toolbar"><label><input type="checkbox" id="p4-email" '+(p.data.email?"checked":"")+'> Email</label><label><input type="checkbox" id="p4-slack" '+(p.data.slack?"checked":"")+'> Slack</label><button data-p4="save-prefs">Save preferences</button></div>'+
  (x.data.length?x.data.map(n=>'<article class="notification-row"><div><strong>'+esc(n.title)+'</strong> · '+esc(n.severity)+'<p>'+esc(n.message)+'</p><small>'+new Date(n.created_at).toLocaleString()+' · '+(n.read_at?"Read":"Unread")+'</small></div>'+(n.read_at?"":'<button data-p4="read" data-id="'+n.id+'">Mark read</button>')+'</article>').join(""):'<p class="empty-inline">No notifications yet.</p>')+'</section>';
 }catch(e){root().innerHTML='<section class="panel error-state">'+esc(e.message)+'</section>';}
}
async function activity(){
 loading();
 try{const x=await api.get("/activity?per_page=100");root().innerHTML='<section class="panel"><h2>Audit events · '+x.pagination.total+'</h2>'+table(["TIME","ACTOR","ACTION","ENTITY","METADATA"],x.data.map(n=>[new Date(n.timestamp).toLocaleString(),n.actor,n.action,n.entity_type+" #"+(n.entity_id||""),JSON.stringify(n.metadata)]))+'</section>';}
 catch(e){root().innerHTML='<section class="panel error-state">'+esc(e.message)+'</section>';}
}
async function settings(){
 loading();
 try{
  const x=await api.get("/settings"),v=x.data.values||{},i=x.data.integrations;
  const fields=[["company_name","Company name",v.company_name||""],["timezone","Timezone",v.timezone||"Europe/Kyiv"],["language","Language",v.language||"en"],["monitoring_interval_seconds","Detailed monitoring interval",v.monitoring_interval_seconds??180],["connectivity_interval_seconds","Connectivity interval",v.connectivity_interval_seconds??30],["default_inventory_threshold","Default inventory threshold",v.default_inventory_threshold??0],["refill_deadline_days","Refill deadline (days)",v.refill_deadline_days??14],["maximum_refill_count","Maximum refill count",v.maximum_refill_count??8],["approved_network_ranges","Approved private CIDRs",Array.isArray(v.approved_network_ranges)?v.approved_network_ranges.join(","):v.approved_network_ranges||""]];
  root().innerHTML='<section class="panel"><h2>Application settings</h2><form id="p4-settings">'+fields.map(([n,l,val])=>'<label class="setting-field">'+esc(l)+'<input name="'+n+'" value="'+esc(val)+'"></label>').join("")+'<button class="primary" type="submit">Save settings</button></form></section><section class="panel"><h2>Integrations</h2><p>SMTP: '+(i.smtp.configured?"Configured":"Not configured")+' · Slack: '+(i.slack.configured?"Configured":"Not configured")+'</p><button data-p4="smtp-test">Test SMTP</button><button data-p4="slack-test">Test Slack</button><p>Secrets are server-side environment variables and are never displayed.</p></section>';
 }catch(e){root().innerHTML='<section class="panel error-state">'+esc(e.message)+'</section>';}
}
async function warehouse(){
 loading();
 try{
  const [x,t,a]=await Promise.all([api.get("/dashboard/warehouse"),api.get("/warehouse/thresholds"),api.get("/warehouse/alerts")]);
  root().innerHTML='<section class="panel"><h2>Available stock</h2>'+table(["MODEL","AVAILABLE"],x.data.by_model.map(v=>[v.model,v.quantity]))+'</section><section class="panel"><div class="panel-heading"><h2>Minimum stock thresholds</h2><button data-p4="new-threshold">＋ Add threshold</button></div>'+table(["MODEL","COLOR","MINIMUM"],t.data.map(v=>[v.model,v.color,v.minimum_stock]))+'</section><section class="panel"><h2>Inventory alerts</h2>'+table(["MODEL","COLOR","AVAILABLE","STATUS"],a.data.map(v=>[v.model,v.color,v.available_stock,v.status]))+'</section>';
 }catch(e){root().innerHTML='<section class="panel error-state">'+esc(e.message)+'</section>';}
}
async function render(){
 const route=location.hash.replace(/^#([^?]*).*$/,"$1");
 if(route==="/users")return users();
 if(route==="/notifications")return notifications();
 if(route==="/activity")return activity();
 if(route==="/settings")return settings();
 if(route==="/warehouse")return warehouse();
}
document.addEventListener("click",async ev=>{
 const b=ev.target.closest("[data-p4]");if(!b)return;
 const action=b.dataset.p4,id=b.dataset.id;
 try{
  if(action==="new-user"){
   const username=prompt("Corporate username:");if(!username)return;
   const email=prompt("Corporate email:");if(!email)return;
   const full_name=prompt("Employee full name:");if(!full_name)return;
   await api.post("/users",{username,email,full_name});toast("Employee created. Issue an invitation to activate the account.","success");return users();
  }
  if(action==="search-users"){const q=document.querySelector("#p4-user-q").value;const x=await api.get("/users?per_page=100&q="+encodeURIComponent(q));return usersRender(x);}
  if(action==="invite"){const x=await api.post("/users/"+id+"/invite",{});window.prompt("Copy this one-time invitation token and send it securely:",x.data.token);return;}
  if(action==="permissions"){const value=prompt("Comma-separated permission codes:",b.dataset.value||"");if(value===null)return;await api.put("/users/"+id,{permissions:value.split(",").map(s=>s.trim()).filter(Boolean)});toast("Permissions updated.","success");return users();}
  if(action==="assign"){const printer=prompt("Printer ID:");if(!printer)return;await api.put("/users/"+id+"/printers/"+Number(printer),{});toast("Printer assigned.","success");return users();}
  if(action==="unassign"){const printer=prompt("Printer ID to remove:");if(!printer)return;await api.delete("/users/"+id+"/printers/"+Number(printer));toast("Printer assignment removed.","success");return users();}
  if(action==="reset2fa"){if(!confirm("Invalidate this employee's TOTP and recovery codes?"))return;await api.post("/users/"+id+"/reset-2fa",{});toast("2FA reset; enrollment required at next login.","success");return users();}
  if(action==="toggle"){await api.post("/users/"+id+"/status",{is_active:b.dataset.active!=="true"});return users();}
  if(action==="read"){await api.post("/notifications/"+id+"/read",{});return notifications();}
  if(action==="save-prefs"){await api.put("/notifications/preferences",{email:document.querySelector("#p4-email").checked,slack:document.querySelector("#p4-slack").checked});toast("Preferences saved.","success");return;}
  if(action==="smtp-test"||action==="slack-test"){const channel=action==="smtp-test"?"smtp":"slack";const x=await api.post("/integrations/"+channel+"/test",{});toast(x.data.accepted?"Provider accepted test message.":"Test not accepted: "+(x.data.error_type||"unknown"),x.data.accepted?"success":"error");return;}
  if(action==="new-threshold"){const model=prompt("Cartridge model:");if(!model)return;const color=prompt("Color (black/cyan/magenta/yellow):");if(!color)return;const minimum_stock=Number(prompt("Minimum stock:", "2"));await api.put("/warehouse/thresholds",{model,color,minimum_stock});toast("Threshold saved.","success");return warehouse();}
 }catch(e){toast(e.message,"error");}
});
function usersRender(x){
 root().innerHTML='<section class="panel"><h2>Employee directory</h2>'+table(["EMPLOYEE","EMAIL","DEPARTMENT","STATUS"],x.data.map(u=>[u.full_name,u.email,u.department,u.is_active?"Active":"Inactive"]))+'</section>';
}
document.addEventListener("submit",async ev=>{
 if(ev.target.id!=="p4-settings")return;
 ev.preventDefault();const d=Object.fromEntries(new FormData(ev.target).entries());
 for(const k of ["monitoring_interval_seconds","connectivity_interval_seconds","default_inventory_threshold","refill_deadline_days","maximum_refill_count"])d[k]=Number(d[k]);
 d.approved_network_ranges=d.approved_network_ranges.split(",").map(s=>s.trim()).filter(Boolean);
 try{await api.put("/settings",d);toast("Settings saved.","success");settings();}catch(e){toast(e.message,"error");}
});
window.addEventListener("hashchange",()=>{render();});
render();
