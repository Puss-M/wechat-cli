"""旅行档案：把一段时间里的本人朋友圈按地点整理成一份可离线打开的行程册。"""

from __future__ import annotations

import base64
import html
import os
import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from .reports import ReportError, _epoch_datetime, _images, _load_records


OWN_VERIFICATIONS = ("xml_author", "user_confirmed_ui")
SYNTHETIC_SOURCE = "synthetic_demo"
SYNTHETIC_VERIFICATION = "synthetic"
TRIP_GAP_DAYS = 7
MAX_RANGE_DAYS = 400
MAX_NARRATIVE_CHARS = 20000
PHOTOS_PER_POST = 6
PHOTO_SIZE_LIMIT = 2 * 1024 * 1024
DEFAULT_PHOTO_BUDGET_MB = 8

_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_WEEKDAYS = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")
_IMAGE_TYPES = {
    ".jpg": ("image/jpeg", (b"\xff\xd8\xff",)),
    ".jpeg": ("image/jpeg", (b"\xff\xd8\xff",)),
    ".png": ("image/png", (b"\x89PNG\r\n\x1a\n",)),
    ".gif": ("image/gif", (b"GIF87a", b"GIF89a")),
    ".webp": ("image/webp", ()),
}
_SKIP_LABELS = {
    "missing": "没有本地文件",
    "unsupported": "格式不支持嵌入",
    "too_large": "超过 2 MB",
    "limit": "超出单条上限",
    "budget": "超出本页照片预算",
    "disabled": "未启用照片嵌入",
}


def _parse_day(value) -> date:
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except (AttributeError, TypeError, ValueError):
        raise ReportError("日期必须使用 YYYY-MM-DD 格式") from None


def parse_range(start, end) -> tuple[date, date]:
    first, last = _parse_day(start), _parse_day(end)
    if last < first:
        raise ReportError("开始日期不能晚于结束日期")
    if (last - first).days > MAX_RANGE_DAYS:
        raise ReportError(f"时间范围不能超过 {MAX_RANGE_DAYS} 天")
    return first, last


def split_narrative(text: str) -> list[str]:
    """手记按空行分段；只做分段和去首尾空白，不改写内容。"""
    if len(text) > MAX_NARRATIVE_CHARS:
        raise ReportError(f"手记不能超过 {MAX_NARRATIVE_CHARS} 字")
    return [block.strip() for block in re.split(r"\n\s*\n", text) if block.strip()]


def read_narrative(path) -> list[str]:
    try:
        return split_narrative(Path(path).expanduser().read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError) as exc:
        raise ReportError(f"无法读取手记文件: {exc}") from exc


def _day(record: dict) -> date | None:
    local = str(record.get("created_at_local") or "")
    if _DATE_RE.fullmatch(local[:10]):
        try:
            return datetime.strptime(local[:10], "%Y-%m-%d").date()
        except ValueError:
            pass
    if record.get("created_at_epoch") is None:
        return None
    try:
        return _epoch_datetime(record).date()
    except (TypeError, ValueError, OSError, OverflowError, KeyError):
        return None


def _sort_key(record: dict) -> tuple[str, str, str]:
    local = str(record.get("created_at_local") or "")
    dated = bool(_DATE_RE.fullmatch(local[:10]))
    day = _day(record)
    return (day.isoformat() if day else "", local[11:19] if dated else "",
            str(record.get("moment_id") or ""))


def _is_synthetic(record: dict) -> bool:
    return (record.get("source") == SYNTHETIC_SOURCE
            and record.get("verification") == SYNTHETIC_VERIFICATION)


def _is_own(record: dict, demo: bool) -> bool:
    if record.get("verification") in OWN_VERIFICATIONS:
        return True
    # 合成记录只在整份归档都是合成数据时才纳入，避免示例数据混进真实档案。
    return demo and _is_synthetic(record)


def _city_key(name: str) -> str:
    return re.sub(r"(特别行政区|市)$", "", name.strip())


def _visit(record: dict) -> dict | None:
    """带城市名、地点名或国家名的记录才算一次“打卡”。"""
    location = record.get("location")
    if not isinstance(location, dict):
        return None
    values = {key: str(location.get(key) or "").strip()
              for key in ("country", "city", "poiName", "poiAddressName")}
    city = next((values[key] for key in ("city", "poiName", "country") if values[key]), "")
    if not city:
        return None
    poi = values["poiName"] or values["poiAddressName"]
    return {"city": city, "key": _city_key(city), "poi": "" if poi == city else poi}


