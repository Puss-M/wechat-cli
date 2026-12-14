import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import click
import pytest
from click.testing import CliRunner

import wechat_cli.commands.travel as travel_module
from wechat_cli.commands.report import report
from wechat_cli.commands.travel import travel
from wechat_cli.core.archive import import_moments_json
from wechat_cli.core.reports import ReportError, _epoch_datetime
from wechat_cli.core.synthetic import _scene_image, write_demo
from wechat_cli.core.travel_report import (
    PHOTO_SIZE_LIMIT,
    _Photos,
    build_travel_report,
    parse_range,
    read_narrative,
    render_travel_report,
)


def _own(moment_id, time, text, city=None, poi=None, images=(), **extra):
    location = {"country": "中国", "city": city} if city else None
    if location and poi:
        location["poiName"] = poi
    record = {"id": moment_id, "time": time, "text": text, "images": list(images), "media": [],
              "location": location, "link": None, "capture_source": "local_sns_cache",
              "ownership_verified": True, "ownership_verification": "xml_author"}
    record.update(extra)
    return record


def _image(name, path):
    return {"id": name, "url": f"https://example.invalid/{name}", "thumbnail_url": None,
            "local_path": str(path) if path else None}


def _archive(source_dir, records, batch):
    source = source_dir / f"{batch}.json"
    source.write_text(json.dumps({"moments": records}, ensure_ascii=False), encoding="utf-8")
    archive = source_dir / batch
    import_moments_json(source, archive, batch_id=batch)
    return archive


def _fixture(tmp_path):
    photo = tmp_path / "img" / "a.png"
    photo.parent.mkdir(parents=True)
    photo.write_bytes(_scene_image(7, "sea"))
    return [
        _own("h1", "2026-05-20T10:00:00+08:00", "五月在家", "成都"),
        _own("t1", "2026-06-12T09:30:00+08:00", "到桂林", "桂林", "象鼻山", [_image("p1", photo)]),
        _own("t2", "2026-06-13T20:10:00+08:00", "夜游", "桂林", "两江四湖", [_image("p2", None)]),
        _own("n1", "2026-06-13T22:00:00+08:00", "路上写的 <b>不是加粗</b> & 测试"),
        _own("h2", "2026-06-20T10:00:00+08:00", "回来了", "成都"),
        _own("t3", "2026-07-02T08:00:00+08:00", "环洱海", "大理", "洱海生态廊道"),
        _own("t4", "2026-07-04T19:00:00+08:00", "古城", "丽江古城", "四方街"),
        _own("u1", "2026-07-11T10:00:00+08:00", "归属不明", "成都",
             ownership_verified=False, ownership_verification="legacy_unknown"),
        _own("d1", "7月12日", "没有年份", "成都"),
        _own("h3", "2026-07-10T10:00:00+08:00", "写法不同", "成都市"),
        _own("h4", "2026-10-01T10:00:00+08:00", "国庆在家", "成都"),
        _own("h5", "2026-08-01T10:00:00+08:00", "八月在家", "成都"),
        _own("g1", "2026-08-20T10:00:00+08:00", "去西安", "西安", "回民街"),
        _own("g2", "2026-09-05T10:00:00+08:00", "又去西安", "西安", "西安城墙"),
    ]


def test_travel_report_keeps_own_posts_in_range_and_infers_trips(tmp_path):
    archive = _archive(tmp_path, _fixture(tmp_path), "main")
    report = build_travel_report(archive, "2026-06-01", "2026-09-30")
    assert [item["moment_id"] for item in report["records"]] == [
        "t1", "t2", "n1", "h2", "t3", "t4", "h3", "h5", "g1", "g2"]
    assert report["title"] == "2026 年 6 至 9 月的旅行档案"
    assert report["home"] == {"city": "成都", "posts": 3}
    assert [(trip["start"], trip["end"], [stop["city"] for stop in trip["stops"]], trip["posts"])
            for trip in report["trips"]] == [
        ("2026-06-12", "2026-06-13", ["桂林"], 2),
        ("2026-07-02", "2026-07-04", ["大理", "丽江古城"], 2),
        ("2026-08-20", "2026-08-20", ["西安"], 1),
        ("2026-09-05", "2026-09-05", ["西安"], 1),
    ]
    assert report["trips"][0]["stops"][0]["pois"] == ["象鼻山", "两江四湖"]
    assert [(entry["city"], entry["posts"]) for entry in report["places"]] == [
        ("成都", 3), ("桂林", 2), ("西安", 2), ("大理", 1), ("丽江古城", 1)]
    assert report["metrics"]["posts"] == 10
    assert report["metrics"]["located"] == 9
    assert report["metrics"]["cities"] == 5
    assert report["coverage"] == {"archive_total": 14,
                                  "skipped": {"unverified": 1, "undated": 1, "outside": 2}}
    assert report["synthetic"] is False


