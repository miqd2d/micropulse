import React from "react";
import { useNavigate } from "react-router-dom";
import { Zap, Eye } from "lucide-react";
import { ResponsiveContainer, AreaChart, Area } from "recharts";
import StatusDot from "./StatusDot";

const envColors = {
  development: "bg-blue-500/20 text-blue-400",
  staging:     "bg-amber-500/20 text-amber-400",
  production:  "bg-green-500/20 text-green-400",
};

const statusColors = {
  healthy:   "border-green-500/30  bg-green-500/5",
  degraded:  "border-amber-500/30  bg-amber-500/5",
  unhealthy: "border-red-500/30    bg-red-500/5",
  unknown:   "border-zinc-700      bg-zinc-900",
};

export default function ServiceCard({ service, liveData }) {
  const navigate = useNavigate();

  // Use live socket data when available, fall back to service object
  const live = liveData || {};

  // Build sparkline from live recentCpu ring buffer
  const recentCpu = live.recentCpu ?? [];
  const sparkData = recentCpu.slice(-20).map((v) => ({ v: v ?? 0 }));

  // Fallback: flat line if no data yet
  const chartData =
    sparkData.length > 1
      ? sparkData
      : Array.from({ length: 10 }, () => ({ v: 0 }));

  const status   = live.status ?? "unknown";
  const cardBorder = statusColors[status] ?? statusColors.unknown;

  const sparkColor = {
    healthy:   "#22c55e",
    degraded:  "#f59e0b",
    unhealthy: "#ef4444",
    unknown:   "#71717a",
  }[status] ?? "#71717a";

  return (
    <div
      onClick={() => navigate(`/services/${service.id}`)}
      className={`
        relative rounded-xl border p-4 cursor-pointer
        transition-all duration-200
        hover:scale-[1.02] hover:shadow-lg hover:shadow-black/30
        ${cardBorder}
      `}
    >
      {/* ── Header ── */}
      <div className="flex items-start justify-between mb-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <StatusDot status={status} />
            <h3 className="font-semibold text-white truncate text-sm">
              {service.name}
            </h3>
          </div>
          <p className="text-xs text-zinc-500 truncate">
            {service.description ?? "No description"}
          </p>
        </div>

        {/* Environment badge */}
        <span
          className={`
            ml-2 shrink-0 text-[10px] font-medium px-2 py-0.5 rounded-full
            ${envColors[service.environment] ?? "bg-zinc-700 text-zinc-300"}
          `}
        >
          {service.environment ?? "—"}
        </span>
      </div>

      {/* ── Sparkline (CPU %) ── */}
      <div className="h-10 w-full mb-3">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={chartData} margin={{ top: 2, right: 0, left: 0, bottom: 2 }}>
            <defs>
              <linearGradient id={`spark-${service.id}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%"  stopColor={sparkColor} stopOpacity={0.3} />
                <stop offset="95%" stopColor={sparkColor} stopOpacity={0}   />
              </linearGradient>
            </defs>
            <Area
              type="monotone"
              dataKey="v"
              stroke={sparkColor}
              strokeWidth={1.5}
              fill={`url(#spark-${service.id})`}
              dot={false}
              isAnimationActive={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* ── Metrics Row ── */}
      <div className="grid grid-cols-3 gap-2 mb-3">
        <Metric label="CPU" value={live.cpu_percent    != null ? `${live.cpu_percent.toFixed(1)}%`    : "—"} />
        <Metric label="MEM" value={live.memory_percent != null ? `${live.memory_percent.toFixed(1)}%` : "—"} />
        <Metric label="RT"  value={live.response_time_ms != null ? `${live.response_time_ms.toFixed(0)}ms` : "—"} />
      </div>

      {/* ── Footer ── */}
      <div className="flex items-center justify-between">
        <span className="text-[10px] text-zinc-600 font-mono">
          {service.service_type ?? "unknown"}
        </span>
        <div className="flex gap-1">
          <button
            onClick={(e) => {
              e.stopPropagation();
              navigate(`/services/${service.id}?tab=chaos`);
            }}
            className="p-1 rounded hover:bg-zinc-700 text-zinc-400 hover:text-amber-400 transition-colors"
            title="Chaos Engineering"
          >
            <Zap size={13} />
          </button>
          <button
            onClick={(e) => {
              e.stopPropagation();
              navigate(`/services/${service.id}`);
            }}
            className="p-1 rounded hover:bg-zinc-700 text-zinc-400 hover:text-blue-400 transition-colors"
            title="View Details"
          >
            <Eye size={13} />
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Small metric cell ──────────────────────────────────────────────────────
function Metric({ label, value }) {
  return (
    <div className="bg-zinc-800/60 rounded-lg px-2 py-1.5 text-center">
      <p className="text-[9px] text-zinc-500 uppercase tracking-wider">{label}</p>
      <p className="text-xs font-mono font-semibold text-zinc-200 mt-0.5">{value}</p>
    </div>
  );
}
