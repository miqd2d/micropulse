import React, { useState, useEffect, useCallback } from 'react'
import { useParams, useSearchParams, useNavigate } from 'react-router-dom'
import { Edit2, Trash2, RefreshCw, Activity, Cpu, MemoryStick, Clock, Heart, Bell, CheckCircle, AlertTriangle, Zap, AlertCircle } from 'lucide-react'
import Sidebar from '../components/Sidebar'
import Navbar from '../components/Navbar'
import MetricChart from '../components/MetricChart'
import ChaosPanel from '../components/ChaosPanel'
import StatusDot from '../components/StatusDot'
import AlertBadge from '../components/AlertBadge'
import { getService, getStats, regenerateKey, deleteService, downloadPythonSDK, downloadNodeSDK } from '../api/services'
import { getServiceAlerts, resolveAlert } from '../api/alerts'
import { useSocket } from '../context/SocketContext'

const tabs = ['Overview', 'Chaos', 'Alerts', 'SDK']

export default function ServiceDetailPage() {
  const { serviceId } = useParams()
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const [service, setService] = useState(null)
  const [stats, setStats] = useState(null)
  const [activeTab, setActiveTab] = useState(searchParams.get('tab') === 'chaos' ? 'Chaos' : 'Overview')
  const [loading, setLoading] = useState(true)
  const [regenerating, setRegenerating] = useState(false)
  const [showKey, setShowKey] = useState(false)
  const [alerts, setAlerts] = useState([])
  const [alertsLoading, setAlertsLoading] = useState(false)
  const { lastHeartbeat, subscribeService, unsubscribeService } = useSocket()
  const [chartData, setChartData] = useState([])

  const load = useCallback(async () => {
    try {
      const [svcRes, statsRes] = await Promise.all([getService(serviceId), getStats(serviceId)])
      setService(svcRes.data)
      setStats(statsRes.data)
      setChartData(statsRes.data.heartbeats?.slice(-50).map(h => ({
        timestamp: h.timestamp,
        cpu_percent: h.cpu_percent,
        memory_percent: h.memory_percent,
        response_time_ms: h.response_time_ms,
        status: h.status === 'healthy' ? 1 : 0,
      })) || [])
    } catch (e) {
      if (e.response?.status === 404) navigate('/dashboard')
    } finally {
      setLoading(false)
    }
  }, [serviceId])

  useEffect(() => {
    load()
    subscribeService(serviceId)
    return () => unsubscribeService(serviceId)
  }, [serviceId])

  useEffect(() => {
    if (!lastHeartbeat || lastHeartbeat.service_id !== serviceId) return
    const point = {
      timestamp: lastHeartbeat.timestamp,
      cpu_percent: lastHeartbeat.cpu_percent,
      memory_percent: lastHeartbeat.memory_percent,
      response_time_ms: lastHeartbeat.response_time_ms,
      status: lastHeartbeat.status === 'healthy' ? 1 : 0,
    }
    setChartData(prev => [...prev.slice(-49), point])
    if (stats) {
      setStats(prev => ({ ...prev, current_status: lastHeartbeat.status }))
    }
  }, [lastHeartbeat])

  const loadAlerts = useCallback(async () => {
    setAlertsLoading(true)
    try {
      const res = await getServiceAlerts(serviceId)
      setAlerts(res)
    } catch (e) {
      console.error('Failed to load alerts', e)
    } finally {
      setAlertsLoading(false)
    }
  }, [serviceId])

  useEffect(() => {
    if (activeTab === 'Alerts') loadAlerts()
  }, [activeTab, loadAlerts])

  const handleResolveAlert = async (alertId) => {
    try {
      await resolveAlert(alertId)
      setAlerts(prev => prev.map(a => a.id === alertId ? { ...a, is_resolved: true, resolved_at: new Date().toISOString() } : a))
    } catch (e) {
      console.error('Failed to resolve alert', e)
    }
  }

  const alertTypeConfig = {
    service_down:       { icon: AlertCircle,  color: 'red',    label: 'Service Down' },
    service_recovered:  { icon: CheckCircle,  color: 'green',  label: 'Recovered' },
    high_cpu:           { icon: Cpu,          color: 'orange', label: 'High CPU' },
    high_memory:        { icon: MemoryStick,  color: 'purple', label: 'High Memory' },
    high_response_time: { icon: Clock,        color: 'amber',  label: 'Slow Response' },
    chaos_started:      { icon: Zap,          color: 'violet', label: 'Chaos Started' },
    chaos_completed:    { icon: Zap,          color: 'blue',   label: 'Chaos Completed' },
  }

  const handleRegenKey = async () => {
    if (!confirm('Regenerate API key? The current key will be immediately invalidated.')) return
    setRegenerating(true)
    try {
      const res = await regenerateKey(serviceId)
      setService(res.data)
    } finally {
      setRegenerating(false)
    }
  }

  const handleDelete = async () => {
    if (!confirm(`Delete service "${service?.name}"? This cannot be undone.`)) return
    await deleteService(serviceId)
    navigate('/dashboard')
  }

  if (loading) return (
    <div className="flex h-screen">
      <Sidebar />
      <div className="flex-1 flex items-center justify-center">
        <div className="w-8 h-8 border-2 border-indigo-500 border-t-transparent rounded-full animate-spin" />
      </div>
    </div>
  )

  const statCards = [
    { label: 'Uptime (24h)', value: `${stats?.uptime_percent ?? 0}%`, icon: Heart, color: 'green' },
    { label: 'Avg CPU (1h)', value: `${stats?.avg_cpu ?? 0}%`, icon: Cpu, color: 'blue' },
    { label: 'Avg Memory (1h)', value: `${stats?.avg_memory ?? 0}%`, icon: MemoryStick, color: 'purple' },
    { label: 'Avg Response (1h)', value: `${stats?.avg_response_time ?? 0}ms`, icon: Clock, color: 'amber' },
    { label: 'Total Heartbeats', value: stats?.total_heartbeats ?? 0, icon: Activity, color: 'indigo' },
  ]

  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden">
        <Navbar title={service?.name || 'Service Detail'} />
        <main className="flex-1 overflow-y-auto p-6">
          {/* Header */}
          <div className="flex items-start justify-between mb-6">
            <div className="flex items-center gap-4">
              <StatusDot status={stats?.current_status || 'unknown'} />
              <div>
                <h1 className="text-2xl font-bold text-white">{service?.name}</h1>
                <p className="text-slate-500 text-sm">{service?.description || 'No description'}</p>
              </div>
              <span className={`px-2.5 py-1 rounded-lg text-xs font-medium ${service?.environment === 'production' ? 'bg-green-500/20 text-green-400' : service?.environment === 'staging' ? 'bg-amber-500/20 text-amber-400' : 'bg-blue-500/20 text-blue-400'}`}>
                {service?.environment}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button onClick={handleRegenKey} disabled={regenerating} className="flex items-center gap-1.5 px-3 py-2 glass rounded-lg text-slate-400 hover:text-white text-sm">
                <RefreshCw size={14} className={regenerating ? 'animate-spin' : ''} /> Regen Key
              </button>
              <button className="flex items-center gap-1.5 px-3 py-2 glass rounded-lg text-slate-400 hover:text-white text-sm">
                <Edit2 size={14} /> Edit
              </button>
              <button onClick={handleDelete} className="flex items-center gap-1.5 px-3 py-2 glass rounded-lg text-red-400 hover:text-red-300 hover:bg-red-500/10 text-sm">
                <Trash2 size={14} /> Delete
              </button>
            </div>
          </div>

          {/* Stats Row */}
          <div className="grid grid-cols-5 gap-4 mb-6">
            {statCards.map(({ label, value, icon: Icon, color }) => (
              <div key={label} className="glass rounded-xl p-4 text-center">
                <Icon size={18} className={`text-${color}-400 mx-auto mb-2`} />
                <p className="text-xl font-bold text-white">{value}</p>
                <p className="text-xs text-slate-500 mt-1">{label}</p>
              </div>
            ))}
          </div>

          {/* Tabs */}
          <div className="flex gap-1 mb-6 border-b border-white/10">
            {tabs.map(tab => (
              <button key={tab} onClick={() => setActiveTab(tab)}
                className={`px-5 py-2.5 text-sm font-medium transition-colors border-b-2 -mb-px ${activeTab === tab ? 'border-indigo-500 text-white' : 'border-transparent text-slate-500 hover:text-white'}`}>
                {tab}
              </button>
            ))}
          </div>

          {/* Tab Content */}
          {activeTab === 'Overview' && (
            <div className="grid grid-cols-2 gap-4">
              <MetricChart data={chartData} dataKey="cpu_percent" label="CPU Usage %" color="#6366f1" type="area" threshold={service?.cpu_threshold} />
              <MetricChart data={chartData} dataKey="memory_percent" label="Memory Usage %" color="#8b5cf6" type="area" threshold={service?.memory_threshold} />
              <MetricChart data={chartData} dataKey="response_time_ms" label="Response Time (ms)" color="#f59e0b" type="area" threshold={service?.response_time_threshold} />
              <MetricChart data={chartData} dataKey="status" label="Heartbeat Timeline (1=healthy)" color="#22c55e" type="line" />
            </div>
          )}

          {activeTab === 'Chaos' && <ChaosPanel serviceId={serviceId} />}

          {activeTab === 'Alerts' && (
            <div className="glass rounded-xl overflow-hidden">
              <div className="p-4 border-b border-white/10 flex items-center justify-between">
                <h3 className="font-semibold text-white flex items-center gap-2">
                  <Bell size={16} className="text-indigo-400" /> Recent Alerts
                  <span className="ml-2 px-2 py-0.5 bg-white/10 rounded-full text-xs text-slate-400">{alerts.length}</span>
                </h3>
                <button onClick={loadAlerts} className="flex items-center gap-1.5 px-3 py-1.5 glass rounded-lg text-xs text-slate-400 hover:text-white">
                  <RefreshCw size={12} /> Refresh
                </button>
              </div>
              {alertsLoading ? (
                <div className="p-8 text-center">
                  <div className="w-6 h-6 border-2 border-indigo-500 border-t-transparent rounded-full animate-spin mx-auto" />
                </div>
              ) : alerts.length === 0 ? (
                <div className="p-12 text-center">
                  <Bell size={36} className="text-slate-700 mx-auto mb-3" />
                  <p className="text-slate-500 text-sm">No alerts for this service</p>
                </div>
              ) : (
                <div className="divide-y divide-white/5">
                  {alerts.map(alert => {
                    const cfg = alertTypeConfig[alert.alert_type] || { icon: AlertTriangle, color: 'slate', label: alert.alert_type }
                    const Icon = cfg.icon
                    const colorMap = {
                      red: 'text-red-400 bg-red-500/10',
                      green: 'text-green-400 bg-green-500/10',
                      orange: 'text-orange-400 bg-orange-500/10',
                      purple: 'text-purple-400 bg-purple-500/10',
                      amber: 'text-amber-400 bg-amber-500/10',
                      violet: 'text-violet-400 bg-violet-500/10',
                      blue: 'text-blue-400 bg-blue-500/10',
                      slate: 'text-slate-400 bg-slate-500/10',
                    }
                    const colors = colorMap[cfg.color] || colorMap.slate
                    return (
                      <div key={alert.id} className={`flex items-start gap-4 p-4 ${alert.is_resolved ? 'opacity-50' : ''}`}>
                        <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 ${colors}`}>
                          <Icon size={15} />
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 mb-0.5">
                            <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${colors}`}>{cfg.label}</span>
                            {alert.is_resolved && (
                              <span className="text-xs text-green-400 flex items-center gap-1">
                                <CheckCircle size={10} /> Resolved
                              </span>
                            )}
                          </div>
                          <p className="text-sm text-slate-300 truncate">{alert.message}</p>
                          <p className="text-xs text-slate-600 mt-1">{new Date(alert.created_at).toLocaleString()}</p>
                        </div>
                        {!alert.is_resolved && (
                          <button
                            onClick={() => handleResolveAlert(alert.id)}
                            className="flex-shrink-0 px-3 py-1.5 glass rounded-lg text-xs text-slate-400 hover:text-green-400 hover:bg-green-500/10 transition-colors"
                          >
                            Resolve
                          </button>
                        )}
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          )}

          {activeTab === 'SDK' && (
            <div className="space-y-4">
              <div className="glass rounded-xl p-6">
                <h3 className="font-semibold text-white mb-4">API Key</h3>
                <div className="flex items-center gap-3">
                  <code className="flex-1 bg-black/30 px-4 py-3 rounded-lg font-mono text-sm text-indigo-300">
                    {showKey ? service?.api_key : '••••••••-••••-••••-••••-••••••••••••'}
                  </code>
                  <button onClick={() => setShowKey(!showKey)} className="px-3 py-2 glass rounded-lg text-sm text-slate-400">{showKey ? 'Hide' : 'Show'}</button>
                  <button onClick={() => navigator.clipboard.writeText(service?.api_key)} className="px-3 py-2 glass rounded-lg text-sm text-slate-400">Copy</button>
                </div>
              </div>
              <div className="glass rounded-xl p-6">
                <h3 className="font-semibold text-white mb-4">Quick Start</h3>
                <pre className="bg-black/30 rounded-lg p-4 text-green-300 text-sm overflow-x-auto">
{`# Python
pip install requests psutil
python micropulse_sdk.py

# Node.js
npm install axios
node micropulse_sdk.js`}
                </pre>
              </div>
              <div className="flex gap-3">
                <button onClick={() => downloadPythonSDK(serviceId)} className="flex-1 py-3 bg-indigo-600 hover:bg-indigo-700 rounded-xl text-white font-medium text-sm text-center">
                  Download Python SDK
                </button>
                <button onClick={() => downloadNodeSDK(serviceId)} className="flex-1 py-3 bg-indigo-600/50 hover:bg-indigo-600 rounded-xl text-white font-medium text-sm text-center">
                  Download Node.js SDK
                </button>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  )
}
