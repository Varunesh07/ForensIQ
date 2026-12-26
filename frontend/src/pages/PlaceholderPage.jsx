import { PageHeader, SectionCard } from "../components/UI.jsx";

export default function PlaceholderPage({ title, description }) {
  return (
    <div>
      <PageHeader title={title} subtitle="Pending Phase 3B implementation" />
      <SectionCard title="Scheduled for Phase 3B">
        <p className="text-sm text-slate-600">{description}</p>
        <p className="mt-2 text-xs text-slate-500">
          The backing FastAPI endpoints are already live under <code className="font-mono">/api/v1</code>.
        </p>
      </SectionCard>
    </div>
  );
}
