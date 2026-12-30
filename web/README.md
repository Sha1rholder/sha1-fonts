# Sha1展示网页

独立静态展示页，使用真实WOFF2可变子集对照原版Noto与Sha1，并提供实时输入试用

## 构建与预览

在仓库根目录运行（首次需先生成完整字体）：

```sh
uv run --locked python src/main.py build
uv run --locked python web/build.py
uv run --locked python -m http.server 8766 --bind 127.0.0.1 --directory dist
```

打开[本地展示页](http://127.0.0.1:8766/)

- 网页构建复用[noto.lock.toml](../noto.lock.toml)的供体与许可证，WOFF2子集缓存在`sha1-fonts/temp/web-fonts/`（按来源、字符集和fontTools版本复用）
- 生成的`dist/`使用相对路径（含`dist/licenses/`），可直接交给GitHub Pages或其他静态托管服务

## 自动部署

- **字体或发布文件变更**：推送到`main`先运行[字体发布工作流](../.github/workflows/release.yml)，成功后若仍为`main`最新提交，则触发[Pages工作流](../.github/workflows/pages.yml)从最新Release提取`sha1-fonts/*.otf`和`OFL.txt`构建并部署（无可用Release或缺少家族时回退从源码构建）
- **仅网页变更**：推送到`main`修改`web/`或`pages.yml`时直接触发Pages工作流，无需重建字体；PR会构建并验证字体与网页但不部署
- **首次启用**：仓库Settings → Pages → Build and deployment将Source设为GitHub Actions

## 字体加载设计

- 四个Sha1家族均从完整OTF切分WOFF2可变子集；基础分片覆盖固定样本、默认输入和ASCII，其余按256码位区间按需加载
- 本地Noto检测通过各可变轴实际Canvas轮廓差异确认是可变字体，再借助静态CFF覆盖检测字体（coverage guard）判断缺字；静态版、未命中或缺字自动回退到同源WOFF2子集
- 禁止浏览器字体合成（`font-synthesis: none`），原生斜体使用独立CSS别名，缺字用CSS虚线框占位而不回退系统字体
- 试用文字仅在浏览器本地处理，仅外观主题存入`localStorage`

## 验证

```sh
uv run --locked python -m unittest discover -s web/tests
```

如需在浏览器中验收本地字体探测、慢网与断网重试，可启动独立夹具服务：

```sh
uv run --locked python web/tests/browser_server.py
```

访问`http://127.0.0.1:8767/<mode>/`，支持`variable`、`static`、`none`、`slow`（2秒延迟）、`failure`（首次IDE子集返回503以测试重试）和`noapi`（禁用FontFace API）
