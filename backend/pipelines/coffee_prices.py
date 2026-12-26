from statistics import median

from app.services.menu import CHECKED_ON, MENU


def benchmark():
    groups = {
        "black_coffee": "Cà phê đen",
        "milk_coffee": "Cà phê sữa",
        "bac_xiu": "Bạc xỉu",
        "milk_coffee_special": "Cà phê sữa đặc biệt",
    }
    result = []
    for key, name in groups.items():
        vals = [item[3] for item in MENU if item[0] == key]
        result.append(
            dict(
                name=name,
                median=median(vals),
                min=min(vals),
                max=max(vals),
                below=sum(v < 35000 for v in vals),
                sample=len(vals),
                checked=CHECKED_ON,
                urls=[v[4] for v in MENU if v[0] == key],
            )
        )
    return result
