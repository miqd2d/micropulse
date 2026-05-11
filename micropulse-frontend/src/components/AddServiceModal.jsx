import React, { useState } from 'react'
import { X } from 'lucide-react'
import { createService } from '../api/services'

export default function AddServiceModal({ onClose, onCreated }) {
  const [form, setForm] = useState({ name: '', description: '', service_type: 'python', environment: 'development', cpu_threshold: 80, memory_threshold: 80, response_time_threshold: 2000, alert_email: '', alert_slack_webhook: '' })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handle = (e) => setForm({ ...form, [e.target.name]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      const res = await createService(form)
      onCreated(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to create service')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4">
      <div className="glass rounded-2xl w-full max-w-lg p-6">
        <div className="flex justify-between items-center mb-6">
          <h2 className="text-xl font-bold text-white">Add New Service</h2>
          <button onClick={onClose}><X className="text-slate-400 hover:text-white" /></button>
        </div>
        {error && <p className="text-red-400 text-sm mb-4">{error}</p>}
        <form onSubmit={submit} className="space-y-4">
          <input name="name" value={form.name} onChange={handle} placeholder="Service Name" required className="w-full bg-white/5 border border-white/10 rounded-lg px-4 py-2.5 text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500" />
          <textarea name="description" value={form.description} onChange={handle} placeholder="Description (optional)" className="w-full bg-white/5 border border-white/10 rounded-lg px-4 py-2.5 text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500 resize-none h-20" />
          <div className="grid grid-cols-2 gap-3">
            <select name="service_type" value={form.service_type} onChange={handle} className="bg-white/5 border border-white/10 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:border-indigo-500">
              <option value="python">Python</option><option value="nodejs">Node.js</option><option value="docker">Docker</option><option value="other">Other</option>
            </select>
            <select name="environment" value={form.environment} onChange={handle} className="bg-white/5 border border-white/10 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:border-indigo-500">
              <option value="development">Development</option><option value="staging">Staging</option><option value="production">Production</option>
            </select>
          </div>
          <div className="grid grid-cols-3 gap-3">
            {[['cpu_threshold', 'CPU %'], ['memory_threshold', 'Mem %'], ['response_time_threshold', 'RT ms']].map(([name, label]) => (
              <div key={name}>
                <label className="text-xs text-slate-500 mb-1 block">{label} Threshold</label>
                <input type="number" name={name} value={form[name]} onChange={handle} className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-white focus:outline-none focus:border-indigo-500" />
              </div>
            ))}
          </div>
          <input name="alert_email" value={form.alert_email} onChange={handle} placeholder="Alert Email (optional)" type="email" className="w-full bg-white/5 border border-white/10 rounded-lg px-4 py-2.5 text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500" />
          <button type="submit" disabled={loading} className="w-full py-3 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 rounded-lg text-white font-semibold transition-colors">
            {loading ? 'Creating...' : 'Create Service'}
          </button>
        </form>
      </div>
    </div>
  )
}
