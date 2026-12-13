"""Generate monthly, yearly, journey and travel reports from a local archive."""

from pathlib import Path

import click

from ..core.reports import (
    ReportError,
    build_journey_report,
    build_monthly_report,
    build_yearly_report,
    render_report,
)
from ..core.travel_report import build_travel_report, read_narrative, render_travel_report


@click.command("report")
@click.option("--archive-dir", required=True, type=click.Path(file_okay=False, path_type=str), help="规范化归档目录")
@click.option("--kind", type=click.Choice(["monthly", "yearly", "journey", "travel"]), required=True,
              help="报告类型")
@click.option("--period", default=None, help="monthly 使用 YYYY-MM；yearly 使用 YYYY")
@click.option("--start", default=None,
              help="travel：开始日期 YYYY-MM-DD；不填则取归档中最早的本人记录")
@click.option("--end", default=None,
              help="travel：结束日期 YYYY-MM-DD（含当天）；不填则取归档中最晚的本人记录")
@click.option("--title", default=None, help="travel：档案标题")
@click.option("--narrative-file", default=None,
              type=click.Path(dir_okay=False, exists=True, path_type=str),
              help="travel：手记文本文件（UTF-8），原文放入档案并标注为作者手记")
@click.option("--photo-budget", default=8, show_default=True, type=click.IntRange(min=0, max=50),
              help="travel：嵌入照片的总预算（MB）；0 表示不嵌入照片")
@click.option("--format", "fmt", type=click.Choice(["markdown", "html"]), default=None,
              help="输出格式；travel 默认 html，其余默认 markdown")
@click.option("--output", "output_path", default=None, type=click.Path(dir_okay=False, path_type=str),
              help="输出文件；默认写入归档目录 reports/")
def report(archive_dir, kind, period, start, end, title, narrative_file, photo_budget, fmt, output_path):
    """从本地朋友圈归档生成月报、年报、回忆旅程或旅行档案。"""
    try:
        if kind == "travel":
            if period:
                raise ReportError("travel 不使用 --period，请用 --start 和 --end 指定时间段")
            narrative = read_narrative(narrative_file) if narrative_file else []
            result = build_travel_report(archive_dir, start, end, title=title, narrative=narrative)
            fmt = fmt or "html"
            default_name = f"travel-{result['start']}_{result['end']}.{ 'html' if fmt == 'html' else 'md' }"
            output = output_path or str(Path(archive_dir) / "reports" / default_name)
            target = render_travel_report(result, archive_dir, output, fmt, photo_budget_mb=photo_budget)
        else:
            if start or end or title or narrative_file:
                raise ReportError("--start、--end、--title 和 --narrative-file 只用于 travel")
            fmt = fmt or "markdown"
            if kind == "monthly":
                if not period:
                    raise ReportError("monthly 必须提供 --period YYYY-MM")
                result = build_monthly_report(archive_dir, period)
                default_name = f"{period}-monthly.{ 'html' if fmt == 'html' else 'md' }"
            elif kind == "yearly":
                if not period:
                    raise ReportError("yearly 必须提供 --period YYYY")
                result = build_yearly_report(archive_dir, period)
                default_name = f"{period}-yearly.{ 'html' if fmt == 'html' else 'md' }"
            else:
                result = build_journey_report(archive_dir)
                default_name = f"journey.{ 'html' if fmt == 'html' else 'md' }"
            output = output_path or str(Path(archive_dir) / "reports" / default_name)
            target = render_report(result, archive_dir, output, fmt)
    except (ReportError, OSError, UnicodeError, KeyError) as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(f"报告已生成: {target}")
