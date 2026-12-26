import { useEffect, useRef } from "react";
import Plotly from "plotly.js-basic-dist-min";
import { METRIC_MAP, isFiniteNumber } from "../utils/format.js";

/**
 * Configurable single-unit historical line chart (no interpolation across missing years).
 */
export function CompanyHistoryChart({ items, metricKey }) {
  const ref = useRef(null);
  const meta = METRIC_MAP[metricKey] || { label: metricKey, unit: "fraction" };
  const isMultiple = meta.unit === "multiple";

  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;

    const years = items.map((r) => `FY${r.fy_end_year}`);
    const values = items.map((r) => {
      const raw = r[metricKey];
      if (!isFiniteNumber(raw)) return null;
      return isMultiple ? raw : raw * 100;
    });

    const data = [
      {
        type: "scatter",
        mode: "lines+markers",
        x: years,
        y: values,
        connectgaps: false,
        name: meta.label,
        line: { color: "#2563eb", width: 2 },
        marker: { color: "#2563eb", size: 7 },
        hovertemplate: isMultiple
          ? "%{x}: %{y:.2f}x<extra></extra>"
          : "%{x}: %{y:.1f}%<extra></extra>",
      },
    ];

    const layout = {
      margin: { t: 18, r: 20, b: 42, l: 58 },
      height: 270,
      paper_bgcolor: "transparent",
      plot_bgcolor: "#ffffff",
      font: { family: "Inter, system-ui, sans-serif", size: 12, color: "#334155" },
      xaxis: { type: "category", showgrid: false, linecolor: "#cbd5e1" },
      yaxis: {
        title: { text: isMultiple ? "Multiple (x)" : "Percentage (%)", font: { size: 11 } },
        gridcolor: "#e2e8f0",
        zeroline: true,
        zerolinecolor: "#94a3b8",
      },
      showlegend: false,
    };

    Plotly.react(el, data, layout, { displayModeBar: false, responsive: true });
    const onResize = () => Plotly.Plots.resize(el);
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      Plotly.purge(el);
    };
  }, [items, metricKey, isMultiple, meta.label]);

  const hasAnyValue = items.some((r) => isFiniteNumber(r[metricKey]));
  if (!hasAnyValue) {
    return (
      <div className="rounded border border-slate-200 bg-slate-50 px-4 py-8 text-center text-xs text-slate-500">
        No finite values available for {meta.label}. Missing years are not interpolated.
      </div>
    );
  }
  return <div ref={ref} className="w-full" aria-label={`${meta.label} history chart`} />;
}

/**
 * Compact bar comparison rendered ONLY when RidgePlus cash yield is inside training support.
 */
export function RidgeCashComparisonChart({ actual, expected, median }) {
  const ref = useRef(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;

    const labels = ["Actual CFO/Assets", "RidgePlus Expected", "Training Median"];
    const values = [actual, expected, median].map((v) => (isFiniteNumber(v) ? v * 100 : null));
    const colors = ["#0f172a", "#2563eb", "#94a3b8"];

    const data = [
      {
        type: "bar",
        x: labels,
        y: values,
        marker: { color: colors },
        text: values.map((v) => (isFiniteNumber(v) ? `${v.toFixed(1)}%` : "Unavailable")),
        textposition: "outside",
        hovertemplate: "%{x}: %{y:.2f}%<extra></extra>",
      },
    ];

    const layout = {
      margin: { t: 26, r: 20, b: 40, l: 54 },
      height: 230,
      paper_bgcolor: "transparent",
      plot_bgcolor: "#ffffff",
      font: { family: "Inter, system-ui, sans-serif", size: 12, color: "#334155" },
      xaxis: { showgrid: false, linecolor: "#cbd5e1" },
      yaxis: {
        title: { text: "CFO / Closing Assets (%)", font: { size: 11 } },
        gridcolor: "#e2e8f0",
        zeroline: true,
        zerolinecolor: "#94a3b8",
        automargin: true,
      },
      showlegend: false,
    };

    Plotly.react(el, data, layout, { displayModeBar: false, responsive: true });
    const onResize = () => Plotly.Plots.resize(el);
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      Plotly.purge(el);
    };
  }, [actual, expected, median]);

  return <div ref={ref} className="w-full" aria-label="RidgePlus actual versus expected cash yield chart" />;
}

/**
 * Configurable model benchmark comparison bar chart for archived synthetic injection experiments.
 */
export function ModelComparisonChart({ items, metricKey = "ap", metricLabel = "Average Precision" }) {
  const ref = useRef(null);

  useEffect(() => {
    const el = ref.current;
    if (!el || !items.length) return undefined;

    const sorted = [...items]
      .filter((r) => isFiniteNumber(r[metricKey]))
      .sort((a, b) => b[metricKey] - a[metricKey]);
    if (!sorted.length) return undefined;

    const data = [
      {
        type: "bar",
        x: sorted.map((r) => r.model),
        y: sorted.map((r) => r[metricKey]),
        marker: {
          color: sorted.map((r) => (r.model === "Tail" ? "#2563eb" : r.model === "IF_signed" ? "#0f172a" : "#94a3b8")),
        },
        text: sorted.map((r) => r[metricKey].toFixed(3)),
        textposition: "outside",
        hovertemplate: "%{x}: %{y:.4f}<extra></extra>",
      },
    ];

    const layout = {
      margin: { t: 24, r: 20, b: 84, l: 54 },
      height: 290,
      paper_bgcolor: "transparent",
      plot_bgcolor: "#ffffff",
      font: { family: "Inter, system-ui, sans-serif", size: 11, color: "#334155" },
      xaxis: { tickangle: -30, showgrid: false, linecolor: "#cbd5e1", automargin: true },
      yaxis: {
        title: { text: metricLabel, font: { size: 11 } },
        gridcolor: "#e2e8f0",
        rangemode: "tozero",
        automargin: true,
      },
      showlegend: false,
    };

    Plotly.react(el, data, layout, { displayModeBar: false, responsive: true });
    const onResize = () => Plotly.Plots.resize(el);
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      Plotly.purge(el);
    };
  }, [items, metricKey, metricLabel]);

  if (!items.some((r) => isFiniteNumber(r[metricKey]))) {
    return (
      <div className="rounded border border-slate-200 bg-slate-50 px-4 py-8 text-center text-xs text-slate-500">
        No finite {metricLabel} values for the selected experiment configuration.
      </div>
    );
  }
  return <div ref={ref} className="w-full" aria-label={`Model comparison bar chart for ${metricLabel}`} />;
}
