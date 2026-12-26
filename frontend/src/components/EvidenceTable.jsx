import { Badge } from "./UI.jsx";
import { formatCrore, formatFiscalYear, formatStatusLabel } from "../utils/format.js";

/**
 * Consistent reusable source provenance & evidence table across Anomaly, Data Quality,
 * and Investigation detail views. Never fabricates sources or exposes local paths.
 */
export default function EvidenceTable({ items = [], emptyMessage = "No evidence provenance records available." }) {
  if (!items.length) {
    return <div className="py-4 text-xs text-slate-500">{emptyMessage}</div>;
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[700px] border-collapse text-left text-xs">
        <thead>
          <tr className="border-b border-slate-200 text-slate-500">
            <th className="py-2 pr-3 font-medium">Field / Year</th>
            <th className="py-2 pr-3 text-right font-medium">Original</th>
            <th className="py-2 pr-3 text-right font-medium">Corrected</th>
            <th className="py-2 pr-3 text-right font-medium">Selected</th>
            <th className="py-2 pr-3 font-medium">Correction</th>
            <th className="py-2 pr-3 font-medium">Verification</th>
            <th className="py-2 font-medium">Source Document</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {items.map((ev) => (
            <tr key={ev.evidence_link_id} className="hover:bg-slate-50">
              <td className="py-1.5 pr-3 font-medium text-slate-800">
                {ev.field} ({formatFiscalYear(ev.input_year)})
                <div className="text-[10px] font-normal text-slate-400">{ev.financial_units || "INR crore"}</div>
              </td>
              <td className="py-1.5 pr-3 text-right tabular-nums">{formatCrore(ev.original_extracted_value)}</td>
              <td className="py-1.5 pr-3 text-right tabular-nums">
                {ev.field_corrected ? formatCrore(ev.corrected_value) : <span className="text-slate-400">—</span>}
              </td>
              <td className="py-1.5 pr-3 text-right tabular-nums">{formatCrore(ev.selected_calculation_value)}</td>
              <td className="py-1.5 pr-3 font-mono text-[11px] text-slate-600">
                {ev.correction_ids ? ev.correction_ids : <span className="text-slate-400">—</span>}
              </td>
              <td className="py-1.5 pr-3">
                <Badge tone={ev.field_corrected || ev.field_verified ? "positive" : "neutral"}>
                  {formatStatusLabel(ev.verification_status)}
                </Badge>
              </td>
              <td className="py-1.5">
                {ev.source_url ? (
                  <a
                    href={ev.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-blue-700 hover:underline"
                  >
                    Source{ev.page_reference ? ` (p.${ev.page_reference})` : ""}
                  </a>
                ) : (
                  <span className="text-slate-400">{formatStatusLabel(ev.source_availability_status)}</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
