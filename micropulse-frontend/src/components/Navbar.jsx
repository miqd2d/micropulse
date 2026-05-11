import React, { useState } from 'react'
import { Bell, User, LogOut, ChevronDown } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useSocket } from '../context/SocketContext'

export default function Navbar({ title }) {
  const { user, logout } = useAuth()
  const { isConnected } = useSocket()
  const [open, setOpen] = useState(false)

  return (
    <header className="h-16 flex items-center justify-between px-6 border-b border-white/10 bg-[#0f0f13]">
      <h1 className="text-xl font-semibold text-white">{title}</h1>
      <div className="flex items-center gap-4">
        <span className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-400' : 'bg-red-400'}`} title={isConnected ? 'Live' : 'Disconnected'} />
        <button className="relative p-2 text-slate-400 hover:text-white">
          <Bell size={20} />
        </button>
        <div className="relative">
          <button onClick={() => setOpen(!open)} className="flex items-center gap-2 text-sm text-slate-300 hover:text-white">
            <div className="w-8 h-8 rounded-full bg-indigo-600 flex items-center justify-center text-white font-bold">
              {user?.full_name?.[0]?.toUpperCase()}
            </div>
            <span>{user?.full_name}</span>
            <ChevronDown size={16} />
          </button>
          {open && (
            <div className="absolute right-0 mt-2 w-40 bg-[#1e1e2e] border border-white/10 rounded-lg shadow-xl z-50">
              <button onClick={logout} className="flex items-center gap-2 w-full px-4 py-3 text-sm text-red-400 hover:bg-white/5">
                <LogOut size={16} /> Logout
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