def test_travel_report_defaults_to_full_span_of_own_records(tmp_path):
    archive = _archive(tmp_path, _fixture(tmp_path), "main")
    report = build_travel_report(archive)
    assert (report["start"], report["end"]) == ("2026-05-20", "2026-10-01")
    assert len(report["records"]) == 12
    with pytest.raises(ReportError):
        build_travel_report(archive, "2030-01-01", "2030-12-31")
    with pytest.raises(ReportError):
        build_travel_report(archive, "2026-09-30", "2026-06-01")
    with pytest.raises(ReportError):
        parse_range("2020-01-01", "2026-01-01")
    with pytest.raises(ReportError):
        parse_range("2026-13-01", "2026-13-02")


def test_travel_record_dated_by_epoch_uses_named_offset(tmp_path):
    epoch = int(datetime(2026, 6, 1, 0, 30, tzinfo=timezone(timedelta(hours=8))).timestamp())
    archive = _archive(tmp_path, [
        _own("e1", "", "只有时间戳", "成都", created_at_epoch=epoch, timezone="UTC+08:00")], "epoch")
    record = {"created_at_epoch": epoch, "timezone": "UTC+08:00"}
    assert _epoch_datetime(record).utcoffset() == timedelta(hours=8)
    assert _epoch_datetime({"created_at_epoch": epoch, "timezone": "+0530"}).utcoffset() == timedelta(hours=5, minutes=30)
    assert _epoch_datetime({"created_at_epoch": epoch, "timezone": "Asia/Shanghai"}).utcoffset() == timedelta(hours=8)
    report = build_travel_report(archive, "2026-06-01", "2026-06-30")
    assert [item["moment_id"] for item in report["records"]] == ["e1"]


def test_travel_html_is_self_contained_and_escaped(tmp_path):
    archive = _archive(tmp_path, _fixture(tmp_path), "main")
    report = build_travel_report(archive, "2026-06-01", "2026-09-30", title="夏天出门记",
                                 narrative=["第一段手记。", "第二段\n换行。"])
    target = render_travel_report(report, archive, archive / "reports" / "travel.html", "html")
    page = target.read_text(encoding="utf-8")
    assert '<h1><span class="period">2026 年 6 至 9 月</span>夏天出门记</h1>' in page
    assert '<figcaption>桂林 · 象鼻山 · 2026-06-12</figcaption>' in page  # 封面取旅途中的照片
    assert "作者手记" in page and "第一段手记。" in page and "第二段\n换行。" in page
    assert page.count("src=\"data:image/png;base64,") == 2  # 时间线一次，封面重复一次
    assert "src=\"http" not in page and "<script" not in page and "<link" not in page
    assert "合成示例数据" not in page
    assert "&lt;b&gt;不是加粗&lt;/b&gt; &amp; 测试" in page
    assert "<b>不是加粗</b>" not in page
    assert "没有本地文件 1 张" in page
    assert "<em>常驻</em>" in page
    assert "嵌入 1 张，未嵌入 1 张" in page
    markdown = render_travel_report(report, archive, archive / "reports" / "travel.md", "markdown")
    text = markdown.read_text(encoding="utf-8")
    assert "## 行程" in text and "第 1 段" in text and "[照片](../assets/" in text


