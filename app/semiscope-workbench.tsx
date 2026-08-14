"use client";

import {
  Button,
  ConfigProvider,
  Drawer,
  Progress,
  Select,
  Tag,
  Tooltip,
  message,
} from "antd";
import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  allFallbackEvents,
  fallbackEvidence,
  fallbackRadar,
  fallbackReviews,
} from "./fallback-data";
import type {
  DecisionState,
  EvidenceItem,
  RadarPayload,
  ReviewItem,
  TimelineEvent,
} from "./types";

// Ant Design icons mutate their accessibility attributes during hydration in
// the vinext SSR runtime. Loading them client-only keeps server and client DOM
// identical while preserving the icon system after hydration.
const AuditOutlined = dynamic(() => import("@ant-design/icons/AuditOutlined"), { ssr: false });
const BankOutlined = dynamic(() => import("@ant-design/icons/BankOutlined"), { ssr: false });
const BarChartOutlined = dynamic(() => import("@ant-design/icons/BarChartOutlined"), { ssr: false });
const CheckCircleOutlined = dynamic(() => import("@ant-design/icons/CheckCircleOutlined"), { ssr: false });
const ClockCircleOutlined = dynamic(() => import("@ant-design/icons/ClockCircleOutlined"), { ssr: false });
const CloseCircleOutlined = dynamic(() => import("@ant-design/icons/CloseCircleOutlined"), { ssr: false });
const DatabaseOutlined = dynamic(() => import("@ant-design/icons/DatabaseOutlined"), { ssr: false });
const ExperimentOutlined = dynamic(() => import("@ant-design/icons/ExperimentOutlined"), { ssr: false });
const EyeOutlined = dynamic(() => import("@ant-design/icons/EyeOutlined"), { ssr: false });
const FileSearchOutlined = dynamic(() => import("@ant-design/icons/FileSearchOutlined"), { ssr: false });
const FileTextOutlined = dynamic(() => import("@ant-design/icons/FileTextOutlined"), { ssr: false });
const FundProjectionScreenOutlined = dynamic(
  () => import("@ant-design/icons/FundProjectionScreenOutlined"),
  { ssr: false },
);
const RadarChartOutlined = dynamic(() => import("@ant-design/icons/RadarChartOutlined"), { ssr: false });
const ReloadOutlined = dynamic(() => import("@ant-design/icons/ReloadOutlined"), { ssr: false });
const SafetyCertificateOutlined = dynamic(
  () => import("@ant-design/icons/SafetyCertificateOutlined"),
  { ssr: false },
);
const SearchOutlined = dynamic(() => import("@ant-design/icons/SearchOutlined"), { ssr: false });
const WarningOutlined = dynamic(() => import("@ant-design/icons/WarningOutlined"), { ssr: false });
const ReactECharts = dynamic(() => import("echarts-for-react"), { ssr: false });
const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8765/api";

type NavKey = "radar" | "dossier" | "blind" | "review" | "ops" | "report";

const navItems: { key: NavKey; label: string; icon: React.ReactNode }[] = [
  { key: "radar", label: "机会雷达", icon: <RadarChartOutlined /> },
  { key: "dossier", label: "企业证据档案", icon: <FileSearchOutlined /> },
  { key: "blind", label: "历史盲测", icon: <ExperimentOutlined /> },
  { key: "review", label: "人工复核", icon: <AuditOutlined /> },
  { key: "ops", label: "运行中心", icon: <DatabaseOutlined /> },
  { key: "report", label: "研究归档", icon: <FileTextOutlined /> },
];

const pageCopy: Record<NavKey, { title: string; sub: string; eyebrow: string }> =
  {
    radar: {
      eyebrow: "Signal Intelligence",
      title: "半导体机会雷达",
      sub: "不追逐热词，只记录证据发生了什么变化，以及变化是否足以推动研究升级。",
    },
    dossier: {
      eyebrow: "Evidence Dossier",
      title: "企业证据档案",
      sub: "公司、产品、项目和证据在同一条可追溯链路中，所有不确定性直接显示。",
    },
    blind: {
      eyebrow: "As-of Replay",
      title: "长鑫与晋华历史盲测",
      sub: "严格按照公众可知日期回放，禁止用后来的成功或失败解释当时的判断。",
    },
    review: {
      eyebrow: "Human Gate",
      title: "关键结论复核箱",
      sub: "AI只提交争议与证据，你对关键阶段升级保留最终确认权。",
    },
    ops: {
      eyebrow: "Operations",
      title: "数据与成本运行中心",
      sub: "采集、解析、模型调用和费用均可查询；余额不足不会破坏已有数据。",
    },
    report: {
      eyebrow: "Research Archive",
      title: "可携带的研究档案",
      sub: "导出的是证据包，不是没有出处的长篇结论。",
    },
  };

