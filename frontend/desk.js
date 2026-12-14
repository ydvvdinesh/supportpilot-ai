"use strict";
const $ = id => document.getElementById(id);
const owners = ["Unassigned","Desk A","Desk B","Desk C","Specialist"];
const priorities = ["Critical","High","Medium","Low"];
const statuses = ["New","In progress","Waiting","Resolved"];
let rows = [], mode = "Inbox", selected, token = "", session = 0;
const tag = (name, text, cls="") => {
  const node = document.createElement(name);
  node.textContent = text;
  node.className = cls;
  return node;
};
const line = (a,b) => {
  const node = tag("div","","line");
  node.append(tag("span",a),tag("span",b));
  return node;
};
const code = r => "SP-" + String(r.id).padStart(4,"0");
const when = iso => new Date(iso).toLocaleString([], {month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"});
const badge = row => tag("span",row.priority,"pill "+row.priority);
const pick = (values, current, label) => {
  const field = tag("label",label);
  const select = tag("select","");
  values.forEach(v => select.add(new Option(v,v,false,v===current)));
  field.append(select);
  return [field,select];
};
owners.forEach(o=>$("assigned").add(new Option(o)));
function lock(){
  session++;
  token=""; rows=[]; selected=null;
  $("desk").hidden=true; $("gate").hidden=false;
  ["list","detail","analytics","metrics"].forEach(id=>$(id).replaceChildren());
  ["count","alerts","message","problem"].forEach(id=>$(id).textContent="");
  $("storage").textContent="Disconnected";
  $("submitQueue").reset(); $("login").reset(); $("intake").close();
  $("search").value=""; $("priority").selectedIndex=0; $("assigned").selectedIndex=0;
}
async function request(method="GET",body,tail=""){
  const stamp=session;
  $("message").textContent=""; $("problem").textContent="";
  try {
    const res=await fetch("/api/inbox"+tail,{method,headers:{Authorization:"Bearer "+token,
      "Content-Type":"application/json"},body:body?JSON.stringify(body):undefined});
    const data=await res.json();
    if(stamp!==session)return;
    if(!res.ok){
      if(res.status===401)lock();
      if(res.status===409)await request();
      $( $("intake").open ? "problem":"message").textContent=data.error || "Cannot update workspace.";
      return;
    }
    rows=data.tickets;
    if(data.added){
      $("submitQueue").reset(); $("intake").close(); selected=data.added[0];
      changeMode("Inbox");
    }
    $("storage").textContent=data.persistent?"Local SQLite":"In memory";
    $("gate").hidden=true; $("desk").hidden=false;
    $("crumb").textContent=data.persistent?"LOCAL / SAVED":"LOCAL / IN MEMORY";
    render();
  }catch{
    $("message").textContent="Unable to load the inbox. Check the local service.";
  }
}
function chart(title, items, property){
  const box=tag("article","");
  box.append(tag("h2",title));
  const counts=new Map();
  items.forEach(r=>counts.set(r[property],(counts.get(r[property])||0)+1));
  if(!items.length)box.append(tag("p","No matching tickets."));
  for(const [name,n] of [...counts].sort((a,b)=>b[1]-a[1])){
    const bar=tag("progress","");
    bar.max=items.length; bar.value=n; bar.setAttribute("aria-label",name);
    box.append(line(name,n+" · "+Math.round(100*n/items.length)+"%"),bar);
  }
  return box;
}
function render(){
  const open=rows.filter(r=>!r.closed), urgent=open.filter(r=>r.escalate);
  $("count").textContent=open.length; $("alerts").textContent=urgent.length;
  $("heading").textContent=mode;
  $("metrics").replaceChildren(...[["Open tickets",open.length],["Overdue",open.filter(r=>r.sla==="overdue").length],
    ["Unassigned",open.filter(r=>r.owner==="Unassigned").length],["Resolved",rows.length-open.length]]
    .map(([label,n])=>{const c=tag("div",label,"card");c.append(tag("b",n));return c;}));
  $("board").hidden=mode==="Analytics"; $("analytics").hidden=mode!=="Analytics";
  if(mode==="Analytics"){
    $("analytics").replaceChildren(chart("Open by team",open,"team"),chart("Owner workload",open,"owner"),
        chart("All statuses",rows,"status"),chart("Open by priority",open,"priority"),
        chart("Open deadlines",open,"sla"),chart("Open sentiment",open,"sentiment"));
    return;
  }
  const source=mode==="Resolved"?rows.filter(r=>r.closed):mode==="Escalations"?urgent:open;
  const needle=$("search").value.trim().toLowerCase();
  const view=source.filter(r=>(!$("priority").selectedIndex || r.priority===$("priority").value)
    && (!$("assigned").selectedIndex || r.owner===$("assigned").value)
    && [code(r),r.summary,r.team].join(" ").toLowerCase().includes(needle))
    .sort((a,b)=>priorities.indexOf(a.priority)-priorities.indexOf(b.priority) ||
      (Date.parse(a.due)||Infinity)-(Date.parse(b.due)||Infinity));
  if(!view.some(r=>r.id===selected))selected=view[0]?.id;
  $("list").replaceChildren(...view.map(r=>{
    const item=tag("button","","ticket"+(r.id===selected?" chosen":""));
    const label=line(code(r)+" · "+r.team,"");
    label.lastChild.replaceWith(badge(r));
    item.append(label,tag("strong",r.summary.split(".")[0]),line(r.status+" · "+r.owner,
      r.sla==="unknown"?"No deadline":r.sla+" · "+when(r.due)));
    item.onclick=()=>{selected=r.id;render();if(innerWidth<=800)$("detail").scrollIntoView();};
    return item;
  }));
  if(!view.length)$("list").append(tag("p",rows.length?"No matching tickets.":"Choose New tickets to start a queue.","empty"));
  detail(view.find(r=>r.id===selected));
}
function detail(r){
  const box=$("detail"); box.replaceChildren();
  if(!r){box.append(tag("p","Select a ticket to review its draft and history."));return;}
  const header=line(code(r)+" / "+r.team,r.review);
  const fields=tag("div","","pair");
  const [ownerField,owner]=pick(owners,r.owner,"Owner");
  const [statusField,status]=pick(statuses,r.status,"Status");
  fields.append(ownerField,statusField);
  const review=tag("input",""); review.type="checkbox";review.checked=r.reviewed;
  const check=tag("label"," Draft reviewed");check.prepend(review);
  const save=tag("button","Save changes","primary");
  save.onclick=async()=>{
    if(status.value==="Resolved"&&(!review.checked||owner.value==="Unassigned")){
      $("message").textContent="Assign an owner and review the draft before resolving.";return;
    }
    save.disabled=true;
    await request("PATCH",{version:r.version,status:status.value,owner:owner.value,reviewed:review.checked},"/"+r.id);
    save.disabled=false;
  };
  const actions=tag("footer","");actions.append(check,save);
  box.append(header,tag("h2",r.summary),tag("p",r.reason+" · "+r.sentiment),fields);
  if(r.duplicate_of)box.append(tag("p","Same message as "+code({id:r.duplicate_of})));
  if(r.knowledge)box.append(tag("p","Knowledge base · "+r.knowledge+" · similarity "+r.knowledge_score));
  if(r.churn_signal)box.append(tag("p","Cancellation signal · review intent"));
  box.append(tag("small","DRAFT REPLY"),tag("blockquote",r.draft),actions);
  const clues=tag("details","");
  clues.append(tag("summary","Evidence · "+r.evidence.length+" matches"),
    tag("p",r.median_hours===null?"Insufficient timing history.":"Historical median: "+r.median_hours+" hours across "+r.timed_cases+" cases."));
  for(const m of r.evidence)clues.append(line("History row "+m.source,"Similarity "+m.score));
  const log=tag("details","");log.append(tag("summary","Activity · "+r.events.length));
  for(const [event,time] of [...r.events].reverse())log.append(line(event,when(time)));
  box.append(clues,log);
}
function changeMode(name){
  mode=name;
  document.querySelectorAll("[data-mode]").forEach(b=>b.classList.toggle("active",b.dataset.mode===name));
  $("search").value="";$("priority").selectedIndex=0;$("assigned").selectedIndex=0;
  if(token)render();
}
document.querySelectorAll("[data-mode]").forEach(b=>b.onclick=()=>{if(token)changeMode(b.dataset.mode)});
$("login").onsubmit=e=>{e.preventDefault();session++;token=$("token").value;$("token").value="";changeMode("Inbox");request();};
$("lock").onclick=lock;
$("refresh").onclick=()=>request();
$("search").oninput=$("priority").onchange=$("assigned").onchange=render;
$("add").onclick=()=>$("intake").showModal();
$("close").onclick=()=>$("intake").close();
$("intake").onclose=()=>{$("submitQueue").reset();$("problem").textContent="";};
$("sample").onclick=()=>{
  $("messages").value=["Checkout fails for every customer","I am locked out of my account",
    "How do I change my avatar?","My laptop edits do not sync","I am frustrated and want to cancel my subscription",
    "The application crashes on startup"].join("\n");
};
$("submitQueue").onsubmit=async e=>{
  e.preventDefault();$("submit").disabled=true;
  try{
    const due_at=$("due").value?new Date($("due").value).toISOString():"";
    const tickets=$("messages").value.split("\n").map(t=>t.trim()).filter(Boolean).map((text,i)=>({id:"Q"+(i+1),text,due_at}));
    const file=$("history").files[0];
    if(file?.size>900000){$("problem").textContent="Use a smaller CSV.";return;}
    await request("POST",{tickets,history_csv:file?await file.text():""});
  }finally{$("submit").disabled=false;}
};
window.addEventListener("pagehide",lock);