def _where(record: dict) -> str | None:
    location = record.get("location")
    if not isinstance(location, dict):
        return None
    parts = [str(location.get(key) or "").strip() for key in ("city", "poiName", "poiAddressName")]
    parts = [part for part in parts if part] or [str(location.get("country") or "").strip()]
    return " · ".join(dict.fromkeys(part for part in parts if part)) or None


def _route(located: list[dict]) -> tuple[dict | None, list[dict], list[dict]]:
    """located 是按时间排好的 [{day, city, key, poi}]。"""
    counts = Counter(item["key"] for item in located)
    home = None
    if counts:
        key, posts = counts.most_common(1)[0]
        tied = sum(1 for count in counts.values() if count == posts)
        if posts >= 2 and tied == 1:
            home = {"city": next(item["city"] for item in located if item["key"] == key),
                    "key": key, "posts": posts}
    trips: list[dict] = []
    current, last = None, None
    if home:
        for item in located:
            if item["key"] == home["key"]:
                current = None
                continue
            if current and last and (item["day"] - last).days > TRIP_GAP_DAYS:
                current = None
            if current is None:
                current = {"start": item["day"], "end": item["day"], "stops": [], "posts": 0}
                trips.append(current)
            stop = current["stops"][-1] if current["stops"] else None
            if stop and stop["key"] == item["key"]:
                stop["departure"], stop["posts"] = item["day"], stop["posts"] + 1
                stop["pois"].append(item["poi"])
            else:
                current["stops"].append({"city": item["city"], "key": item["key"],
                                         "arrival": item["day"], "departure": item["day"],
                                         "posts": 1, "pois": [item["poi"]]})
            current["end"], current["posts"] = item["day"], current["posts"] + 1
            last = item["day"]
    places: dict[str, dict] = {}
    for item in located:
        entry = places.setdefault(item["key"], {"city": item["city"], "posts": 0,
                                                "first": item["day"], "last": item["day"], "pois": []})
        entry["posts"], entry["last"] = entry["posts"] + 1, item["day"]
        if item["poi"]:
            entry["pois"].append(item["poi"])
    ranked = sorted(places.values(), key=lambda entry: (-entry["posts"], entry["first"], entry["city"]))
    for entry in ranked:
        entry["pois"] = list(dict.fromkeys(entry["pois"]))
    for trip in trips:
        for stop in trip["stops"]:
            stop["pois"] = [poi for poi in dict.fromkeys(stop["pois"]) if poi]
    if home:
        home.pop("key")
    return home, trips, ranked


def _range_label(start: date, end: date) -> str:
    if start.year == end.year and start.month == end.month:
        return f"{start.year} 年 {start.month} 月"
    if start.year == end.year:
        return f"{start.year} 年 {start.month} 至 {end.month} 月"
    return f"{start.year}.{start.month:02d} 至 {end.year}.{end.month:02d}"


