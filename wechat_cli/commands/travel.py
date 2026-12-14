"""travel command: export own Moments and build a travel archive in one go."""

import sqlite3
from datetime import datetime
from pathlib import Path

import click

from .moments import moments
from ..core.archive import ArchiveError, import_moments_json
from ..core.reports import ReportError
from ..core.travel_report import (
    DEFAULT_PHOTO_BUDGET_MB,
    build_travel_report,
    parse_range,
    read_narrative,
    render_travel_report,
)
def _import_archive(source, archive, batch_id, assets_root):
    """导入归档；`assets_root` 是可选的资源路径白名单，旧版本没有这个参数。"""
    try:
        return import_moments_json(source, archive, batch_id=batch_id, assets_root=assets_root)
    except TypeError:
        return import_moments_json(source, archive, batch_id=batch_id)


@click.command("travel")
@click.option("--start", required=True, help="开始日期 YYYY-MM-DD")
@click.option("--end", required=True, help="结束日期 YYYY-MM-DD（含当天）")
@click.option("--work-dir", default=None, type=click.Path(file_okay=False, path_type=str),
              help="导出文件、归档和档案的存放目录；默认 ~/.wechat-cli/travel/<start>_<end>")
@click.option("--title", default=None, help="档案标题")
@click.option("--narrative-file", default=None,
              type=click.Path(dir_okay=False, exists=True, path_type=str),
              help="手记文本文件（UTF-8），原文放入档案并标注为作者手记")
@click.option("--photo-budget", default=DEFAULT_PHOTO_BUDGET_MB, show_default=True,
              type=click.IntRange(min=0, max=50),
              help="嵌入照片的总预算（MB）；0 表示档案里不放照片")
@click.option("--no-photos", is_flag=True, help="不解码本机缓存里的朋友圈图片")
@click.option("--open", "open_report", is_flag=True, help="生成后用默认浏览器打开")
@click.pass_context
def travel(ctx, start, end, work_dir, title, narrative_file, photo_budget, no_photos, open_report):
    """一条命令：导出本机缓存里自己的朋友圈，生成一份旅行档案。"""
    try:
        first, last = parse_range(start, end)
        narrative = read_narrative(narrative_file) if narrative_file else []
        # 批次名和导出文件名都带上微秒，连续运行两次也不会撞名
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        work = (Path(work_dir).expanduser().resolve() if work_dir
                else Path.home() / ".wechat-cli" / "travel" / f"{first}_{last}")
        work.mkdir(parents=True, exist_ok=True)
        export_path = work / f"moments-{stamp}.json"
        ctx.invoke(moments, output_path=str(export_path), decode_images=not no_photos,
                   image_output=str(work / "images"))
        archive = work / "archive"
        _import_archive(export_path, archive, f"travel-{stamp}", work)
        report = build_travel_report(archive, start, end, title=title, narrative=narrative)
        target = render_travel_report(report, archive, work / f"旅行档案-{first}_{last}.html", "html",
                                      photo_budget_mb=photo_budget)
    except (ReportError, ArchiveError, OSError, sqlite3.Error, UnicodeError) as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(f"旅行档案已生成: {target}")
    click.echo("档案包含你的朋友圈内容和照片，只保存在本机；分享前请先看一遍。")
    if open_report:
        import webbrowser
        webbrowser.open(target.as_uri())
