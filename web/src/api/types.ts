export type Role = 'ADMIN' | 'ANALYST' | 'VIEWER';
export type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
export type AlertStatus = 'NEW' | 'ACKNOWLEDGED' | 'RESOLVED' | 'FALSE_POSITIVE';
export type ScoreSource = 'ONLINE' | 'PRECOMPUTED' | 'UNSCORED';
export type Confidence = 'HIGH' | 'MEDIUM' | 'LOW' | 'UNKNOWN';
export type ReplayState = 'READY' | 'PLAYING' | 'PAUSED' | 'STOPPED' | 'FINISHED';
export type ScoringMode = 'ONLINE' | 'PRECOMPUTED';
export type UploadState = 'VALIDATING' | 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'REJECTED';
export type ImportStatus = 'PENDING' | 'RUNNING' | 'SUCCEEDED' | 'FAILED';
export type Track = 'W' | 'L';

export interface User {
  id: string;
  username: string;
  role: Role;
}

export interface LoginResponse {
  accessToken: string;
  expiresIn: number;
  user: User;
}

export interface Page<T> {
  content: T[];
  page: number;
  size: number;
  totalElements: number;
  totalPages: number;
}

export interface ProblemDetail {
  field: string;
  reason: string;
}

export interface Problem {
  code: string;
  status: number;
  message: string;
  details?: ProblemDetail[];
  traceId?: string;
}

export interface Technique {
  techniqueId: string;
  name: string;
  tactic: string;
  confidence: Confidence;
  source: string;
  url?: string;
}

export interface AlertSummary {
  id: string;
  scenario: string;
  hostId: string;
  firstTs: string;
  lastTs: string;
  eventCount: number;
  maxScore: number;
  severity: Severity;
  status: AlertStatus;
  scoreSource: ScoreSource;
  topModel?: string | null;
  injected: boolean;
  note: string | null;
  techniques: Technique[];
}

export interface EventView {
  event_uid: string;
  ts: string;
  host_id: string;
  os_family?: string | null;
  log_channel?: string | null;
  event_category?: string | null;
  event_code?: string | null;
  user?: string | null;
  process_name?: string | null;
  parent_process_name?: string | null;
  command_line?: string | null;
  target?: string | null;
  outcome?: string | null;
  num_args?: number | null;
  raw_message?: string | null;
  scenario: string;
  label_source?: string | null;
  score_status?: string | null;
  ensemble?: number | null;
  is_anomaly?: boolean | null;
  score_source?: ScoreSource | null;
  label?: number | null;
  attack_technique?: string | null;
}

export interface ModelScore {
  eventUid: string;
  scores: Record<string, number | null>;
}

export interface ShapItem {
  feature: string;
  labelVi: string;
  value: number;
  contribution: number;
}

export interface LlmExplanation {
  summary: string;
  reasons: string[];
  suggestedActions: string[];
  citedFeatures: string[];
  faithfulness: number;
  lowFaithfulness: boolean;
  promptVersion: string;
  llmModel: string;
  cached: boolean;
  createdAt?: string;
}

export interface AlertHistoryItem {
  ts: string;
  actor: string;
  from: AlertStatus | null;
  to: AlertStatus;
  note: string | null;
}

export interface AlertDetail extends AlertSummary {
  events: EventView[];
  modelScores: ModelScore[];
  shapTop5: ShapItem[];
  explanationStatus: 'OK' | 'N/A';
  llm: LlmExplanation | null;
  history: AlertHistoryItem[];
  tauEns: number;
}

export interface EventContext {
  before: EventView[];
  event: EventView;
  after: EventView[];
}

export interface BatchStatusResult {
  updated: string[];
  failed: { id: string; code: string }[];
}

export interface Overview {
  scenario: string;
  runId: string | null;
  synthetic: boolean;
  kpi: {
    totalEvents: number;
    anomalies: number;
    anomalyRate: number | null;
    openAlerts: number;
    criticalAlerts: number;
    hosts: number;
    scoreSources: Record<ScoreSource, number>;
    precision?: number | null;
    recall?: number | null;
  };
  severityCounts: Record<Severity, number>;
  topHosts: { hostId: string; alerts: number; riskScore: number }[];
  topTechniques: { techniqueId: string; name: string; tactic: string; count: number }[];
  latestAlerts: AlertSummary[];
}

export interface TimelinePoint {
  ts: string;
  events: number;
  anomalies: number;
  alerts: number;
  critical?: number;
}

export interface Timeline {
  bucket: string;
  points: TimelinePoint[];
}

export interface HostRow {
  hostId: string;
  osFamily: string;
  events: number;
  anomalies: number;
  alerts: number;
  openAlerts: number;
  maxSeverity: Severity | null;
  riskScore: number;
  lastSeen: string;
}

export interface HostTimeline {
  hostId: string;
  tau?: number;
  points: {
    ts: string;
    eventUid: string;
    ensemble: number;
    isAnomaly: boolean;
    eventCode: string;
    processName: string | null;
    severity?: Severity | null;
  }[];
  alerts: AlertSummary[];
}

export interface ModelInfo {
  modelId: string;
  track: Track;
  family: string;
  supervised: boolean;
  tau: number | null;
  policy: string | null;
  status: string;
  reason: string | null;
  weights?: Record<string, number> | null;
}

export interface ModelsResponse {
  runId: string | null;
  contractVersion: string | null;
  synthetic: boolean;
  importedAt: string | null;
  models: ModelInfo[];
}

