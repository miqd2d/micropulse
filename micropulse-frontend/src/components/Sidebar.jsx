import React, { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Activity, Server, Bell, Settings, ChevronLeft, ChevronRight, Zap } from 'lucide-react'

const navItems = [
  { to: '/dashboard', icon: Activity, label: 'Dashboard' },
  { to: '/settings', icon: Settings, label: 'Settings' },
]

export default function Sidebar() {
  const [collapsed, setCollapsed] = useState(false)
  const location = useLocation()

  return (
    <aside className={`${collapsed ? 'w-16' : 'w-64'} transition-all duration-300 bg-[#13131a] border-r border-white/10 flex flex-col`}>
      <div className="h-16 flex items-center px-4 border-b border-white/10 gap-3">
        <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center">
          <Zap size={18} className="text-white" />
        </div>
        {!collapsed && <span className="font-bold text-white text-lg">MicroPulse</span>}
      </div>
      <nav className="flex-1 p-3 space-y-1">
        {navItems.map(({ to, icon: Icon, label }) => (
          <Link key={to} to={to} className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors ${location.pathname.startsWith(to) ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white hover:bg-white/5'}`}>
            <Icon size={18} />
            {!collapsed && <span>{label}</span>}
          </Link>
        ))}
      </nav>
      <button onClick={() => setCollapsed(!collapsed)} className="p-4 text-slate-500 hover:text-white flex items-center justify-center border-t border-white/10">
        {collapsed ? <ChevronRight size={18} /> : <ChevronLeft size={18} />}
      </button>
    </aside>
  )
}
