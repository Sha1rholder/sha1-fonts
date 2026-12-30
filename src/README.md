# Sha1字体构建

Sha1用fontmake编译Noto拉丁字体，用FontForge在不同字重和字宽下重绘[易混淆的字符和标点](../README.md#字形变化)。fontTools在内存中为重绘轮廓计算插值差分，直接替换原字形，为直立样式补入Noto简体中文字形，生成完整字体

## 快速开始

在仓库根目录运行以下命令。首次构建需要访问GitHub和Python包索引

```sh
nix develop
uv run --locked python src/main.py build
uv run --locked python -m unittest discover -s src/tests -t src
```

`build`在`sha1-fonts/`中生成4个家族的6个完整可变OTF，自动验证字形、步进和插值。最后一条命令运行回归测试

- `nix develop`进入与字体和网页CI相同的开发环境。[flake.nix](../flake.nix)提供Python 3.15、uv、curl、FontForge、HarfBuzz、Git、GitHub CLI、jq和xz，版本由[flake.lock](../flake.lock)锁定
- 已安装uv、curl和支持Python脚本的FontForge时，可跳过`nix develop`。若`PATH`中有`hb-shape`，验证时会调用HarfBuzz。CI启用这项检查
- Python 3.15及以上的依赖由[pyproject.toml](../pyproject.toml)声明、[uv.lock](../uv.lock)锁定。uv可自动准备解释器。FontForge在独立进程中使用自己的Python运行时

## 上游依赖与缓存

[noto.lock.toml](../noto.lock.toml)固定上游仓库、完整提交ID和下载内容的SHA-256。构建和网页共用[来源准备模块](noto.py)

| 来源 | 输入 | 用途 |
| --- | --- | --- |
| [notofonts/latin-greek-cyrillic](https://github.com/notofonts/latin-greek-cyrillic) | 源码归档中的5个`.glyphspackage`和OFL | fontmake以`variable-cff2`模式分别编译Sans、Serif的直立和斜体，以及Mono直立 |
| [notofonts/noto-cjk](https://github.com/notofonts/noto-cjk) | Sans与Serif的`Variable/OTF/Subset/Noto*SC-VF.otf`和各自的LICENSE | 保留原始SC可变OTF，从字体内读取Adobe版权声明 |

```sh
uv run --locked python src/main.py prepare
uv run --locked python src/main.py build --reuse-outlines
uv run --locked python src/main.py verify
```

`prepare`可单独预取和编译供体，正常构建自动执行。下载缓存按摘要存入`sha1-fonts/temp/downloads/`。7个可变OTF和5份许可证位于`sha1-fonts/temp/noto/`，重复构建会校验缓存。已准备好Python环境和缓存时可离线重建。更新Noto时，在锁文件中同时更换提交ID和相应文件摘要，再完整构建并运行两套测试。下载内容与摘要不符时构建停止

`--reuse-outlines`仅供已有完整缓存时使用，`verify`只核对现有构建。任务包含供体摘要和轮廓设计版本`outline_design_version`，来源、字符集、构造斜体列表、版本或标点参数变化时，复用构建和单独验证都会拒绝旧缓存，需运行一次完整构建

静态CFF供体、轮廓JSON、任务和FontForge日志位于`sha1-fonts/temp/build/`。字体直接输出到`sha1-fonts/`。`sha1-fonts/manifest.json`记录上游版本、来源摘要和字体清单，`sha1-fonts/verification.json`记录验证结果，`sha1-fonts/OFL.txt`汇总版权和许可证

运行`bash .github/scripts/package.sh`生成`sha1-fonts/temp/release/sha1-fonts.tar.xz`。GNU tar按固定顺序和元数据归档，xz用64MiB字典单块压缩，将共用Noto Sans SC轮廓的IDE、Sans和Terminal相邻存放。解压后各OTF与构建产物逐字节一致

## 发布

字体、构建清单和验证报告不嵌入发布版本号。字体格式必需的`head.fontRevision`固定为0

在仓库根目录运行`uv version 0.2.0`指定新版本，将[pyproject.toml](../pyproject.toml)和`uv.lock`一起提交。版本号由`[project].version`决定，填写时不带`v`

推送到`main`时，CI比较整次推送前后的版本号。只有版本号改变且构建、验证和测试通过，才会发布对应的Release，例如`v0.2.0`。CI只上传`sha1-fonts.tar.xz`，将SHA-256写入发布说明。包内`sha1-fonts/`直接包含全部OTF字体、许可证、构建清单和验证报告，包内的[flake.nix](../nix/flake.nix)仅提供`nixosModules.default`，使用用户系统的nixpkgs安装预编译字体。发布前运行`nix build --no-link -f .github/scripts/test-release.nix`，从实际压缩包检查整套字体的安装内容、许可证和三类默认字体设置

手动启动工作流只构建和测试。发布失败时可重跑原推送的工作流，已发布的版本不会被覆盖

## 完整发布字体

| 文件 | 字重 | 字宽 | 命名实例 | 编码字符 |
| --- | --- | --- | --- | --- |
| `Sha1Sans-VariableFont_wdth,wght.otf` | 100–900 | 62.5–100% | 36 | 33328 |
| `Sha1Sans-Italic-VariableFont_wdth,wght.otf` | 100–900 | 62.5–100% | 36 | 2964 |
| `Sha1IDE-VariableFont_wdth,wght.otf` | 100–900 | 62.5–100% | 36 | 33593 |
| `Sha1Terminal-VariableFont_wdth,wght.otf` | 100–900 | 62.5–100% | 36 | 33593 |
| `Sha1Serif-VariableFont_wdth,wght.otf` | 200–900 | 62.5–100% | 32 | 33366 |
| `Sha1Serif-Italic-VariableFont_wdth,wght.otf` | 200–900 | 62.5–100% | 32 | 2964 |

命名字重每隔100取样，字宽取62.5、75、87.5和100，默认位置为`wght=400, wdth=100`。Serif从200开始，与Serif SC供体范围一致。IDE和Terminal都只提供直立样式

每个样式以对应的Noto拉丁可变字体为底，直立样式补入SC独有的码位，最后覆盖重绘字形。SC字重轴以最细字重为默认值，合并时将轮廓和差分重定基准到`wght=400`，分别计算向轻和向重的差分。Italic仅包含拉丁来源及相应的重绘字形，中文使用同家族的直立样式

## Terminal字格规则

Terminal复用IDE的36个FontForge母版。下表的规则优先于后文的通用字形设计。完整字体的`hmtx`仅有0、600和1200三种步进，所有`HVAR`步进差分均为0。`wdth`可调整字形宽窄，字格大小不变

| 步进 | 字符与处理 |
| --- | --- |
| 0 | 保留供体原有的零宽字形，包括组合附加符号、零宽空格和连接符 |
| 600 | ASCII、弯引号、半角假名等各占一格。窄体拉丁字形在格内居中，制表线和块元素横向铺满字格 |
| 600 | `（）`只改步进，括号轮廓和横线坐标与IDE相同 |
| 1200 | `、。，：；！？`相对SC右移200单位，保留圆环和加粗设计 |
| 1200 | 汉字、全角空格、全角拉丁字母、平假名和片假名等宽字符占两格。1000单位的汉字左右各增加100单位留白 |
| 1200 | `—`连同圆点居中，`…`三个点的横向中心依次为200、600、1000 |

上述重绘字符优先。其他非零宽字形按Unicode东亚宽度分类，W和F占两格，H占一格。其余字形按默认步进取最近的一格或两格，900及以上取两格。例如`→`占一格，`★`占两格。原来占三格的`⸻`等符号横向缩至两格

等宽元数据为`post.isFixedPitch=1`、`OS/2.panose.bProportion=9`和`OS/2.xAvgCharWidth=600`。Fontconfig识别为`spacing=90`（Dual）。终端程序也可能自行按Unicode计算列宽，尤其是全角标点和东亚宽度不明确的符号，实际占列可能与字体步进不同

## 字形实现

| 字形 | 实现 |
| --- | --- |
| Sans的`l` | 从Noto Sans SC可变OTF按命名字重生成的实例复制轮廓和步进，在字重轴上插值；SC字形不随字宽轴压缩 |
| IDE和Terminal的`l` | 保留Noto Sans Mono的上部、竖干、右下横脚和步进，仅将左下横脚收回到竖干左边缘 |
| Sans的`1` | 沿Noto Sans原生竖干构造实心尖顶旗头和短底横，步进固定为500，原轮廓水平平移步进差值的一半；Italic使用原生斜体的竖干厚度与倾角 |
| IDE和Terminal的`1` | 沿Noto Sans Mono原生竖干构造同样的实心尖顶旗头，原底横围绕自身中心缩短至80%，保留底横高度和等宽步进 |
| Serif的`1` | 在Noto Serif原生直立或斜体轮廓上构造实心尖顶旗头，下缘通过三次曲线圆滑接入竖干；底部沿用原生衬线曲线，两侧相对竖干的外伸长度各收回20%，保留高度和步进 |
| 四个家族的`0` | 分别保留Noto Sans、Noto Sans Mono、Noto Serif的零的内外轮廓和步进；移除Noto Sans Mono原有斜线，在字腔中心加入同一来源、同一轴位置的英文句点 |
| 四个家族的`O` | 以本家族、同一样式的原生圆环为底形，改为右上开口、向字腔伸入的斜笔及连接右侧圆弧的弯钩；保留原步进，Sans和Serif覆盖Italic |
| 四个家族的`\|` | 延伸至来源字体的`hhea.ascent`与`hhea.descent`，占满升降部高度；保持竖干横向位置、宽度和步进，并添加突出竖干的居中实心圆 |
| `-` | 仅沿垂直方向平移，使轮廓中心与同一家族、同一样式的`>`对齐，保留形状和步进 |
| `*` | 将原生星号下移，使轮廓上下边界的中点与同一位置的`-`中心等高，保留形状和步进 |
| `…` | 保留本家族、同一样式的三个圆点轮廓，垂直中心与`>`对齐；步进取对应SC供体的`中`，三个圆点分别居中字格的三个等分区域，不随字宽轴缩小 |
| Sans的`‘’“”` | 使用匹配字重、字宽和样式的Noto Serif轮廓与步进 |
| IDE和Terminal的`‘’“”` | 使用Noto Serif轮廓，在各自字格内居中，必要时横向压缩以适应步进 |
| 四个家族的`—` | Sans、IDE和Terminal使用Noto Sans，Serif使用Noto Serif，保留匹配字重、字宽和样式的来源横线与步进，在轮廓中心添加突出横线的实心圆；IDE保留来源步进，Terminal使用1200 |

点零的句点按需等比缩小：根据圆点高度范围内的字腔空间限制尺寸，使窄体和重字重的点仍与侧壁分离。内外轮廓不会因加点而缩放

数字`1`的旗头向左突出，上边缘直接斜接到竖干右侧的唯一顶点，形成没有水平顶边或接缝台阶的实心三角。Sans、IDE和Terminal使用主体与底横两个轮廓，Serif把旗头和原生衬线合为一个轮廓；各样式在整个字重和字宽网格内保持节点兼容。实心填充、唯一顶点、原生竖干、底横或衬线以及步进在命名及中间插值位置独立核验

旗头仅沿水平方向向左加宽，外伸长度至少达到底横左侧外伸的90%；已有更宽的旗头保持原宽。长度在去除Italic倾角的坐标中测量，旗尖高度、顶部和下缘连接高度、底横、竖干及步进均保持不变

破折号圆点沿用竖线的四段三次曲线正圆构造，半径取横线厚度的0.9倍，最小16单位、最大为步进的40%。原横线不变，圆心取其轮廓边界中心，Sans和Serif覆盖原生Italic样式

满高竖线的上下边界取排版升降部度量，不取FontForge内部拆分em方框的`ascent`与`descent`。当前所有来源均为顶部1069、底部−293，圆心位于388；原生Italic中的竖线仍沿用来源的直立笔画

Sans和Serif的Italic点零直接使用各自的原生Italic零和句点。只有Sans的SC`l`缺少原生斜体来源，需要按Noto Sans Italic的倾斜角度围绕字形高度中心切变，保留步进和节点拓扑

### 中文标点

中文供体从对应家族的SC可变OTF中提取标点、`l`和`中`，再按`wght`逐一实例化。同一字重的各字宽共用一个供体

- `：；！？`的实心点替换为空心圆，按同字重加粗后`，`的点头宽度确定外径；点头宽度取逗号上半部分节点的水平包围范围，排除下方拖尾。圆环沿用SC的`。`的内外比例并等比缩放，采用固定四段三次曲线
- `！？`的主体上移至同字重SC的`中`的顶部，空心圆中心相对原点中心下移16单位
- `，；！？`的实心部分沿外法线加粗，增量取`。`的平均环壁厚度，保持加粗前的水平中心和垂直范围，再施加主体位移
- `、。，：；！？`的完整轮廓在Sans、IDE和Serif中右移150单位，三者保留1000单位步进。Terminal中右移200单位，步进为1200。各家族的中文标点均不随字宽轴压缩
- `（）`在Terminal中步进为600，其余家族为700，均保留原有轮廓位置。左括号平移−333单位，右括号保持原位置，原曲线不横向缩放
- 括号横线位于主笔画的垂直中心，从原667单位设计字格的1/5或4/5位置连接到该高度的主笔画中心，端点分别约为133.4和533.6

### 自定义艺术字`O`

生成入口为[outlines/custom.py](outlines/custom.py)中的`patch_o(target, base, job)`，在常规拉丁字形重绘之后调用，替换原来的“O加居中句点”占位设计

- 圆环沿用对应家族、字重、字宽与样式的原生`O`比例和笔画对比，长弧按固定16段三次曲线重采样
- 斜笔从字腔左上方伸向右上，穿过圆环并略高于顶线；其粗细随原生横笔变化，在窄体和重字重下根据字腔尺寸限宽
- 右上弧改为平滑弯钩，与斜笔之间保留开口，字腔中心保持空白
- Sans和Serif的Italic直接取原生Italic圆环，在消除倾角的设计坐标中添加笔画后恢复倾角，保留原生斜体的比例和笔画粗细分布
- 所有位置统一为内外两个闭合轮廓，每个轮廓57个节点，不使用会改变节点数量的布尔合并，保证字重和字宽轴插值兼容
- 保留来源步进，IDE沿用对应字宽的字格，Terminal固定为600；`O`无需加入构造斜体列表

独立验证入口为[verification/custom.py](verification/custom.py)中的`check_o`，用fontTools测量实际曲线和填充，核验原生圆环、轮廓方向、空字腔、斜笔长度和端面粗细、斜笔连通、右上留白及步进。命名位置和网格中间位置均执行这些约束

旧版二次轮廓缓存与CFF2不兼容。后续修改设计时应同步更新生成、独立验证与轮廓版本，并完整重建字体

## 构建流程与源码

```mermaid
flowchart TD
    cli[main.py] --> pipeline[build.pipeline]
    pipeline --> noto[noto.prepare]
    noto --> jobs[build.jobs]
    jobs --> worker[FontForge subprocess]
    worker --> outlines[outlines: punctuation / latin / custom]
    outlines --> json[outline JSON]
    json --> masters[build.masters]
    masters --> family[build.family / build.variations]
    family --> complete[build.complete]
    complete --> fonts[sha1-fonts/*.otf]
    cli --> verify[verification.runner]
    verify --> report[sha1-fonts/verification.json]
```

`sha1-fonts/temp/build/jobs.json`通过`BuildJob`字典连接普通Python进程与FontForge进程。每个输出JSON条目包含`width`和由`[x, y, on_curve]`组成的轮廓

FontForge导出三次曲线节点。fontTools将轮廓翻转为PostScript绕向，按统一点序写入Type 2指令，检查母版操作符兼容性。CFF2的`blend`和HVAR共享插值网格，`fvar`和`STAT`记录可变轴与命名样式。命名位置与各自母版一致，中间位置采用相邻网格的双线性插值

完整字体保留拉丁底字的布局表，并给SC和重绘字形分配独立的CFF2差分区域和HVAR步进索引。原始Noto文件和许可证保持不变，派生字体使用Sha1家族和PostScript名称。`name`表不包含版本字符串，唯一标识不嵌入发布编号，`head.fontRevision`固定为0；单独验证也检查这些约束

| 模块 | 负责内容 |
| --- | --- |
| [main.py](main.py) | 构建、单独验证和FontForge任务入口 |
| [noto.py](noto.py) | 锁文件、下载校验、源码编译与供体缓存 |
| [lib.py](lib.py) | 家族、字符集、路径、来源实例和许可证 |
| [build/jobs.py](build/jobs.py)、[build/pipeline.py](build/pipeline.py) | 供体选择、缓存校验和构建编排 |
| [build/masters.py](build/masters.py)、[build/family.py](build/family.py)、[build/variations.py](build/variations.py) | 重绘母版、拓扑、可变字体和插值差分 |
| [build/stat.py](build/stat.py) | 完整字体的字重、字宽和斜体样式表 |
| [build/complete.py](build/complete.py) | 合并重绘轮廓、补入SC字形并重定基准SC字重差分 |
| [build/terminal.py](build/terminal.py)、[verification/terminal.py](verification/terminal.py) | 固定字格、等宽元数据和全字库步进验证 |
| [outlines/pipeline.py](outlines/pipeline.py) | FontForge供体管理与轮廓导出 |
| [outlines/latin.py](outlines/latin.py)、[outlines/punctuation.py](outlines/punctuation.py) | 拉丁和中文标点修改 |
| [outlines/custom.py](outlines/custom.py)、[verification/custom.py](verification/custom.py) | 艺术字`O`生成与独立核验 |
| [outlines/geometry.py](outlines/geometry.py)、[outlines/transforms.py](outlines/transforms.py) | 基础轮廓、加粗、复制、对齐和倾斜 |
| [verification/runner.py](verification/runner.py)、[verification/metadata.py](verification/metadata.py)、[verification/complete.py](verification/complete.py) | 验证编排、发布清单、完整字体覆盖、元数据和HarfBuzz整形 |
| [verification/instances.py](verification/instances.py)、[verification/interpolation.py](verification/interpolation.py) | 命名位置和中间位置验证 |
| [verification/latin.py](verification/latin.py)、[verification/punctuation.py](verification/punctuation.py)、[verification/geometry.py](verification/geometry.py) | 独立几何检查 |
| [verification/styles.py](verification/styles.py) | 原生斜体、构造斜体和400/700字重表现 |
| [tests/](tests/) | 轮廓缓存、入口启动、发布编号和字形回归测试 |

仅`outlines`依赖FontForge运行时。fontmake负责编译上游源码，fontTools负责子集、变量合成与测量，验证器不导入FontForge字形算法

相关文档包括[FontForge的Python脚本接口](https://fontforge.org/docs/scripting/python.html)、[FontForge字形接口](https://fontforge.org/docs/scripting/python/fontforge.html)和[fontTools变量字体构建模块](https://fonttools.readthedocs.io/en/latest/varLib/index.html)

## 验证范围

- 6个完整字体共208个命名实例和138个中间插值位置，直接从发布OTF核验字符覆盖、轮廓和步进
- 各命名位置的轮廓拓扑、坐标、步进、裁剪边界，以及全部README字形约束
- 各中间位置的双线性轮廓和步进插值，以及艺术字`O`、旗头数字`1`、满高竖线和破折号圆点的独立几何约束
- 6个样式各98个拉丁字符的覆盖及400/700字重表现；源设计允许下划线保持固定笔画
- HarfBuzz对每个字体的浅、常规、重位置整形，检查重绘字符无缺字
- 原始字体和许可证哈希保持不变
- 字形回归测试确认验证器能识别原生高位星号、普通圆环`O`、点零来源错误、数字`1`底部衬线变形、破折号圆点偏心、省略号沿用拉丁步进和冒号圆环过宽
- 全部208个命名位置和138个中间位置的`—`均核验来源横线及步进、圆点居中、突出横线、正圆比例和实心填充
- 全部208个命名位置和138个中间位置均检查`*`与`-`的中心高度差，整数坐标取整允许相差半个字体单位。合入完整字体时，将这两个字形的可变轴支撑点转换到目标字体的`avar`坐标，并在全部命名位置对照母版检查轮廓与步进
- 全部208个命名位置和138个中间位置的`…`均核验汉字步进、三个圆点的原生轮廓、三等分布局与`>`垂直对齐

首次克隆或修改字形代码后，请先构建再运行回归测试。测试会读取Noto来源、`sha1-fonts/`中的发布字体和验证报告，以及`sha1-fonts/temp/build/`中的任务和轮廓缓存。验证报告生成于`sha1-fonts/verification.json`

在仓库根目录检查代码

```sh
uv run --locked ty check src web
uv run --locked ruff check src web
uv run --locked ruff format --check src web
```

## 浏览器预览

从仓库根目录启动服务：

```sh
uv run --locked python -m http.server 8765 --bind 127.0.0.1
```

打开[样式回归页面](http://127.0.0.1:8765/src/tests/styles.html)。页面直接加载本地构建的完整Sha1字体，分两批展示98个字符的常规、斜体、粗体和粗斜体样式。可切换字体合成，并对比自动轴设置与显式指定400/700字重、100%字宽的效果

如需自由输入或对比原版Noto与Sha1，请按[展示网页构建说明](../web/README.md)启动本地展示页