export interface MetricValue {
  mean: number | null;
  std: number | null;
  status: 'OK' | 'N/A';
  reason?: string | null;
}

export interface MetricsRow {
  modelId: string;
  nSeeds: number;
  status: string;
  reason: string | null;
  metrics: Record<string, MetricValue>;
}

export interface PerTechniqueRow {
  techniqueId: string;
  name?: string;
  recall: number | null;
  detected: number;
  total: number;
  leakageFlag?: boolean;
}

export interface MetricsResponse {
  scenario: string;
  variant: string;
  policy: string;
  metricNames: string[];
  rows: MetricsRow[];
  perTechnique?: PerTechniqueRow[];
}

export interface CurveSeries {
  modelId: string;
  type: 'roc' | 'pr';
  points: [number, number][];
  auc?: number | null;
}

export interface CurvesResponse {
  series: CurveSeries[];
}

export interface ConfusionRow {
  threshold: number;
  tp: number;
  fp: number;
  tn: number;
  fn: number;
  precision: number | null;
  recall: number | null;
  f1: number | null;
  fpr: number | null;
}

export interface ConfusionGrid {
  modelId: string;
  tau: number | null;
  rows: ConfusionRow[];
}

export interface AblationRow {
  scenario: string;
  config: string;
  auc_pr: number | null;
  f1: number | null;
  recall: number | null;
}

export interface AblationResponse {
  rows: AblationRow[];
}

export interface HeatmapCell {
  tactic: string;
  techniqueId: string;
  name: string;
  count: number;
  detected?: number;
  missed?: number;
  recall?: number | null;
  leakageFlag?: boolean;
  url?: string;
}

export interface Heatmap {
  mode: 'count' | 'coverage';
  tactics: string[];
  cells: HeatmapCell[];
  note?: string;
}

export interface Injection {
  attackScenarioId: string;
  techniqueId: string;
  targetHostId: string;
  simTime: string;
  eventUids: string[];
}

export interface ReplaySession {
  id: string;
  owner: string;
  scenario: string;
  track: Track;
  speed: number;
  scoringMode: ScoringMode;
  state: ReplayState;
  cursor: number;
  total: number;
  progress: number;
  simTime: string | null;
  createdAt: string;
  injections: Injection[];
}

export interface AttackLibraryItem {
  attackScenarioId: string;
  techniqueId: string;
  name: string;
  tactic: string;
  descriptionVi: string;
  eventCount: number;
}

export interface UploadJob {
  id: string;
  owner: string;
  fileName: string;
  track: Track;
  state: UploadState;
  totalRows: number;
  validRows: number;
  invalidRows: number;
  processedRows: number;
  progress: number;
  scenario: string;
  errors: { row: number; field: string; reason: string }[];
  unknownColumns: string[];
  reason: string | null;
  createdAt: string;
  finishedAt: string | null;
}

export interface BenchSplit {
  n_events: number;
  n_pos: number;
  n_hosts: number;
  ts_min: string | null;
  ts_max: string | null;
  dup_rate?: number | null;
}

export interface BenchStats {
  sources: {
    source_dataset: string;
    track: Track;
    scenario: string;
    license?: string;
    url?: string;
    splits: Record<string, BenchSplit>;
    label_classes?: Record<string, number>;
    event_categories?: Record<string, number>;
  }[];
  injected?: { n_events: number; techniques: string[] };
}

export interface LeakageReport {
  checks: { id: string; result: 'PASS' | 'WARN' | 'FAIL'; detail: string }[];
  verdict: 'PASS' | 'WARN' | 'FAIL';
  reviewed_by: string | null;
  adversarial_auc?: { mean: number; std: number } | null;
  top_features?: string[];
  sample_techniques?: { file: string; technique_id: string }[];
}

export interface AdminUser {
  id: string;
  username: string;
  role: Role;
  enabled: boolean;
  locked: boolean;
  lockedUntil: string | null;
  createdAt: string;
}

export interface ArtifactImport {
  id: string;
  runId: string;
  sha256: string;
  contractVersion: string;
  status: ImportStatus;
  active: boolean;
  counts: Record<string, number>;
  error: string | null;
  createdAt: string;
  finishedAt: string | null;
}

export interface AvailableArtifact {
  runId: string;
  path: string;
  contractVersion: string;
  synthetic: boolean;
  alreadyImported: boolean;
}

export interface AuditEntry {
  id: string;
  ts: string;
  actor: string;
  action: string;
  target: string | null;
  before: unknown;
  after: unknown;
  ip: string | null;
  traceId: string | null;
}

export interface Settings {
  b1: number;
  b2: number;
  b3: number;
  groupingWindowSeconds: number;
  updatedAt: string | null;
  updatedBy: string | null;
}

export interface SystemStatus {
  ml: { status: 'UP' | 'DOWN'; runId: string | null; latencyMs: number | null };
  llm: { configured: boolean; provider: string | null };
  activeRunId: string | null;
  synthetic: boolean;
  serverTime: string;
}

export interface LiveEvent {
  eventUid: string;
  ts: string;
  hostId: string;
  scenario: string;
  ensemble: number | null;
  isAnomaly: boolean;
  scoreSource: ScoreSource;
  scoreStatus: string;
}

export interface EventsMessage {
  batch: LiveEvent[];
}

export interface AlertsMessage {
  type: 'CREATED' | 'UPDATED';
  alert: AlertSummary;
}

export interface ReplayMessage {
  session: ReplaySession;
  latencyMs: number;
  missedInjected: string[];
}