def build_travel_report(archive_dir, start=None, end=None, title=None, narrative=None) -> dict:
    """start/end 省略时取归档中本人记录的最早、最晚日期。"""
    root = Path(archive_dir).expanduser().resolve()
    all_records = _load_records(root)
    demo = bool(all_records) and all(_is_synthetic(record) for record in all_records)
    own = [record for record in all_records if _is_own(record, demo)]
    days = [day for day in map(_day, own) if day]
    if not days:
        raise ReportError("归档里没有能确定日期的本人朋友圈记录，无法生成旅行档案")
    first = _parse_day(start) if start else min(days)
    last = _parse_day(end) if end else max(days)
    if last < first:
        raise ReportError("开始日期不能晚于结束日期")
    records, skipped = [], Counter()
    for record in own:
        day = _day(record)
        if day is None:
            skipped["undated"] += 1
        elif first <= day <= last:
            records.append(record)
        else:
            skipped["outside"] += 1
    if not records:
        raise ReportError(f"{first} 至 {last} 没有本人的朋友圈记录")
    records.sort(key=_sort_key)
    located = [dict(day=day, **visit) for day, visit in
               ((_day(record), _visit(record)) for record in records) if visit]
    home, trips, places = _route(located)
    narrative = list(narrative or [])
    if any(not isinstance(block, str) for block in narrative):
        raise ReportError("手记必须是文本段落")
    for trip in trips:
        trip["start"], trip["end"] = trip["start"].isoformat(), trip["end"].isoformat()
        for stop in trip["stops"]:
            stop["arrival"], stop["departure"] = stop["arrival"].isoformat(), stop["departure"].isoformat()
            stop.pop("key")
    for entry in places:
        entry["first"], entry["last"] = entry["first"].isoformat(), entry["last"].isoformat()
    return {
        "kind": "travel",
        "start": first.isoformat(),
        "end": last.isoformat(),
        "title": title or f"{_range_label(first, last)}的旅行档案",
        "period": _range_label(first, last),
        "custom_title": bool(title),
        "narrative": narrative,
        "records": records,
        "synthetic": demo,
        "home": home,
        "trips": trips,
        "places": places,
        "metrics": {
            "posts": len(records),
            "days": len({_day(record) for record in records}),
            "images": sum(len(_images(record)) for record in records),
            "links": sum(1 for record in records if record.get("link")),
            "located": len(located),
            "cities": len(places),
            "trips": len(trips),
            "ui_captured": sum(1 for record in records
                               if record.get("verification") == "user_confirmed_ui"),
        },
        "coverage": {
            "archive_total": len(all_records),
            "skipped": {
                "unverified": len(all_records) - len(own),
                "undated": skipped["undated"],
                "outside": skipped["outside"],
            },
        },
        "total_records": len(all_records),
    }


def _asset_path(root: Path, relative: str) -> Path | None:
    """只接受归档目录内、真实存在的文件。"""
    if not isinstance(relative, str) or not relative:
        return None
    try:
        target = (root / relative).resolve()
    except OSError:
        return None
    if not target.is_file() or root not in target.parents:
        return None
    return target


class _Photos:
    """按预算把归档里的图片读成 data URI；同一文件只读一次。"""

    def __init__(self, root: Path, budget: int):
        self.root, self.budget = root, budget
        self.cache: dict[str, tuple[str | None, str | None]] = {}
        self.sizes: dict[str, int] = {}
        self.embedded = 0

    def get(self, relative) -> tuple[str | None, str | None]:
        if relative not in self.cache:
            self.cache[relative] = self._load(relative)
        return self.cache[relative]

    def _load(self, relative) -> tuple[str | None, str | None]:
        if self.budget <= 0:
            return None, "disabled"
        target = _asset_path(self.root, relative)
        if target is None:
            return None, "missing"
        mime, magic = _IMAGE_TYPES.get(target.suffix.lower(), (None, ()))
        if mime is None:
            return None, "unsupported"
        try:
            size = target.stat().st_size
            if size > PHOTO_SIZE_LIMIT:
                return None, "too_large"
            if size > self.budget:
                return None, "budget"
            data = target.read_bytes()
        except OSError:
            return None, "missing"
        if len(data) > self.budget:
            return None, "budget"
        if not _is_image(data, target.suffix.lower(), magic):
            return None, "unsupported"
        self.budget -= len(data)
        self.sizes[relative] = len(data)
        self.embedded += 1
        return f"data:{mime};base64," + base64.b64encode(data).decode("ascii"), None


def _is_image(data: bytes, suffix: str, magic: tuple) -> bool:
    if suffix == ".webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return any(data.startswith(item) for item in magic)


def _post_view(record: dict, photos: _Photos) -> dict:
    images = _images(record)
    archived = {asset.get("relative_path") for asset in record.get("archive_assets") or []
                if isinstance(asset, dict)}
    items = []
    for image in images[:PHOTOS_PER_POST]:
        relative = image.get("local_path") if isinstance(image, dict) else None
        if not isinstance(relative, str) or relative not in archived:
            items.append((None, "missing"))
        else:
            items.append(photos.get(relative))
    items.extend((None, "limit") for _ in range(len(images) - PHOTOS_PER_POST))
    day = _day(record)
    local = str(record.get("created_at_local") or "")
    link = record.get("link") if isinstance(record.get("link"), dict) else {}
    url = str(link.get("url") or "")
    return {
        "day": day,
        "time": local[11:16] if _DATE_RE.fullmatch(local[:10]) else "",
        "weekday": _WEEKDAYS[day.weekday()] if day else "",
        "where": _where(record),
        "city_key": visit["key"] if (visit := _visit(record)) else None,
        "caption": " · ".join(dict.fromkeys(
            part for part in (visit["city"], visit["poi"]) if part)) if visit else None,
        "text": str(record.get("text") or "").strip(),
        "link_label": str(link.get("title") or link.get("description") or url).strip(),
        "link_url": url if url.startswith(("http://", "https://")) else "",
        "photos": items,
        "image_paths": [image.get("local_path") for image in images[:PHOTOS_PER_POST]
                        if isinstance(image, dict) and isinstance(image.get("local_path"), str)],
    }


