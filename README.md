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

从[GitHub Releases](https://github.com/Sha1rholder/sha1-fonts/releases/latest)下载并解压`sha1-fonts.tar.xz`，安装`sha1-fonts/`中的OTF

## NixOS

在`/etc/nixos/flake.nix`中引入Release压缩包并启用模块（`my-host`替换为你的主机名）：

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
        {
          fonts.sha1.enable = true;
          # 如需设为系统默认字体，启用下一行
          # fonts.sha1.setDefault = true;
        }
      ];
    };
  };
}
```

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
- `—`: Noto Sans缩短横线，中间加个实心小圆点，1单位步进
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
- `…`: Noto Sans Mono缩小圆点并上移到与`>`中间持平，1单位步进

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

Sha1系列字体基于[Noto拉丁字体](https://github.com/notofonts/latin-greek-cyrillic)和[Noto简体中文字体](https://github.com/notofonts/noto-cjk)，以SIL OFL 1.1发布。压缩包内附许可证`sha1-fonts/OFL.txt`
