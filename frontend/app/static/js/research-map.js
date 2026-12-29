"use strict";
window.setupResearch = (state, selectArea) => {
  const id=k=>document.getElementById(k), map=state.map;
  const source=id("market-source"), layer=id("supply-points"), note=id("supply-note");
  const url=new URLSearchParams(location.search);
  const fmt=v=>v==null?"—":v.toLocaleString("vi-VN");
  if(!window.APP_CONFIG.project && ["osm","merged","strict"].includes(url.get("supply"))) source.value=url.get("supply");
  let ward=/^\d{5}$/.test(url.get("ward"))?url.get("ward"):"", version=0, locationVersion=0, marker, current=[];
  const cache=new Map();
  async function get(path, body){
    const r=await fetch("/api/v1/"+path,body?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{});
    if(!r.ok) throw Error();
    return r.json();
  }
  function dashboard(supply){
    if(!cache.has(supply))cache.set(supply,get("studio/dashboard",{category:"cafe",supply}).catch(e=>{cache.delete(supply);throw e;}));
    return cache.get(supply);
  }
  function draw(){
    if(!map || !state.ready)return;
    const data={type:"FeatureCollection",features:current.map(([x,y,name,code,flag,src])=>({
      type:"Feature",geometry:{type:"Point",coordinates:[x,y]},
      properties:{name,flag,src,code,colour:layer.value==="alleys"?"#7242be":flag?"#c65412":"#08785f"}
    }))};
    if(map.getSource("research")){map.getSource("research").setData(data);return;}
    map.addSource("research",{type:"geojson",data,cluster:true,clusterRadius:34,clusterMaxZoom:14});
    map.addLayer({id:"research",type:"circle",source:"research",paint:{
      "circle-color":["case",["has","point_count"],"#12456b",["get","colour"]],
      "circle-radius":["case",["has","point_count"],11,6],"circle-stroke-width":1.5,"circle-stroke-color":"#fff"}});
  }
  if(map){
    map.on("load",draw);
    map.on("style.load",()=>setTimeout(draw,100));
    map.on("click","research",e=>{
      if(state.drawing || state.picking)return;
      const f=e.features[0], p=f.properties;
      if(p.point_count){
        note.textContent=fmt(p.point_count)+" điểm trong cụm.";
        map.easeTo({center:f.geometry.coordinates,zoom:Math.min(17,map.getZoom()+2)});return;
      }
      note.textContent=p.name+" · "+p.code+" · "+(layer.value==="alleys"
        ?p.flag+" hồ sơ theo ngõ · "+fmt(p.src)+" bản ghi kinh doanh trong khoảng 100 m quanh cửa ngõ. Không phải trụ sở."
        :(p.src==="osm"?"OSM":"Nguồn bổ sung")+(p.flag?" · nghi trùng":""));
    });
  } else {
    layer.disabled=true;
    note.textContent="Dùng WeMap SDK để xem lớp điểm nghiên cứu.";
  }
  async function update(){
    const seq=++version, supply=source.value, kind=layer.value;
    id("ward-study").href="/studio?"+new URLSearchParams({ward,supply})+"#demand";
    const card=id("map-insight");
    card.textContent="";
    if(ward)dashboard(supply).then(d=>{
      const r=d.wards.find(w=>w.ward===ward);
      if(seq!==version||!r)return;
      card.textContent=r.name+" · "+(r.competitors==null?"chưa ghi nhận quán cà phê, có thể do thiếu dữ liệu":fmt(r.competitors)+" điểm cà phê · "+fmt(r.per_10k)+"/10.000 dân")+" · "+fmt(r.density)+" dân/km². "+
        (r.audience||"Thiếu chỉ báo")+" · "+r.confidence+". "+r.advice+".";
    }).catch(()=>{if(seq===version)card.textContent="Chưa tải được dữ liệu cạnh tranh.";});
    if(!map)return;
    current=[];draw();
    if(!kind){note.textContent="Lớp POI gốc dùng OSM. Nguồn chọn ở trên áp dụng cho cà phê trong lớp nghiên cứu và vùng phục vụ.";return;}
    note.textContent="Đang tải điểm…";
    try{
      const res=await get("studio/points?"+new URLSearchParams({layer:kind,supply,ward}));
      if(seq!==version)return;
      if(!res.available)throw Error();
      current=res.points;
      draw();
      note.textContent=fmt(current.length)+(kind==="cafe"?" điểm cà phê · Cam là nghi trùng, xanh là các điểm còn lại.":" lối vào ngõ · Chọn mốc tím để xem kinh doanh lân cận.")+
        (ward?" · Theo địa bàn đã chọn.":" · Toàn thành phố.");
    }catch{if(seq===version)note.textContent="Thiếu gói dữ liệu hoặc chưa thể vẽ lớp.";}
  }
  id("aliases").onsubmit=async e=>{
    e.preventDefault();
    const box=id("alias-list"), q=e.target.elements.former.value.trim();
    box.textContent="Đang đối chiếu…";
    try{
      const data=await get("regions/aliases?"+new URLSearchParams({q}));
      box.textContent=data.results.length?"":"Chưa có đối chiếu.";
      for(const r of data.results){
        const b=document.createElement("button");
        b.className="btn small";
        b.textContent=r.former+" · "+r.district+" → "+r.ward;
        b.onclick=()=>{
          if(id("area-level").value!=="xa_phuong"){
            id("area-level").value="xa_phuong";
            id("area-level").dispatchEvent(new Event("change"));
          }
          selectArea(r.ward,{fly:true});
        };
        box.append(b);
      }
    }catch{box.textContent="Thiếu dữ liệu địa danh cũ.";}
  };
  layer.onchange=()=>{
    if(layer.value){
      const enabled=id("market-enabled");
      if(enabled.checked)enabled.click();
      if(layer.value==="cafe"){
        const cafe=document.querySelector('[name="cat"][value="cafe"]');
        if(cafe?.checked)cafe.click();
      }
    }
    update();
  };
  source.onchange=()=>{
    for(const form of ["site-recs-form","site-zones-form"])window.htmx?.trigger(id(form),"htmx:abort");
    id("site-zones").replaceChildren();
    id("site-recs").replaceChildren();
    document.dispatchEvent(new Event("supply-reset"));
    update();
  };
  document.addEventListener("research-ward",e=>{
    const next=/^\d{5}$/.test(e.detail)?e.detail:"";
    if(next!==ward){ward=next;update();}
  });
  document.addEventListener("point-a",async e=>{
    const seq=++locationVersion, box=id("rings");
    box.textContent="";
    if(!e.detail)return;
    const [lng,lat]=e.detail;
    try{
      const d=await get("locations/analyze",{lng,lat});
      if(seq!==locationVersion)return;
      document.dispatchEvent(new CustomEvent("point-rings",{detail:d.rings}));
      box.textContent="Khoảng cách thẳng · "+d.rings.map(r=>r.radius_m+" m có "+fmt(r.counts.cafe||0)+" điểm cà phê OSM, "+fmt(Math.round(r.road_length_m))+" m đường").join(" · ")+". Vùng chồng lấn, không cộng.";
    }catch{if(seq===locationVersion)box.textContent="Không có dữ liệu theo bán kính tại điểm A.";}
  });
  document.addEventListener("click",e=>{
    const b=e.target.closest("[data-place]");
    if(!b)return;
    const x=Number(b.dataset.lng), y=Number(b.dataset.lat);
    if(!Number.isFinite(x)||!Number.isFinite(y)){
      if(b.dataset.place==="company")location.href="/studio?firm="+encodeURIComponent(b.dataset.code)+"#review";
      return;
    }
    id("search-results").replaceChildren();
    if(state.local)state.local.focusPoint(x,y,true);
    if(map){
      marker?.remove();
      const pin=document.createElement("button");
      pin.className="site-pin a";pin.textContent="◎";pin.title=b.textContent;
      marker=new window.wemapgl.Marker({element:pin}).setLngLat([x,y]).addTo(map);
      map.easeTo({center:[x,y],zoom:17});
    }
    if(b.dataset.place==="company"){
      id("market-panel").open=true;
      id("market-link").href="/studio?firm="+encodeURIComponent(b.dataset.code)+"#review";
      id("market-link").textContent="Tra hồ sơ "+b.dataset.code;
    }
  });
  update();
};
