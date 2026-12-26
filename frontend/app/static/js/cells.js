"use strict";
(()=>{
 const by=k=>document.getElementById("cg-"+k);
 const cell=by("cell"), school=by("school"), max=by("max"), svg=by("svg"), saved=by("saved");
 let data,loading=false;
 const key="vietmarket.caugiay.v1";
 const plans=()=>{try{const a=JSON.parse(localStorage.getItem(key));return Array.isArray(a)?a.filter(p=>p&&typeof p.id==="string"):[];}catch{return [];}};
 function list(){
   saved.replaceChildren(new Option("Mở phương án…",""),...plans().map((p,i)=>new Option(p.id+" · "+p.school+" m · ≤ "+p.max,i)));
 }
 function draw(prefer){
   if(!data)return;
   const rows=data.cells;
   if(!rows.length){
     svg.replaceChildren();cell.replaceChildren();by("save").disabled=true;
     by("state").textContent="Chưa có dữ liệu lưới.";return;
   }
   const limit=max.value===""?100:Math.max(0,Number(max.value));
   const hits=rows.filter(c=>c.other<=limit && (!+school.value || (c.school!=null && c.school<=+school.value)));
   const picked=hits.find(c=>c.id===prefer)||hits[0];
   cell.replaceChildren(...hits.map(c=>new Option(c.id+" · "+(c.score??"—"),c.id)));
   if(picked)cell.value=picked.id;
   const rings=c=>c.geometry.type==="Polygon"?[c.geometry.coordinates[0]]:c.geometry.coordinates.map(poly=>poly[0]);
   const pts=rows.flatMap(rings).flat(), xs=pts.map(p=>p[0]), ys=pts.map(p=>p[1]);
   const west=Math.min(...xs),north=Math.max(...ys),scale=Math.min(470/((Math.max(...xs)-west)*.934),450/(north-Math.min(...ys)));
   svg.replaceChildren();
   for(const c of rows){
     const path=document.createElementNS("http://www.w3.org/2000/svg","path");
     path.setAttribute("d",rings(c).map(r=>"M"+r.map(([x,y])=>[15+(x-west)*scale*.934,15+(north-y)*scale].join(",")).join("L")+"Z").join(" "));
     path.setAttribute("fill",!hits.includes(c)?"#fafafa":c.score==null?"#ced5d6":"hsl(166,51%,"+(94-c.score*.64)+"%)");
     path.setAttribute("stroke",picked===c?"#c74b11":"#507777");
     path.setAttribute("stroke-width",picked===c?4:.8);
     if(c.confidence!=="Tham khảo")path.setAttribute("stroke-dasharray","3 2");
     if(hits.includes(c)){path.style.cursor="pointer";path.onclick=()=>draw(c.id);}
     svg.append(path);
   }
   by("state").textContent=hits.length?hits.length+" / "+rows.length+" ô phù hợp":"Không có ô phù hợp. Hãy nới điều kiện.";
   by("save").disabled=!picked;
   by("pdf").href="/api/v1/coffee/report.pdf"+(picked?"?cell="+encodeURIComponent(picked.id):"");
   by("score").textContent=picked?"Điểm "+(picked.score??"—")+" · "+picked.confidence:"";
   by("detail").textContent=picked?picked.near+" điểm hút khách trong 400 m · "+picked.other+" quán ngoài mẫu chuỗi · Trường gần nhất "+(picked.school==null?"chưa rõ":picked.school+" m"):"";
   by("near").replaceChildren(...(picked?.nearest||[]).map(a=>{const li=document.createElement("li");li.textContent=a.name+" · "+a.distance+" m";return li;}));
 }
 by("save").onclick=()=>{if(!cell.value)return;try{
   const p={id:cell.value,school:school.value,max:max.value};
   localStorage.setItem(key,JSON.stringify([p,...plans().filter(v=>JSON.stringify(v)!==JSON.stringify(p))].slice(0,20)));
   list();by("message").textContent="Đã lưu "+p.id+" trên trình duyệt này.";
 }catch{by("message").textContent="Trình duyệt không cho phép lưu."; }};
 saved.onchange=()=>{const p=plans()[saved.value];if(p){max.value=p.max;school.value=p.school;draw(p.id);}};
 max.oninput=school.onchange=()=>draw(cell.value);
 cell.onchange=()=>draw(cell.value);
 async function load(){
   if(data||loading)return;
   loading=true;
   try{
    const res=await fetch("/api/v1/coffee/grid");
    if(!res.ok)throw Error();
    data=await res.json();list();draw();
    const h=data.holdout;
    const caution=h.sample && h.hit_pct<=h.area_pct ? "Tỷ lệ điểm quan sát không vượt tỷ trọng diện tích. " : "";
    by("check").textContent=caution+"Nhóm "+h.top+" ô đầu trong "+h.ranked+" ô đủ dữ liệu chứa "+h.hits+"/"+h.sample+" điểm chuỗi. Tỷ lệ "+h.hit_pct+"% so với "+h.area_pct+"% diện tích phường. Mẫu nhỏ, chưa chứng minh khả năng sinh lời.";
   }catch{data=null;by("state").textContent="Không đọc được lưới. Kiểm tra gói dữ liệu rồi mở lại tab.";}
   finally{loading=false;}
 }
 const trigger=document.querySelector('[data-tab="demand"]');
 trigger.addEventListener("click",load);
 const demand=document.getElementById("demand");
 new MutationObserver(()=>{if(!demand.hidden)load();}).observe(demand,{attributes:true,attributeFilter:["hidden"]});
 if(location.hash==="#demand")trigger.click();
})();
