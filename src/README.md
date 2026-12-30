# Sha1字体构建

使用fontmake编译Noto拉丁可变字体，FontForge在各字重与字宽下重绘[易混淆字符和标点](../README.md#字形变化)，再由fontTools在内存中合成CFF2/HVAR差分并补入Noto简体中文字形，输出完整可变OTF

## 快速开始

在仓库根目录运行（首次构建需联网拉取Noto和Python依赖）：

```sh
nix develop
uv run --locked python src/main.py build
uv run --locked python -m unittest discover -s src/tests -t src
```

已安装uv、curl和支持Python脚本的FontForge时可跳过`nix develop`；`PATH`中有`hb-shape`时验证会自动启用HarfBuzz整形检查。FontForge在独立子进程中使用自身Python运行时

## 上游依赖与缓存

[noto.lock.toml](../noto.lock.toml)锁定上游仓库提交ID与SHA-256（由[noto.py](noto.py)下载校验）：

| 来源 | 输入 | 处理 |
| --- | --- | --- |
| [notofonts/latin-greek-cyrillic](https://github.com/notofonts/latin-greek-cyrillic) | 5个`.glyphspackage`和OFL | fontmake以`variable-cff2`编译Sans/Serif直立与斜体、Mono直立 |
| [notofonts/noto-cjk](https://github.com/notofonts/noto-cjk) | Sans/Serif的`Variable/OTF/Subset/Noto*SC-VF.otf`与LICENSE | 直接复用SC可变OTF，从字体`name`表读取Adobe版权行 |

常用子命令：

```sh
uv run --locked python src/main.py prepare
uv run --locked python src/main.py build --reuse-outlines
uv run --locked python src/main.py verify
```

- 产物目录：`sha1-fonts/`输出6个OTF、`OFL.txt`、`manifest.json`和`verification.json`
- 缓存目录：`sha1-fonts/temp/`下分存`downloads/`（按SHA-256）、`noto/`（供体OTF与许可证）、`build/`（静态供体、轮廓JSON、`jobs.json`和FontForge日志）与`release/`
- `--reuse-outlines`仅在`jobs.json`中的供体指纹、`outline_design_version`及全部设计参数与当前代码一致时可用，否则拒绝复用
- 打包命令：`bash .github/scripts/package.sh`生成`sha1-fonts/temp/release/sha1-fonts.tar.xz`；将共用Noto Sans SC轮廓的IDE、Sans、Terminal相邻归档并以64MiB单块xz压缩以复用中文字形字典

## 发布

字体、构建清单和验证报告不嵌入发布版本号，`head.fontRevision`固定为0

升级版本时运行`uv version <version>`（不带`v`），将[pyproject.toml](../pyproject.toml)和`uv.lock`一起提交。推送到`main`时若版本号变化，CI会在字体构建前创建版本标签，构建、测试和打包验证通过后再发布Release并上传`sha1-fonts.tar.xz`

若当前版本缺少Release，可在GitHub Actions的`Build and release`中选择`Run workflow`，以`main`运行。若构建失败后标签已指向较早的提交，请重跑该提交的原始发布任务。CI不会移动已有标签或覆盖已发布的版本

包内[nix/flake.nix](../nix/flake.nix)无外部依赖，提供`nixosModules.default`和`overlays.default`；本地可通过`nix build --no-link -f .github/scripts/test-release.nix`验证实际压缩包

## 完整发布字体

| 文件 | 字重 | 字宽 | 命名实例 |
| --- | --- | --- | --- |
| `Sha1Sans-VariableFont_wdth,wght.otf` / `-Italic-` | 100–900 | 62.5–100% | 各36个 |
| `Sha1Serif-VariableFont_wdth,wght.otf` / `-Italic-` | 200–900 | 62.5–100% | 各32个 |
| `Sha1IDE-VariableFont_wdth,wght.otf` | 100–900 | 62.5–100% | 36个 |
| `Sha1Terminal-VariableFont_wdth,wght.otf` | 100–900 | 62.5–100% | 36个 |

命名实例字重间隔100、字宽取62.5/75/87.5/100，默认位置为`wght=400, wdth=100`（Serif从200起与SC供体一致）。直立样式以拉丁底字合并SC独有码位（将SC以400为基准拆成轻/重两段差分并重算`OS/2`范围与代码页位），再覆盖重绘字形；Italic仅含拉丁与对应重绘字形

## Terminal字格规则

Terminal复用IDE的36个FontForge母版，在合并CFF2时适配固定字格（下表规则优先于后文通用字形设计）。`hmtx`仅有0、600、1200三种步进，所有`HVAR`步进差分清零，`wdth`仅调整字形宽窄不改变字格：

| 步进 | 字符与处理 |
| --- | --- |
| 0 | 保留供体零宽字形（组合附加符号、零宽空格与连接符等） |
| 600 | ASCII、弯引号、半角假名等占一格；窄体拉丁居中，制表线与块元素横向铺满 |
| 1200 | `（）`在双格内对称外移（左括号相对IDE右移233、右括号右移300），保留横线标记 |
| 1200 | `、。，：；！？`相对SC右移200单位；汉字、全角字母与假名占两格（1000宽汉字左右各加100留白） |
| 600 | `—`缩短横线并保留居中圆点，`…`三点等比缩至80%，横向中心依次为100、300、500 |

其余非零宽字形按Unicode东亚宽度分类：W/F占两格，H占一格，其余按默认步进取最近字格（>=900占两格，超宽符号如`⸻`横向缩至两格）。等宽元数据设为`post.isFixedPitch=1`、`OS/2.panose.bProportion=9`、`OS/2.xAvgCharWidth=600`（Fontconfig识别为Dual；部分终端仍可能按自身Unicode宽表计算列宽）

## 字形实现要点

各家族具体字形变化见[README.md](../README.md#字形变化)，源码中需重点维持的几何与插值约束如下：

- **节点兼容**：所有重绘字形在全部字重/字宽母版保持相同轮廓数与操作符序列；艺术字`O`采用固定16段重采样与双闭合轮廓（各57节点），不使用布尔合并，避免破坏插值
- **斜体处理**：除Sans的SC`l`无原生斜体需按Noto Sans Italic倾角切变外，其余斜体（含`O`、`1`、`0`、`—`、引号）均基于原生Italic供体在去倾角坐标内构造后还原；原生Italic竖线保持直立
- **自适应防碰撞**：点零的句点按圆点高度范围内的字腔空间二分限宽，避免窄体/重字重碰壁；`O`的斜笔粗细随原生横笔变化并受字腔限宽
- **度量基准**：满高竖线取`hhea.ascent`/`hhea.descent`（不取FontForge拆分的em上下界）；中文标点`！？`主体上移对齐同字重SC的`中`顶线，空心圆环按同字重加粗后`，`上半部分宽度缩放；`（）`在原667设计字格内加横线且不横向压缩曲线
- **缓存版本**：修改任何重绘设计时，需同步更新生成逻辑、独立验证与[lib.py](lib.py)中的`OUTLINE_DESIGN_VERSION`

## 架构与模块边界

```mermaid
flowchart TD
    cli[main.py] --> pipeline[build.pipeline]
    pipeline --> noto[noto.prepare]
    noto --> jobs[build.jobs]
    jobs --> worker[FontForge subprocesses]
    worker --> outlines[outlines/]
    outlines --> build[build/: masters / variations / complete]
    build --> fonts[sha1-fonts/*.otf]
    cli --> verify[verification/]
    verify --> report[sha1-fonts/verification.json]
```

- `outlines/`：唯一依赖FontForge运行时的目录，负责拉丁、中文标点与艺术字`O`的重绘及轮廓JSON导出
- `build/`：供体准备、任务校验、并发调度、CFF2/HVAR/STAT合成及Terminal字格适配
- `verification/`：独立于FontForge算法的fontTools验证器，校验全部208个命名实例、138个中间插值位置、元数据/OS/2/STAT、98个拉丁字符的400/700字重及HarfBuzz整形
- `tests/`：缓存与CLI单测（[test_pipeline.py](tests/test_pipeline.py)）以及故意破坏字形的反向回归测试（[test_glyphs.py](tests/test_glyphs.py)）

## 检查与预览

代码检查：

```sh
uv run --locked ty check src web
uv run --locked ruff check src web
uv run --locked ruff format --check src web
```

本地样式矩阵预览（查看98个拉丁字符在常规/斜体/粗体/粗斜体下的表现）：

```sh
uv run --locked python -m http.server 8765 --bind 127.0.0.1
```

打开[样式回归页面](http://127.0.0.1:8765/src/tests/styles.html)；如需自由输入或对照原版Noto，见[展示网页说明](../web/README.md)