def test_travel_photo_budget_and_untrusted_paths(tmp_path):
    archive = _archive(tmp_path, _fixture(tmp_path), "main")
    secret = tmp_path / "secret.png"
    secret.write_bytes(_scene_image(9, "hill"))
    report = build_travel_report(archive, "2026-06-01", "2026-09-30")
    outside = next(item for item in report["records"] if item["moment_id"] == "t3")
    outside["images"] = [_image("p3", secret)]
    outside["archive_assets"] = [{"relative_path": "../secret.png", "kind": "local_path", "status": "available"}]
    page = render_travel_report(report, archive, archive / "reports" / "travel.html", "html").read_text(encoding="utf-8")
    assert "没有本地文件 1 张" in page  # t2 的缺文件、t3 的越界路径各算一次
    assert "嵌入 1 张，未嵌入 2 张" in page
    assert page.count("src=\"data:image/png;base64,") == 2
    small = render_travel_report(report, archive, archive / "reports" / "small.html", "html",
                                 photo_budget_mb=1).read_text(encoding="utf-8")
    assert small.count("src=\"data:image/png;base64,") == 2
    none = render_travel_report(report, archive, archive / "reports" / "none.html", "html",
                                photo_budget_mb=0).read_text(encoding="utf-8")
    assert "src=\"data:image/png;base64," not in none
    assert "未启用照片嵌入 1 张" in none


