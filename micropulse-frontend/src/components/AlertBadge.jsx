import React from 'react'
const colors = { high_cpu: 'bg-orange-500/20 text-orange-400', high_memory: 'bg-amber-500/20 text-amber-400', service_down: 'bg-red-500/20 text-red-400', chaos_started: 'bg-purple-500/20 text-purple-400', chaos_completed: 'bg-green-500/20 text-green-400', high_response_time: 'bg-blue-500/20 text-blue-400' }

export default function AlertBadge({ type }) {
  return <span className={`px-2 py-0.5 rounded text-xs font-medium ${colors[type] || 'bg-slate-700 text-slate-300'}`}>{type?.replace(/_/g, ' ')}</span>
}
