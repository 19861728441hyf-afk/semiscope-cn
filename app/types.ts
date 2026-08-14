export type EvidenceState =
  | "unknown"
  | "lead"
  | "single_source"
  | "corroborated"
  | "confirmed"
  | "contradicted";

export type QueueState = "observe" | "verify" | "deep_research";
export type DecisionState = "pending" | "confirmed" | "rejected" | "held";

export interface Dimension {
  name: string;
  state: EvidenceState;
  note: string;
}

export interface Opportunity {
  id: string;
  entity_id: string;
  name: string;
  subtitle: string;
  queue: QueueState;
  role: "success" | "counterfactual" | "live";
  latest_change: string;
  disclosed_at: string;
  evidence_grade: "S" | "A" | "B" | "C" | "D";
  dimensions: Dimension[];
  evidence_count: number;
  contradiction_count: number;
  next_action: string;
}

export interface EvidenceItem {
  id: string;
  entity_id: string;
  title: string;
  source_name: string;
  source_url: string;
  source_grade: "S" | "A" | "B" | "C" | "D";
  event_date: string;
  disclosed_at: string;
  collected_at: string;
  valid_from: string;
  location: string;
  quote: string;
  independence_group: string;
  label_only: boolean;
}

export interface TimelineEvent {
  id: string;
  entity_id: string;
  title: string;
  detail: string;
  track:
    | "product"
    | "capacity"
    | "customer"
    | "technology"
    | "commercialization"
    | "risk";
  stage: string;
  event_date: string;
  disclosed_at: string;
  evidence_state: EvidenceState;
  evidence_grade: "S" | "A" | "B" | "C" | "D";
  evidence_id: string;
  retrospective_label: boolean;
}

export interface ReviewItem {
  id: string;
  entity_id: string;
  entity_name: string;
  claim: string;
  issue_type: string;
  explanation: string;
  severity: "critical" | "high" | "medium";
  decision: DecisionState;
  evidence_ids: string[];
}

export interface RadarPayload {
  generated_at: string;
  metrics: {
    entities: number;
    evidence: number;
    events: number;
    pending_reviews: number;
  };
  opportunities: Opportunity[];
  recent_changes: TimelineEvent[];
  evidence_curve: {
    date: string;
    cxmt: number;
    jhicc: number;
    debon: number;
  }[];
  cost: {
    pilot_used: number;
    pilot_limit: number;
    monthly_used: number;
    monthly_limit: number;
    ai_enabled: boolean;
  };
  source_health: {
    name: string;
    status: "healthy" | "manual" | "paused";
    last_success: string;
    documents: number;
  }[];
  scheduled_tasks: {
    id: string;
    name: string;
    cron: string;
    status: "scheduled" | "running" | "completed" | "failed";
    next_run_at: string | null;
    last_finished_at: string | null;
    last_error: string;
  }[];
}
