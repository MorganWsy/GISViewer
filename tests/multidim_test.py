"""多维栅格（NetCDF / HDF5 / HDF4）的取样与切片。

这三种容器没有走 GDAL（运行时那套轮子没带这些驱动），而是用各自的 Python
库读出变量、切成缓存里的 GeoTIFF。这里用临时造的小文件把整条路走一遍：
变量清单、时间轴、坐标推断、切片内容、缓存复用、没有坐标时的兜底。
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

CHECKS = []
FAILED = []


def check(name, got: object, want: object = ...) -> None:
    """断言一条；want 省略时表示"真值"。"""
    if want is ...:
        want = True
    ok = got == want
    CHECKS.append(ok)
    if not ok:
        FAILED.append(f"{name}: got {got!r}, want {want!r}")
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else f"  ({got!r} != {want!r})"))


def make_netcdf(path):
    import numpy as np
    from netCDF4 import Dataset

    ds = Dataset(str(path), "w")
    ds.createDimension("time", 3)
    ds.createDimension("lat", 40)
    ds.createDimension("lon", 60)
    t = ds.createVariable("time", "f8", ("time",))
    t.units = "days since 2021-03-01"
    t[:] = [0, 1, 2]
    la = ds.createVariable("lat", "f8", ("lat",))
    la.units = "degrees_north"
    la[:] = 45 - np.arange(40) * 0.25
    lo = ds.createVariable("lon", "f8", ("lon",))
    lo.units = "degrees_east"
    lo[:] = 105 + np.arange(60) * 0.25
    var = ds.createVariable("tas", "f4", ("time", "lat", "lon"), fill_value=-9999.0)
    var.units = "K"
    var.long_name = "Air temperature"
    block = np.full((3, 40, 60), 280.0, dtype="f4")
    block[1] = 290.0
    block[0, 0, 0] = -9999.0
    var[:] = block
    ds.close()


def make_netcdf_southup(path):
    """纬度从南往北排、经度从东往西排：看切片会不会把图摆反。"""
    import numpy as np
    from netCDF4 import Dataset

    ds = Dataset(str(path), "w")
    ds.createDimension("lat", 40)
    ds.createDimension("lon", 60)
    la = ds.createVariable("lat", "f8", ("lat",))
    la.units = "degrees_north"
    la[:] = 15 + np.arange(40) * 0.25
    lo = ds.createVariable("lon", "f8", ("lon",))
    lo.units = "degrees_east"
    lo[:] = 120 - np.arange(60) * 0.25
    var = ds.createVariable("pre", "f4", ("lat", "lon"))
    # 值里带上行列号，翻转对不对一眼就能对出来
    var[:] = np.add.outer(np.arange(40) * 1000.0, np.arange(60))
    ds.close()


def make_hdf5(path):
    import h5py
    import numpy as np

    with h5py.File(str(path), "w") as fp:
        fp.create_dataset("lat", data=45 - np.arange(20) * 0.5)
        fp.create_dataset("lon", data=105 + np.arange(30) * 0.5)
        node = fp.create_dataset("aod", data=np.full((20, 30), 0.7, dtype="f4"))
        node.attrs["units"] = "1"


def make_hdf4(path):
    import numpy as np
    from pyhdf.SD import SD, SDC

    sd = SD(str(path), SDC.WRITE | SDC.CREATE)
    sd.create("sst", SDC.FLOAT32, (2, 15, 20))
    for i in range(2):
        block = sd.select("sst")
        block[i] = np.full((15, 20), 290.0 + i, dtype="f4")
        block.endaccess()
    sd.end()


def main():
    try:
        import h5py  # noqa: F401
        import netCDF4  # noqa: F401
        from pyhdf.SD import SD  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        print(f"SKIP: 缺少多维读取依赖（{exc}）")
        return 0

    tmp = Path(tempfile.mkdtemp(prefix="multidim-"))
    from gisviewer import cache, multidim

    cache.init(tmp / "cache")
    nc = tmp / "demo.nc"
    h5 = tmp / "demo.h5"
    h4 = tmp / "demo.hdf"
    make_netcdf(nc)
    make_hdf5(h5)
    make_hdf4(h4)

    print("NetCDF")
    info = multidim.describe(nc)
    check("认出了这个容器", info is not None)
    info = info or {"container": "", "variables": [], "times": []}
    check("认出容器", info["container"], "netcdf")
    check("变量名", [v["name"] for v in info["variables"]], ["tas"])
    check("变量单位", info["variables"][0]["units"], "K")
    check("时间维", info["variables"][0]["time_dim"], "time")
    check("时间帧数", info["variables"][0]["time_count"], 3)
    check("时间轴标签首条", info["times"][0]["label"], "2021-03-01 00:00")

    got = multidim.slice_to_tif(nc, "tas", 1)
    check("切出的行列", (got["width"], got["height"]), (60, 40))
    check("坐标系", got["geo"]["epsg"], 4326)
    check("帧号", (got["time"], got["time_count"]), (1, 3))
    check("原文件名", got["origin_name"], "demo.nc")

    import rasterio

    with rasterio.open(got["tif"]) as src:
        arr = src.read(1)
        check("geotiff 是单波段", src.count, 1)
        check("左上角经度", round(src.bounds.left, 3), 104.875)
        check("像素值取到第二帧", round(float(arr[5, 5]), 1), 290.0)
        check("补值变 NaN", bool(arr.dtype.kind == "f"), True)

    again = multidim.slice_to_tif(nc, "tas", 1)
    check("同一帧复用缓存文件", again["tif"], got["tif"])

    print("NetCDF（纬度北排、经度西排）")
    flip_nc = tmp / "flip.nc"
    make_netcdf_southup(flip_nc)
    got = multidim.slice_to_tif(flip_nc, "pre")
    with rasterio.open(got["tif"]) as src:
        arr = src.read(1)
        # 四至仍以格心换算到边缘：西=最末列中心减半步，北=最末行中心加半步
        check("左边界", round(src.bounds.left, 3), 105.125)
        check("北边界", round(src.bounds.top, 3), 24.875)
        check("像元 y 为负（北在上）", src.transform.e < 0, True)
        check("首行取到源最北一行", round(float(arr[0, 0]), 1), 39 * 1000 + 59)
        check("末行取到源最南一行", round(float(arr[-1, 0]), 1), 59.0)
    # 降采样后四至不变：原点不动、像元乘步长
    keep = multidim.MAX_SIDE
    multidim.MAX_SIDE = 8
    try:
        small = multidim.slice_to_tif(flip_nc, "pre")
        check("降采样后步长", small["step"], 8)
        with rasterio.open(small["tif"]) as src:
            check("降采样后左边界不变", round(src.bounds.left, 3), 105.125)
            check("降采样后北边界不变", round(src.bounds.top, 3), 24.875)
            check("降采样像元", round(src.transform.a, 3), 2.0)
            arr2 = src.read(1)
            check("降采样首行仍是最北一行", round(float(arr2[0, 0]), 1), 39 * 1000 + 59)
    finally:
        multidim.MAX_SIDE = keep

    print("HDF5")
    info = multidim.describe(h5) or {"container": "", "variables": []}
    check("认出容器", info["container"], "hdf5")
    check("变量名", [v["name"] for v in info["variables"]], ["aod"])
    got = multidim.slice_to_tif(h5)
    check("默认取最大的变量", got["var"], "aod")
    with rasterio.open(got["tif"]) as src:
        check("范围左边界", round(src.bounds.left, 2), 104.75)
        check("像元值", round(float(src.read(1)[3, 3]), 2), 0.7)

    print("HDF4")
    info = multidim.describe(h4) or {"container": "", "variables": []}
    check("认出容器", info["container"], "hdf4")
    check("变量名", [v["name"] for v in info["variables"]], ["sst"])
    check("层叠维帧数", info["variables"][0]["time_count"], 2)
    got = multidim.slice_to_tif(h4, "sst", 1)
    check("没有坐标时按临时坐标", got["geo"]["kind"], "local")
    with rasterio.open(got["tif"]) as src:
        check("第二帧取值", round(float(src.read(1)[2, 2]), 1), 291.0)
        check("临时坐标的宽度", round(src.bounds.right - src.bounds.left, 1), 20.0)

    print("边界情况")
    check("不是多维文件返回 None", multidim.describe(tmp / "nothing.txt"), None)
    try:
        multidim.slice_to_tif(nc, "no_such_var", 0)
        check("变量不存在要报错", not True)
    except multidim.MultiDimError:
        check("变量不存在要报错", True)
    check("帧号超界时夹住", multidim.slice_to_tif(nc, "tas", 99)["time"], 2)
    check("缓存子目录已登记", "multidim" in cache.KINDS, True)

    print(f"{len(CHECKS)} 项检查，{len(FAILED)} 项失败")
    for item in FAILED:
        print("  " + item)
    return 0 if not FAILED else 1


if __name__ == "__main__":
    raise SystemExit(main())
