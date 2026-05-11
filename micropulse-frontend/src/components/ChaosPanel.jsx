import React, { useState, useEffect } from 'react'
import { Skull, Wifi, Cpu, Link2Off, Zap, X } from 'lucide-react'
import { executeChaos, cancelChaos, getChaosHistory, getActiveChaos } from '../api/chaos'
import { useSocket } from '../context/SocketContext'

const statusColors = { pending: 'text-slate-400', running: 'text-amber-400', completed: 'text-green-400', failed: 'text-red-400', cancelled: 'text-slate-500' }

export default function ChaosPanel({ serviceId }) {
  const { activeChaosEvents, subscribeService } = useSocket()
  const [history, setHistory] = useState([])
  const [activeEvent, setActiveEvent] = useState(null)
  const [countdown, setCountdown] = useState(0)
  const [configs, setConfigs] = useState({
    pod_kill: { signal: 'SIGTERM', delay_seconds: 0 },
    network_latency: { latency_ms: 500, jitter_ms: 50, duration_seconds: 30 },
    cpu_memory_stress: { cpu_workers: 2, cpu_percent_target: 80, memory_mb: 128, duration_seconds: 30 },
    dependency_failure: { block_hosts: [], duration_seconds: 30, failure_mode: 'connection_refused' },
  })
  const [hostInput, setHostInput] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    subscribeService(serviceId)
    loadData()
  }, [serviceId])

  useEffect(() => {
    const ev = activeChaosEvents[serviceId]
    if (ev) {
      setActiveEvent(ev)
      // If progress data is available (from chaos_progress socket events), use it
      if (ev.elapsed != null && ev.total != null) {
        setCountdown(Math.max(0, ev.total - ev.elapsed))
      } else if (ev.issued_at && ev.duration_seconds) {
        // chaos_started event — compute remaining from issued_at
        const elapsedSec = (Date.now() - new Date(ev.issued_at).getTime()) / 1000
        setCountdown(Math.max(0, ev.duration_seconds - elapsedSec))
      }
      // Don't reset countdown if we have no timing info (avoids overwriting loadData calc)
    }
  }, [activeChaosEvents, serviceId])

  // Clear active event when chaos completes (socket removes it from activeChaosEvents)
  useEffect(() => {
    if (activeEvent && !activeChaosEvents[serviceId]) {
      setActiveEvent(null)
      setCountdown(0)
      loadData() // refresh history table
    }
  }, [activeChaosEvents, serviceId])

  useEffect(() => {
    if (countdown > 0) {
      const t = setTimeout(() => setCountdown(c => Math.max(0, c - 1)), 1000)
      return () => clearTimeout(t)
    }
  }, [countdown])

  const loadData = async () => {
    try {
      const [hist, active] = await Promise.all([getChaosHistory(serviceId), getActiveChaos(serviceId)])
      setHistory(hist || [])
      if (active && active.active && active.event) {
        const ev = active.event
        setActiveEvent(ev)
        // Calculate remaining time from started_at instead of resetting to full duration
        if (ev.started_at) {
          const elapsedSec = (Date.now() - new Date(ev.started_at).getTime()) / 1000
          const remaining = Math.max(0, (ev.duration_seconds || 30) - elapsedSec)
          setCountdown(Math.round(remaining))
        } else {
          setCountdown(ev.duration_seconds || 30)
        }
      }
    } catch (e) {}
  }

  const execute = async (chaosType, duration) => {
    if (duration <= 0) { setError('Duration must be > 0'); return }
    setError('')
    try {
      const cfg = configs[chaosType]
      if (chaosType === 'cpu_memory_stress' && cfg.memory_mb > 1024) { setError('Memory limit: 1024MB max'); return }
      if (chaosType === 'network_latency' && (cfg.latency_ms < 1 || cfg.latency_ms > 5000)) { setError('Latency: 1-5000ms'); return }
      await executeChaos(serviceId, { chaos_type: chaosType, config: cfg, duration_seconds: duration })
      await loadData()
    } catch (err) {
      setError(err.response?.data?.detail || 'Chaos execution failed')
    }
  }

  const cancel = async () => {
    await cancelChaos(serviceId, activeEvent?.id)
    setActiveEvent(null)
    await loadData()
  }

  const update = (type, key, val) => setConfigs(prev => ({ ...prev, [type]: { ...prev[type], [key]: val } }))

  const addHost = () => {
    if (hostInput.trim()) {
      update('dependency_failure', 'block_hosts', [...configs.dependency_failure.block_hosts, hostInput.trim()])
      setHostInput('')
    }
  }

  const removeHost = (h) => update('dependency_failure', 'block_hosts', configs.dependency_failure.block_hosts.filter(x => x !== h))

  const isActive = !!activeEvent && ['pending', 'running'].includes(activeEvent.status)

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-white">⚡ Chaos Engineering</h2>
        <span className="text-xs text-amber-400 bg-amber-500/10 px-3 py-1 rounded-full border border-amber-500/20">Chaos attacks affect real running processes</span>
      </div>

      {isActive && (
        <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-red-400 font-bold">⚡ CHAOS ACTIVE: {activeEvent.chaos_type?.replace(/_/g,' ')} — {countdown}s remaining</span>
            <button onClick={cancel} className="px-3 py-1 bg-red-600 hover:bg-red-700 rounded-lg text-white text-sm">Cancel</button>
          </div>
          <div className="h-2 bg-white/10 rounded-full">
            <div className="h-2 bg-red-500 rounded-full transition-all" style={{ width: `${(countdown / (activeEvent.duration_seconds || 30)) * 100}%` }} />
          </div>
        </div>
      )}

      {error && <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-3 text-red-400 text-sm">{error}</div>}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4
">
        {/* Card 1 — Pod Killer */}
        <div className="glass rounded-xl p-5 border border-red-500/20">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-10 h-10 rounded-lg bg-red-500/20 flex items-center justify-center">
              <Skull size={20} className="text-red-400" />
            </div>
            <div>
              <h3 className="font-semibold text-white">Pod Killer</h3>
              <p className="text-xs text-slate-500">Simulates a container crash or OOM kill</p>
            </div>
          </div>
          <div className="space-y-3 mb-4">
            <div>
              <label className="text-xs text-slate-500 mb-1 block">Signal</label>
              <select value={configs.pod_kill.signal} onChange={e => update('pod_kill', 'signal', e.target.value)} className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-red-500">
                <option value="SIGTERM">SIGTERM (graceful)</option>
                <option value="SIGKILL">SIGKILL (force)</option>
              </select>
            </div>
            <div>
              <label className="text-xs text-slate-500 mb-1 block">Delay before kill (seconds)</label>
              <input type="number" min={0} max={60} value={configs.pod_kill.delay_seconds} onChange={e => update('pod_kill', 'delay_seconds', Number(e.target.value))} className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-red-500" />
            </div>
          </div>
          <button disabled={isActive} onClick={() => execute('pod_kill', 10)} className="w-full py-2 bg-red-600 hover:bg-red-700 disabled:opacity-40 rounded-lg text-white text-sm font-semibold">
            Execute Attack
          </button>
        </div>

        {/* Card 2 — Network Latency */}
        <div className="glass rounded-xl p-5 border border-amber-500/20">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-10 h-10 rounded-lg bg-amber-500/20 flex items-center justify-center">
              <Wifi size={20} className="text-amber-400" />
            </div>
            <div>
              <h3 className="font-semibold text-white">Network Latency</h3>
              <p className="text-xs text-slate-500">Inject artificial network delay</p>
            </div>
          </div>
          <div className="space-y-3 mb-4">
            <div>
              <label className="text-xs text-slate-500 mb-1 block">Latency: {configs.network_latency.latency_ms}ms</label>
              <input type="range" min={1} max={5000} value={configs.network_latency.latency_ms} onChange={e => update('network_latency', 'latency_ms', Number(e.target.value))} className="w-full accent-amber-400" />
            </div>
            <div>
              <label className="text-xs text-slate-500 mb-1 block">Jitter: {configs.network_latency.jitter_ms}ms</label>
              <input type="range" min={0} max={500} value={configs.network_latency.jitter_ms} onChange={e => update('network_latency', 'jitter_ms', Number(e.target.value))} className="w-full accent-amber-400" />
            </div>
            <div>
              <label className="text-xs text-slate-500 mb-1 block">Duration (seconds)</label>
              <input type="number" min={1} value={configs.network_latency.duration_seconds} onChange={e => update('network_latency', 'duration_seconds', Number(e.target.value))} className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-amber-500" />
            </div>
          </div>
          <button disabled={isActive} onClick={() => execute('network_latency', configs.network_latency.duration_seconds)} className="w-full py-2 bg-amber-600 hover:bg-amber-700 disabled:opacity-40 rounded-lg text-white text-sm font-semibold">
            Inject Latency
          </button>
        </div>

        {/* Card 3 — CPU/Memory Stress */}
        <div className="glass rounded-xl p-5 border border-orange-500/20">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-10 h-10 rounded-lg bg-orange-500/20 flex items-center justify-center">
              <Cpu size={20} className="text-orange-400" />
            </div>
            <div>
              <h3 className="font-semibold text-white">Resource Stress</h3>
              <p className="text-xs text-slate-500">Consume CPU & memory under pressure</p>
            </div>
          </div>
          <div className="space-y-3 mb-4">
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="text-xs text-slate-500 mb-1 block">CPU Workers (1-8)</label>
                <input type="number" min={1} max={8} value={configs.cpu_memory_stress.cpu_workers} onChange={e => update('cpu_memory_stress', 'cpu_workers', Number(e.target.value))} className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-orange-500" />
              </div>
              <div>
                <label className="text-xs text-slate-500 mb-1 block">Memory (MB)</label>
                <input type="number" min={0} max={1024} value={configs.cpu_memory_stress.memory_mb} onChange={e => update('cpu_memory_stress', 'memory_mb', Number(e.target.value))} className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-orange-500" />
              </div>
            </div>
            <div>
              <label className="text-xs text-slate-500 mb-1 block">CPU Target: {configs.cpu_memory_stress.cpu_percent_target}%</label>
              <input type="range" min={0} max={100} value={configs.cpu_memory_stress.cpu_percent_target} onChange={e => update('cpu_memory_stress', 'cpu_percent_target', Number(e.target.value))} className="w-full accent-orange-400" />
            </div>
            <div>
              <label className="text-xs text-slate-500 mb-1 block">Duration (seconds)</label>
              <input type="number" min={1} value={configs.cpu_memory_stress.duration_seconds} onChange={e => update('cpu_memory_stress', 'duration_seconds', Number(e.target.value))} className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-orange-500" />
            </div>
          </div>
          <button disabled={isActive} onClick={() => execute('cpu_memory_stress', configs.cpu_memory_stress.duration_seconds)} className="w-full py-2 bg-orange-600 hover:bg-orange-700 disabled:opacity-40 rounded-lg text-white text-sm font-semibold">
            Start Stress
          </button>
        </div>

        {/* Card 4 — Dependency Failure */}
        <div className="glass rounded-xl p-5 border border-purple-500/20">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-10 h-10 rounded-lg bg-purple-500/20 flex items-center justify-center">
              <Link2Off size={20} className="text-purple-400" />
            </div>
            <div>
              <h3 className="font-semibold text-white">Dependency Failure</h3>
              <p className="text-xs text-slate-500">Block hosts to simulate outages</p>
            </div>
          </div>
          <div className="space-y-3 mb-4">
            <div>
              <label className="text-xs text-slate-500 mb-1 block">Hosts to block</label>
              <div className="flex gap-2">
                <input value={hostInput} onChange={e => setHostInput(e.target.value)} onKeyDown={e => e.key === 'Enter' && addHost()} placeholder="e.g. db.internal" className="flex-1 bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-purple-500" />
                <button onClick={addHost} className="px-3 py-2 bg-purple-600 hover:bg-purple-700 rounded-lg text-white text-sm">+</button>
              </div>
              <div className="flex flex-wrap gap-2 mt-2">
                {configs.dependency_failure.block_hosts.map(h => (
                  <span key={h} className="flex items-center gap-1 px-2 py-1 bg-purple-500/20 text-purple-300 rounded text-xs">
                    {h} <button onClick={() => removeHost(h)} className="hover:text-white"><X size={10} /></button>
                  </span>
                ))}
              </div>
            </div>
            <div>
              <label className="text-xs text-slate-500 mb-1 block">Failure Mode</label>
              <select value={configs.dependency_failure.failure_mode} onChange={e => update('dependency_failure', 'failure_mode', e.target.value)} className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-purple-500">
                <option value="connection_refused">Connection Refused</option>
                <option value="timeout">Timeout</option>
                <option value="dns_failure">DNS Failure</option>
              </select>
            </div>
            <div>
              <label className="text-xs text-slate-500 mb-1 block">Duration (seconds)</label>
              <input type="number" min={1} value={configs.dependency_failure.duration_seconds} onChange={e => update('dependency_failure', 'duration_seconds', Number(e.target.value))} className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-purple-500" />
            </div>
          </div>
          <button disabled={isActive} onClick={() => execute('dependency_failure', configs.dependency_failure.duration_seconds)} className="w-full py-2 bg-purple-600 hover:bg-purple-700 disabled:opacity-40 rounded-lg text-white text-sm font-semibold">
            Block Dependencies
          </button>
        </div>
      </div>

      {/* Chaos History Table */}
      <div className="glass rounded-xl overflow-hidden">
        <div className="p-4 border-b border-white/10">
          <h3 className="font-semibold text-white">Chaos History</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-slate-500 border-b border-white/10">
                <th className="px-4 py-3 text-left">Type</th>
                <th className="px-4 py-3 text-left">Started</th>
                <th className="px-4 py-3 text-left">Duration</th>
                <th className="px-4 py-3 text-left">Status</th>
                <th className="px-4 py-3 text-left">Result</th>
              </tr>
            </thead>
            <tbody>
              {history.length === 0 && (
                <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-600">No chaos events yet</td></tr>
              )}
              {history.map(ev => (
                <tr key={ev.id} className="border-b border-white/5 hover:bg-white/5">
                  <td className="px-4 py-3">
                    <span className="flex items-center gap-2 text-white">
                      <Zap size={14} className="text-amber-400" />
                      {ev.chaos_type?.replace(/_/g, ' ')}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-400">{new Date(ev.started_at).toLocaleString()}</td>
                  <td className="px-4 py-3 text-slate-400">{ev.duration_seconds}s</td>
                  <td className={`px-4 py-3 font-medium ${statusColors[ev.status]}`}>{ev.status}</td>
                  <td className="px-4 py-3 text-slate-500 truncate max-w-xs">{ev.result_summary || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
