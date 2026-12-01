import { useMutation, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, Bot, RefreshCw, Sparkles } from 'lucide-react';
import { useEffect, useState } from 'react';
import { alertsApi } from '@/api/endpoints';
import { ApiError, describeError } from '@/api/errors';
import type { AlertDetail, LlmExplanation } from '@/api/types';
import { useHasRole } from '@/auth/AuthContext';
import { TimeText } from '@/components/TimeText';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { LOW_FAITHFULNESS } from '@/lib/constants';
import { formatPercent } from '@/lib/format';

/** Đếm ngược theo Retry-After (FR-XAI-003) */
function useCountdown(deadline: number | null): number {
  const [left, setLeft] = useState(0);
  useEffect(() => {
    if (!deadline) return;
    const tick = () => Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
    setLeft(tick());
    const id = setInterval(() => {
      const l = tick();
      setLeft(l);
      if (l === 0) clearInterval(id);
    }, 500);
    return () => clearInterval(id);
  }, [deadline]);
  return left;
}

function Explanation({ llm }: { llm: LlmExplanation }) {
  const low = llm.lowFaithfulness || llm.faithfulness < LOW_FAITHFULNESS;
  return (
    <div className="space-y-3 text-sm">
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge tone={low ? 'warning' : 'success'}>Bám sát SHAP: {formatPercent(llm.faithfulness, 0)}</Badge>
        {llm.cached && <Badge>Đã lưu cache</Badge>}
        <Badge>{llm.llmModel}</Badge>
        <Badge>prompt {llm.promptVersion}</Badge>
      </div>
      {low && (
        <p role="note" className="flex items-start gap-2 rounded border border-warning/60 bg-warning/10 px-3 py-2 text-xs">
          <AlertTriangle size={14} className="mt-0.5 shrink-0 text-warning" aria-hidden />
          Diễn giải có thể không bám sát – ít đặc trưng được trích dẫn nằm trong top-5 SHAP. Hãy dựa vào biểu đồ SHAP.
        </p>
      )}
      <p className="leading-relaxed">{llm.summary}</p>
      {llm.reasons.length > 0 && (
        <div>
          <h4 className="text-xs font-semibold text-muted">Lý do</h4>
          <ul className="ml-5 list-disc space-y-0.5">
            {llm.reasons.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </div>
      )}
      {llm.suggestedActions.length > 0 && (
        <div>
          <h4 className="text-xs font-semibold text-muted">Hành động đề xuất</h4>
          <ul className="ml-5 list-disc space-y-0.5">
            {llm.suggestedActions.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </div>
      )}
      {llm.citedFeatures.length > 0 && (
        <div className="flex flex-wrap items-center gap-1 text-xs text-muted">
          Đặc trưng trích dẫn:
          {llm.citedFeatures.map((f) => (
            <code key={f} className="rounded bg-elevated px-1 font-mono">
              {f}
            </code>
          ))}
        </div>
      )}
      {llm.createdAt && (
        <p className="text-[11px] text-muted">
          Tạo lúc <TimeText iso={llm.createdAt} />. LLM chỉ diễn giải, không quyết định nhãn (BR-09).
        </p>
      )}
    </div>
  );
}

/** FR-XAI-003/004: diễn giải LLM (cache hoặc theo yêu cầu, ANALYST+) */
export function LlmCard({ alert }: { alert: AlertDetail }) {
  const canRequest = useHasRole('ANALYST');
  const queryClient = useQueryClient();
  const [retryDeadline, setRetryDeadline] = useState<number | null>(null);
  const countdown = useCountdown(retryDeadline);
  const mutation = useMutation({
    mutationFn: (force: boolean) => alertsApi.explainLlm(alert.id, force),
    meta: { silent: true },
    onSuccess: (llm) => {
      queryClient.setQueryData<AlertDetail>(['alert', alert.id], (old) => (old ? { ...old, llm } : old));
    },
    onError: (err) => {
      if (err instanceof ApiError && err.code === 'LLM_QUOTA_EXCEEDED') setRetryDeadline(Date.now() + (err.retryAfterSeconds ?? 60) * 1000);
    },
  });
  const llm = mutation.data ?? alert.llm;
  const error = mutation.error;
  const disabled = mutation.isPending || countdown > 0;

  return (
    <div className="flex h-full flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="flex items-center gap-1.5 text-sm font-semibold">
          <Bot size={16} aria-hidden /> Diễn giải LLM
        </h3>
        {canRequest && (
          <Button size="sm" variant={llm ? 'ghost' : 'primary'} disabled={disabled} onClick={() => mutation.mutate(!!llm)}>
            {llm ? <RefreshCw size={14} aria-hidden /> : <Sparkles size={14} aria-hidden />}
            {mutation.isPending ? 'Đang tạo…' : countdown > 0 ? `Thử lại sau ${countdown}s` : llm ? 'Tạo lại' : 'Tạo diễn giải'}
          </Button>
        )}
      </div>
      {error && (
        <div role="alert" className="rounded border border-danger/50 bg-danger/10 px-3 py-2 text-xs">
          {describeError(error)}
          {error instanceof ApiError && error.code !== 'LLM_QUOTA_EXCEEDED' && (
            <Button size="sm" variant="ghost" className="ml-2" onClick={() => mutation.mutate(!!llm)}>
              Thử lại
            </Button>
          )}
        </div>
      )}
      {llm ? (
        <Explanation llm={llm} />
      ) : (
        !error && (
          <p className="text-sm text-muted">
            Chưa có diễn giải cho cảnh báo này.{' '}
            {canRequest ? 'Bấm “Tạo diễn giải” để gọi LLM (≤ 10 lần/phút).' : 'Cần vai trò ANALYST để yêu cầu diễn giải mới.'}
          </p>
        )
      )}
    </div>
  );
}
