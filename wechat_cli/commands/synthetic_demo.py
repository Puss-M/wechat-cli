"""synthetic-demo command: build a Moments archive and travel page from invented data."""

import sqlite3
from datetime import date
from pathlib import Path

import click

from ..core.archive import ArchiveError, import_moments_json
from ..core.reports import ReportError
from ..core.synthetic import DEFAULT_SEED, SyntheticDemoError, write_demo
from ..core.travel_report import MAX_RANGE_DAYS, _parse_day, build_travel_report, render_travel_report
def _import_archive(source, archive, batch_id, assets_root):
    """导入归档；`assets_root` 是可选的资源路径白名单，旧版本没有这个参数。"""
    try:
        return import_moments_json(source, archive, batch_id=batch_id, assets_root=assets_root)
    except TypeError:
        return import_moments_json(source, archive, batch_id=batch_id)


@click.command("synthetic-demo")
@click.option("--output-dir", required=True, type=click.Path(file_okay=False, path_type=str),
              help="示例目录；必须不存在或为空")
@click.option("--start", default=None, help="开始日期 YYYY-MM-DD；默认今年 1 月 1 日")
@click.option("--end", default=None, help="结束日期 YYYY-MM-DD（含当天）；默认今天")
@click.option("--seed", default=DEFAULT_SEED, show_default=True, type=int,
              help="随机种子；相同的种子和日期生成相同的示例")
def synthetic_demo(output_dir, start, end, seed):
    """生成一份合成数据的朋友圈归档和旅行档案示例，不含任何真实用户数据。"""
    today = date.today()
    try:
        first = _parse_day(start) if start else today.replace(month=1, day=1)
        last = _parse_day(end) if end else today
        if last < first:
            raise ReportError("开始日期不能晚于结束日期")
        if (last - first).days > MAX_RANGE_DAYS:
            raise ReportError(f"时间范围不能超过 {MAX_RANGE_DAYS} 天")
        target = Path(output_dir).expanduser().resolve()
        summary = write_demo(target, first, last, seed)
        archive = target / "archive"
        _import_archive(target / "moments.json", archive, "synthetic-demo", target)
        report = build_travel_report(archive, first.isoformat(), last.isoformat())
        page = render_travel_report(report, archive, target / "旅行档案-示例.html", "html")
    except (ReportError, SyntheticDemoError, ArchiveError, OSError, sqlite3.Error, UnicodeError) as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(f"合成示例已生成：{summary['records']} 条虚构朋友圈，{summary['images']} 张程序生成的图片")
    click.echo(f"示例档案: {page}")
    click.echo("示例目录里没有任何真实数据。生成你自己的：wechat-cli travel --start YYYY-MM-DD --end YYYY-MM-DD")
