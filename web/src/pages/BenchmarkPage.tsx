import { useQuery } from '@tanstack/react-query';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { benchmarkApi } from '@/api/endpoints';
import type { BenchSplit, LeakageReport } from '@/api/types';
import { DataState } from '@/components/DataState';
import { NaValue } from '@/components/NaValue';
import { PageHeader } from '@/components/PageHeader';
import { TechniqueChip } from '@/components/TechniqueChip';
import { TimeText } from '@/components/TimeText';
import { Badge } from '@/components/ui/Badge';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { formatInt, formatPercent, formatScore } from '@/lib/format';

const VERDICT_TONE = { PASS: 'success', WARN: 'warning', FAIL: 'danger' } as const;
const VERDICT_LABEL = { PASS: 'ĐẠT', WARN: 'CẢNH BÁO', FAIL: 'KHÔNG ĐẠT' };
const SPLITS = ['train', 'val', 'test'];

function SplitCells({ s }: { s: BenchSplit | undefined }) {
  if (!s)
    return (
      <td className="px-3 py-2" colSpan={4}>
        <NaValue reason="NO_DATA" />
      </td>
    );
  return (
    <>
      <td className="px-3 py-2 text-right tabular-nums">{formatInt(s.n_events)}</td>
      <td className="px-3 py-2 text-right tabular-nums">{s.n_events > 0 ? formatPercent(s.n_pos / s.n_events, 2) : <NaValue reason="ZERO_DENOMINATOR" />}</td>
      <td className="px-3 py-2 text-right tabular-nums">{formatInt(s.n_hosts)}</td>
      <td className="px-3 py-2 text-xs">
        <TimeText iso={s.ts_min} withSeconds={false} /> → <TimeText iso={s.ts_max} withSeconds={false} />
      </td>
    </>
  );
}

