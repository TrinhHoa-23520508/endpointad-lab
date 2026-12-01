import type { AblationResponse, BenchStats, LeakageReport } from '@/api/types';

export const BENCH_STATS: BenchStats = {
  sources: [
    {
      source_dataset: 'lmd2023',
      track: 'W',
      scenario: 'T1',
      license: 'CC BY 4.0',
      url: 'https://example.org/lmd-2023',
      splits: {
        train: { n_events: 289_400, n_pos: 3_120, n_hosts: 14, ts_min: '2026-11-14T00:00:00Z', ts_max: '2026-11-17T23:59:59Z' },
        val: { n_events: 96_200, n_pos: 1_010, n_hosts: 14, ts_min: '2026-11-18T00:00:00Z', ts_max: '2026-11-19T23:59:59Z' },
        test: { n_events: 96_513, n_pos: 1_204, n_hosts: 14, ts_min: '2026-11-20T00:00:00Z', ts_max: '2026-11-22T23:59:59Z' },
      },
      label_classes: { Normal: 477_179, EoRS: 3_102, EoHT: 2_233 },
    },
    {
      source_dataset: 'beth',
      track: 'L',
      scenario: 'T2',
      license: 'Kaggle – nghiên cứu',
      url: 'https://example.org/beth',
      splits: {
        train: { n_events: 763_144, n_pos: 0, n_hosts: 8, ts_min: '2026-11-10T00:00:00Z', ts_max: '2026-11-14T00:00:00Z' },
        val: { n_events: 188_967, n_pos: 0, n_hosts: 4, ts_min: '2026-11-14T00:00:00Z', ts_max: '2026-11-16T00:00:00Z' },
        test: { n_events: 188_967, n_pos: 158_432, n_hosts: 10, ts_min: '2026-11-18T00:00:00Z', ts_max: '2026-11-21T00:00:00Z' },
      },
      label_classes: { benign: 1_011_686, evil: 158_432 },
    },
  ],
  injected: { n_events: 412, techniques: ['T1003.001', 'T1059.001', 'T1547.001', 'T1218.011', 'T1021.002', 'T1548.002'] },
};

export const LEAKAGE: LeakageReport = {
  checks: [
    { id: 'split_disjoint', result: 'PASS', detail: 'Không có event_uid/host chung giữa train/val/test' },
    { id: 'forbidden_features', result: 'PASS', detail: 'Không đặc trưng nào thuộc danh sách cấm (BR-03)' },
    { id: 'calibration_val_only', result: 'PASS', detail: 'ECDF/τ chỉ đọc validation' },
    { id: 'injection_test_only', result: 'PASS', detail: 'Sự kiện cấy chỉ ở test; technique không có trong train/val' },
    { id: 'adversarial_auc', result: 'WARN', detail: 'AUC cấy/nền = 0,81 – đặc trưng thời gian phân biệt mạnh' },
  ],
  verdict: 'WARN',
  reviewed_by: null,
  adversarial_auc: { mean: 0.8132, std: 0.0141 },
  top_features: ['hour_of_day', 'dt_prev_event_s', 'proc_rarity_host'],
  sample_techniques: [
    { file: 'Credential Access/CA_lsass_procdump.evtx', technique_id: 'T1003.001' },
    { file: 'Execution/EXEC_powershell_enc.evtx', technique_id: 'T1059.001' },
    { file: 'Persistence/PERS_run_key.evtx', technique_id: 'T1547.001' },
    { file: 'Lateral Movement/LM_admin_share.evtx', technique_id: 'T1021.002' },
  ],
};

export const DATASHEET = `# Datasheet – EndpointAD Lab benchmark (bản demo tổng hợp)

> **Lưu ý:** artifact demo được sinh **tổng hợp** theo đúng hợp đồng dữ liệu; không chứa log thô thật.

## Động cơ
Đánh giá có kiểm soát các mô hình phát hiện bất thường trên log endpoint Windows (Sysmon) và Linux (eBPF).

## Thành phần
| Nguồn | Track | Kịch bản | Giấy phép |
|---|---|---|---|
| LMD-2023 | W | T1 | CC BY 4.0 |
| BETH | L | T2 | Nghiên cứu |
| EVTX-ATTACK-SAMPLES | W | T3 (cấy) | GPL-3.0 |

## Tiền xử lý
- Chuẩn hóa về schema \`endpoint_event\` (DR-01), ẩn danh \`host_id\`, \`user\` bằng HMAC.
- Chia theo thời gian (T1) và theo host gốc (T2); sự kiện cấy chỉ ở test.

## Hạn chế
1. Không suy rộng sang môi trường doanh nghiệp.
2. Kịch bản T3 là cấy nhân tạo – có thể có tín hiệu rò rỉ thời gian (xem kiểm tra rò rỉ).

<script>alert('HTML thô bị bỏ qua')</script>
`;

export const ABLATION: AblationResponse = {
  rows: ['T1', 'T2', 'T3'].flatMap((scenario) => {
    const d = scenario === 'T2' ? -0.12 : scenario === 'T3' ? -0.05 : 0;
    const models = scenario === 'T2' ? ['iforest', 'pca', 'deeplog'] : ['xgb', 'rf', 'iforest', 'deeplog'];
    return [
      ...models.map((m, i) => ({ scenario, config: `single:${m}`, auc_pr: 0.84 - i * 0.07 + d, f1: 0.8 - i * 0.08 + d, recall: 0.76 - i * 0.06 + d })),
      { scenario, config: 'ensemble:uniform', auc_pr: 0.85 + d, f1: 0.82 + d, recall: 0.79 + d },
      { scenario, config: 'ensemble:optimal', auc_pr: 0.88 + d, f1: 0.84 + d, recall: 0.8 + d },
      ...models.map((m, i) => ({ scenario, config: `loo:-${m}`, auc_pr: 0.86 - (i === 0 ? 0.05 : 0.01) + d, f1: 0.82 - (i === 0 ? 0.04 : 0.01) + d, recall: i === 3 ? null : 0.78 + d })),
    ];
  }),
};
