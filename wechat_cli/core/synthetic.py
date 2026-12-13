"""合成示例数据：生成一份虚构人物的朋友圈导出，只用于演示和测试，不含任何真实用户数据。"""

from __future__ import annotations

import json
import math
import random
import struct
import zlib
from datetime import date, timedelta
from pathlib import Path


SOURCE = "synthetic_demo"
VERIFICATION = "synthetic"
NOTE = "全部为程序生成的虚构示例：人物、文字、地点打卡和图片都不对应任何真实用户。"
DEFAULT_SEED = 20260401

# 每个月一段虚构行程：(城市, 配色, [(地点, 文字), ...])
_TRIPS = {
    1: [("哈尔滨", "snow", [
        ("冰雪大世界", "零下二十多度，手机拍两张就自动关机，冰灯是真亮。"),
        ("中央大街", "马迭尔冰棍要在室外吃，半小时都不化。"),
        ("圣索菲尔大教堂", "清晨的鸽子比游客先起床。"),
        ("松花江", "江面冻得很实，有人在上头抽冰尜。"),
    ])],
    2: [("潮州", "ochre", [
        ("牌坊街", "一路走一路吃，蚝烙、鸭母捻、咸水粿，一样没落下。"),
        ("广济桥", "桥中间那段是浮船，下午四点准时拆开。"),
        ("开元寺", "红墙底下坐了一下午，香火味很浓。"),
        ("韩文公祠", "爬上坡刚好遇到一场小雨，石阶很滑。"),
    ])],
    3: [
        ("武汉", "city", [
            ("东湖", "骑车绕绿道，樱花没开，柳树已经绿了。"),
            ("昙华林", "老街新店很多，买了两张明信片。"),
            ("黄鹤楼", "人太多，抬头看了一眼楼顶就走了。"),
        ]),
        ("长沙", "city", [
            ("橘子洲头", "湘江边的风很大，头一回吃到黑色的臭豆腐。"),
        ]),
    ],
    4: [("婺源", "hill", [
        ("篁岭", "油菜花只剩尾巴，晒秋的辣椒倒是挂满了。"),
        ("江湾", "村口的樟树据说有一千多年。"),
        ("李坑", "小溪从村子中间穿过，到处是写生的学生。"),
        ("月亮湾", "拍日出的人比鸟多。"),
    ])],
    5: [("青岛", "sea", [
        ("栈桥", "海鸥还在，买了袋面包渣喂。"),
        ("八大关", "红屋顶一层叠一层，走到哪都是坡。"),
        ("小鱼山", "爬上去十分钟，能看到整片海滩。"),
        ("崂山", "海边山路的公交车开得像过山车。"),
    ])],
    6: [("桂林", "hill", [
        ("象鼻山", "水比想象中清，排队拍照的人很多。"),
        ("两江四湖", "夜游船开得很慢，桥洞里的灯一盏盏亮。"),
        ("阳朔西街", "满街都是啤酒鱼，随便挑一家都没踩雷。"),
        ("遇龙河", "竹筏漂流两个小时，撑筏的师傅一路在唱歌。"),
    ])],
    7: [("威海", "sea", [
        ("火炬八街", "下坡直通大海的路，拍照要排队。"),
        ("猫头山", "海边栈道走一半就累了，坐在礁石上吹风。"),
        ("那香海", "沙滩上全是帐篷，风大得伞都撑不住。"),
        ("刘公岛", "船开得很稳，岛上的老建筑保存得不错。"),
    ])],
    8: [
        ("大理", "hill", [
            ("洱海生态廊道", "租了辆电瓶车环海，骑到才村就晒黑了。"),
            ("喜洲古镇", "破酥粑粑要趁热吃，稻田刚插秧。"),
            ("双廊", "海边的咖啡馆坐了一下午，云压得很低。"),
        ]),
        ("丽江古城", "ochre", [
            ("四方街", "石板路走起来很滑，晚上人声鼎沸。"),
            ("玉龙雪山", "索道排了两小时，山顶的雪比想象中少。"),
        ]),
    ],
    9: [("西安", "ochre", [
        ("大雁塔", "喷泉表演人山人海，塔本身很安静。"),
        ("西安城墙", "租自行车骑了一整圈，屁股疼。"),
        ("回民街", "肉夹馍、镜糕、酸梅汤，一路吃过去。"),
        ("陕西历史博物馆", "讲解器快没电了，还剩两个展厅没看完。"),
    ])],
    10: [("苏州", "city", [
        ("平江路", "摇橹船从桥下过去，船娘唱了两句评弹。"),
        ("拙政园", "人太多，走马观花转了一圈。"),
        ("虎丘", "斜塔比想象中斜得多。"),
        ("山塘街", "傍晚灯亮起来，河面全是金色的。"),
    ])],
    11: [("泉州", "ochre", [
        ("开元寺", "东西塔前面站了很久，石雕很细。"),
        ("西街", "面线糊配油条，老板说这是本地吃法。"),
        ("蟳埔村", "簪花围拍了半小时，头有点重。"),
        ("清源山", "老君岩比照片里大很多。"),
    ])],
    12: [("成都", "city", [
        ("大熊猫基地", "早七点进去，滚滚还没睡醒。"),
        ("宽窄巷子", "人多，茶馆里坐一会儿倒是舒服。"),
        ("青城山", "爬到一半下雨，山里全是雾。"),
        ("东郊记忆", "旧厂房改的园区，周末有市集。"),
    ])],
}
_ARRIVALS = (
    "高铁晚点四十分钟，到酒店天已经黑了。",
    "早班机，五点出门，机场几乎没人。",
    "自驾出发，导航说前方拥堵三公里。",
    "火车上睡了一路，醒来已经过了三个站。",
    "临时决定出来玩，酒店是车上才订的。",
)
_HOME_CITY = "广州"
# (地点, 文字, 配色)；地点为空表示这条没有标记位置
_HOME_NOTES = (
    ("永庆坊", "老骑楼底下喝了杯手冲，价格比天河便宜，坐着发呆很舒服。", "city"),
    ("珠江新城", "加完班沿江走了五公里，写字楼还亮着一半。", "city"),
    ("沙面", "周末的沙面全是拍照的人，树影很好看。", "hill"),
    ("太古仓码头", "傍晚的太古仓，江风很大，日落十分钟就结束了。", "sea"),
    ("白云山", "六点上山，山顶已经有二十个人在等日出。", "hill"),
    ("上下九步行街", "陪外地同学来逛，排队四十分钟吃了一碗云吞面，他说值。", "city"),
    ("广州艺术博物院", "新馆的人比画还多，但三楼的特展确实值得。", "ochre"),
    ("猎德大桥", "夜跑过猎德大桥，桥上的风比江边大得多。", "city"),
    ("沙面", "又来沙面，这次挑了工作日，人少一半。", "hill"),
    ("珠江新城", "楼下新开了家面馆，十三块一碗，汤头意外地正。", "city"),
    ("", "台风预警，全天窝在家，把积压的剧刷完了。", "sea"),
    ("", "五月的最后一个工作日，地铁上人少得不像话。", "city"),
    ("", "把阳台的花全换了一遍，希望这次能活过两个月。", "hill"),
    ("", "深夜改完方案，奖励自己一碗牛肉面。", "ochre"),
    ("", "体检报告一切正常，决定今晚吃顿好的。", "city"),
    ("", "这个月一件正事都没记住，倒是看了七部电影。", "snow"),
    ("", "第一次自己做肠粉，成品像饼，味道还行。", "ochre"),
)
# 城市中心的大致坐标，只取到小数点后两位；所有同城的示例记录共用
_COORDINATES = {
    "哈尔滨": (45.75, 126.65), "潮州": (23.66, 116.62), "武汉": (30.59, 114.31),
    "长沙": (28.23, 112.94), "婺源": (29.25, 117.86), "青岛": (36.07, 120.38),
    "桂林": (25.27, 110.30), "威海": (37.51, 122.12), "大理": (25.61, 100.27),
    "丽江古城": (26.87, 100.23), "西安": (34.34, 108.94), "苏州": (31.30, 120.58),
    "泉州": (24.87, 118.68), "成都": (30.57, 104.07), "广州": (23.13, 113.26),
}
# (天顶, 地平线, 远山, 近山, 太阳)
_PALETTES = {
    "snow": ((214, 226, 238), (245, 248, 250), (176, 196, 214), (150, 170, 190), (250, 250, 245)),
    "sea": ((86, 156, 196), (214, 232, 236), (120, 176, 196), (60, 132, 160), (250, 240, 214)),
    "hill": ((196, 216, 204), (236, 238, 222), (140, 172, 140), (96, 136, 100), (248, 236, 200)),
    "city": ((224, 196, 168), (246, 232, 210), (178, 146, 126), (126, 104, 96), (244, 214, 160)),
    "ochre": ((222, 196, 150), (244, 228, 190), (180, 134, 96), (124, 92, 70), (248, 226, 170)),
}
_MINUTES = (5, 12, 18, 27, 33, 41, 48, 55)


