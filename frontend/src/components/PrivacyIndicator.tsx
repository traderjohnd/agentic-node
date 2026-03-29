import { Shield, ShieldAlert, ShieldCheck, ChevronDown, ChevronUp } from 'lucide-react';
import { useState } from 'react';

interface PrivacyReport {
  tier: string;
  pii_count: number;
  pii_types: string[];
  data_sent_externally: boolean;
}

interface PrivacyIndicatorProps {
  report: PrivacyReport | null;
}

export default function PrivacyIndicator({ report }: PrivacyIndicatorProps) {
  const [expanded, setExpanded] = useState(false);

  if (!report) return null;

  const isLocal = !report.data_sent_externally;

  return (
    <div
      className={`rounded-lg border px-3 py-2 text-xs cursor-pointer transition-colors ${
        isLocal
          ? 'bg-green-900/20 border-green-500/30 text-green-300'
          : 'bg-yellow-900/20 border-yellow-500/30 text-yellow-300'
      }`}
      onClick={() => setExpanded(!expanded)}
    >
      <div className="flex items-center gap-2">
        {isLocal ? (
          <ShieldCheck className="w-4 h-4" />
        ) : (
          <ShieldAlert className="w-4 h-4" />
        )}
        <span className="font-medium">
          {isLocal
            ? 'Fully Local - No data left your Node'
            : `Cloud Enhanced - ${report.pii_count} PII items anonymized`}
        </span>
        {!isLocal && (
          expanded ? <ChevronUp className="w-3 h-3 ml-auto" /> : <ChevronDown className="w-3 h-3 ml-auto" />
        )}
      </div>

      {expanded && !isLocal && report.pii_types.length > 0 && (
        <div className="mt-2 pl-6 space-y-1">
          <p className="text-yellow-400/80">Anonymized PII types:</p>
          <div className="flex flex-wrap gap-1">
            {report.pii_types.map((type, i) => (
              <span key={i} className="bg-yellow-500/20 px-2 py-0.5 rounded text-yellow-200">
                {type}
              </span>
            ))}
          </div>
          <p className="text-yellow-400/60 mt-1">
            Data was sanitized before sending to {report.tier} LLM.
            Original values were restored locally after response.
          </p>
        </div>
      )}
    </div>
  );
}
