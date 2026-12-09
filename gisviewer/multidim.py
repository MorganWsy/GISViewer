"""多维栅格：把 netCDF / HDF5 / HDF4 里的一个变量切成一张普通栅格。

运行时那套 GDAL 没有 netCDF 与 HDF 驱动（rasterio 的轮子不带），所以这类文件
只能靠各自的 Python 库读：netCDF4 读 .nc，h5py 读 .h5/.hdf5，pyhdf 读老的 .hdf。
读出来的一块按 CF 约定推出坐标，写成缓存里的一张 GeoTIFF，后面所有渲染、
缩放、取值都沿用普通栅格那条路，用户的原文件一个字节都不动。
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any, cast

from . import cache

# 大文件先降采样：屏幕上先看得见，再谈精度。4096 够放到街道级
MAX_SIDE = 4096
FILL_NAMES = ("_FillValue", "missing_value", "fill_value", "nodata", "no_data_value", "NoData")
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



def _native_path(path):
    """netCDF4 与 pyhdf 底下是 C 库，Windows 上接不了中文路径。

    先试 8.3 短名（同一卷上取，不复制文件）；取不到就把文件复制到缓存目录，
    用纯英文名打开。h5py 走 Python 的文件接口，不受影响，不用进来。
    """
    text = str(path)
    if text.isascii():
        return text
    try:
        import ctypes

        buf = ctypes.create_unicode_buffer(600)
        size = ctypes.windll.kernel32.GetShortPathNameW(text, buf, 600)
        # 卷上没给某些目录生成短名时，取回来的字符串里还带着中文，不能直接用
        if size and buf.value and buf.value.isascii():
            return buf.value
    except Exception:  # noqa: BLE001, S110 - 取不到短名就往下走复制那条路
        pass
    import os
    import shutil

    key = cache.key("inspect", text, "asciiname")
    copied = cache.blob_path("inspect", key, Path(text).suffix.lower() or ".bin")
    if copied is None:
        return text
    if not copied.exists() or copied.stat().st_size == 0:
        try:
            os.link(text, copied)          # 同一卷上建硬链接，不占额外空间
        except OSError:
            shutil.copyfile(text, copied)  # 跨卷时只能复制
    return str(copied)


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
    with Dataset(_native_path(path)) as ds:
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
    sd = SD(_native_path(path), SDC.READ)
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
    """一维 lon/lat（可能反向）→ GeoTIFF 的 geotransform 与 EPSG。

    CF 约定里一维坐标值是格子中心；_linear_axis 返回的起点已经是
    扣掉半步长的边缘。GDAL 的行序是北在上：纬度从南往北排的文件
    要把数组上下翻过来，经度反向的要把列翻过来（用 flip 键告诉调用方）。
    """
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
    flip_x = dx < 0
    flip_y = dy > 0
    # lon0/lat0 已是首像元的近侧边缘；反向轴的另一头要跨完整个跨度
    west = lon0 + dx * shape[1] if flip_x else lon0
    north = lat0 + dy * shape[0] if flip_y else lat0
    return {"epsg": epsg, "transform": (west, abs(dx), 0.0, north, 0.0, -abs(dy)),
            "kind": "geographic" if geographic else "local",
            "flip_x": flip_x, "flip_y": flip_y,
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

        with Dataset(_native_path(path)) as ds:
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
            # 有的产品把 nodata 与 scale_factor 放在文件根上（比如这套 1km 土壤温度），
            # 变量自己不带属性，只读变量就会漏掉换算
            attrs = {**_attrs_of(fp), **_attrs_of(node)}
            data = node[time_index] if entry["time_dim"] else node[()]
            return data, attrs
    from pyhdf.SD import SD, SDC

    sd = SD(_native_path(path), SDC.READ)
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
        # 填充值用近似比较：源数据可能是 int16，读上来再乘 scale 会带上浮点误差
        near = np.isclose(arr, fill, rtol=0.0, atol=max(1e-6, abs(fill) * 1e-7))
        arr = np.where(near, np.nan, arr)
    nodata = _num(attrs.get("nodata"))
    if nodata is not None and math.isfinite(nodata) and nodata != fill:
        arr = np.where(np.isclose(arr, nodata, rtol=0.0, atol=max(1e-6, abs(nodata) * 1e-7)), np.nan, arr)
    scale = _num(attrs.get("scale_factor"))
    offset = _num(attrs.get("add_offset"))
    if scale not in (None, 0) or offset:
        arr = arr * (1.0 if scale in (None, 0) else scale) + (offset or 0.0)
    return arr.astype("float32", copy=False)


def _write_tif(path, array, transform, epsg=None, wkt=None, description=None):
    from osgeo import gdal, osr

    driver = gdal.GetDriverByName("GTiff")
    height, width = array.shape
    out = driver.Create(path, width, height, 1, gdal.GDT_Float32,
                        options=["TILED=YES", "COMPRESS=DEFLATE", "BIGTIFF=IF_SAFER"])
    out.SetGeoTransform([float(v) for v in transform])
    if wkt:
        out.SetProjection(wkt)
    else:
        srs = osr.SpatialReference()
        srs.ImportFromEPSG(_int(epsg))
        srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        out.SetProjection(srs.ExportToWkt())
    band = out.GetRasterBand(1)
    band.SetNoDataValue(float("nan"))
    if description:
        # 写上波段名，点识别弹窗和右栏就都能显出这个变量是哪一帧
        band.SetDescription(str(description))
    band.WriteArray(array)
    band.FlushCache()
    out.FlushCache()
    out = None



def _struct_pair(raw, key):
    """取 StructMetadata 里 (x,y) 这样的成对数值。"""
    hit = re.search(key + r"=\(\s*([-0-9.eE+]+)\s*,\s*([-0-9.eE+]+)\s*\)", raw)
    # 正则已经限定成数字与指数符号，这里不会拿到别的字符
    return (float(hit.group(1)), float(hit.group(2))) if hit else None  # pi-lens-ignore: unchecked-numeric-parse-python


def _struct_num(raw, key):
    """取 StructMetadata 里的单个数值。"""
    hit = re.search(key + r"=([-0-9.eE+]+)", raw)
    return float(hit.group(1)) if hit else None  # pi-lens-ignore: unchecked-numeric-parse-python


def _hdf4_geo(path):
    """HDF4（HDF-EOS）的网格参数在全局属性 StructMetadata.0 里。

    MODIS 系列用它描述正弦投影的角点与像元大小；这里只认正弦与地理两种，
    其它投影宁可退回"临时坐标"，也不猜一个错的位置。
    """
    try:
        from pyhdf.SD import SD, SDC

        sd = SD(_native_path(path), SDC.READ)
        try:
            raw = sd.attributes().get("StructMetadata.0")
        finally:
            sd.end()
    except Exception:  # noqa: BLE001 - 读不到结构就退回临时坐标
        return None
    if not isinstance(raw, str) or "UpperLeftPointMtrs" not in raw:
        return None

    ul = _struct_pair(raw, "UpperLeftPointMtrs")
    lr = _struct_pair(raw, "LowerRightMtrs")
    xdim = _struct_num(raw, "XDim")
    ydim = _struct_num(raw, "YDim")
    if ul is None or lr is None or not xdim or not ydim:
        return None
    px = (lr[0] - ul[0]) / xdim
    py = (ul[1] - lr[1]) / ydim
    if not (math.isfinite(px) and math.isfinite(py)) or px <= 0 or py <= 0:
        return None

    kind = re.search(r"Projection=(\w+)", raw)
    name = kind.group(1) if kind else ""
    params = re.search(r"ProjParams=\(([^)]*)\)", raw)
    radius = 6371007.181
    if params:
        got = _num(params.group(1).split(",")[0].strip())
        if got and got > 6e6:
            radius = got

    from osgeo import osr

    srs = osr.SpatialReference()
    if name == "GCTP_GEO":
        srs.ImportFromEPSG(4326)
        note = "按文件里的地理坐标摆放"
    elif name == "GCTP_SNSOID":
        srs.ImportFromProj4(
            f"+proj=sinu +lon_0=0 +x_0=0 +y_0=0 +R={radius:.6f} +units=m +no_defs",
        )
        note = "按文件里的正弦投影摆放"
    else:
        return None
    srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return {"transform": (ul[0], px, 0.0, ul[1], 0.0, -py), "wkt": srs.ExportToWkt(),
            "epsg": None, "kind": "projected", "note": note}


def _latlon_candidates(path):
    """配套的经纬度文件通常叫 lon_lat.h5，可能在同目录、上一级或套一层 meta。"""
    base = Path(str(path))
    out = []
    folder = base.parent
    for _ in range(4):
        for cand in (folder / "lon_lat.h5", folder / "meta" / "lon_lat.h5"):
            if cand.exists() and cand not in out:
                out.append(cand)
        if folder.parent == folder:
            break
        folder = folder.parent
    return out


def _latlon_from_netcdf(path, rows):
    import numpy as np
    from netCDF4 import Dataset

    with Dataset(_native_path(path)) as ds:
        def read(name):
            var = None
            for key in (name, name.lower(), name.upper()):
                if key in ds.variables:
                    var = ds.variables[key]
                    break
            if var is None or len(var.shape) != 2 or var.shape[0] <= rows[-1]:
                return None
            return np.asarray(var[rows, :], dtype="float64")

        for a in LAT_NAMES:
            for b in LON_NAMES:
                lat = read(a)
                lon = read(b)
                if lat is not None and lon is not None and lat.shape == lon.shape:
                    return lat, lon
    return None


def _latlon_from_h5(target, rows):
    import h5py
    import numpy as np

    with h5py.File(target, "r") as fp:
        def read(name):
            node = None
            for key in (name, name.lower(), name.upper()):
                node = fp.get(key)
                if node is not None:
                    break
            if not isinstance(node, h5py.Dataset) or len(node.shape) != 2 or node.shape[0] <= rows[-1]:
                return None
            return np.asarray(node.__getitem__((rows, slice(None))), dtype="float64")

        for a in LAT_NAMES:
            for b in LON_NAMES:
                lat = read(a)
                lon = read(b)
                if lat is not None and lon is not None and lat.shape == lon.shape:
                    return lat, lon
    return None


def _sample_rows(rows, step):
    """抽几十行当控制点，行号落在每个隔点块的中间，便于换算坐标。"""
    stride = max(step, math.ceil(rows / 96.0 / step) * step)
    picked = list(range(step // 2, rows, stride))
    return picked or [0]


def _latlon_2d(path, container, shape, step):
    """找二维经纬度：文件自带的，或同目录配套的 lon_lat.h5。"""
    rows, _cols = shape
    picked = _sample_rows(rows, step)
    got = None
    if container == "netcdf":
        got = _latlon_from_netcdf(path, picked)
    elif container == "hdf5":
        got = _latlon_from_h5(str(path), picked)
    if got is None:
        for cand in _latlon_candidates(path):
            got = _latlon_from_h5(str(cand), picked)
            if got is not None:
                break
    if got is None:
        return None
    stride = picked[1] - picked[0] if len(picked) > 1 else 1
    return picked, got[0], got[1], stride


def _warp_gcps(arr, rr, lat, lon, step):
    """用二维经纬度当控制点，把数组重采样到 WGS84 经纬度网格。"""
    import numpy as np
    from osgeo import gdal, osr

    rows, cols = arr.shape
    span = max(step, math.ceil(lon.shape[1] / 48.0 / step) * step)
    cc = list(range(step // 2, lon.shape[1], span))
    if not cc:
        return None
    gcps = []
    for i, row in enumerate(rr):
        y = row // step + 0.5
        if y <= 0 or y > rows:
            continue
        for col in cc:
            x = col // step + 0.5
            if x <= 0 or x > cols:
                continue
            la = lat[i, col]
            lo = lon[i, col]
            if not (math.isfinite(la) and math.isfinite(lo)):
                continue
            if not (-90 <= la <= 90 and -180 <= lo <= 180):
                continue
            gcps.append(gdal.GCP(float(lo), float(la), 0.0, x, y))
    if len(gcps) < 12:
        return None

    src = gdal.GetDriverByName("MEM").Create("", cols, rows, 1, gdal.GDT_Float32)
    # 只给控制点，不给仿射变换：两样都有时 GDAL 会按仿射变换算，
    # 于是把像元坐标当成经纬度，重采样出来整幅是空的
    src.SetGCPs(gcps, osr.SRS_WKT_WGS84_LAT_LONG)
    band = src.GetRasterBand(1)
    # 源里的 nodata 不能写 NaN：GDAL 重采样时按数值比较，NaN 不等于 NaN，
    # 于是整幅无效值会被当成有效值参与插值。改用有限哨兵，重采样后再换回 NaN。
    src_nodata = -9999.0
    band.SetNoDataValue(src_nodata)
    band.WriteArray(np.nan_to_num(np.asarray(arr, dtype="float32"), nan=src_nodata))

    west = min(g.GCPX for g in gcps)
    east = max(g.GCPX for g in gcps)
    south = min(g.GCPY for g in gcps)
    north = max(g.GCPY for g in gcps)
    ow = max(1, min(MAX_SIDE, cols))
    oh = max(1, min(MAX_SIDE, int(round(ow * (north - south) / max(1e-9, east - west)))))
    out = gdal.GetDriverByName("MEM").Create("", ow, oh, 1, gdal.GDT_Float32)
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(4326)
    srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    out.SetProjection(srs.ExportToWkt())
    out.SetGeoTransform((west, (east - west) / ow, 0.0, north, 0.0, -(north - south) / oh))
    # 目标填充值给一个不可能出现的有限数：给 nan 时 GDAL 有时直接写 0，
    # 于是外接矩形里落在影像外的部分会变成 0，和真实的 0 ℃ 混在一起看不出破绽
    sentinel = src_nodata
    gdal.Warp(out, src, options=gdal.WarpOptions(
        dstSRS="EPSG:4326", resampleAlg=gdal.GRA_Bilinear, polynomialOrder=2,
        dstNodata=sentinel))
    got = out.GetRasterBand(1).ReadAsArray()
    got[got <= sentinel / 2] = np.nan
    transform = (west, (east - west) / ow, 0.0, north, 0.0, -(north - south) / oh)
    src = None
    out = None
    return got, transform




def _affine_from_latlon(lat, lon, row_stride=1):
    """二维经纬度如果是规则网格，直接算出仿射变换；不规则返回 None。

    很多产品（比如 1km 土壤温度）配一份 lon_lat.h5，经纬度是按行列均匀递增的，
    这种根本不用重采样，直接用数据本身，速度与数值都更靠谱。
    """
    import numpy as np

    rows, cols = lat.shape
    if rows < 4 or cols < 4:
        return None
    lat_col = np.asarray(lat[:, 0], dtype="float64")
    lon_row = np.asarray(lon[0, :], dtype="float64")
    dlat = np.diff(lat_col)
    dlon = np.diff(lon_row)
    if not dlat.size or not dlon.size:
        return None
    if not np.allclose(lat, lat_col[:, None], atol=1e-6):
        return None
    if not np.allclose(lon, lon_row[None, :], atol=1e-6):
        return None
    # 抽到的行本身隔着 row_stride 行，先按"每抽一行"校验，再折算成"每一行"
    lat_pick = float(np.median(dlat))
    lon_step = float(np.median(dlon))
    if lat_pick == 0 or lon_step == 0:
        return None
    if np.max(np.abs(dlat - lat_pick)) > abs(lat_pick) * 0.02:
        return None
    if np.max(np.abs(dlon - lon_step)) > abs(lon_step) * 0.02:
        return None
    lat_step = lat_pick / max(1, int(row_stride))
    west = float(lon_row[0]) - lon_step / 2.0
    north = float(lat_col[0]) - lat_step / 2.0
    return (west, lon_step, 0.0, north, 0.0, lat_step)

def _pick_variable(entries):
    """没指定变量时挑一个最能代表数据的：优先温度、降水、植被这类量，跳过 QC 与视角。"""
    bad = ("qc", "quality", "flag", "angle", "angl", "view_time", "viewtime", "lat", "lon", "time")
    good = ("lst", "temp", "prec", "prcp", "rain", "et", "ndvi", "evi", "lai", "gpp", "npp",
            "soil", "sm", "value", "data", "tavg", "tmax", "tmin")

    def score(entry):
        name = str(entry.get("name") or "").lower()
        rank = 0.0
        if any(key in name for key in bad):
            rank -= 10.0
        if any(key in name for key in good):
            rank += 5.0
        if entry.get("units"):
            rank += 1.0
        shape = entry.get("shape") or (0, 0)
        rank += 0.000001 * (shape[-1] * shape[-2])
        return (rank, entry.get("name") or "")

    return max(entries, key=score)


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
        entry = _pick_variable(info["variables"])

    frames = max(1, _int(entry.get("time_count"), 1))
    idx = max(0, min(frames - 1, _int(time_index)))

    data, attrs = _read_slice(path, info["container"], entry, idx)
    arr = _clean(data, attrs)
    # 兜底：没认出层叠维时也可能读回三维，取中间那一帧
    while arr.ndim > 2:
        arr = arr[min(idx, arr.shape[0] - 1)]

    # 太大就隔点取，屏幕上先看得见
    step = max(1, math.ceil(max(arr.shape) / MAX_SIDE))

    # 找坐标：一维经纬度（最快） → HDF4 的网格参数 → 二维经纬度（要重采样）
    geo = None
    if info["container"] == "netcdf":
        from netCDF4 import Dataset

        with Dataset(_native_path(path)) as ds:
            geo = _find_axes_netcdf(ds, entry)
    elif info["container"] == "hdf5":
        import h5py

        with h5py.File(path, "r") as fp:
            geo = _find_axes_h5(fp, entry)
    # 一维轴是南→北或东→西排的：数组翻成北在上、西在左，图才不会倒着摆
    if geo is not None:
        if geo.pop("flip_x", False):
            arr = arr[:, ::-1]
        if geo.pop("flip_y", False):
            arr = arr[::-1]
    if geo is None and info["container"] == "hdf4":
        geo = _hdf4_geo(path)
    if geo is None:
        side = _latlon_2d(path, info["container"], arr.shape, step)
        if side is not None:
            rr, lat, lon, stride = side
            direct = _affine_from_latlon(lat, lon, stride)
            if direct is not None:
                arr = arr[::step, ::step]
                # 降采样后整幅的四至不变：原点不动，像元大小乘上步长
                tx = direct
                if step > 1:
                    tx = (tx[0], tx[1] * step, 0.0, tx[3], 0.0, tx[5] * step)
                geo = {"epsg": 4326, "transform": tx, "kind": "geographic",
                       "note": "按文件里的二维经纬度定位"}
            else:
                warped = _warp_gcps(arr[::step, ::step], rr, lat, lon, step)
                if warped is not None:
                    arr, transform = warped
                    geo = {"epsg": 4326, "transform": transform, "kind": "warped",
                           "note": "按文件里的二维经纬度重采样到经纬度网格"}
                    step = 1
    if geo is None:
        height, width = arr.shape
        geo = {"epsg": 3857, "transform": (0.0, 1.0, 0.0, float(height), 0.0, -1.0),
               "kind": "local", "note": "这个变量没有经纬度坐标，先按临时坐标摆放"}

    if step > 1:
        arr = arr[::step, ::step]
        tx = geo["transform"]
        geo["transform"] = (tx[0], tx[1] * step, 0.0, tx[3], 0.0, tx[5] * step)

    key = cache.key("multidim", str(path), f"{entry['name']}|{idx}|{step}|v3")
    dest = cache.blob_path("multidim", key, ".tif")
    if dest is None:
        raise MultiDimError("缓存目录写不进去，没法准备这张图")
    if not dest.exists() or dest.stat().st_size == 0:
        labels = info.get("times") or []
        frame = labels[idx].get("label") if idx < len(labels) else None
        desc = entry["name"] + (" · " + str(frame) if frame else "")
        _write_tif(str(dest), arr, geo["transform"], geo.get("epsg"), geo.get("wkt"), desc)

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