def _skip_text(post: dict) -> str:
    reasons = Counter(reason for _, reason in post["photos"] if reason)
    return "、".join(f"{_SKIP_LABELS[reason]} {count} 张" for reason, count in reasons.items())


def _note_items(report: dict) -> list[tuple[str, str]]:
    metrics, coverage, home = report["metrics"], report["coverage"], report["home"]
    if home:
        route_note = (f"常驻城市按出现最多的地点推断为「{home['city']}」；离开它的连续打卡算一段行程，"
                      f"回到这里发帖或间隔超过 {TRIP_GAP_DAYS} 天则断开")
    elif metrics["located"]:
        route_note = "带地点的记录太分散，没有推断出常驻城市，因此没有划分行程"
    else:
        route_note = "这段时间的记录都没有地点，没有划分行程"
    items = [
        ("归档里的记录", f"{coverage['archive_total']} 条"),
        ("这段时间内本人的朋友圈", f"{metrics['posts']} 条，分布在 {metrics['days']} 天"),
        ("没有纳入", f"{coverage['skipped']['unverified']} 条归属未验证，"
                     f"{coverage['skipped']['undated']} 条日期无法确定，"
                     f"{coverage['skipped']['outside']} 条在时间段之外"),
    ]
    if metrics["ui_captured"]:
        items.append(("来自界面采集", f"{metrics['ui_captured']} 条，按采集时的本人确认纳入"))
    items.append(("带地点的记录", f"{metrics['located']} 条，涉及 {metrics['cities']} 个地点"))
    if metrics["located"]:
        items.append(("行程推断", route_note + "；没有地点的记录不参与推断"))
    embedded, skipped = metrics["photos_embedded"], metrics["photos_skipped"]
    items.append(("照片", f"{metrics['images']} 张：嵌入 {embedded} 张，未嵌入 {sum(skipped.values())} 张"))
    return items


def _cn_day(value: str, year: int) -> str:
    day = date.fromisoformat(value)
    prefix = f"{day.year} 年 " if day.year != year else ""
    return f"{prefix}{day.month} 月 {day.day} 日"


