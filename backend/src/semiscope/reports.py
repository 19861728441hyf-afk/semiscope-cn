from __future__ import annotations

from datetime import datetime
from html import escape

from sqlalchemy import select
from sqlalchemy.orm import Session

from .domain import Entity, Event, Evidence, Review
from .repository import entity_dict, evidence_dict


def _badge(text: str, tone: str = "") -> str:
    return f'<span class="badge {escape(tone)}">{escape(text)}</span>'


def generate_research_brief(session: Session) -> str:
    entities = list(session.scalars(select(Entity).order_by(Entity.id)))
    open_reviews = list(
        session.scalars(
            select(Review)
            .where(Review.decision == "pending")
            .order_by(Review.severity)
        )
    )
    entity_sections: list[str] = []
    source_rows: list[str] = []

    for entity in entities:
        opportunity = entity_dict(session, entity.id)
        if not opportunity:
            continue
        events = list(
            session.scalars(
                select(Event)
                .where(Event.entity_id == entity.id)
                .order_by(Event.event_date)
            )
        )
        dimensions = "".join(
            f"""
            <div class="dimension">
              <div><strong>{escape(item["name"])}</strong>
              {_badge(item["state"], item["state"])}</div>
              <p>{escape(item["note"])}</p>
            </div>
            """
            for item in opportunity["dimensions"]
        )
        timeline = []
        for event in events:
            evidence = evidence_dict(session, event.evidence_id)
            label = _badge("结果标签", "label") if event.retrospective_label else ""
            timeline.append(
                f"""
                <div class="event">
                  <div class="date">{escape(event.disclosed_at)}</div>
                  <div class="event-body">
                    <h4>{escape(event.title)} {_badge(event.evidence_grade, "grade")} {label}</h4>
                    <p>{escape(event.detail)}</p>
                    <div class="event-meta">{escape(event.track)} · {escape(event.stage)} ·
                    证据状态 {escape(event.evidence_state)}</div>
                  </div>
                </div>
                """
            )
            if evidence:
                source_rows.append(
                    f"""
                    <tr>
                      <td>{escape(entity.name)}</td>
                      <td>{escape(evidence["source_grade"])}</td>
                      <td><a href="{escape(evidence["source_url"])}">{escape(evidence["title"])}</a></td>
                      <td>{escape(evidence["disclosed_at"])}</td>
                      <td>{escape(evidence["location"])}</td>
                    </tr>
                    """
                )
        entity_sections.append(
            f"""
            <section class="entity-section">
              <div class="section-head">
                <div>
                  <div class="kicker">{escape(opportunity["role"]).upper()}</div>
                  <h2>{escape(entity.name)}</h2>
                  <p>{escape(entity.description)}</p>
                </div>
                <div class="queue">{escape(opportunity["queue"])}</div>
              </div>
              <div class="dimension-grid">{dimensions}</div>
              <div class="next"><strong>下一验证动作</strong>{escape(entity.next_action)}</div>
              <h3>事件与证据</h3>
              <div class="timeline">{"".join(timeline)}</div>
            </section>
            """
        )

    review_cards = "".join(
        f"""
        <div class="review">
          <div>{_badge(review.severity, "critical")} {_badge(review.entity_name)}</div>
          <h4>{escape(review.claim_text)}</h4>
          <p>{escape(review.explanation)}</p>
        </div>
        """
        for review in open_reviews
    )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>SemiScope CN · 首轮研究证据档案</title>
  <style>
    :root{{--ink:#172227;--muted:#69767c;--line:#dce3e4;--navy:#173b4e;
      --teal:#16857a;--paper:#f3f5f4;--lime:#b9e769;}}
    *{{box-sizing:border-box}} body{{margin:0;background:var(--paper);color:var(--ink);
      font-family:"Segoe UI","Microsoft YaHei UI",sans-serif;line-height:1.65}}
    .cover{{min-height:420px;padding:54px max(6vw,42px);color:#eef7f5;
      background:linear-gradient(135deg,#173b4e,#0e2b38);display:grid;
      grid-template-columns:1.3fr .7fr;align-items:end;gap:40px}}
    .cover h1{{font-size:46px;line-height:1.12;margin:12px 0;letter-spacing:-.04em}}
    .cover p{{max-width:720px;color:rgba(238,247,245,.68)}}
    .kicker{{color:var(--teal);font-size:11px;font-weight:800;letter-spacing:.16em}}
    .cover .kicker{{color:var(--lime)}} .cover-card{{padding:24px;border:1px solid
      rgba(255,255,255,.12);border-radius:16px;background:rgba(255,255,255,.05)}}
    .cover-card strong{{display:block;color:var(--lime);font-size:28px}}
    main{{max-width:1120px;margin:0 auto;padding:42px 28px 80px}}
    .notice{{padding:18px 20px;border-left:4px solid var(--teal);background:#fff;
      border-radius:0 12px 12px 0;color:var(--muted)}}
    .entity-section{{margin-top:32px;padding:28px;border:1px solid var(--line);
      border-radius:17px;background:#fff;box-shadow:0 12px 36px rgba(20,43,52,.06)}}
    .section-head{{display:flex;justify-content:space-between;gap:24px;
      padding-bottom:22px;border-bottom:1px solid var(--line)}}
    h2{{font-size:28px;margin:6px 0}} h3{{margin-top:28px;font-size:17px}}
    .section-head p{{margin:0;max-width:700px;color:var(--muted)}}
    .queue{{height:fit-content;padding:7px 11px;border-radius:8px;color:#fff;background:var(--navy)}}
    .dimension-grid{{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:20px}}
    .dimension{{padding:14px;border:1px solid #e6ebec;border-radius:10px}}
    .dimension p{{margin:6px 0 0;color:var(--muted);font-size:13px}}
    .badge{{display:inline-block;margin-left:6px;padding:2px 7px;border-radius:999px;
      background:#edf1f1;color:#54636a;font-size:10px;font-weight:700}}
    .badge.confirmed,.badge.corroborated{{background:#dcf0eb;color:#176358}}
    .badge.contradicted,.badge.critical{{background:#fbe4e4;color:#9b3f3f}}
    .badge.single_source{{background:#fff0d9;color:#90601b}}
    .badge.grade{{background:#e2f2ef;color:#176d64}}
    .badge.label{{background:#eceff0;color:#69767c}}
    .next{{margin-top:16px;padding:15px;border-radius:10px;background:#f0f7f5;color:#315b55}}
    .next strong{{margin-right:12px}} .event{{display:grid;grid-template-columns:110px 1fr;gap:18px}}
    .date{{padding-top:15px;color:var(--muted);font-size:12px}}
    .event-body{{padding:12px 0 17px;border-bottom:1px solid #e8edee}}
    .event-body h4{{margin:0;font-size:14px}} .event-body p{{margin:5px 0;color:var(--muted)}}
    .event-meta{{font-size:11px;color:#879398}}
    .review-grid{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
    .review{{padding:18px;border:1px solid var(--line);border-radius:12px;background:#fff}}
    .review h4{{margin:10px 0 5px}} .review p{{margin:0;color:var(--muted)}}
    table{{width:100%;border-collapse:collapse;background:#fff}} th,td{{padding:12px;
      border-bottom:1px solid var(--line);text-align:left;vertical-align:top;font-size:12px}}
    th{{background:#eef2f1}} a{{color:var(--teal)}} footer{{margin-top:36px;color:var(--muted);font-size:11px}}
    @media(max-width:760px){{.cover{{grid-template-columns:1fr}}.cover h1{{font-size:34px}}
      .dimension-grid,.review-grid{{grid-template-columns:1fr}}.event{{grid-template-columns:1fr}}
      .date{{padding-bottom:0}}}}
  </style>
</head>
<body>
  <header class="cover">
    <div>
      <div class="kicker">SEMICONDUCTOR EVIDENCE INTELLIGENCE</div>
      <h1>半导体产业证据雷达<br>首轮研究档案</h1>
      <p>这不是买卖建议。报告只发布能够追溯到原始资料的事实，明确区分同期证据、
      事后结果标签、推断和未解决矛盾。</p>
    </div>
    <div class="cover-card">
      <span>研究快照</span><strong>{datetime.now().astimezone().strftime("%Y-%m-%d")}</strong>
      <span>3个样本 · 成功、失败与实时追踪</span>
    </div>
  </header>
  <main>
    <div class="notice"><strong>阅读纪律：</strong>长鑫当前官网时间线和2026年招股书
    只用于结果核验；它们不会进入2017—2019年的历史推理。晋华的投资规模与厂房进度
    不能独立证明商业化。德邦的“小批量交付”不会被写成“量产”。</div>
    {"".join(entity_sections)}
    <section>
      <h2>尚未解决的关键争议</h2>
      <div class="review-grid">{review_cards or "<p>当前没有待复核事项。</p>"}</div>
    </section>
    <section>
      <h2>来源目录</h2>
      <table>
        <thead><tr><th>实体</th><th>等级</th><th>来源</th><th>公开日期</th><th>原文位置</th></tr></thead>
        <tbody>{"".join(source_rows)}</tbody>
      </table>
    </section>
    <footer>由 SemiScope CN 本地证据系统生成。关键结论应结合原文和人工复核记录阅读。</footer>
  </main>
</body>
</html>"""
