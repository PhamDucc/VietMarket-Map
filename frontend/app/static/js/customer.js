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
        node("p","Kiểm tra vị trí hiện hữu, không đo doanh thu. Các điểm có thể trùng, mức độ ghi nhận khác nhau giữa trung tâm và ngoại thành.","cr-note"));
      const details=node("details");
      details.append(node("summary","Xem "+v.eligible+" địa bàn theo hạng thử nghiệm"));
      const list=node("div",null,"cr-scroll");
      v.rows.forEach(row=>list.append(node("p",row.rank+". "+row.name+" · "+row.held+" điểm chuỗi")));
      details.append(list);test.append(details);
    } else test.append(node("p","Thiếu dữ liệu kiểm chứng."));
    const sources=id("evidence");
    sources.replaceChildren(node("summary","Bằng chứng thứ cấp và cách áp dụng"));
    data.evidence.forEach(s=>{
      const line=node("p");
      line.append(source(s.scope,s.url),node("br"),node("span",s.observation+" "+s.decision));
      sources.append(line);
    });
  }
  function draw(){
    if(!detail)return;
    const {personas,balance:b}=detail;
    const who=personas.find(p=>p.key===id("persona").value)||personas[0];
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
    const cap=Number(id("budget").value);
    const matched=b.prices.filter(p=>p.amount<=cap);
    id("offer").textContent=matched.length+"/"+b.prices.length+" mức giá niêm yết không quá "+format(cap)+" đ. "+
      [...new Set(matched.map(p=>p.brand))].join(" · ");
  }
  function select(data,code){
    detail=data?.balance && data?.personas?.length ? {...data,code}:null;
    id("root").hidden=!detail;
    draw();
  }
  id("persona").onchange=draw;
  id("budget").oninput=draw;
  return {overview, select};
})();
