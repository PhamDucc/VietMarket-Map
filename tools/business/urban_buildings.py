"""Manually reconciled names for shared Hanoi buildings. Never a specific suite."""

import re

import shapely as sh
from company_map import UNSAFE, before_ward, observation
from location_checks import LANE
from urban_address import words
from vn_address import street_key

# OSM way, exact OSM name, address spelling, required context, optional civic pair.
# A new label, conflicting number, changed street or a ward split invalidates a rule.
RULES = {
    1316925404: ("n07 b1", "n07 b1", r"(?:kdt|khu do thi) (?:moi )?dich vong", "", ""),
    1316925405: ("n07 b2", "n07 b2", r"(?:kdt|khu do thi) (?:moi )?dich vong", "", ""),
    839881660: (
        "toa nha vien dong",
        "toa nha vien dong",
        "hoang cau",
        "36",
        "hoàng cầu",
    ),
    872186257: (
        "the zen residence",
        "the zen residence",
        r"gamuda|gamuda gardens",
        "",
        "",
    ),
    525807370: (
        "n01 t2",
        "n01 t2",
        r"ngoai giao doan|doan ngoai giao",
        "",
        "hoàng minh thảo",
    ),
    525807371: (
        "n01 t3",
        "n01 t3",
        r"ngoai giao doan|doan ngoai giao",
        "",
        "hoàng minh thảo",
    ),
    843981670: (
        "n01 t4",
        "n01 t4",
        r"ngoai giao doan|doan ngoai giao|phu my complex",
        "",
        "hoàng minh thảo",
    ),
    924724292: ("century tower", "century tower", "minh khai", "458", "minh khai"),
    1309302322: ("plaschem tower", "plaschem", "nguyen van cu", "562", "nguyễn văn cừ"),
    727573734: (
        "daeha business center",
        "daeha business center",
        "kim ma",
        "360",
        "kim mã",
    ),
    841601172: (
        "sky city tower a",
        r"sky city towers? a|thap a toa (?:nha )?sky city(?: tower)?",
        "lang ha",
        "88",
        "láng hạ",
    ),
    841601171: (
        "sky city tower b",
        r"sky city towers? b|toa b tang \d+ toa nha to hop sky city tower",
        "lang ha",
        "88",
        "láng hạ",
    ),
    740919090: (
        "aeon mall ha dong",
        "aeon mall ha dong",
        r"tttm|trung tam thuong mai|tang",
        "",
        "",
    ),
    1582895734: (
        "md complex tower",
        "md complex tower",
        r"khu do thi my dinh (?:i|1)",
        "",
        "",
    ),
    1209721202: ("hpc landmark 105", "hpc landmark 105", "to huu", "", "tố hữu"),
    611909226: ("toa nha ct4 vimeco", "ct4 vimeco", "nguyen chanh", "", "nguyễn chánh"),
    1117626277: (
        "detech tower ii",
        r"detech tower (?:ii|2)",
        "nguyen phong sac",
        "107",
        "nguyễn phong sắc",
    ),
}


def building_reference(matcher, address, region):
    civic = before_ward(address)
    if (
        LANE.search(civic)
        or UNSAFE.search(civic)
        or re.search(
            r"\b(?:nghách|liền kề|đằng sau|cạnh|góc|hoặc|từ số|đến số)\b|[/;]|\d\s*[-–+]\s*\d",
            civic,
        )
    ):
        return None
    tokens = words(civic)
    found = []
    for wid, (name, alias, context, number, road) in RULES.items():
        if not re.search(rf" (?:{alias}) ", tokens) or not re.search(
            rf" (?:{context}) ", tokens
        ):
            continue
        if number:
            end = re.escape(road).replace(r"\ ", r"\s+")
            num = re.search(
                rf"(?<![\w/+-]){number}\s*,?\s+(?:(?:phố|đường)\s+)?{end}$", civic
            )
            if not num or re.search(
                r"\b(?:lô|tầng|phòng|gian|căn|kiốt)\s*(?:số\s*)?$", civic[: num.start()]
            ):
                continue
            head = re.sub(r"\bsố(?: nhà)?\s*$", "", civic[: num.start()])
        else:
            head = civic
            if road:
                head = re.sub(rf"(?:đường|phố)\s+{re.escape(road)}$", "", head)
        if re.search(r"\b(?:đường|phố|số\s*\d)\b|\d+\s+(?:và|hoặc)\s*$", head):
            continue
        oid = f"way/{wid}"
        obj = matcher.landmarks.get(oid)
        if (
            not obj
            or obj[1] != "building"
            or not obj[3]
            or words(obj[3][0]).strip() != name
        ):
            continue
        if (obj[4] and obj[4] != number) or (obj[5] and street_key(obj[5]) != road):
            continue
        xy = obj[-2:]
        code = matcher.geo.ward(*xy)
        if not code or not sh.contains_xy(region, *xy):
            continue
        distance, way = matcher.geo.nearest(road, xy) if road else (None, None)
        if road and (not way or distance > 120):
            continue
        found.append(
            observation(
                "C",
                "local_building",
                obj[3][0],
                [oid],
                sh.Point(xy),
                code,
                "ten_toa_nha_va_dia_ban_tham_khao",
                street_id=way,
                distance_m=round(distance, 1) if way else None,
            )
        )
    return found[0] if len(found) == 1 else None
