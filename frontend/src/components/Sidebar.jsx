import { NavLink } from 'react-router-dom'

const NAV_ITEMS = [
  { path: '/', label: '종합 현황판', icon: '📊' },
  { path: '/comparison', label: '회사 간 비교', icon: '🔄' },
  { path: '/forecast', label: '전망 & 컨센서스', icon: '📈' },
  { path: '/chat', label: 'AI 질의응답', icon: '💬' },
]

export default function Sidebar() {
  return (
    <aside className="fixed left-0 top-0 bottom-0 w-64 bg-dark-950/80 backdrop-blur-xl border-r border-primary-900/30 flex flex-col z-50">
      {/* Logo */}
      <div className="p-6 border-b border-primary-900/20">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-primary-500 to-primary-700 flex items-center justify-center text-white font-bold text-lg shadow-lg shadow-primary-500/20">
            A
          </div>
          <div>
            <h1 className="text-sm font-bold text-white tracking-tight">보험사 계리</h1>
            <p className="text-xs text-dark-400">대시보드 & 전망</p>
          </div>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 p-4 space-y-1">
        <p className="text-xs font-semibold text-dark-500 uppercase tracking-wider mb-3 px-3">메뉴</p>
        {NAV_ITEMS.map(item => (
          <NavLink
            key={item.path}
            to={item.path}
            end={item.path === '/'}
            className={({ isActive }) =>
              `sidebar-item ${isActive ? 'active' : ''}`
            }
          >
            <span className="text-lg">{item.icon}</span>
            <span>{item.label}</span>
          </NavLink>
        ))}

        <div className="border-t border-primary-900/20 my-4" />
        <p className="text-xs font-semibold text-dark-500 uppercase tracking-wider mb-3 px-3">보험사</p>
        <p className="text-xs text-dark-500 px-3">종합 현황판에서 보험사를 선택하세요</p>
      </nav>

      {/* Footer */}
      <div className="p-4 border-t border-primary-900/20">
        <div className="glass-card p-3 text-center">
          <p className="text-xs text-dark-400">IFRS17 / K-ICS 기반</p>
          <p className="text-xs text-primary-400 font-medium mt-1">v1.0.0</p>
        </div>
      </div>
    </aside>
  )
}
