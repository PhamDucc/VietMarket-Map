"""Require a unique historic polygon and constrain candidate geometry to its current ward."""


def boundary(geo, district):
    ward, old = district
    if not ward:
        return None
    if old:
        polygons = geo.former.get(ward, [])
        if len(polygons) == 1 and geo.districts.get(ward) == {old}:
            return polygons[0]
        return None
    codes = geo.current.get(ward, [])
    if len(codes) == 1:
        return geo.tree.geometries[geo.codes.index(codes[0])]
    return None
