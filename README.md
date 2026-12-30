# Sha1字体

![例图](assets/example.webp)

Noto系列的字体补丁，对中英混输时的易混淆字符实现更高区分度并优化部分符号在不开启连字时的表现

易混淆字符：
- `I` `l` `1` `7` `|`
- `,` `，`
- `:` `：`
- `;` `；`
- `!` `！`
- `?` `？`
- `'` `‘` `’`
- `"` `“` `”`
- `(` `（`
- `)` `）`
- `0` `O`

其它优化：
- `、`
- `。`
- `->`
- `*`
- `…`
- `—`

# Install

桌面字体使用OpenType可变字体格式（OTF，CFF2轮廓），需要支持CFF2的应用。升级时请先移除同名旧字体，避免系统加载旧版本

从[GitHub Releases](https://github.com/Sha1rholder/sha1-fonts/releases/latest)选择一个压缩包：
- `Sha1-Complete.tar.xz`：可独立使用的完整字体
- `Sha1-Patch.tar.xz`：需要搭配Noto系列字体使用的轻量补丁
- `Sha1-Nix.tar.xz`：包含完整字体、Nix包和Home Manager模块的flake

## Nix

在系统flake中添加输入，复用已有的nixpkgs：

```nix
inputs.sha1-fonts = {
  url = "https://github.com/Sha1rholder/sha1-fonts/releases/latest/download/Sha1-Nix.tar.xz";
  inputs.nixpkgs.follows = "nixpkgs";
};
```

将`sha1-fonts`加入`outputs`参数。在已启用Home Manager的NixOS模块中配置：

```nix
home-manager.sharedModules = [ sha1-fonts.homeManagerModules.default ];
```

在用户的Home Manager配置中启用：

```nix
fonts.sha1 = {
  enable = true;
  setDefault = true;
};
```

省略`setDefault`只安装字体，保留现有默认字体设置。也可以直接使用`sha1-fonts.packages.${pkgs.stdenv.hostPlatform.system}.default`

运行`nix flake update sha1-fonts`更新到最新发布版。需要在其他机器上复现旧版时，将URL中的`latest/download`替换为`download/v版本号`，指向该版本的固定下载地址

## Sha1 Sans

Sha1 Sans = Sha1 Sans Patch + Noto Sans + Noto Sans SC

- `l`: Noto Sans SC加Variable font
- `1`: Noto Sans顶部加实心三角flag，底部加短横，步进缩短15%
- `|`: Noto Sans加长占满高度，中间加个实心小圆点
- `—`: Noto Sans中间加个实心小圆点
- `：` `；` `！` `？`: Noto Sans SC小圆点改成空心圆，外径接近同字重`，`的实心点头宽度
- `！` `？`: 主体上移且空心圆点下移
- `，` `；` `！` `？`: 实心部分加粗使其匹配空心圆点的视觉重量
- `、` `，` `。` `：` `；` `！` `？`整体右移1/8步进宽度
- `‘` `’` `“` `”`: Noto Serif
- `（` `）`: Noto Sans SC宽度减至原来的2/3，横线从字格1/5或4/5处连接到主笔画中心
- `0`: Noto Sans改点零
- `O`: 自定义艺术字体
- `-`: Noto Sans上移到和Noto Sans的`>`中间持平
- `*`: Noto Sans下移至中心与`-`持平
- `…`: Noto Sans上移到和Noto Sans的`>`中间持平，与单个汉字同宽

## Sha1 Sans Mono

Sha1 Sans Mono = Sha1 Sans Mono Patch + Noto Sans Mono + Noto Sans SC

- `l`: Noto Sans Mono去掉左下角的横
- `1`: Noto Sans Mono顶部加实心三角flag，底部横线稍微缩短
- `|`: Noto Sans Mono加长占满高度，中间加个实心小圆点
- `—`: Noto Sans中间加个实心小圆点
- `：` `；` `！` `？`: Noto Sans SC小圆点改成空心圆，外径接近同字重`，`的实心点头宽度
- `！` `？`: 主体上移且空心圆点下移
- `，` `；` `！` `？`: 实心部分加粗使其匹配空心圆点的视觉重量
- `、` `，` `。` `：` `；` `！` `？`整体右移1/8步进宽度
- `‘` `’` `“` `”`: Noto Serif改等宽
- `（` `）`: Noto Sans SC宽度减至原来的2/3，横线从字格1/5或4/5处连接到主笔画中心
- `0`: Noto Sans Mono改点零
- `O`: 自定义艺术字体
- `-`: Noto Sans Mono上移到和Noto Sans Mono的`>`中间持平
- `*`: Noto Sans Mono下移至中心与`-`持平
- `…`: Noto Sans Mono上移到和Noto Sans Mono的`>`中间持平，与单个汉字同宽

## Sha1 Serif

Sha1 Serif = Sha1 Serif Patch + Noto Serif + Noto Serif SC

- `1`: Noto Serif顶部加实心三角flag，底部横线稍微缩短
- `|`: Noto Serif加长占满高度，中间加个实心小圆点
- `—`: Noto Serif中间加个实心小圆点
- `：` `；` `！` `？`: Noto Serif SC小圆点改成空心圆，外径接近同字重`，`的实心点头宽度
- `！` `？`: 主体上移且空心圆点下移
- `，` `；` `！` `？`: 实心部分加粗使其匹配空心圆点的视觉重量
- `、` `，` `。` `：` `；` `！` `？`整体右移1/8步进宽度
- `（` `）`: Noto Serif SC宽度减至原来的2/3，横线从字格1/5或4/5处连接到主笔画中心
- `0`: Noto Serif改点零
- `O`: 自定义艺术字体
- `-`: Noto Serif上移到和Noto Serif的`>`中间持平
- `*`: Noto Serif下移至中心与`-`持平
- `…`: Noto Serif上移到和Noto Serif的`>`中间持平，与单个汉字同宽

# 从源码构建

安装uv、curl和带Python脚本支持的FontForge。安装HarfBuzz的`hb-shape`可同时验证整形结果

```sh
uv run --locked python src/main.py build
```

首次构建按[noto.lock.toml](noto.lock.toml)中的固定提交下载并校验上游文件。拉丁字体由[notofonts/latin-greek-cyrillic](https://github.com/notofonts/latin-greek-cyrillic)的Glyphs源码编译，简体中文字体直接使用[notofonts/noto-cjk](https://github.com/notofonts/noto-cjk)的SC可变OTF。仓库不存放字体文件，无需Git LFS

在`Sha1/patch/`和`Sha1/complete/`中分别生成5个可变OTF。依赖更新、缓存和测试见[构建文档](src/README.md)，网页预览见[展示页文档](web/README.md)

# 许可证与来源

派生字体使用Sha1家族名称和PostScript名称，以SIL OFL 1.1发布。每个Release压缩包都包含构建生成的许可证`Sha1/OFL.txt`

实现参考：[FontForge的Python脚本接口](https://fontforge.org/docs/scripting/python.html)、[FontForge字形接口](https://fontforge.org/docs/scripting/python/fontforge.html)和[fontTools变量字体构建模块](https://fonttools.readthedocs.io/en/latest/varLib/index.html)
