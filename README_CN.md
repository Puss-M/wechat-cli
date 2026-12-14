# WeChat CLI

[![CI](https://github.com/Puss-M/wechat-cli/actions/workflows/ci.yml/badge.svg)](https://github.com/Puss-M/wechat-cli/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](pyproject.toml)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

一个免费、在本机运行的微信数据命令行工具。

> **v1.0.3。**公开源码仓库：[Puss-M/wechat-cli](https://github.com/Puss-M/wechat-cli)。当前提供源码 ZIP 和 wheel，暂未发布到 PyPI 或 npm。

> [!IMPORTANT]
> **仅供个人备份自己产生的数据。** 本工具只在本机读取你自己微信账号缓存的数据，用于个人记录备份与迁移。请勿用于导出他人数据、绕过平台限制、商业用途或其他违反微信服务条款及当地法律法规的用途。使用者自行承担使用风险，作者不对任何滥用后果负责。

v1 增加可选的微信桌面界面采集：它不会上传数据，会在本地滚动已打开的微信窗口，保存每页截图和能从辅助功能树读取的文字/链接，再与本地缓存去重合并。微信没有暴露给辅助功能树的图片、地点或卡片字段，会保留在截图中，不会被伪造为结构化字段。

## 导出自己的朋友圈

朋友圈命令读取当前电脑微信缓存的数据。它会根据本机微信数据目录和联系人记录识别当前账号，再与每条朋友圈记录的作者核对；无法确认账号时会停止导出，不会导出其他作者的帖子。输出可包含文字、时间、图片地址、地点和分享链接信息。实际范围受微信本机缓存影响。

### 环境与安装

- 本候选版首发目标为 Windows + 微信 4.x。
- 需要 Python 3.10 或更新版本；候选版使用 Python 3.12 验证。
- 其他系统、微信版本和电脑还没有独立验证。

解压候选源码 ZIP，在 PowerShell 中进入源码目录后运行：

~~~powershell
py -3.12 -m pip install .
wechat-cli --version
wechat-cli --help
wechat-cli moments --help
~~~

本工具免费并采用 Apache-2.0 许可。每位使用者都在自己的电脑上安装，并读取自己的微信数据。安装时会下载普通 Python 依赖；微信数据在本机处理。

首次导出前，请启动 Windows 微信并运行 `wechat-cli init`。该命令会检测本机微信数据库，并从运行中的 `Weixin.exe` 进程读取信息以提取数据库密钥，然后把配置和密钥保存在 `~/.wechat-cli/`。完成初始化后才能运行朋友圈命令。

### 导出文字和元数据

~~~powershell
wechat-cli moments --format json --output .\my-moments.json
wechat-cli moments --format markdown --output .\my-moments.md
~~~

命令默认会离线解码本机缓存中能确认属于自己的朋友圈图片，并写入 `~/.wechat-cli/decoded_images`；只导出文字和元数据时使用 `--no-decode-images`。

### 建立本地朋友圈归档

导出 JSON 后，可以导入独立的规范化归档目录。归档保留每次导入快照，在 SQLite 中按朋友圈 ID 去重并记录内容版本；已有本地图片和截图会复制到归档的 `assets/` 并使用相对路径。

~~~powershell
wechat-cli moments --format json --output .\my-moments.json
wechat-cli archive-moments --input .\my-moments.json --archive-dir .\my-moments-archive
~~~

### 生成个人记忆 Web App

归档完成后，可以生成离线浏览的私人杂志式 Web App：

~~~powershell
wechat-cli memory-web --archive-dir .\my-moments-archive
python -m http.server 4173 --directory .\my-moments-archive
~~~

打开 `http://127.0.0.1:4173/memory-app/`。页面包含年度总览、年度刊物、最近回忆和回忆旅程；数据只读取本地归档，不上传朋友圈内容。

归档目录包含 `moments.sqlite`、`snapshots/` 和 `assets/`。重复导入可以使用新的批次继续合并；手动指定 `--batch-id` 时必须使用尚未使用的批次名。无完整年份的 UI 日期、未知归属或缺失媒体会标记为不完整，不会被悄悄当作完整记录。归档仍只包含本机可读取到的内容，不代表微信账号全部历史。

### 生成月度、年度和回忆报告

报告只读取规范化归档，不会重新扫描微信，也不会联网。月报和年报只把能够可靠归属到完整年月的记录纳入趋势统计；无年份、无时区或 UI 未逐条 XML 验证的内容会在“数据覆盖”中单列。

~~~powershell
wechat-cli report --archive-dir .\my-moments-archive --kind monthly --period 2026-09
wechat-cli report --archive-dir .\my-moments-archive --kind yearly --period 2026
wechat-cli report --archive-dir .\my-moments-archive --kind journey --format html
~~~

默认输出到归档目录的 `reports/`，可用 `--output` 指定文件。月度小记包含发帖数、活跃天数、媒体/地点统计和原帖时间线；年度报告增加月度趋势；回忆旅程按时间排列所有归档记录并汇总地点。第一版不自动生成叙事性事实，避免把缺失数据写成完整经历。

补齐未缓存历史（先在微信中打开“我 → 朋友圈”并保持窗口可见）：

~~~powershell
python -m pip install pywinauto pyautogui
wechat-cli moments --ui-collect --ui-confirm-own --ui-max-pages 300 --format json --output .\my-moments-v1.json
~~~

如果还没有初始化本地数据库，可直接使用独立的 UI 采集命令：

~~~powershell
wechat-cli moments-ui --confirm-own --max-pages 300 --output .\my-moments-ui.json
~~~

采集过程会在输出目录旁生成 `moments-ui/ui_screenshots/` 和 `ui_capture_manifest.json`。如果微信窗口标题不匹配，可使用 `--ui-window-title` 指定正则。中断后从微信页面当前位置重新运行，并加 `--resume` 合并已有 JSON；它受微信版本、窗口可访问性和本地缓存/界面能看到的历史范围限制。

命令会扫描朋友圈缓存中的所有候选记录，再按 XML 作者筛选当前账号，因此数据库行使用旧账号别名时也不会漏掉自己的帖子。损坏、重复或归属不明的单条记录默认跳过，并在 JSON 的 `diagnostics` 和 Markdown 的“导出诊断”中列出；需要审计数据完整性时可加 `--strict`，让首个异常直接停止。

为避免覆盖文件，输出文件已存在时命令会停止。再次导出前请更换文件名或自行移走旧文件。

### 把自己的朋友圈做成旅行档案

旅行档案按时间段读取归档里本人的朋友圈，把带地点的记录整理成行程、地点和按月时间线，生成一个可以离线打开的网页。照片从归档里读取并直接嵌进网页（默认最多 8 MB，`--photo-budget 0` 表示不嵌入）；网页不引用外部字体、脚本或图片地址，也不联网。

最省事的是一条命令完成导出、归档和生成（需要先 `wechat-cli init`）：

~~~powershell
wechat-cli travel --start 2026-06-01 --end 2026-09-30 --open
~~~

文件在 `~/.wechat-cli/travel/<start>_<end>/`，重复运行会沿用同一个归档并更新网页。已经有归档时可以直接生成：

~~~powershell
wechat-cli report --archive-dir .\my-moments-archive --kind travel --start 2026-06-01 --end 2026-09-30
wechat-cli report --archive-dir .\my-moments-archive --kind travel --start 2026-06-01 --end 2026-09-30 --title "夏天出门记" --narrative-file .\notes.txt
~~~

不填 `--start` 和 `--end` 时，取归档中本人记录的最早和最晚日期。`--narrative-file` 是自己写好的手记（UTF-8 文本，按空行分段），会原文放进网页并标注为“作者手记”；工具不会替你生成心情或故事。

规则和边界：

- 只纳入通过 XML 作者验证的记录，以及采集时确认过属于本人的界面采集记录。归属不明、日期无法确定和时间段之外的记录会在“数据说明”里计数，不进入档案。
- 常驻城市按带地点记录里出现最多的城市推断（至少 2 条且是唯一最多）。离开常驻城市的连续打卡算一段行程，回到常驻城市发帖或间隔超过 7 天则断开。行程是从打卡推断的，不是真实路线；没有地点的记录不参与推断。
- 单张照片超过 2 MB、格式不是 JPEG/PNG/GIF/WebP，或超出预算时不嵌入，网页会写明未嵌入的张数和原因；没有本地文件的图片同样会标注。
- 网页里有自己的朋友圈文字、地点和照片，只保存在本机。分享或上传前请先自己看一遍。

想先看效果，可以生成一份完全虚构的示例，不含任何真实数据：

~~~powershell
wechat-cli synthetic-demo --output-dir .\travel-demo --start 2026-06-01 --end 2026-09-30
~~~

示例目录里有 `moments.json`、程序生成的图片、一个归档和 `旅行档案-示例.html`。示例记录都标记为 `synthetic`，页面顶部会显示“合成示例数据”；归档里一旦出现真实记录，合成记录就不会再被当作本人朋友圈。

想直接看完成品，不用装任何东西：**<https://travel.gofintech.cn/>** 是一份用合成数据做成的示例档案，附三步上手指引。同一份示例也在仓库里：[`docs/travel-demo/`](docs/travel-demo/)，可以下载后离线打开。

> 注意：本功能目前在 `feat/travel-archive` 分支上，尚未合入 `main`。用上面的源码包安装时，请确认分支或等待合并。

### 保存可查看的图片

有两种可选方式：

- --download-images 会向当前账号自己朋友圈记录中的图片地址发起网络请求。
- 默认离线读取微信本机图片缓存，只处理能由自己帖子 ID 和图片 ID 映射的缓存文件；`--no-decode-images` 可关闭。

先下载一张验证：

~~~powershell
wechat-cli moments --download-images --download-limit 1 --image-output .\my-moment-images --format json --output .\my-moments-with-images.json
~~~

网络下载依赖朋友圈 XML 中保存的图片地址。微信地址可能已经过期或要求微信客户端鉴权，出现 HTTP 400 时不代表 XML 中没有图片；命令会尝试原图和缩略图，仍失败则在对应图片项写入 `download_error`，不会生成空文件。

离线解码缓存图片：

~~~powershell
wechat-cli moments --decode-images --auto-image-key --image-limit 1 --image-output .\my-own-images --format json --output .\my-moments-with-local-images.json
~~~

密钥会优先根据本机元数据和映射到自己帖子的图片缓存推导。如果微信版本不适用该规则，可选用本机 wx_key 扩展，或通过 --image-key-file 指定密钥。密钥探测不会读取其他朋友圈图片。输出目录中会生成图片和 `manifest.json`，清单会记录 `moment_id`、`media_id`、图片序号、缓存源文件和输出文件；JSON 中对应的图片项也会写入 `local_path`、`local_size` 和 `decode_source`，可以反查“这张图片属于哪条朋友圈”。

缓存文件名规则属于按微信版本观察到的实验性映射，不保证覆盖所有版本；缺少帖子 ID、图片 ID 或匹配缓存时会跳过，不会扫描无关图片。`manifest.json` 的 `decoded` 只表示当前电脑实际找到并解码的缓存图片。如果导出的朋友圈图片条目数大于 `decoded`，差额表示这些历史图片没有出现在当前电脑可映射的缓存中，不能据此宣称已经恢复微信服务器上的全部历史图片。

离线解码只读取当前微信账号目录下、由本人帖子 ID 和图片 ID 推导出的缓存文件，不会把其他账号的混杂图片导出。图片验证完成后，可直接打开 `manifest.json` 中的 `output` 路径，或打开 JSON 图片项中的 `local_path`。

确认样例图片正常后，去掉数量限制即可处理所有可映射的图片。缓存不存在、记录缺少图片 ID 或帖子未缓存时，图片可能无法导出。

### 恢复限制

请把本工具理解为“读取自己能访问到的数据”，而不是微信服务器恢复工具：

- 截至 v1.0.2，微信没有向个人账号公开一个可按 `moment_id` 导出或恢复朋友圈历史图片的免费接口。本工具不能凭帖子 ID 重新生成已经失效或不可访问的原图。
- `--download-images` 只能请求朋友圈 XML 中仍然有效的图片地址；地址可能过期、需要微信客户端鉴权，或只返回缩略图。请求失败时不会伪造空文件。
- `--decode-images` 只能处理当前电脑微信账号目录中仍存在、并且能由本人帖子 ID 和图片 ID 映射的缓存。`manifest.json` 的 `decoded` 数量不等于账号的全部历史图片数量。
- 在微信客户端中重新打开“我 → 朋友圈”并点开缺失图片，可能让微信重新下载并生成本机缓存；这取决于服务器仍保留图片以及当前登录状态。重新加载后再运行 `--decode-images` 才能尝试离线导出。
- 如果当前电脑、手机和旧备份中都没有图片，且微信客户端也无法显示，免费本地 CLI 没有可用数据源可以恢复原图。旧手机、旧电脑或系统备份应先保留，不要先清理微信缓存或卸载微信。
- `--ui-collect` 保存的是微信窗口截图和能从辅助功能树读取的文字/链接；截图可作为证据查看，但不能保证还原成原始图片文件，也不能补出微信没有暴露的地点、卡片或图片字段。
- 不要把微信二维码、Cookie、数据库、密钥或登录目录上传给所谓“朋友圈恢复服务器”。本工具默认不上传微信数据，也不需要第三方服务器账号。

### 其他命令

v1 也保留原有的聊天记录、联系人、收藏和统计命令。运行 `wechat-cli --help` 可查看命令列表。

## 隐私与使用

默认导出在本机离线完成。只有主动使用 --download-images 时，工具才会请求自己帖子里的图片地址。本工具不会发送、修改、点赞或评论微信消息。请只处理自己有权访问的数据，并遵守适用法律和微信相关条款。

## 许可

Apache-2.0，详见 LICENSE。现有数据库支持基于 [wechat-decrypt](https://github.com/ylytdeng/wechat-decrypt)。
