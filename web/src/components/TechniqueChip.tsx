import { ExternalLink } from 'lucide-react';
import { Link } from 'react-router-dom';
import { mitreUrl } from '@/lib/format';
import { scopeSearch, getLastScope } from '@/hooks/useScope';

interface TechniqueChipProps {
  techniqueId: string;
  name?: string;
  /** Bấm chip mở danh sách cảnh báo lọc theo technique */
  linkToAlerts?: boolean;
}

export function TechniqueChip({ techniqueId, name, linkToAlerts = true }: TechniqueChipProps) {
  const label = (
    <span className="font-mono text-xs" title={name}>
      {techniqueId}
    </span>
  );
  return (
    <span className="inline-flex items-center gap-1 rounded border border-border bg-elevated px-1.5 py-0.5">
      {linkToAlerts ? (
        <Link
          to={{ pathname: '/alerts', search: scopeSearch(getLastScope(), { technique: techniqueId }) }}
          className="hover:underline"
          aria-label={`Cảnh báo có technique ${techniqueId}${name ? ` (${name})` : ''}`}
        >
          {label}
        </Link>
      ) : (
        label
      )}
      <a
        href={mitreUrl(techniqueId)}
        target="_blank"
        rel="noopener noreferrer"
        className="text-muted hover:text-primary"
        aria-label={`Mở ${techniqueId} trên MITRE ATT&CK`}
      >
        <ExternalLink size={11} aria-hidden />
      </a>
    </span>
  );
}
