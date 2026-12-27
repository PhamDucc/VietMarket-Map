"""Add map hints to unresolved sites. Original positions are preserved for all replacements."""

from collections import Counter
from dataclasses import replace

from pipelines.address_resolution import resolve
from pipelines.address_variants import normalized
from pipelines.coverage_split import partition
from pipelines.historic_lookup import supplement
from pipelines.location_match import meters
from pipelines.spatial_evidence import Evidence, address_key
from pipelines.upgrade_gate import evaluate

LABELS = {
    "precise": "Khớp số nhà và đường trong địa bàn, chưa xác minh doanh nghiệp",
    "preferred": "Ưu tiên bằng chứng địa chỉ thay mốc cũ, chưa duyệt",
    "project": "Mốc tham khảo cùng dự án, không xác định tòa hoặc căn",
    "settlement": "Mốc tham khảo cùng thôn/xóm, không xác định số nhà",
    "sequence": "Mốc cùng dãy số gần, không xác định số nhà",
    "linear": "Nội suy theo đường OSM giữa hai số cùng chẵn lẻ",
    "street_cluster": "Mốc từ cụm địa chỉ cùng đường trong địa bàn",
    "lane_cluster": "Mốc từ cụm địa chỉ trong cùng ngõ",
    "local_road": "Đại diện đoạn đường OSM trong địa bàn, không phải số nhà",
    "frontage": "Mốc gần số ngõ trên đường chính, chưa xác nhận lối vào",
    "parent": "Chỉ xác định được đoạn đường chính của ngõ",
    "adjacent": "Mốc số gần cùng chẵn lẻ, chưa xác định số nhà",
}
COARSE = set(LABELS) - {"precise", "preferred"}


def enrich(run, roads, raw, index):
    from pipelines.location_confidence import GUIDES, Match, baseline
    from pipelines.registry_recovery import recover_missing

    run.before = partition(run)
    roads = supplement(roads, raw)
    extra = Evidence(raw, roads.geo)
    run.inputs["supplement"] = extra.count
    rural: Counter[str] = Counter()
    for sid, site in sorted(run.sites.items()):
        if not site.address or sid in run.audit or sid in run.held:
            continue
        record = run.live.get(sid)
        current = run.new.get(sid)
        if record and record["lop"] not in GUIDES:
            continue
        if current and current.method not in {
            "corridor",
            "nearby",
            "junction",
            "bracket",
            "lane",
            "village",
            "building",
        }:
            continue
        old = baseline(record) if record else current.pin if current else None
        choice = run.upgrades.get(sid)
        if not choice:
            result = resolve(site, roads, extra, old)
            if not result:
                continue
            method, p, pins = result
            if not roads.geo.accepts(site, p):
                continue
            if old is None and method == "settlement" and run.geo.names[p.ward].startswith("Xã "):
                if rural[p.ward] >= 5:
                    continue
                rural[p.ward] += 1
            score = 0.7 if method == "precise" else 0.45 if method == "linear" else 0.18
            choice = Match(p, method, min(score, p.score), tuple(sorted({q.rid for q in pins})))
        if not old:
            run.new[sid] = choice
            run.reasons["no_match"] -= 1
            continue
        key = normalized(site.address)
        same = key is not None and key == address_key(choice.pin.address)
        rule = evaluate(old, choice.pin, "address" if choice.method == "precise" else choice.method, same)
        if rule["action"] == "prefer":
            peers = extra.local(site, extra.numbers.get(key, []))
            if not roads.geo.accepts(site, choice.pin) or any(
                q.ward != choice.pin.ward or meters(q.xy, choice.pin.xy) > 30 for q in peers
            ):
                rule.update(action="review", reason="conflicting_evidence")
        run.checks[sid] = rule
        if rule["action"] == "prefer" and roads.geo.accepts(site, choice.pin):
            run.original[sid] = (old, record["lop"] if record else current.method)
            updated = replace(choice, method="preferred")
            if record:
                run.preferred[sid] = updated
            else:
                run.new[sid] = updated
    recover_missing(run, roads, extra, index)
