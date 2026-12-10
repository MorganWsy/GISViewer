/* 界面文字的中英两套说法。
 *
 * 约定：代码里不写死中文，一律 t('键名')；HTML 里用 data-i18n / data-i18n-tip /
 * data-i18n-ph 标出要翻的节点，applyI18n() 负责填。
 *
 * 英文没写到的键会退回中文，所以可以分批补，界面不会出现空字符串或键名。
 */
(function () {
  'use strict';

  const STORE = 'tulan.lang';
  const LANGS = ['zh', 'en'];

  const zh = {
    'lang.zh': '中文',
    'lang.en': 'English',

    'chrome.settings': '设置：**底图**、**密钥**、**显示**与**快捷键**',
    'chrome.closeSettings': '关闭设置',
    'chrome.expandLegend': '展开图例',
    'chrome.collapseLegend': '收起图例',
    'chrome.collapseChip': '收起文件信息',
    'chrome.expandChip': '展开文件信息',
    'chrome.ramp': '色带：点击更换',
    'chrome.showKey': '显示密钥',
    'chrome.pickDir': '选择一个固定目录',
    'chrome.pickCache': '选择缓存目录',
    'chrome.clearDefault': '清除，恢复默认',
    'chrome.checkNow': '现在检查',
    'chrome.repo': '在浏览器中打开 github.com/MorganWsy/GISViewer',
    'chrome.newHotkey': '点击后按下新的组合键',

    'legend.title': '图例',
    'legend.ramp.auto': '色带：自动（{0}）',
    'legend.ramp.pick': '色带：{0}。点击更换',
    'pyr.title': '创建金字塔',
    'pyr.sub': '为影像生成一组逐级降采样的显示副本',
    'pyr.fact.size': '原始尺寸',
    'pyr.fact.bytes': '文件大小',
    'pyr.fact.levels': '副本层级',
    'pyr.fact.where': '保存位置',
    'pyr.where.value': '本机缓存目录',
    'pyr.method': '采样方法',
    'pyr.m.average': '平均值',
    'pyr.d.average': '区域等权汇总，取值不越界',
    'pyr.m.bilinear': '双线性',
    'pyr.d.bilinear': '邻域加权插值，过渡更连续',
    'pyr.m.cubic': '三次卷积',
    'pyr.d.cubic': '锐度最好，边缘可能过冲',
    'pyr.m.nearest': '最近邻',
    'pyr.d.nearest': '只取原值，不生成新的类别',
    'pyr.tag.cont': '连续数据',
    'pyr.tag.cat': '分类数据',
    'pyr.rec': '推荐',
    'pyr.note': '副本保存在本机缓存目录，不会改动原文件及其所在文件夹。创建过程在后台进行，可以随时取消。',
    'pyr.never': '以后不再询问',
    'pyr.skip': '暂不创建',
    'pyr.build': '创建',
    'rail.bandName': '名称',
    'rail.dataType': '数据类型',
    'rail.unit': '数值单位',
    'rail.colormap': '色表',
    'rail.geomType': '几何类型',
    'rail.featureCount': '要素数',
    'rail.hasZ': 'Z 值坐标',
    'rail.hasM': 'M 值坐标',
    'rail.encoding': '属性表编码',
    'rail.variables': '变量数',
    'rail.format': '格式',
    'rail.sampleTile': '取样',
    'rail.readFailed': '读取失败',
    'ramp.title': '色带',
    'ramp.auto': '自动，按数据类型',
    'ramp.autoWith': '自动，按数据类型（{0}）',
    'ramp.autoNamed': '自动，{0}',
    'ramp.cont': '连续数据',
    'ramp.cat': '分类数据',
    'md.frame': '第 {0} 帧',
    'rail.md': '多维数据',
    'rail.mdContainer': '容器',
    'rail.mdVar': '变量',
    'rail.mdTime': '时间',
    'md.switching': '正在读取{0}里的这一帧…',
    'md.slicing': '正在加载图层…',
    'tip.mdContainer': '这类文件把一整条时间轴或多个变量装在同一个文件里。\n这里写的是它用的容器格式（netCDF、HDF5、HDF4），不是数据内容本身。\n打开时会先切出当前这一帧画到地图上，切换变量或时间在图例上方选。',
    'rail.projRec': '推荐投影',
    'rail.projAlbers': '中国等积圆锥投影（中央经线 105°、标准纬线 25°/47°，无标准 EPSG 编码）',
    'rail.projAlbersN': 'China Albers Equal Area Conic',
    'rail.projGk3': 'CGCS2000 3 度分带高斯克吕格 {0} 带（EPSG:{1}）',
    'rail.projGk3N': 'CGCS2000 3 Degree GK zone {0}',
    'rail.projGk6': 'CGCS2000 6 度分带高斯克吕格 {0} 带（EPSG:{1}）',
    'rail.projGk6N': 'CGCS2000 GK zone {0}',
    'rail.projUtm': 'WGS84 UTM {0} 带（EPSG:{1}）',
    'rail.projUtmN': 'WGS 1984 UTM zone {0}',
    'rail.projMerc': 'WGS84 Web 墨卡托（EPSG:3857）',
    'rail.projMercN': 'WGS 1984 Web Mercator (auxiliary sphere)',
    'rail.projRobinson': '罗宾森投影（ESRI:54030，无 EPSG 编码）',
    'rail.projRobinsonN': 'World Robinson',
    'tip.projRec': '按数据范围整理的投影坐标系，供转换坐标时参考。\n1. 名称写法与 ArcGIS Pro 一致，中文名与编码换行附在下面。\n2. 已是投影坐标的数据同样列出：原来的投影不一定适合当前范围。\n3. 覆盖全球的数据推荐 Web 墨卡托，与底图一致；全球版面制图可换罗宾森投影。\n4. 带号按范围中心经度算，范围跨带时任选其一，变形差异通常可以忽略。',

    'set.title': '设置',
    'set.nav.base': '底图',
    'set.nav.render': '栅格与矢量',
    'set.nav.look': '外观',
    'set.nav.file': '文件',
    'set.nav.sys': '系统',
    'set.nav.about': '关于',
    /* ---------- 设置页每一项的 ⓘ 气泡：一行一条，圆点分条 ---------- */
    'set.tip.basemap': '底图只用来作位置参照，不参与读数与量算。\n天地图、高德是国内服务，国外区域建议换 Esri 或 OpenStreetMap。\n密钥和注记跟着所选底图自动显隐。',
    'set.tip.annotation': '天地图影像自身不带地名、道路名这些文字。\n勾上后叠加一层专门的注记瓦片，地名才显示。\n只在底图为天地图影像时可用。',
    'set.tip.key': '调用天地图服务需要自己的密钥。\n到天地图官网（tianditu.gov.cn）免费申请，填一次后保存。\n不用密钥的底图（Esri、OpenStreetMap、高德）不受影响。',
    'set.tip.ramp': '给栅格数值配色用的渐变方案，只影响显示。\n图例顶部的色带条也能临时换，这里改的是默认值。\n科学数据建议用语义色带，如植被指数用绿棕渐变。',
    'set.tip.classCount': '按数值分成几级上色（分级设色）。\n级数少，图面简明但丢了细节；级数多，细节多但图面花。\n只对单波段分级图有效，多波段彩色合成不走这里。',
    'set.tip.legendDec': '图例数值统一保留的小数位。\n自动：按数据量级和缩放系数自己挑位数，多数时候不用管。\n固定 0～6 位：图例里所有数值按此位数显示。',
    'set.tip.nodata': '被标记为无效的像元怎么画。\n透明：让底图透出来，最常用。\n固定色：用指定颜色填满，看覆盖范围更直观。',
    'set.tip.rasterDefault': '打开多波段影像时默认看哪一种。\n单波段：按数值上色，适合科学数据。\n彩色合成：红绿蓝合成真彩色，适合卫星影像。',
    'set.tip.vectorColor': '矢量要素的填充色，点是填色、线是描色。\n每次打开文件可以临时在地图上改，这里改的是默认值。',
    'set.tip.drawLimit': '拖动地图时一次最多画多少个要素。\n数值大看得全但拖动变慢，数值小拖动流畅但可能缺边角。\n超出部分在停止拖动后自动补齐。',
    'set.tip.maxFeatures': '属性表每批读取的条数。\n批大：翻页少但每次等待久；批小：响应快但翻页多。\n数据量大时建议用默认值。',
    'set.tip.lang': '整套界面文字换成中文或英文。\n数据里的字段名、坐标系名称等来自数据本身，不随此设置变。',
    'set.tip.theme': '深色、浅色或跟随系统。\n只改软件自身的配色，不影响地图和数据的颜色。',
    'set.tip.fontUi': '界面文字（菜单、右栏、浮层）用的字体。\n列表里只列系统里实际安装了的字体。',
    'set.tip.fontNum': '数字、坐标、英文标签用的字体。\n等宽字体下数字对得齐，看长坐标更舒服。',
    'set.tip.unitLang': '长度、角度单位的写法。\n英文符号：m、km、°；中文：米、千米、度。\n只是写法不同，换算不受影响。',
    'set.tip.zoom': '整套界面文字的缩放，不动地图。\n高分辨率屏幕上建议调大。',
    'set.tip.alpha': '右侧信息栏、浮层的背景不透明度。\n调低能透出地图，但文字对比度也会下降。',
    'set.tip.toastSec': '底部提示气泡停留多久后自动消失。\n设长一点不容易错过重要提示。',
    'set.tip.ctxMenu': '在资源管理器里右键文件，菜单里加一项「用图览打开」。\n只是写入注册表的一项开关，卸载或关掉后自动清理。',
    'set.tip.openDir': '点顶栏文件夹按钮时，文件框默认停在这个目录。\n留空则用上次打开的位置。',
    'set.tip.restore': '启动时自动重新打开上次看的文件并回到当时的视野。\n关掉后每次启动就是干净的一张白图。',
    'set.tip.recentMax': '「最近打开」列表最多记几条，超出后旧的被挤掉。\n改小只影响列表，不删数据。',
    'set.tip.cache': '金字塔、切片帧、直方图这类读取缓存放在这个目录。\n可以指到空间宽裕的盘；原始数据不会被复制或改动。\n「打开文件夹」直接看它，「清空缓存」只影响下次读取的速度。',
    'set.tip.copies': '从资源管理器拖进来的文件会先复制到这里再读取。\n正常退出时自动删除；异常退出留下的按「副本保留时长」清理。\n读取加速用的缓存在「缓存位置」那一栏，不是这个目录。',
    'set.tip.keepHours': '拖进来的文件先复制再读取，正常退出时当场删除副本。\n这项管的是异常退出（断电、强制结束）留下的副本保留多久，超过后启动时自动清理。',
    'set.tip.autoStart': '登录 Windows 后自动启动图览。\n写的是当前用户的启动项，不需要管理员权限。',
    'set.tip.topmost': '开启后窗口始终显示在其他程序之上：切到大纲、表格或其他软件时不会被盖住。\n顶栏最小化按钮左边那枚置顶按钮和这里同一个开关，两边同步。',
    'set.tip.pyrAsk': '打开大影像时，如果原文件还没有金字塔，会先问一次要不要建。\n选过「以后不再询问」之后开关会自动关闭，在这里重新打开即可恢复询问。\n金字塔只是缓存里的显示副本，原文件不会被改动。',
    'set.tip.deskLnk': '在桌面放一个图览的快捷方式。\n删了这里可以随时补回。',
    'set.tip.closeAct': '点右上角关闭按钮时软件怎么做。\n驻留托盘：窗口收起、后台待命，热键一键唤回。\n直接退出：真正退出程序。',
    'set.tip.closeAsk': '关闭前再问一次，防止误点。\n选了「直接退出」且不询问，关了就是真关了。',
    'set.tip.updFreq': '隔多久自动检查一次新版本。\n旁边的按钮随时手动检查。\n检查只读服务器上的清单，不会自动下载安装。',
    'set.tip.hotkey': '这组快捷键是全局的：在任何程序里按下都能把图览唤到前台。\n点右侧按钮后直接按新的组合键即可修改。',
    'set.tip.hotkey2': '在资源管理器或桌面选中文件后按下，直接在图览中打开。\n空格单独按下已被系统占用，要搭配 Ctrl、Alt 这类修饰键。',
    'set.about.updFreq': '检查更新',

    'set.base.label': '底图',
    'set.base.none': '无底图',
    'set.base.tdtImg': '天地图影像',
    'set.base.tdtVec': '天地图矢量',
    'set.base.esri': 'Esri 卫星影像',
    'set.base.osm': 'OpenStreetMap',
    'set.base.amap': '高德影像',
    'set.base.annot': '天地图注记',
    'set.base.key': '天地图密钥',
    'set.base.keyPh': '填一次就行，之后不用管',

    'set.render.ramp': '色带',
    'set.render.classes': '分级级数',
    'set.render.classN': '{0} 级',
    'set.render.classDefault': '{0} 级（默认）',
    'set.render.legendDec': '图例小数位',
    'set.render.legendDecAuto': '自动（默认）',
    'set.render.legendDecN': '{0} 位',
    'set.render.nodata': '无数据像元',
    'set.render.nodataTransparent': '透出底图（默认）',
    'set.render.nodataBlack': '涂黑',
    'set.render.nodataWhite': '涂白',
    'set.render.multi': '多波段默认显示',
    'set.render.multiComposite': '前三个波段合成（默认）',
    'set.render.multiSingle': '第一个波段，单色分级',
    'set.render.vecColor': '要素颜色',
    'set.render.colorOrange': '橙（默认）',
    'set.render.colorYellow': '明黄',
    'set.render.colorCyan': '青',
    'set.render.colorGreen': '草绿',
    'set.render.colorMagenta': '品红',
    'set.render.drawLimit': '视野内单次绘制',
    'set.render.limitN': '{0} 个',
    'set.render.limitFast': '{0} 个（快）',
    'set.render.limitDefault': '{0} 个（默认）',
    'set.render.limitSlow': '{0} 个（大图层会慢）',
    'set.render.precision': '几何精度',
    'set.render.precisionAuto': '自动（推荐）',
    'set.render.precisionAccurate': '精确优先',
    'set.render.precisionFast': '速度优先',
    'set.render.attrBatch': '属性表每批条数',
    'set.render.rowsN': '{0} 条',
    'set.render.rowsDefault': '{0} 条（默认）',
    'set.render.rowsSlow': '{0} 条（大图层会慢）',

    'set.look.theme': '主题',
    'set.look.themeAuto': '跟随系统',
    'set.look.themeLight': '浅色',
    'set.look.themeDark': '深色',
    'set.look.themePaper': '暖纸',
    'set.look.themeInk': '墨黑',
    'set.look.themeSlate': '青岩',
    'set.look.fontUi': '界面字体',
    'set.look.fontNum': '数字与英文字体',
    'set.look.unit': '单位显示',
    'set.look.unitEn': '英文（m、km、°）',
    'set.look.unitZh': '中文（米、千米、度）',
    'set.look.zoom': '界面字号',
    'set.look.zoomN': '{0}%',
    'set.look.zoomCompact': '{0}%（紧凑）',
    'set.look.zoomDefault': '{0}%（默认）',
    'set.look.zoomTiring': '{0}%（费眼）',
    'set.look.alpha': '面板不透明度',
    'set.look.toast': '浮窗停留时间',
    'set.look.toastN': '{0} 秒',
    'set.look.toastDefault': '{0} 秒（默认）',
    'set.look.lang': '界面语言',

    'set.file.ctxMenu': '资源管理器右键',
    'set.file.ctxOpen': '用图览打开',
    'set.file.openDir': '文件框起始目录',
    'set.file.openDirPh': '点右侧按钮选择，留空则跟随上次打开文件',
    'set.file.restore': '启动时恢复上次文件',
    'set.file.recent': '最近打开条数',
    'set.file.recentN': '{0} 条',
    'set.file.recentDefault': '{0} 条（默认）',
    'set.file.cacheDir': '副本存放位置',
    'set.file.cacheDirPh': '点右侧按钮选择，留空则用系统临时目录',
    'set.file.keep': '副本保留时长',
    'set.file.keepN': '{0} 小时',
    'set.file.keepDefault': '{0} 小时（默认）',
    'set.file.keepDays': '{0} 天',
    'set.file.cachePath': '缓存位置',
    'set.file.openFolder': '打开文件夹',
    'set.file.clearCache': '清空缓存',
    'set.file.counting': '正在统计…',

    'set.sys.autostart': '开机自启动',
    'set.sys.topmost': '窗口置顶',
    'set.sys.pyrAsk': '打开大影像时询问创建金字塔',
    'set.sys.deskLnk': '桌面快捷方式',
    'set.sys.closeAct': '关闭按钮行为',
    'set.sys.closeMin': '驻留托盘',
    'set.sys.closeExit': '直接退出',
    'set.sys.closeAsk': '关闭时询问',
    'set.sys.keys': '键盘操作',
    'set.sys.keyToggle': '唤出或收起窗口',
    'set.sys.keyOpen': '打开资源管理器中选中的文件',
    'set.sys.keyCheck': '对资源管理器中选中的文件做体检',
    'set.sys.keyClose': '收起提示、识别弹窗与属性表',
    'set.sys.keyFit': '回到全图',
    'set.sys.keyFind': '定位到属性表查找框',
    'set.sys.keyEnter': '路径框回车：打开文件或按坐标定位',
    'set.sys.reset': '恢复默认',

    'set.about.version': '版本',
    'set.about.repo': '项目仓库',
  };

  const en = {
    'lang.zh': '中文',
    'lang.en': 'English',

    'chrome.settings': 'Settings: **basemap**, **key**, **display** and **shortcuts**',
    'chrome.closeSettings': 'Close settings',
    'chrome.expandLegend': 'Expand legend',
    'chrome.collapseLegend': 'Collapse legend',
    'chrome.collapseChip': 'Collapse file info',
    'chrome.expandChip': 'Expand file info',
    'chrome.ramp': 'Colour ramp: click to change',
    'chrome.showKey': 'Show key',
    'chrome.pickDir': 'Choose a fixed folder',
    'chrome.pickCache': 'Choose cache folder',
    'chrome.clearDefault': 'Clear and use the default',
    'chrome.checkNow': 'Check now',
    'chrome.repo': 'Open github.com/MorganWsy/GISViewer in your browser',
    'chrome.newHotkey': 'Click, then press a new key combination',

    'legend.title': 'Legend',
    'legend.ramp.auto': 'Colour ramp: auto ({0})',
    'legend.ramp.pick': 'Colour ramp: {0}. Click to change',
    'pyr.title': 'Create pyramids',
    'pyr.sub': 'Build a set of downsampled copies so the image opens fast',
    'pyr.fact.size': 'Pixels',
    'pyr.fact.bytes': 'File size',
    'pyr.fact.levels': 'Levels',
    'pyr.fact.where': 'Stored in',
    'pyr.where.value': 'the local cache folder',
    'pyr.method': 'Resampling',
    'pyr.m.average': 'Average',
    'pyr.d.average': 'Equal-weight mean, never leaves the value range',
    'pyr.m.bilinear': 'Bilinear',
    'pyr.d.bilinear': 'Distance-weighted neighbours, smoother transitions',
    'pyr.m.cubic': 'Cubic',
    'pyr.d.cubic': 'Sharpest, may overshoot at edges',
    'pyr.m.nearest': 'Nearest',
    'pyr.d.nearest': 'Reuses original values, invents no classes',
    'pyr.tag.cont': 'Continuous',
    'pyr.tag.cat': 'Categorical',
    'pyr.rec': 'Suggested',
    'pyr.note': 'The copy lives in the local cache. Your file and its folder are not touched. Building runs in the background and can be cancelled.',
    'pyr.never': "Don't ask again",
    'pyr.skip': 'Not now',
    'pyr.build': 'Create',
    'rail.bandName': 'Name',
    'rail.dataType': 'Data type',
    'rail.unit': 'Unit',
    'rail.colormap': 'Colour table',
    'rail.geomType': 'Geometry',
    'rail.featureCount': 'Features',
    'rail.hasZ': 'Has Z',
    'rail.hasM': 'Has M',
    'rail.encoding': 'Attribute encoding',
    'rail.variables': 'Variables',
    'rail.format': 'Format',
    'rail.sampleTile': 'Tile',
    'rail.readFailed': 'Read failed',
    'ramp.title': 'Colour ramp',
    'ramp.auto': 'Auto, by data type',
    'ramp.autoWith': 'Auto, by data type ({0})',
    'ramp.autoNamed': 'Auto, {0}',
    'ramp.cont': 'Continuous',
    'ramp.cat': 'Categorical',
    'md.frame': 'Frame {0}',
    'rail.md': 'Multi-dimensional',
    'rail.mdContainer': 'Container',
    'rail.mdVar': 'Variable',
    'rail.mdTime': 'Time',
    'md.switching': 'Reading this frame from {0}…',
    'md.slicing': 'Loading layer…',
    'tip.mdContainer': 'Files like this pack a whole time axis or several variables into one file.\nThis row shows the container format it uses (netCDF, HDF5, HDF4), not the data itself.\nOne frame is sliced out to draw on the map at open time; switch variable or frame above the legend.',
    'rail.projRec': 'Suggested CRS',
    'rail.projAlbers': 'China equal-area conic (CM 105\u00b0, SP 25\u00b0/47\u00b0, no standard EPSG code)',
    'rail.projAlbersN': 'China Albers Equal Area Conic',
    'rail.projGk3': 'CGCS2000 3-degree Gauss-Kruger zone {0} (EPSG:{1})',
    'rail.projGk3N': 'CGCS2000 3 Degree GK zone {0}',
    'rail.projGk6': 'CGCS2000 6-degree Gauss-Kruger zone {0} (EPSG:{1})',
    'rail.projGk6N': 'CGCS2000 GK zone {0}',
    'rail.projUtm': 'WGS 84 UTM zone {0} (EPSG:{1})',
    'rail.projUtmN': 'WGS 1984 UTM zone {0}',
    'rail.projMerc': 'WGS 84 Web Mercator (EPSG:3857)',
    'rail.projMercN': 'WGS 1984 Web Mercator (auxiliary sphere)',
    'rail.projRobinson': 'Robinson (ESRI:54030, no EPSG code)',
    'rail.projRobinsonN': 'World Robinson',
    'tip.projRec': 'Projected CRSs that suit this data extent, for reference when reprojecting.\n1. Names follow ArcGIS Pro wording; the long name and EPSG code sit on the line below.\n2. Already-projected data gets the list too: the stored projection is not always a good fit.\n3. Global coverage: Web Mercator matches the basemap; Robinson suits global print layouts.\n4. Zone numbers follow the extent centre longitude; when the extent spans zones, either works.',

    'set.title': 'Settings',
    'set.nav.base': 'Basemap',
    'set.nav.render': 'Raster & vector',
    'set.nav.look': 'Appearance',
    'set.nav.file': 'Files',
    'set.nav.sys': 'System',
    'set.nav.about': 'About',
    /* ---------- Settings page per-item tip bubbles ---------- */
    'set.tip.basemap': 'The basemap is only a positional backdrop; it plays no role in reading or measuring.\nTianditu and Amap are China-focused services; for other regions prefer Esri or OpenStreetMap.\nThe key and annotation rows appear only for the map that needs them.',
    'set.tip.annotation': 'Tianditu imagery itself carries no place names or road labels.\nWhen checked, a dedicated annotation tile layer is added so names show.\nOnly available while the basemap is Tianditu imagery.',
    'set.tip.key': 'Your own key is required to call the Tianditu service.\nApply for one for free at tianditu.gov.cn, then fill it in once and save.\nMaps that need no key (Esri, OpenStreetMap, Amap) are unaffected.',
    'set.tip.ramp': 'The color scheme used to paint raster values; display only.\nThe ramp bar atop the legend changes it per file; this sets the default.\nFor scientific data prefer the semantic ramps, e.g. the green-brown one for vegetation indices.',
    'set.tip.classCount': 'How many levels the values are grouped into (classified coloring).\nFewer levels: simpler map, less detail; more levels: more detail, busier map.\nApplies to single-band classified rasters only; multi-band true color is unaffected.',
    'set.tip.legendDec': 'Decimal places kept for every legend number.\nAuto: picked from the data magnitude and pixel scale, fine for most cases.\nA fixed 0-6: every legend number shows exactly that many digits.',
    'set.tip.nodata': 'How pixels marked as invalid are drawn.\nTransparent: lets the basemap show through, the usual choice.\nSolid color: fills them so the coverage extent reads at a glance.',
    'set.tip.rasterDefault': 'Which view a multi-band image opens in by default.\nSingle band: values colored by ramp, for scientific data.\nTrue color: red-green-blue composite, for satellite imagery.',
    'set.tip.vectorColor': 'The fill color of vector features: fill for polygons and points, stroke for lines.\nCan be changed per file on the map; this sets the default.',
    'set.tip.drawLimit': 'How many features are drawn per pass while dragging.\nLarger: more complete but dragging gets sluggish; smaller: smoother but corners may lag behind.\nAnything missing is filled in after the drag stops.',
    'set.tip.maxFeatures': 'How many rows the attribute table reads per batch.\nLarger batches: fewer page turns but longer waits; smaller: snappier but more paging.\nThe default suits large datasets.',
    'set.tip.lang': 'Switches every interface string between Chinese and English.\nField names, CRS names and the like come from the data itself and are unaffected.',
    'set.tip.theme': 'Dark, light, or follow the system.\nOnly restyles the app itself; map and data colors are untouched.',
    'set.tip.fontUi': 'The typeface for interface text (menus, rail, popovers).\nThe list only shows fonts actually installed on this system.',
    'set.tip.fontNum': 'The typeface for digits, coordinates and Latin labels.\nA monospaced font keeps digit columns aligned, easier for long coordinates.',
    'set.tip.unitLang': 'How length and angle units are written.\nLatin symbols: m, km, °; Chinese: mi, qianmi, du.\nOnly the wording; conversion is unaffected.',
    'set.tip.zoom': 'Scales all interface text without touching the map.\nLarger helps on high-resolution screens.',
    'set.tip.alpha': 'Background opacity of the right rail and popovers.\nLower values reveal the map but reduce text contrast.',
    'set.tip.toastSec': 'How long a bottom toast stays before auto-dismissing.\nLonger makes important hints harder to miss.',
    'set.tip.ctxMenu': 'Adds an "Open with Tulan" entry to the Explorer right-click menu.\nA single registry switch; uninstalling or toggling off cleans it up.',
    'set.tip.openDir': 'The folder the file dialog starts in when you press the folder button.\nLeave empty to always start from the last location.',
    'set.tip.restore': 'On startup, reopen the last-viewed file and restore its viewport.\nTurn off to always start with a clean, empty map.',
    'set.tip.recentMax': 'How many entries the recent list keeps; older ones drop off.\nShrinking only trims the list, no data is deleted.',
    'set.tip.cache': 'Read caches such as pyramids, sliced frames and histograms live in this directory.\nIt can point to a roomier disk; original data is never copied or modified.\n"Open folder" shows it; "Clear cache" only slows the next open.',
    'set.tip.copies': 'Files dragged in from Explorer are copied here first, then read.\nDeleted on a normal exit; crash leftovers are cleaned per the retention setting.\nThe read-acceleration cache lives in the "Cache location" row, not this one.',
    'set.tip.keepHours': 'Dragged-in files are copied first and read from the copy; a normal exit deletes it on the spot.\nThis is how long crash leftovers stay before the next startup sweeps them.',
    'set.tip.autoStart': 'Start Tulan automatically after logging into Windows.\nA per-user startup entry; no admin rights needed.',
    'set.tip.topmost': 'Keeps the window above all other programs: it never hides behind outlines, tables or other apps.\nThe pin button left of the minimize button is the same switch, kept in sync.',
    'set.tip.pyrAsk': 'When a large image has no pyramid yet, ask once whether to build it.\nAfter choosing "never ask again" the switch turns itself off; re-enable it here to get the question back.\nThe pyramid is only a cached display copy; the original file is untouched.',
    'set.tip.deskLnk': 'Puts a Tulan shortcut on the desktop.\nDeleted by hand? Recreate it here anytime.',
    'set.tip.closeAct': 'What the close button does.\nTray: hides the window and stays in the background, one hotkey brings it back.\nExit: quits for real.',
    'set.tip.closeAsk': 'Asks once more before closing, against accidental clicks.\nWith "Exit" plus no ask, close really means close.',
    'set.tip.updFreq': 'How often to check for a new version.\nThe button next to it checks right now.\nChecking only reads the manifest; nothing is downloaded or installed.',
    'set.tip.hotkey': 'This hotkey is global: pressing it in any program brings Tulan to the front.\nClick the button on the right, then just press the new combination.',
    'set.tip.hotkey2': 'Press it with a file selected in Explorer or on the desktop to open it straight in Tulan.\nSpace alone is taken by the system; combine it with Ctrl, Alt and the like.',
    'set.about.updFreq': 'Check for updates',

    'set.base.label': 'Basemap',
    'set.base.none': 'None',
    'set.base.tdtImg': 'Tianditu imagery',
    'set.base.tdtVec': 'Tianditu vector',
    'set.base.esri': 'Esri satellite',
    'set.base.osm': 'OpenStreetMap',
    'set.base.amap': 'Amap imagery',
    'set.base.annot': 'Tianditu labels',
    'set.base.key': 'Tianditu key',
    'set.base.keyPh': 'Fill it in once; you will not need it again',

    'set.render.ramp': 'Colour ramp',
    'set.render.classes': 'Classes',
    'set.render.classN': '{0} classes',
    'set.render.classDefault': '{0} classes (default)',
    'set.render.legendDec': 'Legend decimals',
    'set.render.legendDecAuto': 'Auto (default)',
    'set.render.legendDecN': '{0} dp',
    'set.render.nodata': 'NoData pixels',
    'set.render.nodataTransparent': 'Show basemap through (default)',
    'set.render.nodataBlack': 'Paint black',
    'set.render.nodataWhite': 'Paint white',
    'set.render.multi': 'Multi-band default',
    'set.render.multiComposite': 'First three bands as RGB (default)',
    'set.render.multiSingle': 'First band only, graduated',
    'set.render.vecColor': 'Feature colour',
    'set.render.colorOrange': 'Orange (default)',
    'set.render.colorYellow': 'Yellow',
    'set.render.colorCyan': 'Cyan',
    'set.render.colorGreen': 'Green',
    'set.render.colorMagenta': 'Magenta',
    'set.render.drawLimit': 'Features drawn per view',
    'set.render.limitN': '{0} features',
    'set.render.limitFast': '{0} features (fast)',
    'set.render.limitDefault': '{0} features (default)',
    'set.render.limitSlow': '{0} features (slow on large layers)',
    'set.render.precision': 'Geometry precision',
    'set.render.precisionAuto': 'Auto (recommended)',
    'set.render.precisionAccurate': 'Precision first',
    'set.render.precisionFast': 'Speed first',
    'set.render.attrBatch': 'Attribute rows per batch',
    'set.render.rowsN': '{0} rows',
    'set.render.rowsDefault': '{0} rows (default)',
    'set.render.rowsSlow': '{0} rows (slow on large layers)',

    'set.look.theme': 'Theme',
    'set.look.themeAuto': 'Follow system',
    'set.look.themeLight': 'Light',
    'set.look.themeDark': 'Dark',
    'set.look.themePaper': 'Warm paper',
    'set.look.themeInk': 'Ink',
    'set.look.themeSlate': 'Slate',
    'set.look.fontUi': 'Interface font',
    'set.look.fontNum': 'Numbers and Latin font',
    'set.look.unit': 'Units',
    'set.look.unitEn': 'English (m, km, °)',
    'set.look.unitZh': 'Chinese (米, 千米, 度)',
    'set.look.zoom': 'Interface scale',
    'set.look.zoomN': '{0}%',
    'set.look.zoomCompact': '{0}% (compact)',
    'set.look.zoomDefault': '{0}% (default)',
    'set.look.zoomTiring': '{0}% (large)',
    'set.look.alpha': 'Panel opacity',
    'set.look.toast': 'Toast duration',
    'set.look.toastN': '{0} s',
    'set.look.toastDefault': '{0} s (default)',
    'set.look.lang': 'Language',

    'set.file.ctxMenu': 'Explorer context menu',
    'set.file.ctxOpen': 'Open with Tulan',
    'set.file.openDir': 'Start folder for the file dialog',
    'set.file.openDirPh': 'Pick a folder on the right; empty follows the last opened file',
    'set.file.restore': 'Reopen the last file at startup',
    'set.file.recent': 'Recent entries',
    'set.file.recentN': '{0} items',
    'set.file.recentDefault': '{0} items (default)',
    'set.file.cacheDir': 'Working copy folder',
    'set.file.cacheDirPh': 'Pick a folder on the right; empty uses the system temp folder',
    'set.file.keep': 'Keep working copies for',
    'set.file.keepN': '{0} hours',
    'set.file.keepDefault': '{0} hours (default)',
    'set.file.keepDays': '{0} days',
    'set.file.cachePath': 'Cache folder',
    'set.file.openFolder': 'Open folder',
    'set.file.clearCache': 'Clear cache',
    'set.file.counting': 'Counting…',

    'set.sys.autostart': 'Start with Windows',
    'set.sys.topmost': 'Always on top',
    'set.sys.pyrAsk': 'Ask before building pyramids',
    'set.sys.deskLnk': 'Desktop shortcut',
    'set.sys.closeAct': 'Close button',
    'set.sys.closeMin': 'Keep in tray',
    'set.sys.closeExit': 'Exit',
    'set.sys.closeAsk': 'Ask when closing',
    'set.sys.keys': 'Keyboard',
    'set.sys.keyToggle': 'Show or hide the window',
    'set.sys.keyOpen': 'Open the file selected in Explorer',
    'set.sys.keyCheck': 'Check the file selected in Explorer',
    'set.sys.keyClose': 'Dismiss tips, identify popups and the attribute table',
    'set.sys.keyFit': 'Back to the full extent',
    'set.sys.keyFind': 'Focus the attribute search box',
    'set.sys.keyEnter': 'Enter in the path box: open a file or locate coordinates',
    'set.sys.reset': 'Reset',

    'set.about.version': 'Version',
    'set.about.repo': 'Repository',
  };

  const DICT = { zh, en };
  let current = 'zh';

  function read() {
    try {
      const got = localStorage.getItem(STORE);
      return LANGS.includes(got) ? got : 'zh';
    } catch {
      return 'zh';
    }
  }

  function fill(text, args) {
    if (!args || !args.length) return text;
    return text.replace(/\{(\d+)\}/g, function (all, idx) {
      const got = args[Number(idx)];
      return got === undefined ? all : String(got);
    });
  }

  function t(key, ...args) {
    const table = DICT[current] || zh;
    let text = table[key];
    if (text === undefined) text = zh[key];
    if (text === undefined) return key;
    return fill(text, args);
  }

  function applyI18n(root) {
    const scope = root || document;
    scope.querySelectorAll('[data-i18n]').forEach(function (node) {
      const args = (node.getAttribute('data-i18n-args') || '')
        .split(',')
        .map(function (v) { return v.trim(); })
        .filter(function (v) { return v !== ''; });
      node.textContent = t(node.getAttribute('data-i18n'), ...args);
    });
    scope.querySelectorAll('[data-i18n-tip]').forEach(function (node) {
      const text = t(node.getAttribute('data-i18n-tip'));
      node.setAttribute('data-tip', text);
      if (node.hasAttribute('aria-label')) node.setAttribute('aria-label', text);
    });
    scope.querySelectorAll('[data-i18n-ph]').forEach(function (node) {
      node.setAttribute('placeholder', t(node.getAttribute('data-i18n-ph')));
    });
  }

  function setLang(lang) {
    current = LANGS.includes(lang) ? lang : 'zh';
    try {
      localStorage.setItem(STORE, current);
    } catch {
      /* 隐私模式下写不进去，这一次照样用 */
    }
    document.documentElement.lang = current === 'en' ? 'en' : 'zh-CN';
    applyI18n();
    window.dispatchEvent(new CustomEvent('tulan:lang', { detail: current }));
  }

  function langNow() {
    return current;
  }

  current = read();
  document.documentElement.lang = current === 'en' ? 'en' : 'zh-CN';

  window.t = t;
  window.setLang = setLang;
  window.langNow = langNow;
  window.applyI18n = applyI18n;

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { applyI18n(); });
  } else {
    applyI18n();
  }
})();
