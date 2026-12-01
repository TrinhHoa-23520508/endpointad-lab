import type { AttackLibraryItem, ModelInfo } from '@/api/types';

export const TECHNIQUES = [
  { techniqueId: 'T1003.001', name: 'LSASS Memory', tactic: 'Credential Access' },
  { techniqueId: 'T1059.001', name: 'PowerShell', tactic: 'Execution' },
  { techniqueId: 'T1210', name: 'Exploitation of Remote Services', tactic: 'Lateral Movement' },
  { techniqueId: 'T1550.002', name: 'Pass the Hash', tactic: 'Defense Evasion' },
  { techniqueId: 'T1550.003', name: 'Pass the Ticket', tactic: 'Lateral Movement' },
  { techniqueId: 'T1547.001', name: 'Registry Run Keys / Startup Folder', tactic: 'Persistence' },
  { techniqueId: 'T1218.011', name: 'Rundll32', tactic: 'Defense Evasion' },
  { techniqueId: 'T1053.005', name: 'Scheduled Task', tactic: 'Persistence' },
  { techniqueId: 'T1087.002', name: 'Domain Account', tactic: 'Discovery' },
  { techniqueId: 'T1021.002', name: 'SMB/Windows Admin Shares', tactic: 'Lateral Movement' },
  { techniqueId: 'T1548.002', name: 'Bypass User Account Control', tactic: 'Privilege Escalation' },
  { techniqueId: 'T1071.001', name: 'Web Protocols', tactic: 'Command and Control' },
  { techniqueId: 'T1105', name: 'Ingress Tool Transfer', tactic: 'Command and Control' },
  { techniqueId: 'T1566.001', name: 'Spearphishing Attachment', tactic: 'Initial Access' },
  { techniqueId: 'T1560.001', name: 'Archive via Utility', tactic: 'Collection' },
  { techniqueId: 'T1486', name: 'Data Encrypted for Impact', tactic: 'Impact' },
] as const;

export const LINUX_TECHNIQUES = [
  { techniqueId: 'T1059.004', name: 'Unix Shell', tactic: 'Execution' },
  { techniqueId: 'T1105', name: 'Ingress Tool Transfer', tactic: 'Command and Control' },
  { techniqueId: 'T1053.003', name: 'Cron', tactic: 'Persistence' },
] as const;

export const TACTICS = [
  'Initial Access',
  'Execution',
  'Persistence',
  'Privilege Escalation',
  'Defense Evasion',
  'Credential Access',
  'Discovery',
  'Lateral Movement',
  'Collection',
  'Command and Control',
  'Exfiltration',
  'Impact',
];

export const MODEL_REGISTRY: ModelInfo[] = [
  { modelId: 'iforest', track: 'W', family: 'Isolation Forest', supervised: false, tau: 0.962, policy: 'P1', status: 'OK', reason: null },
  { modelId: 'pca', track: 'W', family: 'PCA reconstruction', supervised: false, tau: 0.955, policy: 'P1', status: 'OK', reason: null },
  { modelId: 'rf', track: 'W', family: 'Random Forest', supervised: true, tau: 0.71, policy: 'P1', status: 'OK', reason: null },
  { modelId: 'xgb', track: 'W', family: 'XGBoost', supervised: true, tau: 0.74, policy: 'P1', status: 'OK', reason: null },
  { modelId: 'deeplog', track: 'W', family: 'DeepLog (LSTM)', supervised: false, tau: 0.93, policy: 'P1', status: 'OK', reason: null },
  { modelId: 'lstm_sup', track: 'W', family: 'LSTM giám sát', supervised: true, tau: null, policy: null, status: 'N/A', reason: 'NOT_TRAINED' },
  { modelId: 'ensemble', track: 'W', family: 'Ensemble có trọng số', supervised: false, tau: 0.95, policy: 'P1', status: 'OK', reason: null, weights: { iforest: 0.15, pca: 0.1, rf: 0.25, xgb: 0.35, deeplog: 0.15 } },
  { modelId: 'iforest', track: 'L', family: 'Isolation Forest', supervised: false, tau: 0.97, policy: 'P2', status: 'OK', reason: null },
  { modelId: 'pca', track: 'L', family: 'PCA reconstruction', supervised: false, tau: 0.96, policy: 'P2', status: 'OK', reason: null },
  { modelId: 'deeplog', track: 'L', family: 'DeepLog (LSTM)', supervised: false, tau: 0.94, policy: 'P2', status: 'OK', reason: null },
  { modelId: 'ensemble', track: 'L', family: 'Ensemble có trọng số', supervised: false, tau: 0.96, policy: 'P2', status: 'OK', reason: null, weights: { iforest: 0.5, pca: 0.2, deeplog: 0.3 } },
];

export const ATTACK_LIBRARY: AttackLibraryItem[] = [
  { attackScenarioId: 'evtx_t1003_001_a', techniqueId: 'T1003.001', name: 'LSASS Memory', tactic: 'Credential Access', descriptionVi: 'Đọc bộ nhớ lsass.exe bằng procdump để lấy thông tin xác thực', eventCount: 14 },
  { attackScenarioId: 'evtx_t1059_001_a', techniqueId: 'T1059.001', name: 'PowerShell', tactic: 'Execution', descriptionVi: 'PowerShell ẩn cửa sổ chạy lệnh mã hóa base64', eventCount: 9 },
  { attackScenarioId: 'evtx_t1547_001_a', techniqueId: 'T1547.001', name: 'Registry Run Keys', tactic: 'Persistence', descriptionVi: 'Ghi khóa Run để duy trì khi khởi động', eventCount: 6 },
  { attackScenarioId: 'evtx_t1218_011_a', techniqueId: 'T1218.011', name: 'Rundll32', tactic: 'Defense Evasion', descriptionVi: 'Dùng rundll32 nạp DLL độc hại', eventCount: 7 },
  { attackScenarioId: 'evtx_t1021_002_a', techniqueId: 'T1021.002', name: 'SMB/Admin Shares', tactic: 'Lateral Movement', descriptionVi: 'Di chuyển ngang qua chia sẻ ADMIN$', eventCount: 11 },
  { attackScenarioId: 'evtx_t1548_002_a', techniqueId: 'T1548.002', name: 'Bypass UAC', tactic: 'Privilege Escalation', descriptionVi: 'Vượt UAC qua fodhelper.exe', eventCount: 8 },
];

export const PROCESSES_W = ['svchost.exe', 'explorer.exe', 'chrome.exe', 'powershell.exe', 'cmd.exe', 'rundll32.exe', 'lsass.exe', 'winword.exe', 'procdump.exe', 'wmic.exe', 'schtasks.exe', 'reg.exe'];
export const PROCESSES_L = ['bash', 'sshd', 'cron', 'python3', 'curl', 'wget', 'systemd', 'sh', 'nc'];

export const FEATURE_LABELS: [string, string][] = [
  ['cmd_entropy', 'Entropy dòng lệnh'],
  ['parent_is_office', 'Tiến trình cha là ứng dụng Office'],
  ['num_args', 'Số tham số dòng lệnh'],
  ['proc_rarity_host', 'Độ hiếm của tiến trình trên host'],
  ['hour_of_day', 'Giờ trong ngày'],
  ['target_is_lsass', 'Đích truy cập là lsass.exe'],
  ['has_encoded_flag', 'Có cờ -enc (lệnh mã hóa)'],
  ['dt_prev_event_s', 'Khoảng cách tới sự kiện trước (giây)'],
  ['event_code_freq', 'Tần suất mã sự kiện'],
];
