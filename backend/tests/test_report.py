from __future__ import annotations

from semiscope.reports import generate_research_brief


def test_html_report_is_standalone_and_traceable(session):
    html = generate_research_brief(session)
    assert "<!doctype html>" in html.lower()
    assert "长鑫存储" in html
    assert "福建晋华" in html
    assert "德邦科技" in html
    assert "来源目录" in html
    assert "2019-09-21" in html
    assert "不输出买卖建议" in html or "不是买卖建议" in html