function LeakageCard({ report }: { report: LeakageReport }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-sm">Kết luận rò rỉ:</span>
        <Badge tone={VERDICT_TONE[report.verdict]} className="px-3 py-1 text-sm">
          {report.verdict} – {VERDICT_LABEL[report.verdict]}
        </Badge>
        {report.adversarial_auc && (
          <span className="text-sm text-muted">
            AUC adversarial: {formatScore(report.adversarial_auc.mean)} ± {formatScore(report.adversarial_auc.std)} (PASS ≤ 0,75 &lt; WARN ≤ 0,90 &lt; FAIL)
          </span>
        )}
        <span className="text-xs text-muted">Người duyệt: {report.reviewed_by ?? 'chưa duyệt (MAN)'}</span>
      </div>
      <table className="w-full text-sm">
        <thead className="border-b border-border text-left text-xs text-muted">
          <tr>
            <th className="py-1.5">Kiểm tra</th>
            <th className="py-1.5">Kết quả</th>
            <th className="py-1.5">Chi tiết</th>
          </tr>
        </thead>
        <tbody>
          {report.checks.map((c) => (
            <tr key={c.id} className="border-b border-border/60">
              <td className="py-1.5 font-mono text-xs">{c.id}</td>
              <td className="py-1.5">
                <Badge tone={VERDICT_TONE[c.result]}>{c.result}</Badge>
              </td>
              <td className="py-1.5 text-xs">{c.detail}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {report.top_features && report.top_features.length > 0 && (
        <p className="text-xs text-muted">Đặc trưng phân biệt nhất (adversarial): {report.top_features.join(', ')}</p>
      )}
      {report.sample_techniques && report.sample_techniques.length > 0 && (
        <div>
          <h4 className="mb-1 text-xs font-semibold text-muted">Tệp mẫu → technique</h4>
          <ul className="grid gap-1 text-xs sm:grid-cols-2">
            {report.sample_techniques.map((s) => (
              <li key={s.file} className="flex items-center gap-2">
                <TechniqueChip techniqueId={s.technique_id} linkToAlerts={false} />
                <span className="truncate font-mono">{s.file}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export default function BenchmarkPage() {
  const stats = useQuery({ queryKey: ['bench-stats'], queryFn: benchmarkApi.stats });
  const leakage = useQuery({ queryKey: ['bench-leakage'], queryFn: benchmarkApi.leakage });
  const datasheet = useQuery({ queryKey: ['bench-datasheet'], queryFn: benchmarkApi.datasheet });
  const split = useQuery({ queryKey: ['bench-split'], queryFn: benchmarkApi.split });

  return (
    <div className="space-y-4">
      <PageHeader title="Benchmark" description="Thống kê nguồn dữ liệu, cách chia tập, datasheet và kiểm tra rò rỉ" />
      <Card>
        <CardHeader title="Thống kê theo nguồn và split" description="Từ bench_stats.json; tỷ lệ dương = n_pos / n_events" />
        <DataState isLoading={stats.isLoading} error={stats.error} onRetry={() => void stats.refetch()} isEmpty={stats.data?.sources.length === 0}>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-sm">
              <thead className="border-b border-border text-left text-xs text-muted">
                <tr>
                  <th className="px-3 py-2">Nguồn</th>
                  <th className="px-3 py-2">Kịch bản / track</th>
                  <th className="px-3 py-2">Split</th>
                  <th className="px-3 py-2 text-right">Sự kiện</th>
                  <th className="px-3 py-2 text-right">Tỷ lệ dương</th>
                  <th className="px-3 py-2 text-right">Host</th>
                  <th className="px-3 py-2">Khoảng thời gian</th>
                </tr>
              </thead>
              <tbody>
                {stats.data?.sources.flatMap((src) =>
                  SPLITS.map((sp, i) => (
                    <tr key={`${src.source_dataset}-${src.scenario}-${sp}`} className={i === SPLITS.length - 1 ? 'border-b border-border' : ''}>
                      {i === 0 && (
                        <td className="px-3 py-2 align-top" rowSpan={SPLITS.length}>
                          <div className="font-medium">{src.source_dataset}</div>
                          {src.license && <div className="text-[11px] text-muted">Giấy phép: {src.license}</div>}
                          {src.url && (
                            <a href={src.url} target="_blank" rel="noopener noreferrer" className="text-[11px] text-primary hover:underline">
                              Nguồn
                            </a>
                          )}
                          {src.label_classes && (
                            <div className="mt-1 text-[11px] text-muted">
                              {Object.entries(src.label_classes)
                                .map(([k, v]) => `${k}: ${formatInt(v)}`)
                                .join(' · ')}
                            </div>
                          )}
                        </td>
                      )}
                      {i === 0 && (
                        <td className="px-3 py-2 align-top" rowSpan={SPLITS.length}>
                          {src.scenario} / {src.track}
                          {split.data?.[src.scenario] && <div className="text-[11px] text-muted">Chia: {split.data[src.scenario].method}</div>}
                        </td>
                      )}
                      <td className="px-3 py-2">{sp}</td>
                      <SplitCells s={src.splits[sp]} />
                    </tr>
                  )),
                )}
              </tbody>
            </table>
          </div>
          {stats.data?.injected && (
            <CardBody className="flex flex-wrap items-center gap-2 border-t border-border text-xs">
              Sự kiện cấy (T3): <b>{formatInt(stats.data.injected.n_events)}</b> · technique:
              {stats.data.injected.techniques.map((t) => (
                <TechniqueChip key={t} techniqueId={t} linkToAlerts={false} />
              ))}
            </CardBody>
          )}
        </DataState>
      </Card>
      <Card>
        <CardHeader title="Kiểm tra rò rỉ" description="leakage_report.json" />
        <CardBody>
          <DataState isLoading={leakage.isLoading} error={leakage.error} onRetry={() => void leakage.refetch()}>
            {leakage.data && <LeakageCard report={leakage.data} />}
          </DataState>
        </CardBody>
      </Card>
      <Card>
        <CardHeader title="Datasheet" description="datasheet.md – hiển thị đã lọc, không cho HTML thô" />
        <CardBody>
          <DataState isLoading={datasheet.isLoading} error={datasheet.error} isEmpty={!datasheet.data?.markdown} emptyTitle="Chưa có datasheet">
            <article className="prose-md max-w-none text-sm">
              <ReactMarkdown remarkPlugins={[remarkGfm]} skipHtml>
                {datasheet.data?.markdown ?? ''}
              </ReactMarkdown>
            </article>
          </DataState>
        </CardBody>
      </Card>
    </div>
  );
}