_STYLE = """
:root{--paper:#f1ede4;--ink:#1e2925;--muted:#69706a;--line:#c9c4b8;--accent:#d45f3f;--max:1040px}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font-family:'Courier New',ui-monospace,monospace;font-size:13px;line-height:1.7}
.grain{position:fixed;inset:0;pointer-events:none;opacity:.14;background-image:url("data:image/svg+xml,%3Csvg viewBox='0 0 180 180' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='.12'/%3E%3C/svg%3E")}
.masthead,main,footer{max-width:var(--max);margin:auto;padding:0 22px}
.masthead{display:flex;justify-content:space-between;align-items:center;min-height:72px;border-bottom:1px solid var(--line)}
.brand{letter-spacing:.18em;font-weight:700}
.edition{color:var(--muted);font-size:10px;letter-spacing:.14em}
.notice{margin-top:22px;border:1px solid var(--ink);padding:12px 16px;font-size:12px}
.notice b{color:var(--accent)}
.hero{display:grid;grid-template-columns:minmax(0,1fr);gap:28px;padding:56px 0 40px;border-bottom:1px solid var(--line)}
.hero.with-photo{grid-template-columns:minmax(0,1fr) 280px;align-items:center}
.eyebrow{margin:0 0 18px;color:var(--accent);font-size:10px;letter-spacing:.2em}
.period{display:block;margin-bottom:8px;color:var(--muted);font-size:clamp(18px,1.8vw,26px);line-height:1.3;letter-spacing:0}
h1{margin:0;font-family:Georgia,'Times New Roman',serif;font-weight:400;font-size:clamp(44px,5.6vw,76px);line-height:1.1;letter-spacing:-.03em;text-wrap:balance}
.cover{position:relative;margin:0;width:100%;aspect-ratio:4/5;overflow:hidden;background:#d8d2c5;transform:rotate(2deg);box-shadow:14px 16px 0 rgba(30,41,37,.08)}
.cover img{display:block;width:100%;height:100%;object-fit:cover;filter:saturate(.85)}
.cover figcaption{position:absolute;left:10px;bottom:10px;background:var(--paper);padding:2px 8px;font-size:10px}
.facts{grid-column:1/-1;display:grid;grid-template-columns:repeat(4,1fr);gap:18px;margin-top:44px;padding-top:18px;border-top:1px solid var(--line)}
.fact b{display:block;font-family:Georgia,'Times New Roman',serif;font-weight:400;font-size:30px;line-height:1.1}
.fact span{color:var(--muted);font-size:10px;letter-spacing:.08em}
.section{padding:56px 0;border-bottom:1px solid var(--line)}
.heading{display:flex;align-items:baseline;flex-wrap:wrap;gap:6px 16px;margin:0 0 28px}
.heading h2{margin:0;font-family:Georgia,'Times New Roman',serif;font-weight:400;font-size:34px;letter-spacing:-.02em}
.heading span{color:var(--muted);font-size:10px;letter-spacing:.12em}
.essay{max-width:680px}
.essay p{margin:0 0 1.1em;font-family:Georgia,'Times New Roman',serif;font-size:18px;line-height:1.75;white-space:pre-line}
.trip{display:grid;grid-template-columns:210px minmax(0,1fr);gap:24px;padding:24px 0;border-top:1px solid var(--line)}
.trip:first-of-type{border-top:0;padding-top:0}
.when b{display:block;font-family:Georgia,'Times New Roman',serif;font-weight:400;font-size:24px;line-height:1.25}
.when small{display:block;margin-top:6px;color:var(--muted);font-size:10px;letter-spacing:.08em}
.route{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:16px 32px}
.route li{position:relative;min-width:150px;padding-top:14px;border-top:1px solid var(--ink)}
.route li::before{content:"";position:absolute;left:0;top:-4px;width:7px;height:7px;background:var(--accent);border-radius:50%}
.route b{display:block;font-family:Georgia,'Times New Roman',serif;font-weight:400;font-size:22px;line-height:1.2}
.route small{display:block;color:var(--muted);font-size:10px}
.route span{display:block;margin-top:6px;font-size:12px;color:var(--muted)}
.places{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr))}
.place{background:var(--paper);padding:16px 18px;border:1px solid var(--line);margin:0 -1px -1px 0}
.place.home{background:#e6e2d9}
.place b{font-family:Georgia,'Times New Roman',serif;font-weight:400;font-size:22px}
.place em{margin-left:8px;color:var(--accent);font-size:10px;font-style:normal;letter-spacing:.1em}
.place small{display:block;color:var(--muted);font-size:10px}
.place p{margin:6px 0 0;font-size:12px;color:var(--muted)}
.notes{margin:0;padding:0;list-style:none}
.notes li{display:grid;grid-template-columns:190px minmax(0,1fr);gap:18px;padding:8px 0;border-top:1px solid var(--line);font-size:12px}
.notes li:last-child{border-bottom:1px solid var(--line)}
.notes b{font-weight:500}
.notes li.wide{grid-template-columns:1fr;gap:2px}
.month{margin-top:44px}
.month:first-of-type{margin-top:0}
.month h3{margin:0 0 4px;font-family:Georgia,'Times New Roman',serif;font-weight:400;font-size:26px}
.post{display:grid;grid-template-columns:132px minmax(0,1fr);gap:20px;padding:20px 0;border-top:1px solid var(--line)}
.post time{display:block;font-size:12px}
.post time small{display:block;color:var(--muted);font-size:10px}
.post .where{display:block;margin-top:4px;color:var(--accent);font-size:11px}
.post p{margin:0;font-family:Georgia,'Times New Roman',serif;font-size:17px;line-height:1.7;white-space:pre-wrap;overflow-wrap:anywhere}
.post .plain{color:var(--muted);font-family:inherit;font-size:12px}
.post .link{display:block;margin-top:6px;font-size:11px;overflow-wrap:anywhere}
.post a{color:var(--ink)}
.photos{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.photos img{display:block;width:132px;height:132px;object-fit:cover;filter:saturate(.85)}
.photos.one img{width:min(100%,420px);height:auto}
.skip{margin:8px 0 0;color:var(--muted);font-size:11px}
.empty{color:var(--muted);font-size:13px}
footer{display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px 20px;padding:28px 22px 44px;color:var(--muted);font-size:10px;letter-spacing:.1em}
@media(max-width:760px){.hero.with-photo{grid-template-columns:1fr}.cover{width:72%}.facts{grid-template-columns:repeat(2,1fr)}.trip{grid-template-columns:1fr;gap:10px}.post{grid-template-columns:1fr;gap:8px}.notes li{grid-template-columns:1fr;gap:2px}.when small,.route small,.place small,.fact span,.post time small{font-size:11px}}
@media print{.grain{display:none}body{background:#fff}.post,.trip{break-inside:avoid}}
"""


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _cover(posts: list[dict], home: dict | None) -> dict | None:
    """优先取旅途中（非常驻城市）带照片的记录；没有就退回到任意带照片的记录。"""
    home_key = _city_key(home["city"]) if home else None
    with_photo = [post for post in posts if post["photos"] and post["photos"][0][0]]
    ranked = sorted(with_photo, key=lambda post: post["city_key"] in (None, home_key))
    for post in ranked:
        uri = post["photos"][0][0]
        if len(uri) <= 700000:  # 封面会在时间线里再出现一次，只选小图
            return {"uri": uri, "caption": post["caption"], "day": post["day"]}
    return None


