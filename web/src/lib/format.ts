export const VN_OFFSET_MINUTES = 7 * 60;

function pad(n: number, width = 2): string {
  return String(n).padStart(width, '0');
}

/** Date đã dịch +7h; đọc bằng getUTC* để ra giờ Việt Nam không phụ thuộc múi giờ máy */
function toVnShifted(iso: string): Date | null {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  return new Date(d.getTime() + VN_OFFSET_MINUTES * 60_000);
}

/** Giờ Việt Nam (UTC+07:00): dd/MM/yyyy HH:mm:ss */
export function formatTs(iso: string | null | undefined, withSeconds = true): string {
  if (!iso) return '—';
  const v = toVnShifted(iso);
  if (!v) return '—';
  const date = `${pad(v.getUTCDate())}/${pad(v.getUTCMonth() + 1)}/${v.getUTCFullYear()}`;
  const time = `${pad(v.getUTCHours())}:${pad(v.getUTCMinutes())}`;
  return withSeconds ? `${date} ${time}:${pad(v.getUTCSeconds())}` : `${date} ${time}`;
}

export function formatTimeShort(iso: string | null | undefined): string {
  if (!iso) return '—';
  const v = toVnShifted(iso);
  if (!v) return '—';
  return `${pad(v.getUTCHours())}:${pad(v.getUTCMinutes())}:${pad(v.getUTCSeconds())}`;
}

/** Nhãn trục biểu đồ (giờ VN) từ epoch ms */
export function formatAxisTime(ms: number): string {
  const v = new Date(ms + VN_OFFSET_MINUTES * 60_000);
  return `${pad(v.getUTCDate())}/${pad(v.getUTCMonth() + 1)} ${pad(v.getUTCHours())}:${pad(v.getUTCMinutes())}`;
}

/** Chuỗi UTC cho tooltip */
export function formatUtc(iso: string | null | undefined): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return `${d.toISOString().replace('T', ' ').replace(/\.\d{3}Z$/, '')} UTC`;
}

/** ISO UTC → giá trị cho <input type="datetime-local"> theo giờ VN */
export function isoToVnInput(iso: string | null | undefined): string {
  if (!iso) return '';
  const v = toVnShifted(iso);
  if (!v) return '';
  return `${v.getUTCFullYear()}-${pad(v.getUTCMonth() + 1)}-${pad(v.getUTCDate())}T${pad(v.getUTCHours())}:${pad(v.getUTCMinutes())}`;
}

/** Giá trị <input type="datetime-local"> (giờ VN) → ISO UTC */
export function vnInputToIso(value: string): string | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(value);
  if (!m) return null;
  const [y, mo, d, h, mi] = m.slice(1).map(Number);
  const utcMs = Date.UTC(y, mo - 1, d, h, mi) - VN_OFFSET_MINUTES * 60_000;
  return new Date(utcMs).toISOString();
}

const intFmt = new Intl.NumberFormat('vi-VN');

export function formatInt(n: number | null | undefined): string {
  if (n === null || n === undefined || Number.isNaN(n)) return '—';
  return intFmt.format(n);
}

export function formatScore(n: number | null | undefined, digits = 4): string {
  if (n === null || n === undefined || Number.isNaN(n)) return '—';
  return n.toFixed(digits);
}

export function formatPercent(n: number | null | undefined, digits = 1): string {
  if (n === null || n === undefined || Number.isNaN(n)) return '—';
  return `${(n * 100).toFixed(digits)}%`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KiB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MiB`;
}

export function mitreUrl(techniqueId: string): string {
  return `https://attack.mitre.org/techniques/${techniqueId.replace('.', '/')}/`;
}
