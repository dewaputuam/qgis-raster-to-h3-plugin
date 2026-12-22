"""
One set of names for h3-py 3.x and 4.x.

`pip install h3` installs version 4 since 2024, which renamed every function this plugin calls (geo_to_h3 -> latlng_to_cell,
h3_to_geo_boundary -> cell_to_boundary, ...). The plugin keeps the version 3 names and gets them from here, so it works with
whichever version the QGIS Python has.
"""
import h3 as _h3
from h3.api import basic_int as _int

V4 = hasattr(_h3, "latlng_to_cell")

if V4:
    geo_to_h3 = _h3.latlng_to_cell
    h3_to_geo = _h3.cell_to_latlng
    h3_to_parent = _h3.cell_to_parent
    h3_get_resolution = _h3.get_resolution
    cell_area = _h3.cell_area
    _valid = _h3.is_valid_cell
    int_titik = _int.latlng_to_cell
    int_pusat = _int.cell_to_latlng
    int_batas = _int.cell_to_boundary
    int_luas = _int.cell_area

    def h3_to_geo_boundary(cell, geo_json=False):
        """Outline of a cell; geo_json=True gives a closed (lng, lat) ring, as version 3 did."""
        ring = _h3.cell_to_boundary(cell)
        if not geo_json:
            return ring
        ring = tuple((lng, lat) for lat, lng in ring)
        return ring + ring[:1]
else:
    geo_to_h3 = _h3.geo_to_h3
    h3_to_geo = _h3.h3_to_geo
    h3_to_parent = _h3.h3_to_parent
    h3_get_resolution = _h3.h3_get_resolution
    h3_to_geo_boundary = _h3.h3_to_geo_boundary
    cell_area = _h3.cell_area
    _valid = _h3.h3_is_valid
    int_titik = _int.geo_to_h3
    int_pusat = _int.h3_to_geo
    int_batas = _int.h3_to_geo_boundary
    int_luas = _int.cell_area


def h3_is_valid(cell):
    """False for None/NaN/anything that is not a cell (version 4 raises for some of these)."""
    try:
        return bool(_valid(cell))
    except (TypeError, ValueError):
        return False


__version__ = getattr(_h3, "__version__", "?")