def _html_document(report: dict, posts: list[dict], synthetic: bool) -> str:
    e = _esc
    start, end, title = report["start"], report["end"], report["title"]
    year, metrics, home = int(start[:4]), report["metrics"], report["home"]
    cover = _cover(posts, home)
    alt = "合成示例图片" if synthetic else "朋友圈照片"
    heading = report["title"] if report["custom_title"] else "旅行档案"
    out = [
        "<!doctype html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        "<meta name=\"referrer\" content=\"no-referrer\">\n"
        f"<title>{e(title)}</title>\n<style>{_STYLE}</style>\n</head>\n<body>\n"
        "<div class=\"grain\" aria-hidden=\"true\"></div>\n",
        "<header class=\"masthead\"><span class=\"brand\">旅行档案</span>"
        "<span class=\"edition\">本地生成 · 不联网</span></header>\n<main>\n",
    ]
    if synthetic:
        out.append("<p class=\"notice\"><b>合成示例数据</b>　这份档案里的人物、地点打卡、文字和图片"
                   "全部由程序生成，不对应任何真实用户。</p>\n")
    out.append(f"<section class=\"hero{' with-photo' if cover else ''}\">")
    out.append(f"<div><p class=\"eyebrow\">朋友圈 · {e(start)} — {e(end)}</p>\n"
               f"<h1><span class=\"period\">{e(report['period'])}</span>{e(heading)}</h1></div>\n")
    if cover:
        caption = " · ".join(part for part in (cover["caption"] or "", cover["day"].isoformat()) if part)
        out.append(f"<figure class=\"cover\"><img src=\"{cover['uri']}\" alt=\"{alt}\">"
                   f"<figcaption>{e(caption)}</figcaption></figure>\n")
    out.append("<div class=\"facts\">\n")
    for value, label in ((metrics["posts"], "条朋友圈"), (metrics["days"], "天有记录"),
                         (metrics["cities"], "个地点"), (metrics["trips"], "段行程")):
        out.append(f"<div class=\"fact\"><b>{value}</b><span>{label}</span></div>\n")
    out.append("</div>\n</section>\n")
    if report["narrative"]:
        out.append("<section class=\"section\"><div class=\"heading\">"
                   "<h2>手记</h2><span>作者手记 · 原文放入</span></div><div class=\"essay\">\n")
        out.extend(f"<p>{e(block)}</p>\n" for block in report["narrative"])
        out.append("</div></section>\n")
    out.append("<section class=\"section\"><div class=\"heading\"><h2>行程</h2><span>按带地点的朋友圈推断</span></div>\n")
    if report["trips"]:
        for index, trip in enumerate(report["trips"], start=1):
            out.append(f"<article class=\"trip\"><div class=\"when\"><b>第 {index} 段</b>"
                       f"<small>{e(_cn_day(trip['start'], year))} — {e(_cn_day(trip['end'], year))}"
                       f"<br>{trip['posts']} 条带地点的朋友圈</small></div>\n<ol class=\"route\">\n")
            single = len(trip["stops"]) == 1
            for stop in trip["stops"]:
                same_day = stop["arrival"] == stop["departure"]
                days = "" if single else e(_cn_day(stop["arrival"], year)) + (
                    "" if same_day else f" — {e(_cn_day(stop['departure'], year))}")
                meta = " · ".join(part for part in (days, f"{stop['posts']} 条") if part)
                out.append(f"<li><b>{e(stop['city'])}</b><small>{meta}</small>"
                           f"<span>{e('、'.join(stop['pois'])) if stop['pois'] else '没有标记具体地点'}</span></li>\n")
            out.append("</ol></article>\n")
    else:
        out.append("<p class=\"empty\">没有推断出离开常驻城市的行程，地点记录见下一节。</p>\n")
    out.append("</section>\n<section class=\"section\"><div class=\"heading\"><h2>地点</h2>"
               f"<span>{metrics['located']} 条记录带有地点</span></div>\n")
    if report["places"]:
        home_key = _city_key(home["city"]) if home else None
        out.append("<div class=\"places\">\n")
        for entry in report["places"]:
            badge = "<em>常驻</em>" if _city_key(entry["city"]) == home_key else ""
            span = (f"{_cn_day(entry['first'], year)} — {_cn_day(entry['last'], year)}"
                    if entry["first"] != entry["last"] else _cn_day(entry["first"], year))
            pois = f"<p>{e('、'.join(entry['pois']))}</p>" if entry["pois"] else ""
            out.append(f"<div class=\"place{' home' if badge else ''}\"><b>{e(entry['city'])}</b>{badge}"
                       f"<small>{entry['posts']} 条 · {e(span)}</small>{pois}</div>\n")
        out.append("</div>\n")
    else:
        out.append("<p class=\"empty\">这段时间的记录都没有标记地点。</p>\n")
    out.append("</section>\n<section class=\"section\"><div class=\"heading\"><h2>数据说明</h2>"
               "<span>数字都来自本地归档</span></div>\n<ul class=\"notes\">\n")
    for label, value in _note_items(report):
        out.append(f"<li><span>{e(label)}</span><b>{e(value)}</b></li>\n")
    out.append("<li class=\"wide\">本页由 wechat-cli 在本机生成，不联网，不含外部字体、脚本或图片地址；"
               "分享前请确认其中的私人内容。<b>仅限本人保存</b></li>\n</ul></section>\n")
    out.append("<section class=\"section\"><div class=\"heading\"><h2>时间线</h2>"
               f"<span>{metrics['posts']} 条，按时间排列</span></div>\n")
    month = None
    for post in posts:
        key = post["day"].strftime("%Y-%m")
        if key != month:
            month = key
            out.append(f"<div class=\"month\"><h3>{post['day'].year} 年 {post['day'].month} 月</h3>\n")
        stamp = post["day"].strftime("%m-%d")
        when = f"<time datetime=\"{post['day'].isoformat()}\">{stamp} {e(post['time'])}<small>{post['weekday']}</small></time>"
        where = f"<span class=\"where\">{e(post['where'])}</span>" if post["where"] else ""
        if post["text"]:
            body = f"<p>{e(post['text'])}</p>"
        else:
            body = "<p class=\"plain\">（无文字）</p>"
        if post["link_label"]:
            if post["link_url"]:
                body += (f"<a class=\"link\" href=\"{e(post['link_url'])}\" rel=\"noopener noreferrer\" "
                         f"target=\"_blank\">分享的链接：{e(post['link_label'])}</a>")
            else:
                body += f"<span class=\"link\">分享的链接：{e(post['link_label'])}</span>"
        shown = [uri for uri, _ in post["photos"] if uri]
        if shown:
            imgs = "".join(f"<img src=\"{uri}\" alt=\"{alt}\" loading=\"lazy\" decoding=\"async\">"
                           for uri in shown)
            body += f"<div class=\"photos{' one' if len(shown) == 1 else ''}\">{imgs}</div>"
        if len(shown) != len(post["photos"]):
            body += f"<p class=\"skip\">{e(_skip_text(post))}</p>"
        out.append(f"<article class=\"post\"><div>{when}{where}</div><div>{body}</div></article>\n")
    out.append("</div></section>\n</main>\n")
    out.append("<footer><span>wechat-cli · 旅行档案</span>"
               f"<span>归档记录 {report['coverage']['archive_total']} 条</span></footer>\n</body>\n</html>\n")
    return "".join(out)


