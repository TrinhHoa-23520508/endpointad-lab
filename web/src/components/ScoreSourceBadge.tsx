import { Archive, CircleSlash, Zap } from 'lucide-react';
import type { ScoreSource } from '@/api/types';
import { SCORE_SOURCE_HINT, SCORE_SOURCE_LABEL } from '@/lib/constants';
import { Tooltip } from './ui/Tooltip';

const ICON = { ONLINE: Zap, PRECOMPUTED: Archive, UNSCORED: CircleSlash };

export function ScoreSourceBadge({ source }: { source: ScoreSource | null | undefined }) {
  if (!source) return <span className="text-muted">—</span>;
  const Icon = ICON[source];
  return (
    <Tooltip content={SCORE_SOURCE_HINT[source]}>
      <span tabIndex={0} className="inline-flex items-center gap-1 text-xs text-muted">
        <Icon size={12} aria-hidden />
        {SCORE_SOURCE_LABEL[source]}
      </span>
    </Tooltip>
  );
}
