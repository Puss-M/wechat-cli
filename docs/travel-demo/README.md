# 旅行档案示例页

这是给扫码或点进来的访客看的静态页：先看一份合成数据的旅行档案，再按三步生成自己的一份。页面里没有任何真实用户数据。

- `index.html`：落地页
- `travel.html`：用合成数据生成的旅行档案，由 `synthetic-demo` 命令产出

## 重新生成示例

在仓库根目录运行（日期和种子固定，结果可以复现）：

~~~powershell
py -3.12 -m wechat_cli.main synthetic-demo --output-dir ..\travel-demo-build --start 2026-06-01 --end 2026-09-30 --seed 20260401
copy ..\travel-demo-build\旅行档案-示例.html docs\travel-demo\travel.html
~~~

`travel.html` 是自包含的：样式内联，照片以 data URI 嵌入，不引用外部资源。

## 发布

这个目录是静态文件，需要手动发布后别人才能访问，例如在仓库设置里把 GitHub Pages 的来源设为 `main` 分支的 `/docs`，地址会是 `https://puss-m.github.io/wechat-cli/travel-demo/`。展示墙的“扫码带走”二维码指向投稿时填的链接。

页面上的安装说明假定 `travel` 命令已经合并进 `main`；合并之前不要对外发布这个页面。