def _markdown_document(report: dict, posts: list[dict], root: Path, report_dir: Path) -> str:
    start, end, metrics = report["start"], report["end"], report["metrics"]
    year = int(start[:4])
    lines = [f"# {report['title']}", "", f"{start} 至 {end} · 本人朋友圈 {metrics['posts']} 条 · "
                                          f"{metrics['days']} 天有记录 · {metrics['cities']} 个地点 · "
                                          f"{metrics['trips']} 段行程", ""]
    if report["synthetic"]:
        lines += ["> 合成示例数据：这份档案里的人物、地点打卡、文字和图片全部由程序生成，"
                  "不对应任何真实用户。", ""]
    if report["narrative"]:
        lines += ["## 手记", "", "作者手记，原文放入：", ""]
        lines += [block + "\n" for block in report["narrative"]]
    lines += ["## 行程", ""]
    if report["trips"]:
        for index, trip in enumerate(report["trips"], start=1):
            lines.append(f"### 第 {index} 段 · {_cn_day(trip['start'], year)} — "
                         f"{_cn_day(trip['end'], year)} · {trip['posts']} 条带地点的朋友圈")
            lines.append("")
            for stop in trip["stops"]:
                same_day = stop["arrival"] == stop["departure"]
                days = _cn_day(stop["arrival"], year) + ("" if same_day else f" — {_cn_day(stop['departure'], year)}")
                pois = "、".join(stop["pois"]) or "没有标记具体地点"
                lines.append(f"- {days} {stop['city']}：{pois}（{stop['posts']} 条）")
            lines.append("")
    else:
        lines += ["没有推断出离开常驻城市的行程。", ""]
    lines += ["## 地点", ""]
    lines += [f"- {entry['city']}：{entry['posts']} 条" + ("（常驻）" if report["home"] and _city_key(entry["city"]) == _city_key(report["home"]["city"]) else "")
              for entry in report["places"]] or ["这段时间的记录都没有标记地点。"]
    lines += ["", "## 数据说明", ""]
    lines += [f"- {label}：{value}" for label, value in _note_items(report)]
    lines += ["", "## 时间线", ""]
    month = None
    for post in posts:
        key = post["day"].strftime("%Y-%m")
        if key != month:
            month = key
            lines += [f"### {post['day'].year} 年 {post['day'].month} 月", ""]
        stamp = post["day"].isoformat() + (f" {post['time']}" if post["time"] else "")
        suffix = []
        if post["where"]:
            suffix.append(f"地点：{post['where']}")
        links = []
        for relative in post["image_paths"]:
            target = _asset_path(root, relative)
            if target:
                links.append(f"[照片]({Path(os.path.relpath(target, report_dir)).as_posix()})")
        if links:
            suffix.append("照片：" + " ".join(links))
        skipped = post["photos"]
        if any(reason for _, reason in skipped):
            suffix.append(f"未嵌入照片：{_skip_text(post)}")
        text = post["text"].replace("\n", " ") or "（无文字）"
        if post["link_label"]:
            text += f"（分享的链接：{post['link_label']}）"
        lines.append(f"- **{stamp} {post['weekday']}** {text}" + (f"（{'；'.join(suffix)}）" if suffix else ""))
    return "\n".join(lines).rstrip() + "\n"


def render_travel_report(report: dict, archive_dir, output_path, fmt: str = "html",
                         photo_budget_mb: int = DEFAULT_PHOTO_BUDGET_MB) -> Path:
    if fmt not in ("html", "markdown"):
        raise ReportError("旅行档案只支持 html 或 markdown 格式")
    root = Path(archive_dir).expanduser().resolve()
    target = Path(output_path).expanduser().resolve()
    budget = max(0, int(photo_budget_mb) * 1024 * 1024)
    photos = _Photos(root, budget)
    posts = [_post_view(record, photos) for record in report["records"]]
    view = dict(report)
    view["metrics"] = {**report["metrics"],
                       "photos_embedded": photos.embedded,
                       "photos_skipped": dict(Counter(reason for post in posts
                                                      for _, reason in post["photos"] if reason))}
    if fmt == "html":
        document = _html_document(view, posts, report["synthetic"])
    else:
        document = _markdown_document(view, posts, root, target.parent)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(document, encoding="utf-8", newline="\n")
    except OSError as exc:
        raise ReportError(f"无法写入旅行档案: {exc}") from exc
    return target