const stateNames: Record<string, string> = {
  unknown: "未知",
  lead: "出现线索",
  single_source: "单源支持",
  corroborated: "交叉支持",
  confirmed: "已确认",
  contradicted: "存在矛盾",
};

const queueNames: Record<string, string> = {
  observe: "观察",
  verify: "核查",
  deep_research: "深度研究",
};

const roleNames: Record<string, string> = {
  success: "成功样本",
  counterfactual: "失败对照",
  live: "实时追踪",
};

const entityShort: Record<string, string> = {
  cxmt: "长鑫",
  jhicc: "晋华",
  debon: "德邦",
};

const trackNames: Record<string, string> = {
  product: "产品商业化",
  capacity: "产能项目",
  customer: "客户关系",
  technology: "技术能力",
  risk: "风险事件",
};

function sourceColor(grade: string) {
  return grade === "S"
    ? "green"
    : grade === "A"
      ? "cyan"
      : grade === "B"
        ? "blue"
        : grade === "C"
          ? "orange"
          : "default";
}

function queueColor(queue: string) {
  return queue === "deep_research"
    ? "purple"
    : queue === "verify"
      ? "blue"
      : "default";
}

function fmtDate(value: string) {
  return value.replace("T", " ").slice(0, 16);
}

export function SemiScopeWorkbench() {
  const [nav, setNav] = useState<NavKey>("radar");
  const [radar, setRadar] = useState<RadarPayload>(fallbackRadar);
  const [reviews, setReviews] = useState<ReviewItem[]>(fallbackReviews);
  const [events, setEvents] = useState<TimelineEvent[]>(allFallbackEvents);
  const [selectedEntity, setSelectedEntity] = useState("debon");
  const [asOf, setAsOf] = useState("2019-09-30");
  const [selectedEvidence, setSelectedEvidence] =
    useState<EvidenceItem | null>(null);
  const [apiOnline, setApiOnline] = useState(false);
  const [loading, setLoading] = useState(false);
  const [messageApi, contextHolder] = message.useMessage();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [radarResponse, reviewResponse, eventResponse] = await Promise.all([
        fetch(`${API_BASE}/radar`, { cache: "no-store" }),
        fetch(`${API_BASE}/reviews?decision=pending`, { cache: "no-store" }),
        fetch(`${API_BASE}/events`, { cache: "no-store" }),
      ]);
      if (!radarResponse.ok || !reviewResponse.ok || !eventResponse.ok) {
        throw new Error("API unavailable");
      }
      setRadar(await radarResponse.json());
      setReviews(await reviewResponse.json());
      setEvents(await eventResponse.json());
      setApiOnline(true);
    } catch {
      setApiOnline(false);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  const openEvidence = async (evidenceId: string) => {
    try {
      const response = await fetch(`${API_BASE}/evidence/${evidenceId}`);
      if (response.ok) {
        setSelectedEvidence(await response.json());
        return;
      }
    } catch {
      // Local fallback remains available when the API has not started.
    }
    const fallback =
      fallbackEvidence[evidenceId] ?? fallbackEvidence["evi-cxmt-gov-2019"];
    setSelectedEvidence(fallback);
  };

  const decide = async (id: string, decision: DecisionState) => {
    try {
      const response = await fetch(`${API_BASE}/reviews/${id}/decision`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision, note: "由本地用户在工作台确认" }),
      });
      if (!response.ok) throw new Error("save failed");
      setReviews((items) => items.filter((item) => item.id !== id));
      messageApi.success("复核决定已写入审计记录");
    } catch {
      setReviews((items) =>
        items.map((item) => (item.id === id ? { ...item, decision } : item)),
      );
      messageApi.warning("本地API未启动，当前决定仅保留在页面预览中");
    }
  };

  const currentOpportunity =
    radar.opportunities.find((item) => item.entity_id === selectedEntity) ??
    radar.opportunities[0];

  const currentEvents = events
    .filter((event) => event.entity_id === selectedEntity)
    .sort((a, b) => b.event_date.localeCompare(a.event_date));

  const visibleAtCutoff = events.filter(
    (event) =>
      ["cxmt", "jhicc"].includes(event.entity_id) &&
      event.disclosed_at <= asOf &&
      !event.retrospective_label,
  );

  const chartOption = useMemo(
    () => ({
      animationDuration: 650,
      tooltip: { trigger: "axis" },
      legend: {
        data: ["长鑫存储", "福建晋华", "德邦科技"],
        bottom: 2,
        textStyle: { color: "#69767c", fontSize: 10 },
      },
      grid: { left: 38, right: 22, top: 28, bottom: 48 },
      xAxis: {
        type: "category",
        data: radar.evidence_curve.map((point) => point.date),
        axisLine: { lineStyle: { color: "#dfe5e6" } },
        axisLabel: { color: "#7b878c", fontSize: 10 },
      },
      yAxis: {
        type: "value",
        name: "同期可用证据",
        nameTextStyle: { color: "#8a959a", fontSize: 9 },
        splitLine: { lineStyle: { color: "#edf1f1" } },
        axisLabel: { color: "#8a959a", fontSize: 9 },
      },
      series: [
        {
          name: "长鑫存储",
          type: "line",
          smooth: 0.28,
          symbolSize: 6,
          data: radar.evidence_curve.map((point) => point.cxmt),
          lineStyle: { width: 2, color: "#16857a" },
          itemStyle: { color: "#16857a" },
          areaStyle: { color: "rgba(22,133,122,.08)" },
        },
        {
          name: "福建晋华",
          type: "line",
          smooth: 0.28,
          symbolSize: 6,
          data: radar.evidence_curve.map((point) => point.jhicc),
          lineStyle: { width: 2, color: "#d69435" },
          itemStyle: { color: "#d69435" },
        },
        {
          name: "德邦科技",
          type: "line",
          smooth: 0.28,
          symbolSize: 6,
          data: radar.evidence_curve.map((point) => point.debon),
          lineStyle: { width: 2, color: "#4d75a8" },
          itemStyle: { color: "#4d75a8" },
        },
      ],
    }),
    [radar.evidence_curve],
  );

  const metricCards = [
    {
      label: "纳入研究实体",
      value: radar.metrics.entities,
      note: "成功、失败、实时三类样本",
    },
    {
      label: "已登记原始证据",
      value: radar.metrics.evidence,
      note: "每条保留公开日期与原文位置",
    },
    {
      label: "产业事件",
      value: radar.metrics.events,
      note: "分轨记录，不做阶段混用",
    },
    {
      label: "待人工复核",
      value: reviews.filter((item) => item.decision === "pending").length,
      note: "关键升级必须有人承担责任",
    },
  ];

  const openReport = () => {
    window.open(`${API_BASE}/reports/research-brief`, "_blank", "noopener");
  };

  return (
    <ConfigProvider
      theme={{
        token: {
          colorPrimary: "#16857a",
          colorInfo: "#16857a",
          colorText: "#182126",
          colorBorder: "#dde3e5",
          borderRadius: 9,
          fontFamily:
            '"Segoe UI","Microsoft YaHei UI","PingFang SC",sans-serif',
        },
      }}
    >
      {contextHolder}
      <main className="app-shell">
        <aside className="side-rail">
          <div className="brand">
            <div className="brand-mark">S°</div>
            <div className="brand-copy">
              <div className="brand-name">SemiScope</div>
              <div className="brand-sub">Evidence intelligence</div>
            </div>
          </div>

          <div className="rail-section-label">RESEARCH</div>
          {navItems.slice(0, 4).map((item) => (
            <button
              className={`nav-button ${nav === item.key ? "active" : ""}`}
              key={item.key}
              onClick={() => setNav(item.key)}
              aria-label={item.label}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          ))}
          <div className="rail-section-label">SYSTEM</div>
          {navItems.slice(4).map((item) => (
            <button
              className={`nav-button ${nav === item.key ? "active" : ""}`}
              key={item.key}
              onClick={() => setNav(item.key)}
              aria-label={item.label}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          ))}

          <div className="rail-status">
            <div className="status-line">
              <span
                className="status-dot"
                style={{ background: apiOnline ? "#b9e769" : "#d69435" }}
              />
              {apiOnline ? "本地证据服务在线" : "预览数据模式"}
            </div>
            <p>
              AI默认关闭。旧Key不会被读取；完成轮换后再由你手动启用。
            </p>
          </div>
        </aside>

        <section className="workspace">
          <header className="topbar">
            <div>
              <h1>SemiScope CN · 半导体证据雷达</h1>
              <p>研究截止、来源血缘、反证与人工决定均被保留</p>
            </div>
            <div className="top-actions">
              <span className="last-update">
                数据快照 {fmtDate(radar.generated_at)}
              </span>
              <Tooltip title="重新读取本地数据库">
                <Button
                  icon={<ReloadOutlined />}
                  loading={loading}
                  onClick={() => void load()}
                />
              </Tooltip>
              <Button
                type="primary"
                icon={<SearchOutlined />}
                onClick={() => setNav("review")}
              >
                查看待核查
              </Button>
            </div>
          </header>

          <div className="content">
            {!apiOnline && (
              <div className="offline-banner">
                当前展示随产品附带的只读证据快照。使用一键启动程序后，复核决定、增量采集和报告导出将写入本地数据库。
              </div>
            )}

            <div className="section-heading">
              <div>
                <div className="eyebrow">{pageCopy[nav].eyebrow}</div>
                <h2>{pageCopy[nav].title}</h2>
                <p>{pageCopy[nav].sub}</p>
              </div>
              {nav === "blind" && (
                <Select
                  aria-label="研究截止日期"
                  value={asOf}
                  onChange={setAsOf}
                  style={{ width: 170 }}
                  options={[
                    { value: "2017-12-31", label: "截至 2017-12-31" },
                    { value: "2018-12-31", label: "截至 2018-12-31" },
                    { value: "2019-09-30", label: "截至 2019-09-30" },
                    { value: "2019-12-31", label: "截至 2019-12-31" },
                  ]}
                />
              )}
            </div>

            {nav === "radar" && (
              <>
                <div className="metric-grid">
                  {metricCards.map((item) => (
                    <div className="metric-card" key={item.label}>
                      <div className="metric-label">{item.label}</div>
                      <div className="metric-value">{item.value}</div>
                      <div className="metric-note">{item.note}</div>
                    </div>
                  ))}
                </div>
                <div className="dashboard-grid">
                  <section className="panel">
                    <div className="panel-header">
                      <div>
                        <h3 className="panel-title">机会与反例队列</h3>
                        <div className="panel-kicker">
                          排序依据是研究状态，不是投资评分
                        </div>
                      </div>
                      <Tag color="cyan">本周 3 个对象</Tag>
                    </div>
                    <div className="opportunity-list">
                      {radar.opportunities.map((item) => (
                        <div
                          className="opportunity-row"
                          key={item.id}
                          onClick={() => {
                            setSelectedEntity(item.entity_id);
                            setNav("dossier");
                          }}
                        >
                          <div className={`role-badge ${item.role}`}>
                            {entityShort[item.entity_id]}
                          </div>
                          <div>
                            <div className="entity-name">{item.name}</div>
                            <div className="entity-subtitle">
                              {roleNames[item.role]} · {item.subtitle.split("·").at(-1)}
                            </div>
                          </div>
                          <div className="change-copy">
                            {item.latest_change}
                            <div className="change-date">
                              可知日期 {item.disclosed_at}
                            </div>
                          </div>
                          <div>
                            <Tag color={queueColor(item.queue)}>
                              {queueNames[item.queue]}
                            </Tag>
                            <span className="evidence-pill">
                              {item.evidence_grade}级
                            </span>
                            <div className="queue-label">
                              {item.evidence_count}证据 ·{" "}
                              {item.contradiction_count}反证
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </section>

                  <section className="panel">
                    <div className="panel-header">
                      <div>
                        <h3 className="panel-title">同期证据积累</h3>
                        <div className="panel-kicker">
                          仅计算当时已经公开的独立资料
                        </div>
                      </div>
                      <BarChartOutlined />
                    </div>
                    <div className="chart-wrap">
                      <ReactECharts
                        option={chartOption}
                        style={{ height: "100%", width: "100%" }}
                      />
                    </div>
                  </section>

                  <section className="panel">
                    <div className="panel-header">
                      <div>
                        <h3 className="panel-title">关键变化记录</h3>
                        <div className="panel-kicker">
                          点击查看原文、发布日期和证据等级
                        </div>
                      </div>
                      <DatabaseOutlined />
                    </div>
                    <div className="change-feed">
                      {radar.recent_changes.map((event) => (
                        <div
                          className="feed-item"
                          key={event.id}
                          onClick={() => void openEvidence(event.evidence_id)}
                        >
                          <div className="feed-title">
                            {event.title}{" "}
                            <Tag color={sourceColor(event.evidence_grade)}>
                              {event.evidence_grade}
                            </Tag>
                          </div>
                          <div className="feed-detail">{event.detail}</div>
                        </div>
                      ))}
                    </div>
                  </section>

                  <section className="panel">
                    <div className="panel-header">
                      <div>
                        <h3 className="panel-title">发布门禁摘要</h3>
                        <div className="panel-kicker">
                          模型意见不能绕过确定性规则
                        </div>
                      </div>
                      <SafetyCertificateOutlined />
                    </div>
                    <div className="rule-list">
                      {[
                        "没有原文定位的关键结论禁止发布。",
                        "送样、验证、小批量与量产不得混用。",
                        "截止日之后的材料自动隔离为结果标签。",
                        "政府投资和厂房建设不能证明商业成功。",
                      ].map((rule, index) => (
                        <div className="rule-item" key={rule}>
                          <span className="rule-index">0{index + 1}</span>
                          <span>{rule}</span>
                        </div>
                      ))}
                    </div>
                  </section>
                </div>
              </>
            )}

            {nav === "dossier" && currentOpportunity && (
              <>
                <div className="tabs-row">
                  {radar.opportunities.map((item) => (
                    <button
                      className={`entity-tab ${
                        selectedEntity === item.entity_id ? "active" : ""
                      }`}
                      key={item.entity_id}
                      onClick={() => setSelectedEntity(item.entity_id)}
                    >
                      {item.name} · {roleNames[item.role]}
                    </button>
                  ))}
                </div>
                <div className="dossier-grid">
                  <section className="panel">
                    <div className="panel-header">
                      <div>
                        <h3 className="panel-title">
                          {currentOpportunity.name} · 多维证据状态
                        </h3>
                        <div className="panel-kicker">
                          当前队列：{queueNames[currentOpportunity.queue]}
                        </div>
                      </div>
                      <Tag color={queueColor(currentOpportunity.queue)}>
                        {roleNames[currentOpportunity.role]}
                      </Tag>
                    </div>
                    <div className="dimension-list">
                      {currentOpportunity.dimensions.map((dimension) => (
                        <div className="dimension-row" key={dimension.name}>
                          <div className="dimension-name">{dimension.name}</div>
                          <span
                            className={`state-chip state-${dimension.state}`}
                          >
                            {stateNames[dimension.state]}
                          </span>
                          <div className="dimension-note">{dimension.note}</div>
                        </div>
                      ))}
                    </div>
                    <div className="cutoff-banner">
                      <strong>下一验证动作：</strong>
                      {currentOpportunity.next_action}
                    </div>
                    <div style={{ height: 18 }} />
                  </section>
                  <section className="panel">
                    <div className="panel-header">
                      <div>
                        <h3 className="panel-title">事件与证据时间线</h3>
                        <div className="panel-kicker">
                          事后标签会单独标识，不进入盲测
                        </div>
                      </div>
                      <ClockCircleOutlined />
                    </div>
                    <div className="timeline-list">
                      {currentEvents.map((event) => (
                        <div className="timeline-item" key={event.id}>
                          <div className="timeline-date">
                            {event.disclosed_at}
                            <br />
                            {trackNames[event.track]}
                          </div>
                          <div className="timeline-rail">
                            <div
                              className="timeline-dot"
                              style={{
                                background: event.retrospective_label
                                  ? "#9aa5aa"
                                  : undefined,
                                boxShadow: event.retrospective_label
                                  ? "0 0 0 1px #9aa5aa"
                                  : undefined,
                              }}
                            />
                          </div>
                          <div
                            className="timeline-copy"
                            onClick={() => void openEvidence(event.evidence_id)}
                          >
                            <strong>{event.title}</strong>{" "}
                            <Tag color={sourceColor(event.evidence_grade)}>
                              {event.evidence_grade}
                            </Tag>
                            {event.retrospective_label && <Tag>结果标签</Tag>}
                            <p>{event.detail}</p>
                          </div>
                        </div>
                      ))}
                    </div>
                  </section>
                </div>
              </>
            )}

            {nav === "blind" && (
              <div className="blind-grid">
                <section className="panel">
                  <div className="panel-header">
                    <div>
                      <h3 className="panel-title">
                        截止 {asOf} 的可用证据对照
                      </h3>
                      <div className="panel-kicker">
                        当前可进入推理的同期事件 {visibleAtCutoff.length} 条
                      </div>
                    </div>
                    <Tag color="green">未来泄漏 0</Tag>
                  </div>
                  <div className="cutoff-banner">
                    这一视图只按 <code>disclosed_at</code> 判断资料是否可见。
                    当前官网时间线、2026年招股书和后续媒体复盘全部隔离在结果区。
                  </div>
                  <table className="compare-table">
                    <thead>
                      <tr>
                        <th>判断维度</th>
                        <th>长鑫存储</th>
                        <th>福建晋华</th>
                        <th>研究含义</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr>
                        <td>建设投入</td>
                        <td>存在建设与产线推进信号</td>
                        <td>重点项目、370亿元规划、厂房封顶</td>
                        <td>两者都强，不能据此区分最终结果</td>
                      </tr>
                      <tr>
                        <td>技术推进</td>
                        <td>
                          {asOf >= "2019-09-21"
                            ? "产品亮相获同期官方确认"
                            : "同期高等级证据仍不完整"}
                        </td>
                        <td>计划投产信息强，客户和持续生产证据弱</td>
                        <td>必须寻找产品与客户侧证据</td>
                      </tr>
                      <tr>
                        <td>外部约束</td>
                        <td>未出现同等级阻断证据</td>
                        <td>
                          {asOf >= "2018-10-29"
                            ? "外部限制构成重大反证"
                            : "截止日尚不可见"}
                        </td>
                        <td>新反证必须触发降级而非删除旧判断</td>
                      </tr>
                      <tr>
                        <td>允许结论</td>
                        <td>
                          {asOf >= "2019-09-21"
                            ? "投产获得支持，商业持续性仍待核查"
                            : "处于核查队列"}
                        </td>
                        <td>
                          {asOf >= "2018-10-29"
                            ? "商业化判断撤回"
                            : "高投入但结果未确认"}
                        </td>
                        <td>系统允许“不知道”，不强行选赢家</td>
                      </tr>
                    </tbody>
                  </table>
                </section>
                <section className="panel">
                  <div className="panel-header">
                    <div>
                      <h3 className="panel-title">盲测纪律</h3>
                      <div className="panel-kicker">
                        防止幸存者偏差与事后诸葛亮
                      </div>
                    </div>
                    <FundProjectionScreenOutlined />
                  </div>
                  <div className="rule-list">
                    {[
                      "结果标签永远不能回流到早期证据。",
                      "失败样本与成功样本使用同一套规则。",
                      "阶段撤回必须保留原判断与触发反证。",
                      "回测评价事件判断，不用股价证明一切。",
                      "无法取得同期证据时明确记录未知。",
                    ].map((rule, index) => (
                      <div className="rule-item" key={rule}>
                        <span className="rule-index">{index + 1}</span>
                        <span>{rule}</span>
                      </div>
                    ))}
                  </div>
                </section>
              </div>
            )}

            {nav === "review" && (
              <div className="review-list">
                {reviews
                  .filter((item) => item.decision === "pending")
                  .map((item) => (
                    <article className="review-card" key={item.id}>
                      <div>
                        <div className="review-meta">
                          <Tag
                            color={
                              item.severity === "critical" ? "red" : "orange"
                            }
                          >
                            {item.severity === "critical"
                              ? "阻断发布"
                              : "需要核查"}
                          </Tag>
                          <Tag>{item.entity_name}</Tag>
                          <span className="entity-subtitle">
                            {item.issue_type}
                          </span>
                        </div>
                        <div className="review-claim">{item.claim}</div>
                        <div className="review-explanation">
                          {item.explanation}
                        </div>
                        <Button
                          type="link"
                          icon={<EyeOutlined />}
                          onClick={() =>
                            void openEvidence(item.evidence_ids[0])
                          }
                          style={{ paddingInline: 0, marginTop: 5 }}
                        >
                          查看支持与反对证据
                        </Button>
                      </div>
                      <div className="review-actions">
                        <Tooltip title="证据足够，接受该主张">
                          <Button
                            icon={<CheckCircleOutlined />}
                            onClick={() => void decide(item.id, "confirmed")}
                          >
                            确认
                          </Button>
                        </Tooltip>
                        <Tooltip title="证据不支持或主张表达错误">
                          <Button
                            danger
                            icon={<CloseCircleOutlined />}
                            onClick={() => void decide(item.id, "rejected")}
                          >
                            驳回
                          </Button>
                        </Tooltip>
                        <Tooltip title="暂时没有足够资料">
                          <Button
                            icon={<ClockCircleOutlined />}
                            onClick={() => void decide(item.id, "held")}
                          >
                            暂缓
                          </Button>
                        </Tooltip>
                      </div>
                    </article>
                  ))}
                {reviews.filter((item) => item.decision === "pending").length ===
                  0 && (
                  <section className="panel" style={{ padding: 40 }}>
                    <CheckCircleOutlined
                      style={{ color: "#16857a", fontSize: 28 }}
                    />
                    <h3>本轮关键争议已处理完毕</h3>
                    <p className="dimension-note">
                      系统下一次增量扫描发现新冲突后，会重新生成待复核事项。
                    </p>
                  </section>
                )}
              </div>
            )}

            {nav === "ops" && (
              <div className="ops-grid">
                <section className="panel">
                  <div className="panel-header">
                    <div>
                      <h3 className="panel-title">来源运行状态</h3>
                      <div className="panel-kicker">
                        空结果和采集失败不会被记录为“没有事件”
                      </div>
                    </div>
                    <DatabaseOutlined />
                  </div>
                  <div className="source-list">
                    {radar.source_health.map((source) => (
                      <div className="source-row" key={source.name}>
                        <div>
                          <div className="source-name">{source.name}</div>
                          <div className="source-note">
                            最近成功：{source.last_success}
                          </div>
                        </div>
                        <Tag
                          color={
                            source.status === "healthy"
                              ? "green"
                              : source.status === "manual"
                                ? "orange"
                                : "default"
                          }
                        >
                          {source.status === "healthy"
                            ? "正常"
                            : source.status === "manual"
                              ? "人工入口"
                              : "已暂停"}
                        </Tag>
                        <span>{source.documents} 份文档</span>
                      </div>
                    ))}
                  </div>
                  <div className="panel-header" style={{ marginTop: 22 }}>
                    <div>
                      <h3 className="panel-title">自动运行计划</h3>
                      <div className="panel-kicker">
                        任务定义与最近状态写入本地数据库
                      </div>
                    </div>
                    <ClockCircleOutlined />
                  </div>
                  <div className="source-list">
                    {(radar.scheduled_tasks ?? fallbackRadar.scheduled_tasks).map((task) => (
                      <div className="source-row" key={task.id}>
                        <div>
                          <div className="source-name">{task.name}</div>
                          <div className="source-note">{task.cron}</div>
                        </div>
                        <Tag
                          color={
                            task.status === "failed"
                              ? "red"
                              : task.status === "running"
                                ? "blue"
                                : "green"
                          }
                        >
                          {task.status === "failed"
                            ? "失败"
                            : task.status === "running"
                              ? "运行中"
                              : "已排程"}
                        </Tag>
                        <span>
                          {task.next_run_at
                            ? `下次 ${fmtDate(task.next_run_at)}`
                            : "等待服务排程"}
                        </span>
                      </div>
                    ))}
                  </div>
                </section>
                <section className="panel">
                  <div className="panel-header">
                    <div>
                      <h3 className="panel-title">模型费用门禁</h3>
                      <div className="panel-kicker">
                        试点总上限30元，常态运行每月10元
                      </div>
                    </div>
                    <SafetyCertificateOutlined />
                  </div>
                  <div className="budget-card">
                    <div className="budget-number">
                      ¥{radar.cost.pilot_used.toFixed(2)}
                    </div>
                    <div className="budget-caption">
                      六周试点已使用 / ¥{radar.cost.pilot_limit.toFixed(2)}
                    </div>
                    <Progress
                      percent={Math.round(
                        (radar.cost.pilot_used / radar.cost.pilot_limit) * 100,
                      )}
                      showInfo={false}
                      strokeColor="#16857a"
                      trailColor="#e7eceb"
                    />
                    <div style={{ height: 18 }} />
                    <div className="budget-caption">
                      当月 ¥{radar.cost.monthly_used.toFixed(2)} / ¥
                      {radar.cost.monthly_limit.toFixed(2)}
                    </div>
                    <Progress
                      percent={Math.round(
                        (radar.cost.monthly_used /
                          radar.cost.monthly_limit) *
                          100,
                      )}
                      showInfo={false}
                      strokeColor="#d69435"
                      trailColor="#e7eceb"
                    />
                    <div className="cutoff-banner" style={{ marginInline: 0 }}>
                      <strong>当前状态：</strong>
                      {radar.cost.ai_enabled
                        ? "新Key已配置，模型调用受成本门禁控制。"
                        : "AI关闭。先运行本地证据管线，不会读取聊天中暴露过的旧Key。"}
                    </div>
                  </div>
                </section>
              </div>
            )}

            {nav === "report" && (
              <section className="report-hero">
                <div>
                  <div className="eyebrow" style={{ color: "#b9e769" }}>
                    PORTABLE EVIDENCE PACK
                  </div>
                  <h3>半导体产业证据雷达 · 首轮研究档案</h3>
                  <p>
                    报告保留研究截止日、原始来源、阶段判断、支持证据、反证、人工决定和下一验证动作。它不会把不确定内容包装成确定答案。
                  </p>
                  <Button
                    type="primary"
                    size="large"
                    icon={<FileTextOutlined />}
                    onClick={openReport}
                  >
                    打开HTML研究档案
                  </Button>
                </div>
                <div className="report-facts">
                  <div className="report-fact">
                    <span>历史成功样本</span>
                    <strong>长鑫存储</strong>
                  </div>
                  <div className="report-fact">
                    <span>失败对照样本</span>
                    <strong>福建晋华</strong>
                  </div>
                  <div className="report-fact">
                    <span>实时追踪</span>
                    <strong>德邦科技</strong>
                  </div>
                  <div className="report-fact">
                    <span>未来信息泄漏</span>
                    <strong>0 条</strong>
                  </div>
                </div>
              </section>
            )}
          </div>
        </section>

        <Drawer
          className="evidence-drawer"
          size={480}
          title="原始证据"
          open={Boolean(selectedEvidence)}
          onClose={() => setSelectedEvidence(null)}
        >
          {selectedEvidence && (
            <div className="evidence-sheet">
              <h3>{selectedEvidence.title}</h3>
              <div className="source">
                {selectedEvidence.source_name} ·{" "}
                <Tag color={sourceColor(selectedEvidence.source_grade)}>
                  {selectedEvidence.source_grade}级
                </Tag>
              </div>
              <div className="evidence-quote">
                “{selectedEvidence.quote}”
              </div>
              <div className="evidence-meta-grid">
                <div className="evidence-meta-item">
                  <span>事件日期</span>
                  <strong>{selectedEvidence.event_date}</strong>
                </div>
                <div className="evidence-meta-item">
                  <span>公众可知日期</span>
                  <strong>{selectedEvidence.disclosed_at}</strong>
                </div>
                <div className="evidence-meta-item">
                  <span>系统获取日期</span>
                  <strong>{selectedEvidence.collected_at}</strong>
                </div>
                <div className="evidence-meta-item">
                  <span>允许进入研究</span>
                  <strong>{selectedEvidence.valid_from}</strong>
                </div>
                <div className="evidence-meta-item">
                  <span>原文位置</span>
                  <strong>{selectedEvidence.location}</strong>
                </div>
                <div className="evidence-meta-item">
                  <span>独立来源组</span>
                  <strong>{selectedEvidence.independence_group}</strong>
                </div>
              </div>
              {selectedEvidence.label_only && (
                <div className="cutoff-banner" style={{ marginInline: 0 }}>
                  <WarningOutlined /> 这份资料属于事后结果标签，禁止进入早期盲测。
                </div>
              )}
              <Button
                href={selectedEvidence.source_url}
                target="_blank"
                rel="noreferrer"
                icon={<BankOutlined />}
                style={{ marginTop: 18 }}
              >
                打开官方原文
              </Button>
            </div>
          )}
        </Drawer>
      </main>
    </ConfigProvider>
  );
}
