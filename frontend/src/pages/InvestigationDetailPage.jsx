import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client.js";
import EvidenceTable from "../components/EvidenceTable.jsx";
import { Badge, PageHeader, SectionCard, StatePanel } from "../components/UI.jsx";
import {
  INVESTIGATION_DISPOSITIONS,
  INVESTIGATION_STATUSES,
  formatFiscalYear,
  formatScore,
  formatStatusLabel,
} from "../utils/format.js";

export default function InvestigationDetailPage() {
  const { investigationId } = useParams();
  const [state, setState] = useState({ loading: true, error: null, detail: null, notes: [], activity: [] });
  const [edit, setEdit] = useState({ review_status: "open", review_disposition: "", title: "", analyst_summary: "" });
  const [saveMsg, setSaveMsg] = useState({ busy: false, ok: null, error: null });
  const [newNote, setNewNote] = useState("");
  const [noteMsg, setNoteMsg] = useState({ busy: false, error: null });
  const [editingNoteId, setEditingNoteId] = useState(null);
  const [editingNoteText, setEditingNoteText] = useState("");

  const loadAll = useCallback(
    async (signal) => {
      const [detail, notes, activity] = await Promise.all([
        api.investigationDetail(investigationId, signal),
        api.investigationNotes(investigationId, signal),
        api.investigationActivity(investigationId, signal),
      ]);
      setState({ loading: false, error: null, detail, notes, activity });
      setEdit({
        review_status: detail.review_status,
        review_disposition: detail.review_disposition || "",
        title: detail.title || "",
        analyst_summary: detail.analyst_summary || "",
      });
    },
    [investigationId]
  );

  useEffect(() => {
    const controller = new AbortController();
    setState((p) => ({ ...p, loading: true, error: null }));
    loadAll(controller.signal).catch((err) => {
      if (err?.name === "AbortError") return;
      setState({ loading: false, error: err, detail: null, notes: [], activity: [] });
    });
    return () => controller.abort();
  }, [loadAll]);

  async function handleSaveReview(e) {
    e.preventDefault();
    if (edit.review_status === "closed" && !edit.review_disposition) {
      setSaveMsg({ busy: false, ok: null, error: "Select a review disposition before closing this investigation." });
      return;
    }
    setSaveMsg({ busy: true, ok: null, error: null });
    try {
      await api.updateInvestigation(investigationId, {
        review_status: edit.review_status,
        review_disposition: edit.review_disposition || null,
        title: edit.title.trim() || null,
        analyst_summary: edit.analyst_summary.trim() || null,
      });
      await loadAll();
      setSaveMsg({ busy: false, ok: "Review state saved.", error: null });
    } catch (err) {
      setSaveMsg({ busy: false, ok: null, error: err.message });
    }
  }

  async function handleArchive() {
    if (!window.confirm("Archive this investigation? Activity history is preserved, and the record becomes read-only.")) {
      return;
    }
    setSaveMsg({ busy: true, ok: null, error: null });
    try {
      await api.archiveInvestigation(investigationId);
      await loadAll();
      setSaveMsg({ busy: false, ok: "Investigation archived.", error: null });
    } catch (err) {
      setSaveMsg({ busy: false, ok: null, error: err.message });
    }
  }

  async function handleAddNote(e) {
    e.preventDefault();
    if (!newNote.trim()) {
      setNoteMsg({ busy: false, error: "Note content cannot be empty." });
      return;
    }
    setNoteMsg({ busy: true, error: null });
    try {
      await api.createNote(investigationId, { content: newNote.trim() });
      setNewNote("");
      await loadAll();
      setNoteMsg({ busy: false, error: null });
    } catch (err) {
      // Preserve draft text on failure
      setNoteMsg({ busy: false, error: err.message });
    }
  }

  async function handleUpdateNote(noteId) {
    if (!editingNoteText.trim()) {
      setNoteMsg({ busy: false, error: "Note content cannot be empty." });
      return;
    }
    setNoteMsg({ busy: true, error: null });
    try {
      await api.updateNote(investigationId, noteId, { content: editingNoteText.trim() });
      setEditingNoteId(null);
      setEditingNoteText("");
      await loadAll();
      setNoteMsg({ busy: false, error: null });
    } catch (err) {
      setNoteMsg({ busy: false, error: err.message });
    }
  }

  async function handleDeleteNote(noteId) {
    if (!window.confirm("Delete this analyst note permanently?")) return;
    setNoteMsg({ busy: true, error: null });
    try {
      await api.deleteNote(investigationId, noteId);
      await loadAll();
      setNoteMsg({ busy: false, error: null });
    } catch (err) {
      setNoteMsg({ busy: false, error: err.message });
    }
  }

  if (state.loading || state.error) {
    return (
      <>
        <PageHeader title={`Investigation: ${investigationId}`} />
        <StatePanel loading={state.loading} error={state.error} />
      </>
    );
  }

  const { detail, notes, activity } = state;
  const ctx = detail.analytical_context;
  const obs = ctx?.observation_summary;
  const anomaly = ctx?.anomaly_detail;
  const quality = ctx?.quality_detail;
  const questions = ctx?.suggested_questions?.items || [];
  const evidenceItems = ctx?.evidence_preview?.items || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title={detail.title || `Investigation ${detail.investigation_id}`}
        subtitle={`ID: ${detail.investigation_id} · Observation: ${detail.observation_id} · Type: ${formatStatusLabel(detail.investigation_type)} · Dataset: ${detail.dataset_version}`}
        actions={
          <>
            <Link
              to="/investigations"
              className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              ← All Investigations
            </Link>
            {obs?.population_status === "scored_candidate" && (
              <Link
                to={`/anomalies/${obs.id}`}
                className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-blue-700 hover:bg-slate-50"
              >
                Open Anomaly Detail
              </Link>
            )}
            {!detail.is_archived && (
              <button
                type="button"
                onClick={handleArchive}
                className="rounded-md border border-rose-300 bg-white px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50"
              >
                Archive
              </button>
            )}
          </>
        }
      />

      {detail.is_archived && (
        <div className="rounded-md border border-slate-300 bg-slate-100 px-4 py-2.5 text-xs text-slate-700">
          This investigation is archived (read-only). Activity history remains preserved.
        </div>
      )}
      {!detail.dataset_version_matches_current && detail.stale_reason && (
        <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
          <strong>Dataset version notice:</strong> {detail.stale_reason}
        </div>
      )}

      {/* User-Authored Review State */}
      <SectionCard
        title="Review State & Disposition (User-Authored)"
        subtitle="Stored locally in SQLite. Never alters DuckDB anomaly scores, primary ranks, or verified source evidence."
      >
        <form onSubmit={handleSaveReview} className="space-y-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label htmlFor="edit-status" className="mb-1 block text-xs font-medium text-slate-600">
                Review Status
              </label>
              <select
                id="edit-status"
                disabled={detail.is_archived}
                value={edit.review_status}
                onChange={(e) => setEdit((p) => ({ ...p, review_status: e.target.value }))}
                className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs disabled:bg-slate-100"
              >
                {INVESTIGATION_STATUSES.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="edit-disp" className="mb-1 block text-xs font-medium text-slate-600">
                Disposition {edit.review_status === "closed" && <span className="text-rose-600">*</span>}
              </label>
              <select
                id="edit-disp"
                disabled={detail.is_archived}
                value={edit.review_disposition}
                onChange={(e) => setEdit((p) => ({ ...p, review_disposition: e.target.value }))}
                className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs disabled:bg-slate-100"
              >
                <option value="">None selected</option>
                {INVESTIGATION_DISPOSITIONS.map((d) => (
                  <option key={d.value} value={d.value}>
                    {d.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="edit-title" className="mb-1 block text-xs font-medium text-slate-600">
                Title
              </label>
              <input
                id="edit-title"
                type="text"
                disabled={detail.is_archived}
                maxLength={200}
                value={edit.title}
                onChange={(e) => setEdit((p) => ({ ...p, title: e.target.value }))}
                className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs disabled:bg-slate-100"
              />
            </div>
          </div>

          <div>
            <label htmlFor="edit-summary" className="mb-1 block text-xs font-medium text-slate-600">
              Analyst Summary
            </label>
            <textarea
              id="edit-summary"
              rows={3}
              disabled={detail.is_archived}
              maxLength={4000}
              value={edit.analyst_summary}
              onChange={(e) => setEdit((p) => ({ ...p, analyst_summary: e.target.value }))}
              placeholder="Summarize review findings and open questions..."
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs disabled:bg-slate-100"
            />
          </div>

          {saveMsg.ok && <div className="text-xs font-medium text-emerald-700">{saveMsg.ok}</div>}
          {saveMsg.error && <div className="text-xs font-medium text-rose-700">{saveMsg.error}</div>}

          {!detail.is_archived && (
            <button
              type="submit"
              disabled={saveMsg.busy}
              className="rounded-md bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {saveMsg.busy ? "Saving..." : "Save Review State"}
            </button>
          )}
        </form>
      </SectionCard>

      {/* Notes & Activity History */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <SectionCard
          title="Analyst Notes (Plain Text, Not Verified Evidence)"
          subtitle={`${notes.length} note(s) recorded`}
        >
          {noteMsg.error && (
            <div className="mb-3 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
              {noteMsg.error}
            </div>
          )}

          <div className="space-y-3">
            {notes.length === 0 && (
              <div className="text-xs text-slate-500">No notes yet.</div>
            )}
            {notes.map((n) => (
              <div key={n.note_id} className="rounded border border-slate-200 bg-slate-50 p-3 text-xs">
                {editingNoteId === n.note_id ? (
                  <div className="space-y-2">
                    <textarea
                      rows={3}
                      maxLength={5000}
                      value={editingNoteText}
                      onChange={(e) => setEditingNoteText(e.target.value)}
                      className="w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                    />
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => handleUpdateNote(n.note_id)}
                        className="rounded bg-blue-600 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-blue-700"
                      >
                        Save Note
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setEditingNoteId(null);
                          setEditingNoteText("");
                        }}
                        className="rounded border border-slate-300 bg-white px-2.5 py-1 text-[11px] text-slate-700"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    <p className="whitespace-pre-wrap text-slate-800">{n.content}</p>
                    <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                      <span>Updated {n.updated_at.replace("T", " ").replace("Z", " UTC")}</span>
                      {!detail.is_archived && (
                        <div className="flex gap-3">
                          <button
                            type="button"
                            onClick={() => {
                              setEditingNoteId(n.note_id);
                              setEditingNoteText(n.content);
                            }}
                            className="font-medium text-blue-700 hover:underline"
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteNote(n.note_id)}
                            className="font-medium text-rose-700 hover:underline"
                          >
                            Delete
                          </button>
                        </div>
                      )}
                    </div>
                  </>
                )}
              </div>
            ))}
          </div>

          {!detail.is_archived && (
            <form onSubmit={handleAddNote} className="mt-4 space-y-2 border-t border-slate-200 pt-3">
              <label htmlFor="new-note" className="block text-xs font-medium text-slate-600">
                Add Note
              </label>
              <textarea
                id="new-note"
                rows={2}
                maxLength={5000}
                value={newNote}
                onChange={(e) => setNewNote(e.target.value)}
                placeholder="Write a plain-text observation or follow-up item..."
                className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
              <button
                type="submit"
                disabled={noteMsg.busy}
                className="rounded-md bg-slate-800 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-900 disabled:opacity-50"
              >
                Add Note
              </button>
            </form>
          )}
        </SectionCard>

        <SectionCard
          title="Activity History"
          subtitle="Transactional log of review changes (not claimed tamper-proof)"
        >
          <div className="max-h-[360px] overflow-y-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-1.5 pr-3 font-medium">Action</th>
                  <th className="py-1.5 pr-3 font-medium">Change</th>
                  <th className="py-1.5 font-medium">Timestamp (UTC)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {activity.map((a) => (
                  <tr key={a.activity_id}>
                    <td className="py-1.5 pr-3 font-medium text-slate-800">{formatStatusLabel(a.action_type)}</td>
                    <td className="py-1.5 pr-3 font-mono text-[10px] text-slate-600">
                      {a.previous_state ? `${a.previous_state} → ` : ""}
                      {a.new_state || "—"}
                    </td>
                    <td className="py-1.5 tabular-nums text-slate-500">{a.created_at.replace("T", " ").replace("Z", "")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      </div>

      {/* Linked Read-Only Analytical Context */}
      {obs && (
        <SectionCard
          title="Linked Analytical Context (Read-Only from DuckDB)"
          subtitle={`${obs.company_name || obs.symbol} · ${formatFiscalYear(obs.fy_end_year)} · ${formatStatusLabel(obs.population_status)}`}
        >
          <div className="mb-4 grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
            <div>
              <div className="text-slate-500">Global Rank</div>
              <div className="font-semibold tabular-nums">{obs.rank !== null ? `#${obs.rank}` : "Unranked"}</div>
            </div>
            <div>
              <div className="text-slate-500">Empirical Tail Score</div>
              <div className="font-mono font-semibold tabular-nums">{formatScore(obs.Tail)}</div>
            </div>
            <div>
              <div className="text-slate-500">Peer Reference</div>
              <div className="mt-0.5">
                <Badge tone={obs.peer_support_status === "industry_supported" ? "positive" : "caution"}>
                  {formatStatusLabel(obs.peer_support_status)}
                </Badge>
              </div>
            </div>
            <div>
              <div className="text-slate-500">Alerts / Evidence</div>
              <div className="font-medium tabular-nums">
                {obs.alert_count} alerts · {obs.evidence_link_count} links
              </div>
            </div>
          </div>

          {anomaly?.headline_summary && (
            <div className="mb-4 rounded border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
              <div className="font-semibold text-slate-900">Automated Summary</div>
              <p className="mt-0.5">{anomaly.headline_summary}</p>
            </div>
          )}

          {quality && (
            <div className="mb-4 rounded border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
              <div className="font-semibold">{quality.headline}</div>
              <p className="mt-1">{quality.financial_interpretation}</p>
            </div>
          )}

          {questions.length > 0 && (
            <div className="mb-4">
              <h3 className="mb-2 text-xs font-semibold text-slate-800">
                Suggested Investigation Questions (Deterministic, Not Verified Findings)
              </h3>
              <ul className="space-y-1.5 text-xs">
                {questions.slice(0, 6).map((q) => (
                  <li key={q.question_id} className="rounded border border-slate-200 bg-slate-50 px-3 py-1.5 text-slate-700">
                    <span className="font-medium text-blue-700">[{q.alert_category}]</span> {q.question_text}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div>
            <h3 className="mb-2 text-xs font-semibold text-slate-800">Source Evidence Preview</h3>
            <EvidenceTable items={evidenceItems} />
          </div>
        </SectionCard>
      )}
    </div>
  );
}
