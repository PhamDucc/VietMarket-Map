"use strict";
window.customerResearch = (() => {
  const id = k => document.getElementById("cr-"+k);
  const format = n => n == null ? "Chưa đủ dữ liệu" : n.toLocaleString("vi-VN",{maximumFractionDigits:2});
  function node(tag, text, cls) {
    const e=document.createElement(tag);
    if(text!=null)e.textContent=text;
    if(cls)e.className=cls;
    return e;
  }
  function source(title,url){
    const a=node("a",title+" ↗");
    if(/^https:\/\//.test(url)){a.href=url;a.rel="noopener noreferrer";a.target="_blank";}
    return a;
  }
  function bar(label,value,max){
    const row=node("div",null,"cr-row"), meter=node("meter");
    meter.max=max; meter.value=value; meter.setAttribute("aria-label",label);
    row.append(node("span",label),meter,node("strong",format(value)));
    return row;
  }
  let research,detail;
  function orders(t){
    id("transactions").hidden=!t;
    if(!t)return;
    const panel=id("receipts");
    panel.replaceChildren(node("p",t.scope),source("Mẫu hóa đơn",t.receipt_url));
    const list=node("div",null,"cr-list");
    const pick=id("basket");
    pick.replaceChildren();
    t.baskets.forEach((r,i)=>{
      const item=node("article");
      item.append(node("strong",r.label),node("p",format(r.share_pct)+"% số đơn"),node("p",format(r.mean_vnd)+" đ/hóa đơn"));
      list.append(item);
      pick.add(new Option(r.label,String(i)));
    });
    panel.append(list,source("Cơ cấu và giá trị hóa đơn · tr. 11–12",t.basket_url),
      node("p","Chi tiêu trung bình mỗi khách "+format(t.per_guest_vnd)+" đ · "+format(t.promotion_pct)+"% giao dịch dùng ưu đãi."),
      source("Chi tiêu và ưu đãi · tr. 9",t.summary_url),node("p",t.limits,"cr-note"));
    pick.onchange=()=>{
      const r=t.baskets[Number(pick.value)], base=t.baskets[0];
      const delta=r.mean_vnd-base.mean_vnd;
      id("basket-result").textContent=r.label+" · "+format(r.share_pct)+"% số đơn. "+
        (delta?"Trung bình "+(delta>0?"cao":"thấp")+" hơn đơn chỉ đồ uống "+format(Math.abs(delta))+" đ.":"Dùng làm mốc so sánh.");
    };
    pick.value="1";pick.onchange();
    const local=id("delivery");
    local.replaceChildren(node("h4","Đơn giao hàng tại Hà Nội · GoFood"));
    for(const row of t.delivery){
      const p=node("p");
      p.append(source(row.publisher+" · "+row.period,row.url),node("br"),node("span",row.findings));
      local.append(p);
    }
    local.append(node("p",t.delivery_limit,"cr-note"),
      node("strong","Gợi ý thử nghiệm · Giữ lựa chọn mua lẻ, cho phép thêm món ăn và đối chiếu cả đối thủ bán trà khi xem thị trường giao hàng."));
    if(t.sales)renderSales(local,t.sales);
  }
  function renderSales(container,sales){
    const rows=Array.isArray(sales.rows)?sales.rows:[];
    const catOf=r=>r.category||"Khác";
    const venueOf=r=>r.venue||"Chưa rõ chi nhánh";
    const box=node("section",null,"cr-sales");
    box.id="cr-sales";
    box.setAttribute("aria-label","Lượt bán công khai theo món trên beFood Hà Nội");
    box.append(node("h4","Lượt bán công khai theo món · beFood Hà Nội"));
    const tools=node("div",null,"cr-sales-tools");
    const catWrap=node("label","Nhóm đồ uống"), catSelect=node("select",null,"input");
    catSelect.id="cr-sales-category";
    catSelect.add(new Option("Tất cả nhóm đồ uống",""));
    [...new Set(rows.map(catOf))].sort((a,b)=>a.localeCompare(b,"vi"))
      .forEach(c=>catSelect.add(new Option(c,c)));
    catWrap.append(catSelect);
    const venueWrap=node("label","Chi nhánh"), venueSelect=node("select",null,"input");
    venueSelect.id="cr-sales-venue";
    venueSelect.add(new Option("Tất cả chi nhánh",""));
    [...new Set(rows.map(venueOf))].sort((a,b)=>a.localeCompare(b,"vi"))
      .forEach(v=>venueSelect.add(new Option(v,v)));
    venueWrap.append(venueSelect);
    tools.append(catWrap,venueWrap);
    const meta=node("p",null,"cr-sales-meta");
    meta.setAttribute("aria-live","polite");
    const list=node("div",null,"cr-sales-list");
    function paint(){
      const cat=catSelect.value, venue=venueSelect.value;
      const shown=rows.filter(r=>(!cat||catOf(r)===cat)&&(!venue||venueOf(r)===venue));
      const parts=["Đang lọc: "+format(shown.length)+"/"+format(rows.length)+" dòng"];
      if(sales.observed)parts.push("Ghi nhận: "+sales.observed);
      meta.textContent=parts.join(" · ");
      list.replaceChildren();
      if(!shown.length){
        list.append(node("p",rows.length?"Không có món phù hợp với bộ lọc đang chọn.":"Chưa có dữ liệu món bán công khai.","cr-note"));
        return;
      }
      for(const r of shown){
        const card=node("article",null,"cr-sale");
        const head=node("div",null,"cr-sale-head");
        head.append(node("strong",r.item||"Món chưa rõ tên"),node("span",catOf(r),"cr-tag"));
        const stats=node("div",null,"cr-sale-stats");
        const price=typeof r.price_vnd==="number"&&Number.isFinite(r.price_vnd)?format(r.price_vnd)+" đ":"Chưa có giá";
        const sold=typeof r.sold==="number"&&Number.isFinite(r.sold)?format(r.sold)+(r.lower_bound?"+":""):"—";
        const soldNode=node("strong","Đã bán: "+sold,"cr-sold");
        if(r.lower_bound)soldNode.title="Mốc tối thiểu hiển thị công khai";
        stats.append(node("span","Giá: "+price),soldNode);
        const venueLine=node("div",null,"cr-sale-venue");
        const vLabel=venueOf(r);
        venueLine.append(
          node("span","Chi nhánh: "),
          typeof r.url==="string"&&/^https:\/\//.test(r.url)?source(vLabel,r.url):node("span",vLabel)
        );
        card.append(head,stats,venueLine);
        list.append(card);
      }
    }
    catSelect.onchange=paint;
    venueSelect.onchange=paint;
    box.append(tools,meta,list);
    if(sales.note)box.append(node("p",sales.note,"cr-note"));
    container.append(box);
    paint();
  }
  function overview(data,stats,wards){
    research=data;
    if(!data)return;
    if(stats && wards){
      const missing=wards.filter(w=>!w.count).map(w=>w.name);
      id("quality").textContent="Độ phủ cà phê · "+(wards.length-missing.length)+"/"+wards.length+
        " xã/phường có điểm. Sau khi gộp "+format(stats.merged)+" cặp còn "+format(stats.total)+
        " bản ghi, trong đó "+format(stats.uncertain)+" cần đối chiếu."+
        (missing.length?" Chưa ghi nhận ở "+missing.join(", ")+". Thiếu điểm không đồng nghĩa với thiếu đối thủ.":"");
    }
    orders(data.transactions);
    const {reviews:r,validation:v}=data;
    const panel=id("reviews");
    panel.replaceChildren(node("h4","Khách chấm điểm gì?"),
      node("p",r.venues.length+" quán tại Hà Nội · "+r.comments+" bình luận hiển thị trên Foody · thang 10"));
    r.aspects.forEach(a=>panel.append(bar(a.name,a.score,10)));
    const more=node("details");
    more.append(node("summary","Xem điểm từng quán và nguồn"));
    for (const s of r.venues) {
      const line=node("p");
      line.append(source(s.name,s.url),node("br"),node("span",r.aspects.map((a,i)=>a.name+" "+format(s.scores[i])).join(" · ")));
      more.append(line);
    }
    panel.append(node("p",r.limit,"cr-note"),more);
    const test=id("test");
    test.replaceChildren(node("h4","Kiểm tra trên nhiều địa bàn"));
    if(v?.sample){
      test.append(node("p","Tách "+v.sample+" bản ghi có tên khớp bốn chuỗi trước khi xếp hạng. So nhóm "+v.top+" địa bàn dẫn đầu trong "+v.eligible+" địa bàn đủ dữ liệu."),
        bar("Theo mô hình",v.hits,v.sample),bar("Theo mật độ dân số",v.density_hits,v.sample),
        node("p","Tỷ lệ điểm chuỗi trong nhóm đầu là "+format(v.share)+"%. Xếp theo mật độ dân số đạt "+format(100*v.density_hits/v.sample)+"%."),
        node("p","Nhóm này chiếm "+format(v.area_pct)+"% diện tích và "+format(v.population_pct)+"% dân số của các địa bàn được xếp."),
        node("p","Kiểm tra vị trí hiện hữu, không đo doanh thu. Các điểm có thể trùng, mức độ ghi nhận khác nhau giữa trung tâm và ngoại thành.","cr-note"));
      if(v.variants?.length){
        const why=node("details");
        why.append(node("summary","Vì sao mô hình thua cách xếp theo dân số?"),
          node("p","Tính lại với từng phần của điểm, cùng "+v.eligible+" địa bàn và cùng lấy "+v.top+" nơi đầu. Số bản ghi chuỗi trong nhóm đầu:"),
          bar("Theo mô hình",v.hits,v.sample));
        v.variants.forEach(x=>why.append(bar(x.name,x.hits,v.sample)));
        why.append(node("p","Mô hình trừ điểm nơi đã nhiều quán, còn chuỗi lại hay nằm ở những nơi đó. Trọng số vẫn giữ nguyên: mục đích là tìm nơi nên khảo sát, không phải đoán chỗ chuỗi đã mở.","cr-note"));
        test.append(why);
      }
      const details=node("details");
      details.append(node("summary","Xem "+v.eligible+" địa bàn theo hạng thử nghiệm"));
      const list=node("div",null,"cr-scroll");
      v.rows.forEach(row=>list.append(node("p",row.rank+". "+row.name+" · "+row.held+" điểm chuỗi")));
      details.append(list);test.append(details);
    } else test.append(node("p","Thiếu dữ liệu kiểm chứng."));
    const chains=id("chains"), checks=data.chains?.rows||[];
    chains.hidden=!checks.length;
    chains.replaceChildren(node("summary","So sánh từng chuỗi với hai cách xếp đơn giản"));
    chains.append(node("p","Mỗi lượt chỉ tách tên khớp một chuỗi, giữ các chuỗi còn lại. Đếm điểm của chuỗi đã tách trong 20% địa bàn dẫn đầu từng cách xếp. Cùng số địa bàn, ưu tiên mã nhỏ khi bằng điểm."));
    const cases=node("div",null,"cr-list");
    for(const r of checks){
      const card=node("article");
      card.append(node("strong",r.brand),node("p",r.sample+" điểm · top "+r.top+"/"+r.eligible+" địa bàn"),
        bar("Mô hình",r.model,r.sample),bar("Dân/km²",r.density,r.sample),bar("Quán khác/km²",r.supply,r.sample));
      cases.append(card);
    }
    const wins=checks.filter(r=>r.supply>Math.max(r.model,r.density)).length;
    chains.append(node("p","Mật độ quán còn lại dẫn đầu ở "+wins+"/"+checks.length+" phép thử. Chỉ dùng phép so này khi tìm nơi tập trung chuỗi hiện hữu. Mật độ quán cao cũng có thể báo hiệu cạnh tranh mạnh."),cases,node("p","Các chuỗi có thể chọn cùng khu vực. Phép thử đo mức độ trùng vị trí, không đo lợi nhuận.","cr-note"));
    const sources=id("evidence");
    sources.replaceChildren(node("summary","Bằng chứng thứ cấp và cách áp dụng"));
    data.evidence.forEach(s=>{
      const line=node("p");
      line.append(source(s.scope,s.url),node("br"),node("span",s.observation+" "+s.decision));
      sources.append(line);
    });
  }
  function rankAreas(who,kind) {
    const target=id("ranking"), scenarios=research?.scenarios;
    const index=scenarios?.weights.indexOf(Number(id("weight").value));
    const rows=scenarios?.groups[kind]?.[who.key];
    if(!rows?.length || index<0) {
      target.replaceChildren(node("p","Chưa đủ địa bàn tương đồng để tính hạng."));
      return;
    }
    const ranked=[...rows].sort((a,b)=>a.ranks[index]-b.ranks[index]||a.code.localeCompare(b.code));
    const selected=ranked.find(r=>r.code===detail.code);
    const list=node("div",null,"cr-list");
    target.replaceChildren(node("h4","Ưu tiên cho "+who.label.toLowerCase()+" · "+rows.length+" "+kind.toLowerCase()),
      node("p",selected?selected.name+" đứng hạng "+selected.ranks[index]+"/"+rows.length+". So sánh với nhóm dẫn đầu.":"Địa bàn đang chọn thiếu tín hiệu, không xếp hạng. Các địa bàn có thể đối chiếu ở dưới."),list);
    const cards=ranked.slice(0,3);
    if(selected && !cards.includes(selected))cards.push(selected);
    for(const r of cards){
      const card=node("article",null,r===selected?"current":"");
      const btn=node("button",r.ranks[index]+". "+r.name);
      btn.type="button";
      btn.onclick=()=>{
        const ward=document.getElementById("coffee-ward");
        ward.value=r.code;
        ward.dispatchEvent(new Event("change"));
        ward.focus();
      };
      const link=node("a","Xem điểm kinh doanh ↗");
      link.href="/?"+new URLSearchParams({map:document.querySelector(".studio").dataset.mapMode==="offline"?"offline":"local",companies:"off",layer:"outlets",ward:r.code});
      link.target="_blank";link.rel="noopener";
      card.append(btn,node("p",format(r.scores[index])+"/100 · Dải hạng "+Math.min(...r.ranks)+"–"+Math.max(...r.ranks)),
        node("p",format(r.access)+" điểm bổ trợ/km² · "+format(r.population)+" dân/km² · "+format(r.supply)+" quán/10.000 dân"),
        node("p",format(r.uncertain)+"/"+format(r.count)+" bản ghi cần đối chiếu","cr-note"),link);
      list.append(card);
    }
  }
  function draw(){
    if(!detail)return;
    const {personas,balance:b}=detail;
    const who=personas.find(p=>p.key===id("persona").value)||personas[0];
    rankAreas(who,b.kind==="xã"?"Xã":"Phường");
    const a=b.metrics[who.key], c=b.metrics.count;
    const name={office:"văn phòng",education:"giáo dục",transit:"giao thông"}[who.key];
    const profile=id("profile");
    profile.replaceChildren(node("h4",who.moment),node("p","Nhu cầu · "+who.need),node("p","Mong muốn · "+who.want),
      node("strong",who.proposal||"Chưa ghi nhận điểm bổ trợ phù hợp."),node("p","Chỉ số cần có · "+who.metric),
      node("p",who.caveat,"cr-note"));
    const peer=id("peers");
    const message=a.side==null||c.side==null?"Chưa đủ quan sát để so sánh.":a.side>0?
      (c.side<0?"Tín hiệu tiếp cận cao và ít quán trên đầu người. Kiểm tra độ phủ dữ liệu trước khi chọn.":
      "Tín hiệu tiếp cận cao, nguồn cung cũng từ trung vị trở lên. Cần tạo khác biệt."):
      "Chưa có tín hiệu tiếp cận vượt trung vị cho nhóm này.";
    peer.replaceChildren(node("h4","So với trung vị "+b.peers+" "+b.kind+" có dữ liệu"),
      node("p","Điểm "+name+"/km² · "+format(a.value)+" so với "+format(a.reference)),
      node("p","Quán/10.000 dân · "+format(c.value)+" so với "+format(c.reference)),
      node("strong",message),node("p","Giả thuyết theo POI. Mật độ điểm không đo số lượt khách.","cr-note"));
    const record=research?.validation?.rows.find(r=>r.code===detail.code);
    if(record)peer.append(node("p","Sau khi tách chuỗi · hạng "+record.rank+" · "+record.held+" điểm chuỗi."));
    priceFit();
  }
  function priceFit(){
    if(!detail)return;
    const cap=Number(id("budget").value);
    id("cap").textContent=format(cap)+" đ một ly";
    const group=id("drink").value;
    const sample=detail.balance.prices.filter(p=>!group||p.group===group).sort((a,b)=>a.amount-b.amount);
    const matched=sample.filter(p=>p.amount<=cap);
    const next=sample[matched.length];
    id("offer").textContent=matched.length+"/"+sample.length+" món mẫu không quá "+format(cap)+" đ. "+
      (next?"Cần thêm "+format(next.amount-cap)+" đ để đạt mức giá kế tiếp. ":"")+
      "Giá niêm yết của chuỗi, chưa tính khác biệt dung tích, kênh bán và phí giao hàng.";
    const menu=id("menu");
    menu.replaceChildren();
    for(const p of sample){
      const line=node("p");
      line.append(source(p.brand+" · "+p.item,p.url),node("span"," · "+format(p.amount)+" đ · "+
        (p.amount<=cap?"Trong ngân sách":"Vượt "+format(p.amount-cap)+" đ")));
      menu.append(line);
    }
  }
  let localRequest;
  async function localContext(code,signal){
    const line=id("local");
    line.textContent="Đang đối chiếu các lớp bản đồ…";
    const calls=["roads","roads&alley=true","pois","expansion&layer=coverage","expansion&layer=numbered"];
    const counts=await Promise.all(calls.map(async path=>{
      const [route,...filters]=path.split("&");
      try{
        const res=await fetch("/api/v1/"+route+"?"+["limit=1","ward="+encodeURIComponent(code),...filters].join("&"),{signal});
        if(!res.ok)return null;
        return (await res.json()).total;
      }catch{return null;}
    }));
    if(signal.aborted)return;
    const [roads,alleys,pois,sites,matched]=counts.map(format);
    const link=node("a","Xem hồ sơ có mốc trên bản đồ ↗");
    link.href="/?"+new URLSearchParams({map:document.querySelector(".studio").dataset.mapMode==="offline"?"offline":"local",companies:"off",layer:"coverage",ward:code});
    link.target="_blank";link.rel="noopener";
    line.replaceChildren(node("strong","Lớp bản đồ · "+code),node("br"),
      node("span",roads+" đoạn đường giao địa bàn, gồm "+alleys+" đoạn ngõ/ngách · "+pois+" POI · "+sites+" hồ sơ có mốc, gồm "+matched+" đã duyệt hoặc khớp địa chỉ. "),
      link,node("br"),node("span","Các đoạn qua ranh giới có thể xuất hiện ở hai địa bàn. Số đoạn không đo lưu lượng.","cr-note"));
  }
  function select(data,code){
    localRequest?.abort();
    detail=data?.balance && data?.personas?.length ? {...data,code}:null;
    id("root").hidden=!detail;
    if(detail){
      localRequest=new AbortController();
      localContext(code,localRequest.signal);
    }
    draw();
  }
  id("weight").onchange=draw;
  id("persona").onchange=draw;
  id("budget").oninput=priceFit;
  id("drink").onchange=priceFit;
  return {overview, select};
})();