class SyntheticDemoError(ValueError):
    """The demo cannot be generated as requested."""


def _palette(style: str, rng: random.Random) -> list[bytes]:
    factor = rng.uniform(0.9, 1.1)
    return [bytes(max(0, min(255, int(channel * factor + rng.randint(-10, 10)))) for channel in color)
            for color in _PALETTES[style]]


def _ridge(width: int, base: int, rng: random.Random, amplitude: float) -> list[int]:
    waves = [(rng.uniform(0.3, 1) * amplitude, rng.uniform(1, 3), rng.uniform(0, 6.28))
             for _ in range(3)]
    return [int(base - sum(size * math.sin(frequency * 6.28 * x / width + phase)
                           for size, frequency, phase in waves)) for x in range(width)]


def _scene_image(seed: int, style: str, width: int = 240, height: int = 160) -> bytes:
    """一张程序生成的渐变小风景（PNG），不是照片。"""
    rng = random.Random(seed)
    sky_top, sky_low, far, near, sun = _palette(style, rng)
    horizon = int(height * rng.uniform(0.46, 0.6))
    far_line = _ridge(width, horizon, rng, height * 0.1)
    near_line = _ridge(width, horizon + 14, rng, height * 0.16)
    sun_x, sun_y = rng.randint(20, width - 20), rng.randint(14, max(15, horizon - 20))
    radius = rng.randint(8, 13)
    sky = [bytes(a + (b - a) * y // max(horizon, 1) for a, b in zip(sky_top, sky_low))
           for y in range(horizon + 1)]
    rows = []
    for y in range(height):
        base = sky[y] if y <= horizon else far
        row = bytearray()
        for x in range(width):
            if y >= near_line[x]:
                color = near
            elif y >= far_line[x]:
                color = far
            elif (x - sun_x) ** 2 + (y - sun_y) ** 2 <= radius * radius:
                color = sun
            else:
                color = base
            row += color
        rows.append(b"\x00" + row)

    def chunk(kind: bytes, payload: bytes) -> bytes:
        body = kind + payload
        return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def _months(start: date, end: date):
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        if month == 12:
            following = date(year + 1, 1, 1)
        else:
            following = date(year, month + 1, 1)
        yield date(year, month, 1), following - timedelta(days=1)
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)


