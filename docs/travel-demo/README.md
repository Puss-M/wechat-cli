# 旅行档案示例页

给扫码或点进来的访客看的静态页：先看一份合成数据的旅行档案，再按三步生成自己的一份。页面里没有任何真实用户数据。

- `index.html`：落地页
- `travel.html`：用合成数据生成的旅行档案，由 `synthetic-demo` 命令产出

## 线上地址

| 用途 | 地址 | 说明 |
|---|---|---|
| 主地址（展示墙二维码用这个） | <https://travel.gofintech.cn/> | Cloudflare Pages + 自定义域名，国内直连 |
| 备用 | <https://travel-archive-8f2.pages.dev/> | 同一份部署的 Pages 默认域名 |

两处内容相同，都是纯静态页，不加载任何外部资源。

## 重新生成示例

在仓库根目录运行（日期和种子固定，结果可以复现）：

~~~powershell
py -3.12 -m wechat_cli.main synthetic-demo --output-dir ..\travel-demo-build --start 2026-06-01 --end 2026-09-30 --seed 20260401
copy ..\travel-demo-build\旅行档案-示例.html docs\travel-demo\travel.html
~~~

`travel.html` 是自包含的：样式内联，照片以 data URI 嵌入，不引用外部资源。`index.html` 里的内嵌预览和链接都指向同目录的 `travel.html`。

## 重新部署

部署目录只需要这两个文件。在仓库外任意空目录里放好 `index.html` 和 `travel.html`，然后：

~~~powershell
npx wrangler pages deploy <目录> --project-name travel-archive --branch main
~~~

Cloudflare 项目名是 `travel-archive`，自定义域名 `travel.gofintech.cn` 已绑定到它。改完内容后重新部署即可，域名和证书不用动。

> 页面上的安装说明假定 `travel` 命令可用；它目前在 `feat/travel-archive` 分支，尚未合入 `main`。对外发布前请确认分支已合并。