def test_photos_skip_wrong_or_oversized_files(tmp_path):
    size = len(_scene_image(1, "sea"))
    budget = size + 10
    photos = _Photos(tmp_path, budget)
    assert photos.get(None) == (None, "missing")
    assert photos.get("missing.png") == (None, "missing")
    (tmp_path / "big.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * PHOTO_SIZE_LIMIT)
    (tmp_path / "fake.png").write_bytes(b"not a png")
    (tmp_path / "photo.bmp").write_bytes(b"BM\x00\x00")
    (tmp_path / "good.png").write_bytes(_scene_image(1, "sea"))
    (tmp_path / "also-good.png").write_bytes(_scene_image(2, "city"))
    assert photos.get("big.png") == (None, "too_large")
    assert photos.get("fake.png") == (None, "unsupported")
    assert photos.get("photo.bmp") == (None, "unsupported")
    assert photos.get("good.png")[0].startswith("data:image/png;base64,")
    assert photos.get("also-good.png")[1] == "budget"
    assert photos.embedded == 1


def test_single_city_archive_has_no_trips(tmp_path):
    archive = _archive(tmp_path, [
        _own("a", "2026-06-05T10:00:00+08:00", "珠江边", "广州", "猎德大桥"),
        _own("b", "2026-06-06T10:00:00+08:00", "没有地点"),
        _own("c", "2026-06-07T10:00:00+08:00", "界面采集", "广州", "沙面",
             capture_source="wechat_ui", ownership_verified=True, ownership_verification="user_confirmed_ui"),
    ], "single")
    report = build_travel_report(archive, "2026-06-01", "2026-06-30")
    assert report["trips"] == [] and report["home"] == {"city": "广州", "posts": 2}
    assert report["metrics"]["ui_captured"] == 1 and report["metrics"]["located"] == 2
    page = render_travel_report(report, archive, archive / "reports" / "travel.html", "html").read_text(encoding="utf-8")
    assert "没有推断出离开常驻城市的行程" in page
    assert "来自界面采集" in page
    assert "src=\"data:image" not in page and 'class="hero"' in page
    assert '<h1><span class="period">2026 年 6 月</span>旅行档案</h1>' in page


def test_narrative_is_split_without_rewriting(tmp_path):
    source = tmp_path / "notes.txt"
    source.write_text("\ufeff第一段。\n\n\n  第二段\n还有一行。  \n", encoding="utf-8")
    assert read_narrative(source) == ["第一段。", "第二段\n还有一行。"]
    with pytest.raises(ReportError):
        read_narrative(tmp_path / "missing.txt")
    (tmp_path / "big.txt").write_text("字" * 20001, encoding="utf-8")
    with pytest.raises(ReportError):
        read_narrative(tmp_path / "big.txt")


def test_synthetic_archive_is_labelled_and_never_mixes_with_real_records(tmp_path):
    demo = tmp_path / "demo"
    write_demo(demo, date(2026, 6, 1), date(2026, 6, 30), 11)
    archive = _archive(tmp_path, json.loads((demo / "moments.json").read_text(encoding="utf-8"))["moments"], "pure")
    report = build_travel_report(archive, "2026-06-01", "2026-06-30")
    assert report["synthetic"] is True and report["trips"]
    assert all(stop["city"] == "桂林" for trip in report["trips"] for stop in trip["stops"])
    page = render_travel_report(report, archive, archive / "reports" / "travel.html", "html").read_text(encoding="utf-8")
    assert "合成示例数据" in page and "alt=\"合成示例图片\"" in page
    assert "src=\"http" not in page

    # 一旦归档里出现真实记录，合成记录就不再被当作本人朋友圈
    real_source = tmp_path / "real.json"
    real_source.write_text(json.dumps({"moments": [
        _own("real", "2026-06-15T10:00:00+08:00", "真实记录", "成都")]}, ensure_ascii=False), encoding="utf-8")
    import_moments_json(real_source, archive, batch_id="real-batch")
    mixed = build_travel_report(archive, "2026-06-01", "2026-06-30")
    assert mixed["synthetic"] is False
    assert [item["moment_id"] for item in mixed["records"]] == ["real"]
    assert mixed["coverage"]["skipped"]["unverified"] == report["coverage"]["archive_total"]


def test_report_cli_builds_travel_and_rejects_mixed_options(tmp_path):
    archive = _archive(tmp_path, _fixture(tmp_path), "main")
    runner = CliRunner()
    result = runner.invoke(report, ["--archive-dir", str(archive), "--kind", "travel",
                                    "--start", "2026-06-01", "--end", "2026-09-30"])
    assert result.exit_code == 0, result.output
    assert (archive / "reports" / "travel-2026-06-01_2026-09-30.html").is_file()
    result = runner.invoke(report, ["--archive-dir", str(archive), "--kind", "travel", "--format", "markdown"])
    assert result.exit_code == 0, result.output
    assert (archive / "reports" / "travel-2026-05-20_2026-10-01.md").is_file()
    result = runner.invoke(report, ["--archive-dir", str(archive), "--kind", "travel", "--period", "2026-06"])
    assert result.exit_code != 0 and "travel 不使用 --period" in result.output
    result = runner.invoke(report, ["--archive-dir", str(archive), "--kind", "monthly", "--period", "2026-06",
                                    "--start", "2026-06-01"])
    assert result.exit_code != 0 and "只用于 travel" in result.output
    result = runner.invoke(report, ["--archive-dir", str(archive), "--kind", "monthly", "--period", "2026-06"])
    assert result.exit_code == 0, result.output
    assert (archive / "reports" / "2026-06-monthly.md").is_file()


def _fake_moments(calls):
    @click.command()
    @click.option("--output", "output_path")
    @click.option("--decode-images/--no-decode-images", "decode_images")
    @click.option("--image-output", "image_output")
    def fake(output_path, decode_images, image_output):
        calls.append((output_path, decode_images, image_output))
        Path(output_path).write_text(json.dumps({"moments": [
            _own("m1", "2026-06-05T10:00:00+08:00", "出门", "广州", "沙面")]}, ensure_ascii=False),
            encoding="utf-8")
    return fake


def test_travel_command_chains_export_archive_and_report(tmp_path, monkeypatch):
    calls, opened = [], []
    monkeypatch.setattr(travel_module, "moments", _fake_moments(calls))
    monkeypatch.setattr("webbrowser.open", opened.append)
    work = tmp_path / "work"
    args = ["--start", "2026-06-01", "--end", "2026-06-30", "--work-dir", str(work), "--open"]
    result = CliRunner().invoke(travel, args)
    assert result.exit_code == 0, result.output
    assert calls[0][1:] == (True, str(work / "images"))
    assert Path(calls[0][0]).parent == work
    assert (work / "archive" / "moments.sqlite").is_file()
    page = work / "旅行档案-2026-06-01_2026-06-30.html"
    assert "出门" in page.read_text(encoding="utf-8")
    assert opened == [page.as_uri()]
    assert CliRunner().invoke(travel, args + ["--no-photos"]).exit_code == 0
    assert calls[1][1] is False
    bad = CliRunner().invoke(travel, ["--start", "2026-06-30", "--end", "2026-06-01", "--work-dir", str(work)])
    assert bad.exit_code != 0 and "开始日期不能晚于结束日期" in bad.output
