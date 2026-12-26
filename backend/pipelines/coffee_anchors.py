def matches(cells, maximum: int, school: int):
    return [
        c
        for c in cells
        if c["other"] <= maximum and (not school or c["school"] is not None and c["school"] <= school)
    ]