def _location(city: str, poi: str) -> dict | None:
    if not city:
        return None
    latitude, longitude = _COORDINATES[city]
    location = {"country": "中国", "city": city,
                "latitude": f"{latitude:.2f}", "longitude": f"{longitude:.2f}"}
    if poi:
        location["poiName"] = poi
    return location


def plan_records(start: date, end: date, seed: int) -> list[dict]:
    """只做计划、不写文件；相同种子和日期得到相同的记录。"""
    rng = random.Random(seed)
    events = []
    for month_first, month_last in _months(start, end):
        stops = _TRIPS.get(month_first.month)
        segment_start, segment_end = max(month_first, start), min(month_last, end)
        if not stops or (segment_end - segment_start).days + 1 < max(len(stops), 10):
            continue
        length = len(stops) if len(stops) > 1 else rng.randint(2, 3)
        opening = segment_start + timedelta(
            days=rng.randint(0, (segment_end - segment_start).days + 1 - length))
        if rng.random() < 0.5:
            events.append((opening, stops[0][0], "", rng.choice(_ARRIVALS), stops[0][1]))
        for index, (city, style, notes) in enumerate(stops):
            days_here = length if len(stops) == 1 else 1
            for order, (poi, text) in enumerate(notes):
                offset = index + order * days_here // len(notes)
                events.append((opening + timedelta(days=offset), city, poi, text, style))
    busy = {event[0] for event in events}
    cursor = start + timedelta(days=rng.randint(0, 2))
    deck, previous = [], None  # 日常文案一轮洗牌用完再换下一轮，避免隔几天重复
    while cursor <= end:
        if cursor not in busy and rng.random() < 0.8:
            if not deck:
                deck = list(_HOME_NOTES)
                rng.shuffle(deck)
                if deck[-1] == previous and len(deck) > 1:
                    deck[-1], deck[0] = deck[0], deck[-1]
            previous = poi, text, style = deck.pop()
            events.append((cursor, _HOME_CITY if poi else "", poi, text, style))
        cursor += timedelta(days=rng.randint(1, 4))
    events = [event + (rng.randint(8, 22), rng.choice(_MINUTES)) for event in events]
    events.sort(key=lambda event: (event[0], event[5], event[6]))
    records = []
    for index, (day, city, poi, text, style, hour, minute) in enumerate(events, start=1):
        record_id = f"syn-{seed}-{index:05d}"
        images = []
        for count in range(_image_count(rng)):
            stored = rng.random() >= 0.15
            images.append({
                "id": f"{record_id}-{count + 1}",
                "url": f"https://example.invalid/synthetic/{record_id}-{count + 1}.png",
                "thumbnail_url": None,
                "local_path": None,
                "synthetic_seed": (rng.randrange(1 << 30), style) if stored else None,
            })
        records.append({
            "id": record_id,
            "time": f"{day.isoformat()}T{hour:02d}:{minute:02d}:00+08:00",
            "text": text,
            "images": images,
            "media": [],
            "location": _location(city, poi),
            "link": None,
            "capture_source": SOURCE,
            "ownership_verified": False,
            "ownership_verification": VERIFICATION,
        })
    return records


def _image_count(rng: random.Random) -> int:
    roll = rng.random()
    return 0 if roll < 0.4 else 1 if roll < 0.8 else 2 if roll < 0.95 else 3


def write_demo(output_dir, start: date, end: date, seed: int) -> dict:
    """写出 moments.json 和程序生成的图片；图片用绝对路径，便于导入归档时拷入。"""
    target = Path(output_dir).expanduser()
    if target.exists() and any(target.iterdir()):
        raise SyntheticDemoError("输出目录非空，未覆盖；请换一个空目录")
    records = plan_records(start, end, seed)
    images_dir = target / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    generated = 0
    for record in records:
        for image in record["images"]:
            scene = image.pop("synthetic_seed")
            if scene is None:
                continue
            path = images_dir / f"{image['id']}.png"
            path.write_bytes(_scene_image(*scene))
            image["local_path"] = str(path.resolve())
            generated += 1
    payload = {"source": SOURCE, "scope": "synthetic", "ownership": "synthetic",
               "synthetic": True, "count": len(records), "note": NOTE, "moments": records}
    (target / "moments.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8", newline="\n")
    return {"output_dir": str(target), "records": len(records), "images": generated,
            "start": start.isoformat(), "end": end.isoformat()}
