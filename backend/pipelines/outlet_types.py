from pipelines.outlet_dedup import clean
from pipelines.outlet_input import Row


def kind(row: Row) -> str:
    name = clean(row["name"])
    if "chi nhanh" in name:
        return "Chi nhánh theo tên"
    if name.startswith(("ho kinh doanh ", "hkd ")):
        return "Hộ kinh doanh theo tên"
    if row["category"] == "company" or name.startswith(("cong ty ", "cty ")):
        return "Công ty theo tên"
    if row["layer"] in {"base", "additional"}:
        return "Hồ sơ danh bạ"
    if row["layer"] == "retail":
        return "Bán lẻ và tiện ích"
    if row["layer"] == "food":
        return "Ăn uống"
    return "Cơ sở dịch vụ"
