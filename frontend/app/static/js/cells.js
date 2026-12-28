"use strict";
(()=>{
 const by=k=>document.getElementById("cg-"+k);
 const cell=by("cell"), school=by("school"), max=by("max"), svg=by("svg"), saved=by("saved");
 let data,loading=false;
 // Hàm lưu, mở dự án dùng chung nằm ở studio.js (nạp trước)
 let entries=[],wanted=LINK.cell?{id:LINK.cell,school:0,max:"100"}:null;
 async function list(){
   let mine=[];
   try{mine=(await accountProjects("grid")).map(p=>({id:p.content.cell,school:p.content.school,max:p.content.max_other??"",label:p.name}));}
   catch(err){by("message").textContent=err.message;}
   entries=[...mine,...localGrid().map(p=>({...p,label:p.id+(signedIn?" (trên máy này)":"")}))];
   saved.replaceChildren(new Option("Mở phương án…",""),...entries.map((p,i)=>new Option(p.label+" · "+p.school+" m · ≤ "+(p.max===""?100:p.max),i)));
 }
 function open(p){max.value=p.max;school.value=p.school;draw(p.id);}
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
   cell.replaceChildren(...hits.map(c=>new Option(c.id+" · "+fmt(c.score),c.id)));
   if(picked)cell.value=picked.id;
   const rings=c=>c.geometry.type==="Polygon"?[c.geometry.coordinates[0]]:c.geometry.coordinates.map(poly=>poly[0]);
   const pts=rows.flatMap(rings).flat(), xs=pts.map(p=>p[0]), ys=pts.map(p=>p[1]);
   const west=Math.min(...xs),north=Math.max(...ys),scale=Math.min(470/((Math.max(...xs)-west)*.934),450/(north-Math.min(...ys)));
   svg.replaceChildren();
   for(const c of rows){
     const path=document.createElementNS("http://www.w3.org/2000/svg","path");
     path.setAttribute("d",rings(c).map(r=>"M"+r.map(([x,y])=>[15+(x-west)*scale*.934,15+(north-y)*scale].join(",")).join("L")+"Z").join(" "));
     path.setAttribute("fill",!hits.includes(c)?"#fafafa":c.score==null?"#ced5d6":"hsl(165,38%,"+(94-c.score*.64)+"%)");
     path.setAttribute("stroke",picked===c?"#b5482f":"#5b6962");
     path.setAttribute("stroke-width",picked===c?4:.8);
     if(c.confidence!=="Tham khảo")path.setAttribute("stroke-dasharray","3 2");
     if(hits.includes(c)){path.style.cursor="pointer";path.onclick=()=>draw(c.id);}
     svg.append(path);
   }
   by("state").textContent=hits.length?hits.length+" / "+rows.length+" ô phù hợp":"Không có ô phù hợp. Hãy nới điều kiện.";
   by("save").disabled=!picked;
   by("pdf").href="/api/v1/coffee/report.pdf"+(picked?"?cell="+encodeURIComponent(picked.id):"");
   by("map").hidden=!picked;
   if(picked)by("map").href=mapLink("",{cell:picked.id}).href;
   by("score").textContent=picked?"Điểm "+fmt(picked.score)+" · "+picked.confidence:"";
   by("parts").textContent=picked?.parts?.length?"Gồm: "+picked.parts.map(p=>p.label+" "+fmt(p.points)+"/"+p.max).join(", ")+" điểm.":"";
   by("detail").textContent=picked?picked.near+" điểm hút khách trong 400 m · "+picked.other+" quán ngoài mẫu chuỗi · Trường gần nhất "+(picked.school==null?"chưa rõ":picked.school+" m"):"";
   by("near").replaceChildren(...(picked?.nearest||[]).map(a=>{const li=document.createElement("li");li.textContent=a.name+" · "+a.distance+" m";return li;}));
 }
 by("save").onclick=async()=>{if(!cell.value)return;
   const p={id:cell.value,school:school.value,max:max.value};
   try{
     if(signedIn)await saveProject("Ô "+p.id+", Cầu Giấy",gridContent(p));
     else localStorage.setItem(gridKey,JSON.stringify([p,...localGrid().filter(v=>JSON.stringify(v)!==JSON.stringify(p))].slice(0,20)));
     await list();
     by("message").textContent="Đã lưu "+p.id+(signedIn?" vào tài khoản.":" trên trình duyệt này.");
   }catch(err){by("message").textContent=signedIn?err.message:"Trình duyệt không cho phép lưu.";}
 };
 saved.onchange=()=>{const p=entries[saved.value];if(p)open(p);};
 document.addEventListener("projects-changed",list);
 document.addEventListener("open-grid",e=>{
   wanted={id:e.detail.cell,school:e.detail.school,max:e.detail.max_other??""};
   trigger.click();
   if(data){open(wanted);wanted=null;}
 });
 max.oninput=school.onchange=()=>draw(cell.value);
 cell.onchange=()=>draw(cell.value);
 async function load(){
   if(data||loading)return;
   loading=true;
   try{
    const res=await fetch("/api/v1/coffee/grid");
    if(!res.ok)throw Error();
    data=await res.json();list();draw();
    if(wanted){open(wanted);wanted=null;if(LINK.cell)document.getElementById("cg-study").scrollIntoView();}
    const h=data.holdout;
    const caution=h.sample && h.hit_pct<=h.area_pct ? "Tỷ lệ điểm quan sát không vượt tỷ trọng diện tích. " : "";
    by("check").textContent=caution+"Nhóm "+h.top+" ô đầu trong "+h.ranked+" ô đủ dữ liệu chứa "+h.hits+"/"+h.sample+" điểm chuỗi. Tỷ lệ "+fmt(h.hit_pct)+"% so với "+fmt(h.area_pct)+"% diện tích phường. Mẫu nhỏ, chưa chứng minh khả năng sinh lời.";
   }catch{data=null;by("state").textContent="Không đọc được lưới. Kiểm tra gói dữ liệu rồi mở lại tab.";}
   finally{loading=false;}
 }
 const trigger=document.querySelector('[data-tab="demand"]');
 trigger.addEventListener("click",load);
 const demand=document.getElementById("demand");
 new MutationObserver(()=>{if(!demand.hidden)load();}).observe(demand,{attributes:true,attributeFilter:["hidden"]});
 if(location.hash==="#demand")trigger.click();
})();
