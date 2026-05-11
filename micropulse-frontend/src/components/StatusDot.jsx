export default function StatusDot({ status }) {
  const colors = {
    healthy:   "bg-green-500  shadow-green-500/50",
    degraded:  "bg-amber-500  shadow-amber-500/50",
    unhealthy: "bg-red-500    shadow-red-500/50",
    unknown:   "bg-zinc-500",
  };

  return (
    <span
      className={`
        inline-block w-2 h-2 rounded-full shadow-sm shrink-0
        ${colors[status] ?? colors.unknown}
      `}
    />
  );
}
