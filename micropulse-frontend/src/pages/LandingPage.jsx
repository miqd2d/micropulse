import React, { useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { Activity, Zap, Bell, ChevronRight, Server, Shield, BarChart2, ArrowRight } from 'lucide-react'

function ParticleBackground() {
  const canvasRef = useRef(null)

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    let animId
    const particles = []

    const resize = () => {
      canvas.width = window.innerWidth
      canvas.height = window.innerHeight
    }
    resize()
    window.addEventListener('resize', resize)

    for (let i = 0; i < 80; i++) {
      particles.push({
        x: Math.random() * canvas.width,
        y: Math.random() * canvas.height,
        r: Math.random() * 1.5 + 0.5,
        dx: (Math.random() - 0.5) * 0.4,
        dy: (Math.random() - 0.5) * 0.4,
        opacity: Math.random() * 0.5 + 0.1,
      })
    }

    const draw = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height)
      particles.forEach(p => {
        p.x += p.dx
        p.y += p.dy
        if (p.x < 0 || p.x > canvas.width) p.dx *= -1
        if (p.y < 0 || p.y > canvas.height) p.dy *= -1
        ctx.beginPath()
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2)
        ctx.fillStyle = `rgba(99, 102, 241, ${p.opacity})`
        ctx.fill()
      })
      particles.forEach((a, i) => {
        particles.slice(i + 1).forEach(b => {
          const dist = Math.hypot(a.x - b.x, a.y - b.y)
          if (dist < 120) {
            ctx.beginPath()
            ctx.moveTo(a.x, a.y)
            ctx.lineTo(b.x, b.y)
            ctx.strokeStyle = `rgba(99,102,241,${0.08 * (1 - dist / 120)})`
            ctx.stroke()
          }
        })
      })
      animId = requestAnimationFrame(draw)
    }
    draw()
    return () => { cancelAnimationFrame(animId); window.removeEventListener('resize', resize) }
  }, [])

  return <canvas ref={canvasRef} className="absolute inset-0 z-0 pointer-events-none" />
}

