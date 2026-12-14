# WeChat CLI

[![CI](https://github.com/Puss-M/wechat-cli/actions/workflows/ci.yml/badge.svg)](https://github.com/Puss-M/wechat-cli/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](pyproject.toml)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

A free, local command-line tool for your own WeChat data.

> **v1.0.3.** The public source repository is [Puss-M/wechat-cli](https://github.com/Puss-M/wechat-cli). Source ZIP and wheel downloads are provided; PyPI and npm publication are not included yet.

> [!IMPORTANT]
> **For personal backup of your own data only.** This tool reads data cached on your own computer for your own WeChat account, for personal record backup and migration. Do not use it to export other people's data, bypass platform restrictions, or for any commercial or ToS-violating purpose. Use at your own risk; the author is not responsible for misuse.

The v1 workflow adds an optional WeChat desktop UI capture path. It runs locally, scrolls an already-open WeChat window, saves page screenshots and text/links exposed by the accessibility tree, then merges them with the local cache. Images, locations, or cards that WeChat does not expose to accessibility are preserved in screenshots instead of being invented as structured fields.

## Moments export

The Moments command reads the current account data cached on this computer. It identifies the account from the local WeChat data directory and contact records, then checks each timeline record's author. It stops if it cannot confirm the account and does not export other authors' posts. Results can include text, time, image URLs, locations, and shared-link metadata. Coverage depends on what WeChat has cached locally.

### Requirements and installation

- Windows with WeChat 4.x is the target for this candidate.
- Python 3.10 or later is required. Python 3.12 was used for candidate validation.
- Other operating systems, WeChat versions, and computers have not been independently verified.

Extract the source candidate ZIP, open PowerShell in its folder, and run:

~~~powershell
py -3.12 -m pip install .
wechat-cli --version
wechat-cli --help
wechat-cli moments --help
~~~

The CLI is free under Apache-2.0. Each user installs it on their own computer and reads their own WeChat data. Installation downloads ordinary Python packages; WeChat data is processed locally.

Before the first data export, start WeChat for Windows and run `wechat-cli init`. It detects the local WeChat database and reads the running `Weixin.exe` process to derive database keys, then saves the configuration and keys under `~/.wechat-cli/`. This step is required before running the Moments command.

### Export text and metadata

~~~powershell
wechat-cli moments --format json --output .\my-moments.json
wechat-cli moments --format markdown --output .\my-moments.md
~~~

To backfill history not present in the local cache, open **Me -> Moments** in WeChat and keep the window visible:

~~~powershell
python -m pip install pywinauto pyautogui
wechat-cli moments --ui-collect --ui-confirm-own --ui-max-pages 300 --format json --output .\my-moments-v1.json
~~~

If the local database has not been initialized yet, use the standalone UI collector:

~~~powershell
wechat-cli moments-ui --confirm-own --max-pages 300 --output .\my-moments-ui.json
~~~

The collector writes `moments-ui/ui_screenshots/` and `ui_capture_manifest.json` next to the output directory. Use `--ui-window-title` if the window title differs. After an interruption, reopen the Moments page at the desired position and add `--resume` to merge into the existing JSON; coverage still depends on the WeChat build, accessibility labels, and history visible to the desktop client.

The command scans all cached timeline candidates and then filters by the XML author, so rows stored with a legacy account alias are not silently missed. Corrupt, duplicate, or ambiguous rows are skipped by default and listed in JSON `diagnostics` or the Markdown export diagnosis. Add `--strict` when auditing data integrity and require the first anomaly to stop the export.

The command refuses to overwrite an existing output file. Rename or remove the old export before running the same command again.

### Save pictures so they can be viewed

There are two optional methods:

- --download-images makes network requests to image URLs found in verified posts from the current account.
- --decode-images works offline with local WeChat image cache files whose names map to the current account’s own post and image IDs.

Download one image first:

~~~powershell
wechat-cli moments --download-images --download-limit 1 --image-output .\my-moment-images --format json --output .\my-moments-with-images.json
~~~

For offline cache decoding:

~~~powershell
wechat-cli moments --decode-images --auto-image-key --image-limit 1 --image-output .\my-own-images
~~~

The decoder derives the key from local metadata and cache files mapped to the current account’s own posts. If the installed WeChat build uses a different scheme, it can optionally use the local wx_key extension or a key supplied with --image-key-file. Key discovery does not read other Moments image files. Output includes a manifest listing successful and failed files.

After confirming a sample image, remove the limit to process all matching images. A missing cache file, missing image ID, or uncached post can result in an image being omitted.

### Turn your own Moments into a travel archive

The travel archive reads your own Moments from a date range, groups located posts into trips and places, and writes a self-contained web page you can open offline. Photos are pulled from the archive and embedded as data URIs (8 MB budget by default, `--photo-budget 0` to embed none). The page references no external fonts, scripts or images, and never goes online.

One command does export, archive and build (run `wechat-cli init` first):

~~~powershell
wechat-cli travel --start 2026-06-01 --end 2026-09-30 --open
~~~

Output lands in `~/.wechat-cli/travel/<start>_<end>/`; running it again reuses the same archive. If you already have an archive:

~~~powershell
wechat-cli report --archive-dir .\my-moments-archive --kind travel --start 2026-06-01 --end 2026-09-30
~~~

Omit `--start` and `--end` to use the earliest and latest dated post in the archive. `--narrative-file` takes your own notes (UTF-8, blank-line separated paragraphs) and places them verbatim under “作者手记”; the tool never writes feelings or narrative for you.

Rules and limits:

- Only posts verified as your own are included (XML author check, or a UI capture you confirmed). Undated, unverified, or out-of-range posts are counted in the page's data notes rather than silently dropped.
- The home city is the most frequent located city (at least two posts, and a unique maximum). Consecutive posts away from it form a trip; posting back home or a gap over 7 days ends it. Trips are inferred from location tags, not a real route, and posts without a location take no part.
- A photo is skipped when it exceeds 2 MB, is not JPEG/PNG/GIF/WebP, or would exceed the budget. The page states how many were skipped and why.
- The page contains your own Moments text, places and photos. It stays on your machine; read it before sharing it.

To see the result without exporting anything, generate a fully invented sample:

~~~powershell
wechat-cli synthetic-demo --output-dir .\travel-demo --start 2026-06-01 --end 2026-09-30
~~~

The sample carries `synthetic` markers, shows a banner on the page, and is never treated as your Moments once a real post enters the same archive.

A finished example is up at **<https://travel.gofintech.cn/>**, built from synthetic data; the same files are in [`docs/travel-demo/`](docs/travel-demo/).

> This feature currently lives on the `feat/travel-archive` branch and is not merged into `main` yet.

### Other commands

The candidate also contains the existing chat, contact, favorites, and statistics commands. Run wechat-cli --help to list them. This candidate’s additional verification focuses on the Moments command.

## Privacy and use

By default, export is local and offline. The optional --download-images flag sends requests to the image URLs in your own posts. The tool does not send, modify, like, or comment on WeChat messages. Use it only with data you are authorized to access and follow the applicable laws and WeChat terms.

## License

Apache-2.0. See LICENSE. The existing database support builds on [wechat-decrypt](https://github.com/ylytdeng/wechat-decrypt).
