import React, { useState, useEffect, useCallback } from 'react'
import { Plus, Activity, Server, AlertTriangle, Zap } from 'lucide-react'
import Sidebar from '../components/Sidebar'
import Navbar from '../components/Navbar'
import ServiceCard from '../components/ServiceCard'
import AddServiceModal from '../components/AddServiceModal'
import SDKModal from '../components/SDKModal'
import { listServices } from '../api/services'
import { getServiceStats } from '../api/services'
import { useSocket } from '../context/SocketContext'

export default function DashboardPage() {
  const [services, setServices] = useState([])
  const [liveData, setLiveData] = useState({})
  const [showAdd, setShowAdd] = useState(false)
  const [newService, setNewService] = useState(null)
  const [loading, setLoading] = useState(true)
  const { lastHeartbeat, activeChaosEvents } = useSocket()

  const load = useCallback(async () => {
    try {
      const res = await listServices()
      setServices(res.data)
      // Seed liveData so cards show metrics immediately (before socket events arrive)
      const statsResults = await Promise.allSettled(
        res.data.map(svc => getServiceStats(svc.id))
      )
      const seeded = {}
      res.data.forEach((svc, i) => {
        const r = statsResults[i]
        if (r.status === 'fulfilled' && r.value?.data) {
          const s = r.value.data
          const lastHb = s.heartbeats?.length > 0 ? s.heartbeats[s.heartbeats.length - 1] : null
          seeded[svc.id] = {
            status: s.current_status ?? 'unknown',
            cpu_percent: lastHb?.cpu_percent ?? null,
            memory_percent: lastHb?.memory_percent ?? null,
            response_time_ms: lastHb?.response_time_ms ?? null,
            recentCpu: (s.heartbeats ?? []).slice(-20).map(h => h.cpu_percent ?? 0),
          }
        }
      })
      setLiveData(prev => ({ ...seeded, ...prev }))
    } catch (e) {
      console.error('Failed to load services', e)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  useEffect(() => {
    if (!lastHeartbeat) return
    setLiveData(prev => ({
      ...prev,
      [lastHeartbeat.service_id]: {
        ...prev[lastHeartbeat.service_id],
        status: lastHeartbeat.status,
        cpu_percent: lastHeartbeat.cpu_percent,
        memory_percent: lastHeartbeat.memory_percent,
        response_time_ms: lastHeartbeat.response_time_ms,
        lastSeen: lastHeartbeat.timestamp,
        recentCpu: [...(prev[lastHeartbeat.service_id]?.recentCpu || []).slice(-19), lastHeartbeat.cpu_percent],
      }
    }))
  }, [lastHeartbeat])

  const handleCreated = (svc) => {
    setServices(prev => [...prev, svc])
    setShowAdd(false)
    setNewService(svc)
  }

  const healthy = services.filter(s => liveData[s.id]?.status === 'healthy').length
  const unhealthy = services.filter(s => liveData[s.id]?.status === 'unhealthy').length
  const activeChaos = Object.keys(activeChaosEvents).length

  const metrics = [
    { label: 'Total Services', value: services.length, icon: Server, color: 'indigo' },
    { label: 'Healthy', value: healthy, icon: Activity, color: 'green' },
    { label: 'Unhealthy', value: unhealthy, icon: AlertTriangle, color: 'red' },
    { label: 'Active Chaos', value: activeChaos, icon: Zap, color: 'amber' },
  ]

  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden">
        <Navbar title="Dashboard" />
        <main className="flex-1 overflow-y-auto p-6">
          {/* Summary Row */}
          <div className="grid grid-cols-4 gap-4 mb-6">
            {metrics.map(({ label, value, icon: Icon, color }) => (
              <div key={label} className="glass rounded-xl p-5 flex items-center gap-4">
                <div className={`w-12 h-12 rounded-xl bg-${color}-500/15 flex items-center justify-center`}>
                  <Icon size={22} className={`text-${color}-400`} />
                </div>
                <div>
                  <p className="text-2xl font-bold text-white">{value}</p>
                  <p className="text-xs text-slate-500">{label}</p>
                </div>
              </div>
            ))}
          </div>

          {/* Services Header */}
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-semibold text-white text-lg">Your Services</h2>
            <button onClick={() => setShowAdd(true)} className="flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 rounded-lg text-white text-sm font-medium transition-colors">
              <Plus size={16} /> Add Service
            </button>
          </div>

          {/* Services Grid */}
          {loading ? (
            <div className="grid grid-cols-3 gap-4">
              {[1, 2, 3].map(i => <div key={i} className="glass rounded-xl h-48 animate-pulse" />)}
            </div>
          ) : services.length === 0 ? (
            <div className="text-center py-24">
              <Server size={48} className="text-slate-700 mx-auto mb-4" />
              <h3 className="text-lg font-semibold text-white mb-2">No services yet</h3>
              <p className="text-slate-500 mb-6">Add your first service to start monitoring</p>
              <button onClick={() => setShowAdd(true)} className="px-6 py-3 bg-indigo-600 hover:bg-indigo-700 rounded-xl text-white font-medium">
                + Add Your First Service
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
              {services.map(svc => (
                <ServiceCard key={svc.id} service={svc} liveData={liveData[svc.id]} />
              ))}
            </div>
          )}
        </main>
      </div>

      {showAdd && <AddServiceModal onClose={() => setShowAdd(false)} onCreated={handleCreated} />}
      {newService && <SDKModal service={newService} onClose={() => setNewService(null)} />}
    </div>
  )
}