const MockDashboard = () => (
  <div className="w-full max-w-2xl mx-auto bg-[#13131a] border border-white/10 rounded-2xl overflow-hidden shadow-2xl">
    <div className="flex items-center gap-2 px-4 py-3 border-b border-white/10">
      <div className="w-3 h-3 rounded-full bg-red-500" />
      <div className="w-3 h-3 rounded-full bg-amber-500" />
      <div className="w-3 h-3 rounded-full bg-green-500" />
      <span className="ml-3 text-xs text-slate-500">MicroPulse Dashboard</span>
    </div>
    <div className="p-4 grid grid-cols-2 gap-3">
      {[
        { name: 'Payment Service', status: 'healthy', cpu: 23, mem: 45 },
        { name: 'Auth Service', status: 'healthy', cpu: 12, mem: 31 },
        { name: 'Order Service', status: 'degraded', cpu: 78, mem: 82 },
        { name: 'Notification API', status: 'unhealthy', cpu: null, mem: null },
      ].map(svc => (
        <div key={svc.name} className={`glass rounded-xl p-3 border ${svc.status === 'unhealthy' ? 'border-red-500/40' : svc.status === 'degraded' ? 'border-amber-500/30' : 'border-white/10'}`}>
          <div className="flex items-center gap-2 mb-2">
            <span className={`w-2 h-2 rounded-full ${svc.status === 'healthy' ? 'bg-green-400' : svc.status === 'degraded' ? 'bg-amber-400' : 'bg-red-500'}`} />
            <span className="text-xs text-white font-medium truncate">{svc.name}</span>
          </div>
          <div className="flex gap-2">
            <span className="text-xs bg-white/5 px-2 py-0.5 rounded text-slate-400">CPU: {svc.cpu ?? '—'}%</span>
            <span className="text-xs bg-white/5 px-2 py-0.5 rounded text-slate-400">MEM: {svc.mem ?? '—'}%</span>
          </div>
        </div>
      ))}
    </div>
    <div className="px-4 pb-4">
      <div className="bg-amber-500/10 border border-amber-500/20 rounded-lg p-2 text-xs text-amber-400 flex items-center gap-2">
        <Zap size={12} /> Chaos event running: CPU Stress on Order Service — 18s remaining
      </div>
    </div>
  </div>
)

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[#0f0f13] text-white overflow-x-hidden">
      {/* Navbar */}
      <nav className="relative z-10 flex items-center justify-between px-8 py-5 border-b border-white/10">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center">
            <Zap size={16} className="text-white" />
          </div>
          <span className="font-bold text-lg">MicroPulse</span>
        </div>
        <div className="flex items-center gap-4">
          <a href="#features" className="text-slate-400 hover:text-white text-sm transition-colors">Features</a>
          <a href="#how-it-works" className="text-slate-400 hover:text-white text-sm transition-colors">How It Works</a>
          <Link to="/login" className="text-slate-400 hover:text-white text-sm transition-colors">Login</Link>
          <Link to="/register" className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 rounded-lg text-sm font-medium transition-colors">
            Get Started Free
          </Link>
        </div>
      </nav>

      {/* Hero */}
      <section className="relative flex flex-col items-center text-center px-6 pt-24 pb-32 overflow-hidden">
        <ParticleBackground />
        <div className="relative z-10">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 text-sm mb-8">
            <span className="w-2 h-2 rounded-full bg-indigo-400 animate-pulse" />
            Real-time microservice monitoring
          </div>
          <h1 className="text-6xl font-black mb-6 bg-gradient-to-br from-white via-slate-200 to-slate-500 bg-clip-text text-transparent leading-tight max-w-4xl">
            Monitor Every Pulse.<br />Survive Every Storm.
          </h1>
          <p className="text-xl text-slate-400 mb-10 max-w-2xl">
            Register your services, embed our 2-line SDK, and get instant real-time health monitoring, smart alerting, and production-grade chaos engineering — all in one platform.
          </p>
          <div className="flex items-center gap-4 justify-center">
            <Link to="/register" className="flex items-center gap-2 px-8 py-3.5 bg-indigo-600 hover:bg-indigo-700 rounded-xl text-white font-semibold transition-all hover:scale-105 shadow-lg shadow-indigo-500/30">
              Get Started Free <ArrowRight size={18} />
            </Link>
            <a href="#features" className="flex items-center gap-2 px-8 py-3.5 glass rounded-xl text-white font-semibold hover:bg-white/10 transition-colors">
              View Demo <ChevronRight size={18} />
            </a>
          </div>
          <div className="mt-16">
            <MockDashboard />
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="px-8 py-24 border-t border-white/10">
        <div className="max-w-5xl mx-auto">
          <h2 className="text-4xl font-bold text-center mb-4">Everything you need to build resilient services</h2>
          <p className="text-slate-400 text-center mb-16 text-lg">From real-time metrics to chaos engineering — one platform, zero compromise.</p>
          <div className="grid grid-cols-3 gap-6">
            {[
              { icon: Activity, color: 'indigo', title: 'Real-Time Monitoring', desc: 'Live CPU, memory, and response time metrics streamed directly to your dashboard via WebSocket. No refresh needed.' },
              { icon: Zap, color: 'amber', title: 'Chaos Engineering', desc: 'Run 4 types of chaos attacks — pod kill, network latency, resource stress, dependency failure — on any service.' },
              { icon: Bell, color: 'green', title: 'Smart Alerting', desc: 'Threshold-based alerts via Email and Slack. Automatic detection of downed services within 90 seconds.' },
              { icon: Shield, color: 'purple', title: 'API Key Security', desc: 'Each service gets a unique API key. Keys are scoped, rotatable, and never exposed in list endpoints.' },
              { icon: BarChart2, color: 'blue', title: 'Historical Analytics', desc: 'Query up to 24h uptime, hourly averages, and trend data. Powered by time-series indexed PostgreSQL.' },
              { icon: Server, color: 'rose', title: 'Multi-Language SDKs', desc: 'Auto-generated Python and Node.js SDKs with your API key pre-filled. Embed with 2 lines of code.' },
            ].map(({ icon: Icon, color, title, desc }) => (
              <div key={title} className="glass rounded-2xl p-6 hover:border-indigo-500/30 transition-colors">
                <div className={`w-12 h-12 rounded-xl bg-${color}-500/15 flex items-center justify-center mb-4`}>
                  <Icon size={22} className={`text-${color}-400`} />
                </div>
                <h3 className="font-bold text-white mb-2">{title}</h3>
                <p className="text-slate-500 text-sm leading-relaxed">{desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="px-8 py-24 border-t border-white/10 bg-white/[0.02]">
        <div className="max-w-4xl mx-auto text-center">
          <h2 className="text-4xl font-bold mb-4">Up and running in 3 steps</h2>
          <p className="text-slate-400 mb-16 text-lg">From zero to monitored in under 5 minutes.</p>
          <div className="grid grid-cols-3 gap-8">
            {[
              { step: '01', title: 'Register & Add Your Service', desc: 'Create an account, add your microservice with a name and environment tag. Takes 30 seconds.' },
              { step: '02', title: 'Embed the SDK', desc: 'Copy the 2-line snippet from your dashboard. Paste into your service. The SDK auto-collects metrics.' },
              { step: '03', title: 'Monitor, Alert & Test', desc: 'Watch live metrics flow in. Set alert thresholds. Launch chaos attacks. See how your service survives.' },
            ].map(({ step, title, desc }) => (
              <div key={step} className="relative">
                <div className="text-7xl font-black text-indigo-600/10 mb-4">{step}</div>
                <h3 className="font-bold text-white text-lg mb-2">{title}</h3>
                <p className="text-slate-500 text-sm leading-relaxed">{desc}</p>
              </div>
            ))}
          </div>

          {/* Tech Stack */}
          <div className="mt-20 flex items-center justify-center gap-8 flex-wrap">
            {['FastAPI', 'PostgreSQL', 'Redis', 'React 18', 'Socket.io', 'Docker', 'Python SDK', 'Node.js SDK'].map(t => (
              <span key={t} className="px-4 py-2 glass rounded-full text-sm text-slate-400">{t}</span>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="px-8 py-24 border-t border-white/10 text-center">
        <h2 className="text-5xl font-black mb-6 bg-gradient-to-r from-indigo-400 to-purple-400 bg-clip-text text-transparent">
          Ready to monitor your pulse?
        </h2>
        <p className="text-slate-400 text-lg mb-10">Free to use. Open infrastructure. No credit card required.</p>
        <Link to="/register" className="inline-flex items-center gap-2 px-10 py-4 bg-indigo-600 hover:bg-indigo-700 rounded-xl text-white font-bold text-lg transition-all hover:scale-105 shadow-xl shadow-indigo-500/30">
          Start Monitoring Free <ArrowRight size={20} />
        </Link>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/10 px-8 py-8 flex items-center justify-between text-slate-600 text-sm">
        <div className="flex items-center gap-2">
          <Zap size={14} className="text-indigo-500" />
          <span>MicroPulse © 2025</span>
        </div>
        <div className="flex gap-6">
          <a href="#" className="hover:text-slate-400 transition-colors">Docs</a>
          <a href="#" className="hover:text-slate-400 transition-colors">GitHub</a>
          <a href="#" className="hover:text-slate-400 transition-colors">Privacy</a>
        </div>
      </footer>
    </div>
  )
}
