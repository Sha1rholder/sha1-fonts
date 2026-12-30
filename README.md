# Sha1字体

![例图](assets/example.webp)

基于Noto的可变字体系列，让中英文混排中的易混淆字符更好区分，并优化关闭连字时的符号显示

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

从[GitHub Releases](https://github.com/Sha1rholder/sha1-fonts/releases/latest)下载并解压`sha1-fonts.tar.xz`。安装`Sha1/complete/`中所需的OTF即可，无需另装Noto。Sans和Serif各有直立与斜体，IDE和Terminal各有直立字体

## NixOS

在`/etc/nixos/flake.nix`中添加Release压缩包作为输入。将`sha1-fonts`加入现有的`outputs`参数，并将模块加入对应主机的`modules`列表。以下示例中的`my-host`替换为你的主机名

```nix
{
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  inputs.sha1-fonts.url =
    "https://github.com/Sha1rholder/sha1-fonts/releases/latest/download/sha1-fonts.tar.xz";

  outputs = { nixpkgs, sha1-fonts, ... }: {
    nixosConfigurations.my-host = nixpkgs.lib.nixosSystem {
      modules = [
        ./configuration.nix
        sha1-fonts.nixosModules.default
      ];
    };
  };
}
```

在`configuration.nix`中启用后，Nix会安装`complete/`中的全部预编译OTF，包括Sha1 Sans、Sha1 IDE、Sha1 Terminal和Sha1 Serif，无需本地编译字体

```nix
fonts.sha1.enable = true;
```

如需将Sha1 Sans、Sha1 IDE和Sha1 Serif分别设为系统默认的无衬线、等宽和衬线字体，再添加`fonts.sha1.setDefault = true;`

在`/etc/nixos`下运行以下命令应用配置。以后升级字体时，先运行`nix flake update sha1-fonts`再重新应用配置

```sh
sudo nixos-rebuild switch --flake .#my-host
```

如需固定版本，将URL中的`latest/download`替换为`download/v版本号`，选择提供`sha1-fonts.tar.xz`的Release

# 字形变化

## Sha1 Sans

基于Noto Sans和Noto Sans SC

- `l`: Noto Sans SC加Variable font
- `1`: Noto Sans顶部加实心三角flag，底部加短横，步进改为500
- `|`: Noto Sans加长占满高度，中间加个实心小圆点
- `—`: Noto Sans中间加个实心小圆点
- `、` `，` `。` `：` `；` `！` `？`: Noto Sans SC整体右移150
- `：` `；` `！` `？`: 小圆点改成空心圆，外径接近同字重`，`的实心点头宽度
- `！` `？`: 主体上移且空心圆点下移
- `，` `；` `！` `？`: 实心部分加粗使其匹配空心圆点的视觉重量
- `‘` `’` `“` `”`: Noto Serif
- `（` `）`: Noto Sans SC步进设为700，保留原有括号轮廓和横线位置
- `0`: Noto Sans改点零
- `O`: 自定义艺术字体
- `-`: Noto Sans上移到与`>`中间持平
- `*`: Noto Sans下移至中心与`-`持平
- `…`: Noto Sans上移到与`>`中间持平，与单个汉字同宽

## Sha1 IDE

基于Noto Sans Mono和Noto Sans SC

- `l`: Noto Sans Mono去掉左下角的横
- `1`: Noto Sans Mono顶部加实心三角flag，底部横线稍微缩短
- `|`: Noto Sans Mono加长占满高度，中间加个实心小圆点
- `—`: Noto Sans中间加个实心小圆点
- `、` `，` `。` `：` `；` `！` `？`: Noto Sans SC整体右移150
- `：` `；` `！` `？`: 小圆点改成空心圆，外径接近同字重`，`的实心点头宽度
- `！` `？`: 主体上移且空心圆点下移
- `，` `；` `！` `？`: 实心部分加粗使其匹配空心圆点的视觉重量
- `‘` `’` `“` `”`: Noto Serif改步进使其等宽
- `（` `）`: Noto Sans SC步进改为700，保留原有括号轮廓和横线位置
- `0`: Noto Sans Mono改点零
- `O`: 自定义艺术字体
- `-`: Noto Sans Mono上移到与`>`中间持平
- `*`: Noto Sans Mono下移至中心与`-`持平
- `…`: Noto Sans Mono上移到与`>`中间持平，与单个汉字同宽

弱等宽，不带等宽元数据，1单位步进等于600

## Sha1 Terminal

基于Noto Sans Mono和Noto Sans SC，固定每格步进为600

- `l`: Noto Sans Mono去掉左下角的横
- `1`: Noto Sans Mono顶部加实心三角flag，底部横线稍微缩短
- `|`: Noto Sans Mono加长占满高度，中间加个实心小圆点
- `—`: Noto Sans中间加个实心小圆点，2单位步进
- `、` `，` `。` `：` `；` `！` `？`: Noto Sans SC整体右移200步进宽度，改2单位步进
- `：` `；` `！` `？`: 小圆点改成空心圆，外径接近同字重`，`的实心点头宽度
- `！` `？`: 主体上移且空心圆点下移
- `，` `；` `！` `？`: 实心部分加粗使其匹配空心圆点的视觉重量
- `‘` `’` `“` `”`: Noto Serif改1单位步进
- `（` `）`: Noto Sans SC改1单位步进，保留原有括号轮廓和横线位置
- `0`: Noto Sans Mono改点零
- `O`: 自定义艺术字体
- `-`: Noto Sans Mono上移到与`>`中间持平
- `*`: Noto Sans Mono下移至中心与`-`持平
- `…`: Noto Sans Mono上移到与`>`中间持平，2单位步进

所有字符严格等宽，带有等宽元数据，1单位步进等于600，汉字为2单位步进，其他符号的步进见[Terminal字格规则](src/README.md#terminal字格规则)

## Sha1 Serif

基于Noto Serif和Noto Serif SC

- `1`: Noto Serif顶部加实心三角flag，底部横线稍微缩短
- `|`: Noto Serif加长占满高度，中间加个实心小圆点
- `—`: Noto Serif中间加个实心小圆点
- `、` `，` `。` `：` `；` `！` `？`: Noto Serif SC整体右移150步进宽度
- `：` `；` `！` `？`: 小圆点改成空心圆，外径接近同字重`，`的实心点头宽度
- `！` `？`: 主体上移且空心圆点下移
- `，` `；` `！` `？`: 实心部分加粗使其匹配空心圆点的视觉重量
- `（` `）`: Noto Serif SC步进设为700，保留原有括号轮廓和横线位置
- `0`: Noto Serif改点零
- `O`: 自定义艺术字体
- `-`: Noto Serif上移到和Noto Serif的`>`中间持平
- `*`: Noto Serif下移至中心与`-`持平
- `…`: Noto Serif上移到和Noto Serif的`>`中间持平，与单个汉字同宽

# 许可证与来源

Sha1系列字体基于[Noto拉丁字体](https://github.com/notofonts/latin-greek-cyrillic)和[Noto简体中文字体](https://github.com/notofonts/noto-cjk)，以SIL OFL 1.1发布。压缩包内附许可证`Sha1/OFL.txt`
