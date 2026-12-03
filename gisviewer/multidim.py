"""多维栅格：把 netCDF / HDF5 / HDF4 里的一个变量切成一张普通栅格。

运行时那套 GDAL 没有 netCDF 与 HDF 驱动（rasterio 的轮子不带），所以这类文件
只能靠各自的 Python 库读：netCDF4 读 .nc，h5py 读 .h5/.hdf5，pyhdf 读老的 .hdf。
读出来的一块按 CF 约定推出坐标，写成缓存里的一张 GeoTIFF，后面所有渲染、
缩放、取值都沿用普通栅格那条路，用户的原文件一个字节都不动。
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, cast

from . import cache

# 大文件先降采样：屏幕上先看得见，再谈精度。4096 够放到街道级
MAX_SIDE = 4096
FILL_NAMES = ("_FillValue", "missing_value", "fill_value")
LON_NAMES = ("lon", "longitude", "x", "XLONG", "nav_lon")
LAT_NAMES = ("lat", "latitude", "y", "XLAT", "nav_lat")

NETCDF_EXT = (".nc", ".nc4", ".cdf", ".nc3")
HDF5_EXT = (".h5", ".hdf5", ".he5")
HDF4_EXT = (".hdf", ".h4")

NETCDF_MAGIC = (b"CDF\x01", b"CDF\x02", b"CDF\x05")
HDF5_MAGIC = b"\x89HDF\r\n\x1a\n"
HDF4_MAGIC = b"\x0e\x03\x13\x01"


class MultiDimError(Exception):
    """这个文件读不了，或者这个变量切不出来。"""


def _suffix(path):
    return Path(str(path)).suffix.lower()


def container_of(path):
    """先看文件头，再退回扩展名。h5 与 nc4 的魔数相同，靠扩展名分开。"""
    try:
        with open(path, "rb") as fp:
            head = fp.read(8)
    except OSError:
        head = b""
    if head.startswith(NETCDF_MAGIC):
        return "netcdf"
    if head.startswith(HDF4_MAGIC):
        return "hdf4"
    suf = _suffix(path)
    # 后缀先于 HDF5 魔数：netCDF4 文件本身就是 HDF5 容器，只看魔数会判错
    if suf in NETCDF_EXT:
        return "netcdf"
    if suf in HDF5_EXT:
        return "hdf5"
    if suf in HDF4_EXT:
        return "hdf4"
    if head.startswith(HDF5_MAGIC):
        return "hdf5"
    return None


def label_of(container):
    return {"netcdf": "NetCDF", "hdf5": "HDF5", "hdf4": "HDF4"}.get(container, "多维栅格")


# ---------- 各容器统一成同一种描述 ----------

def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _num(value):
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def _attrs_of(obj):
    """把各种库的属性表归一成普通字典，数组与标量都转成可 JSON 的值。"""
    out = {}
    try:
        if hasattr(obj, "attrs"):                 # h5py
            items = list(obj.attrs.items())
        elif hasattr(obj, "ncattrs"):             # netCDF4
            items = [(key, obj.getncattr(key)) for key in obj.ncattrs()]
        else:                                     # pyhdf
            items = list((obj.attributes() or {}).items())
    except Exception:  # noqa: BLE001 - 各库抛的异常类型不统一
        return out
    for key, value in items:
        if isinstance(value, bytes):
            value = value.decode("utf-8", "replace")
        elif hasattr(value, "tolist"):
            value = value.tolist()
        if isinstance(value, (str, int, float, bool)) or value is None:
            out[key] = value
        elif isinstance(value, (list, tuple)) and len(value) <= 4:
            out[key] = [v for v in value if isinstance(v, (str, int, float))]
    return out


def _fill_of(attrs):
    for name in FILL_NAMES:
        if name in attrs:
            got = attrs[name]
            if isinstance(got, list) and got:
                got = got[0]
            val = _num(got)
            if val is not None:
                return val
    return None


def _time_units(attrs):
    units = str(attrs.get("units") or "")
    return units if " since " in units.lower() else ""


def _time_labels(values, units):
    """把 time 变量的数值换成日期文字；解不出来就退回序号。"""
    try:
        import cftime

        dates = cftime.num2date(values, units, calendar=str(units) and "standard")
        return [d.strftime("%Y-%m-%d %H:%M") if hasattr(d, "strftime") else str(d) for d in dates]
    except Exception:  # noqa: BLE001 - 时间单位千奇百怪，解不出就显示序号
        return [f"第 {i + 1} 帧" for i in range(len(values))]


def _looks_time(name, attrs):
    low = str(name).lower()
    if "time" in low or low in ("t", "valid_time"):
        return True
    return bool(_time_units(attrs))


def _variable_entry(name, dims, shape, dtype, attrs, time_dim=None):
    return {
        "name": name,
        "dims": [str(d) for d in dims],
        "shape": [_int(s) for s in shape],
        "dtype": str(dtype),
        "units": str(attrs.get("units") or ""),
        "long_name": str(attrs.get("long_name") or attrs.get("description") or ""),
        "time_dim": time_dim,
    }


def _describe_netcdf(path):
    from netCDF4 import Dataset

    out = {"container": "netcdf", "variables": [], "times": [], "time_var": None}
    with Dataset(path) as ds:
        names = list(ds.variables)
        for name in names:
            var = ds.variables[name]
            if var.ndim < 2:
                continue
            attrs = _attrs_of(var)
            dims = list(var.dimensions)
            entry = _variable_entry(name, dims, var.shape, var.dtype, attrs)
            if entry["time_dim"] is None and _looks_time(dims[0], attrs):
                entry["time_dim"] = dims[0]
            entry["time_dim"] = entry["time_dim"] or None
            if entry["time_dim"]:
                entry["time_count"] = entry["shape"][0]
            out["variables"].append(entry)
        for name in names:
            var = ds.variables[name]
            attrs = _attrs_of(var)
            units = _time_units(attrs)
            if not units or var.ndim != 1:
                continue
            values = var[:]
            labels = _time_labels(list(values), units)
            out["times"] = [{"index": i, "label": lab} for i, lab in enumerate(labels)]
            out["time_var"] = name
            break
    return out


def _describe_hdf5(path):
    import h5py

    out = {"container": "hdf5", "variables": [], "times": [], "time_var": None}
    with h5py.File(path, "r") as fp:
        found = []

        def walk(name, obj):
            if not isinstance(obj, h5py.Dataset) or obj.ndim < 2:
                return
            base = name.rsplit("/", 1)[-1]
            if base.lower() in LON_NAMES + LAT_NAMES and obj.ndim == 2:
                return
            attrs = _attrs_of(obj)
            entry = _variable_entry(name, [f"dim{i}" for i in range(obj.ndim)],
                                    obj.shape, obj.dtype, attrs)
            # HDF5 没有维度名，多维变量一律把第一维当层叠维（时间/季节/高度）
            if obj.ndim >= 3:
                entry["time_dim"] = entry["dims"][0]
                entry["time_count"] = obj.shape[0]
            found.append(entry)

        fp.visititems(walk)
    out["variables"] = found
    return out


def _describe_hdf4(path):
    from pyhdf.SD import SD, SDC

    out = {"container": "hdf4", "variables": [], "times": [], "time_var": None}
    sd = SD(str(path), SDC.READ)
    try:
        for name in sd.datasets():
            ds = sd.select(name)
            try:
                info = ds.info()
                rank = _int(info[1])
                dims = [_int(v) for v in info[2]]
                if rank < 2:
                    continue
                attrs = _attrs_of(ds)
                entry = _variable_entry(name, [f"dim{i}" for i in range(rank)], dims,
                                        info[3], attrs)
                if rank >= 3 and _looks_time("time", attrs):
                    entry["time_dim"] = "dim0"
                    entry["time_count"] = dims[0]
                out["variables"].append(entry)
            finally:
                ds.endaccess()
    finally:
        sd.end()
    return out


def describe(path):
    """列出这个多维文件里能画的变量。认不出容器就返回 None。"""
    container = container_of(path)
    if container == "netcdf":
        info = _describe_netcdf(path)
    elif container == "hdf5":
        info = _describe_hdf5(path)
    elif container == "hdf4":
        info = _describe_hdf4(path)
    else:
        return None
    info["label"] = label_of(container)
    if not info["variables"]:
        info["note"] = "这个文件里没有二维以上的数值变量"
    return info


# ---------- 坐标：从 CF 的经纬度变量推 ----------

def _diffs(values):
    return [values[i + 1] - values[i] for i in range(len(values) - 1)]


def _linear_axis(values):
    """一维坐标轴是不是等间距。返回 (起点, 步长) 或 None。"""
    if len(values) < 2:
        return None
    step = _diffs(values)
    if not step:
        return None
    avg = sum(step) / len(step)
    if avg == 0:
        return None
    for d in step:
        if abs(d - avg) > abs(avg) * 0.01:
            return None
    return (values[0] - avg / 2.0, avg)


def _regular_2d(axis, along_col=True):
    """二维经纬度里，取一行或一列看看是不是线性。"""
    values = list(axis)
    if len(values) < 2:
        return None
    return _linear_axis(values)


def _geo_from_axes(lon, lat, shape):
    """一维 lon/lat（可能反向）→ GeoTIFF 的 geotransform 与 EPSG。"""
    if len(lon) != shape[1] or len(lat) != shape[0]:
        return None
    x = _linear_axis(list(lon))
    y = _linear_axis(list(lat))
    if not x or not y:
        return None
    lon0, dx = x
    lat0, dy = y
    if abs(dx) <= 0 or abs(dy) <= 0:
        return None
    # 经纬度：值是度数、范围在合理区间里，才按地理坐标系摆
    geographic = (-360 <= lon0 <= 360 and -90 <= lat0 <= 90
                  and abs(dx) <= 10 and abs(dy) <= 10)
    epsg = 4326 if geographic else 3857
    return {"epsg": epsg, "transform": (lon0, dx, 0.0, lat0, 0.0, dy),
            "kind": "geographic" if geographic else "local",
            "note": "" if geographic else "这个变量没有经纬度坐标，先按临时坐标摆放"}


def _find_axes_netcdf(ds, entry):
    """从 netCDF 里找与变量形状对得上的 lon/lat。"""
    shape = entry["shape"]
    if entry["time_dim"]:
        shape = shape[1:]
    lon = lat = None
    for name in ds.variables:
        low = name.lower()
        var = ds.variables[name]
        if var.ndim != 1:
            continue
        if low in LON_NAMES or "lon" in low:
            lon = lon if lon is not None else var[:]
        elif low in LAT_NAMES or "lat" in low:
            lat = lat if lat is not None else var[:]
    if lon is None or lat is None:
        return None
    return _geo_from_axes(list(lon), list(lat), shape)


def _find_axes_h5(fp, entry):
    shape = entry["shape"]
    if entry["time_dim"]:
        shape = shape[1:]
    lon = lat = None

    def pick(node):
        base = node.rsplit("/", 1)[-1].lower()
        if base in LON_NAMES or "lon" in base:
            return "lon"
        if base in LAT_NAMES or "lat" in base:
            return "lat"
        return None

    for name in fp:
        kind = pick(name)
        if not kind:
            continue
        node = fp[name]
        if not hasattr(node, "shape") or len(node.shape) != 1:
            continue
        if kind == "lon" and lon is None:
            lon = node[:]
        elif kind == "lat" and lat is None:
            lat = node[:]
    if lon is None or lat is None:
        return None
    return _geo_from_axes(list(lon), list(lat), shape)


# ---------- 切片并写缓存 ----------

def _read_slice(path, container, entry, time_index):
    """按变量与帧号读一块二维数组，顺带给出填充值。"""
    name = entry["name"]
    attrs = {}
    if container == "netcdf":
        from netCDF4 import Dataset

        with Dataset(path) as ds:
            var = ds[name]
            attrs = _attrs_of(var)
            if entry["time_dim"]:
                data = var[time_index, :, :]
            else:
                data = var[:]
            return data, attrs
    if container == "hdf5":
        import h5py

        with h5py.File(path, "r") as fp:
            node = cast(Any, fp[name])
            attrs = _attrs_of(node)
            data = node[time_index] if entry["time_dim"] else node[()]
            return data, attrs
    from pyhdf.SD import SD, SDC

    sd = SD(str(path), SDC.READ)
    try:
        ds = cast(Any, sd.select(name))
        try:
            attrs = _attrs_of(ds)
            info = ds.info()
            dims = [_int(v) for v in info[2]]
            if entry["time_dim"] and len(dims) >= 3:
                block = ds.get(start=(time_index, 0, 0), count=(1, dims[1], dims[2]))
                data = block[0]
            else:
                data = ds.get()
            return data, attrs
        finally:
            ds.endaccess()
    finally:
        sd.end()


def _clean(data, attrs):
    """补值换成 NaN，再套上 scale_factor / add_offset。"""
    import numpy as np

    arr = np.ma.asarray(data).astype("float32", copy=False)
    arr = np.ma.filled(arr, np.nan) if np.ma.isMaskedArray(arr) else arr.astype("float32", copy=False)
    fill = _fill_of(attrs)
    if fill is not None and math.isfinite(fill):
        arr = np.where(arr == fill, np.nan, arr)
    scale = _num(attrs.get("scale_factor"))
    offset = _num(attrs.get("add_offset"))
    if scale not in (None, 0) or offset:
        arr = arr * (1.0 if scale in (None, 0) else scale) + (offset or 0.0)
    return arr.astype("float32", copy=False)


def _write_tif(path, array, transform, epsg):
    from osgeo import gdal, osr

    driver = gdal.GetDriverByName("GTiff")
    height, width = array.shape
    out = driver.Create(path, width, height, 1, gdal.GDT_Float32,
                        options=["TILED=YES", "COMPRESS=DEFLATE", "BIGTIFF=IF_SAFER"])
    out.SetGeoTransform([float(v) for v in transform])
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(_int(epsg))
    srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    out.SetProjection(srs.ExportToWkt())
    band = out.GetRasterBand(1)
    band.SetNoDataValue(float("nan"))
    band.WriteArray(array)
    band.FlushCache()
    out.FlushCache()
    out = None


def slice_to_tif(path, var=None, time_index=0):
    """把变量的一帧写成缓存里的 GeoTIFF，返回 {tif, var, time, width, height, ...}。"""
    info = describe(path)
    if not info or not info["variables"]:
        raise MultiDimError("这个文件里没有能画的二维变量")
    entry = None
    if var:
        for item in info["variables"]:
            if item["name"] == var:
                entry = item
                break
        if entry is None:
            raise MultiDimError(f"文件里没有名为「{var}」的变量")
    else:
        entry = max(info["variables"], key=lambda v: (v["shape"][-1] * v["shape"][-2], v["name"]))

    frames = max(1, _int(entry.get("time_count"), 1))
    idx = max(0, min(frames - 1, _int(time_index)))

    data, attrs = _read_slice(path, info["container"], entry, idx)
    arr = _clean(data, attrs)
    # 兜底：没认出层叠维时也可能读回三维，取中间那一帧
    while arr.ndim > 2:
        arr = arr[min(idx, arr.shape[0] - 1)]

    # 找坐标：netCDF 看它自己的变量，HDF5 看同文件里的 lon/lat
    geo = None
    if info["container"] == "netcdf":
        from netCDF4 import Dataset

        with Dataset(path) as ds:
            geo = _find_axes_netcdf(ds, entry)
    elif info["container"] == "hdf5":
        import h5py

        with h5py.File(path, "r") as fp:
            geo = _find_axes_h5(fp, entry)
    if geo is None:
        height, width = arr.shape
        geo = {"epsg": 3857, "transform": (0.0, 1.0, 0.0, float(height), 0.0, -1.0),
               "kind": "local", "note": "这个变量没有经纬度坐标，先按临时坐标摆放"}

    # 太大就隔点取，屏幕上先看得见
    step = max(1, math.ceil(max(arr.shape) / MAX_SIDE))
    if step > 1:
        arr = arr[::step, ::step]
        tx = geo["transform"]
        geo["transform"] = (tx[0] + tx[1] * (step - 1) / 2.0, tx[1] * step,
                            0.0, tx[3] + tx[5] * (step - 1) / 2.0, 0.0, tx[5] * step)

    key = cache.key("multidim", str(path), f"{entry['name']}|{idx}|{step}|v1")
    dest = cache.blob_path("multidim", key, ".tif")
    if dest is None:
        raise MultiDimError("缓存目录写不进去，没法准备这张图")
    if not dest.exists() or dest.stat().st_size == 0:
        _write_tif(str(dest), arr, geo["transform"], geo["epsg"])

    height, width = arr.shape
    origin = Path(str(path))
    try:
        origin_size = origin.stat().st_size
    except OSError:
        origin_size = 0
    return {
        "tif": str(dest),
        "origin_name": origin.name,
        "origin_size": origin_size,
        "var": entry["name"],
        "time": idx,
        "time_count": frames,
        "times": info["times"],
        "width": width,
        "height": height,
        "step": step,
        "geo": geo,
        "variables": info["variables"],
        "label": info["label"],
        "container": info["container"],
        "units": entry["units"],
    }
