import json
import struct
import zlib
from datetime import date
from pathlib import Path

import pytest
from click.testing import CliRunner

from wechat_cli.commands.synthetic_demo import synthetic_demo
from wechat_cli.core.synthetic import (
    SOURCE,
    VERIFICATION,
    SyntheticDemoError,
    _scene_image,
    plan_records,
    write_demo,
)


def _day(record):
    return record["time"][:10]


def _city(record):
    return (record["location"] or {}).get("city")


def test_plan_is_deterministic_and_stays_inside_the_range():
    start, end = date(2026, 6, 1), date(2026, 9, 30)
    records = plan_records(start, end, 5)
    assert records == plan_records(start, end, 5)
    assert records != plan_records(start, end, 6)
    days = sorted(_day(record) for record in records)
    assert start.isoformat() <= days[0] and days[-1] <= end.isoformat()
    assert len(records) > 30
    away = {(_day(record)[5:7], _city(record)) for record in records if _city(record) not in (None, "广州")}
    assert {month for month, _ in away} == {"06", "07", "08", "09"}
    assert {city for _, city in away} == {"桂林", "威海", "大理", "丽江古城", "西安"}
    assert any(record["location"] is None for record in records)
    ids = [record["id"] for record in records]
    assert ids == sorted(ids) and len(set(ids)) == len(ids)
    assert all(record["capture_source"] == SOURCE for record in records)


def test_short_ranges_have_no_trip():
    records = plan_records(date(2026, 6, 1), date(2026, 6, 5), 1)
    assert records and all(_city(record) in (None, "广州") for record in records)


def test_scene_is_a_valid_png():
    data = _scene_image(3, "sea")
    assert data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(b"IEND\xaeB`\x82")
    width, height, depth, colour, *_ = struct.unpack(">IIBBBBB", data[16:29])
    assert (width, height, depth, colour) == (240, 160, 8, 2)
    position, raw = 8, b""
    while position < len(data):
        length = struct.unpack(">I", data[position:position + 4])[0]
        kind, payload = data[position + 4:position + 8], data[position + 8:position + 8 + length]
        crc = struct.unpack(">I", data[position + 8 + length:position + 12 + length])[0]
        assert zlib.crc32(kind + payload) == crc
        if kind == b"IDAT":
            raw = zlib.decompress(payload)
        position += 12 + length
    assert len(raw) == 160 * (1 + 240 * 3)


def test_write_demo_marks_every_record_and_refuses_a_used_directory(tmp_path):
    target = tmp_path / "demo"
    summary = write_demo(target, date(2026, 6, 1), date(2026, 8, 31), 3)
    payload = json.loads((target / "moments.json").read_text(encoding="utf-8"))
    assert payload["synthetic"] is True
    assert payload["count"] == summary["records"] == len(payload["moments"])
    stored = 0
    for record in payload["moments"]:
        assert record["capture_source"] == SOURCE
        assert record["ownership_verified"] is False
        assert record["ownership_verification"] == VERIFICATION
        for image in record["images"]:
            assert image["url"].startswith("https://example.invalid/")
            if image["local_path"] is None:
                continue
            assert Path(image["local_path"]).read_bytes().startswith(b"\x89PNG")
            stored += 1
    assert stored == summary["images"] > 0
    assert summary["images"] < sum(len(record["images"]) for record in payload["moments"])
    with pytest.raises(SyntheticDemoError):
        write_demo(target, date(2026, 6, 1), date(2026, 8, 31), 3)


def test_synthetic_demo_cli_builds_archive_and_travel_page(tmp_path):
    target = tmp_path / "demo"
    args = ["--output-dir", str(target), "--start", "2026-06-01", "--end", "2026-09-30", "--seed", "5"]
    result = CliRunner().invoke(synthetic_demo, args)
    assert result.exit_code == 0, result.output
    assert "示例档案" in result.output and "没有任何真实数据" in result.output
    assert (target / "archive" / "moments.sqlite").is_file()
    page = (target / "旅行档案-示例.html").read_text(encoding="utf-8")
    assert "合成示例数据" in page
    assert "2026 年 6 至 9 月的旅行档案" in page
    assert "src=\"data:image/png;base64," in page and "src=\"http" not in page
    assert "第 4 段" in page and "大理" in page and "丽江古城" in page
    again = CliRunner().invoke(synthetic_demo, args)
    assert again.exit_code != 0 and "非空" in again.output
    reversed_range = CliRunner().invoke(synthetic_demo, [
        "--output-dir", str(tmp_path / "other"), "--start", "2026-09-30", "--end", "2026-06-01"])
    assert reversed_range.exit_code != 0 and "开始日期不能晚于结束日期" in reversed_range.output
