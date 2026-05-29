export default function KPICard({ title, value, unit, change, changeLabel, icon, color = 'primary' }) {
  const isPositive = change > 0;
  const isNegative = change < 0;

  const colorMap = {
    primary: 'from-primary-500/20 to-primary-700/10',
    emerald: 'from-emerald-500/20 to-emerald-700/10',
    amber: 'from-amber-500/20 to-amber-700/10',
    rose: 'from-rose-500/20 to-rose-700/10',
  };

  const iconBgMap = {
    primary: 'bg-primary-500/20 text-primary-300',
    emerald: 'bg-emerald-500/20 text-emerald-300',
    amber: 'bg-amber-500/20 text-amber-300',
    rose: 'bg-rose-500/20 text-rose-300',
  };

  return (
    <div className="kpi-card animate-fade-in-up">
      <div className={`absolute inset-0 bg-gradient-to-br ${colorMap[color]} rounded-2xl opacity-50`} />
      <div className="relative">
        <div className="flex items-center justify-between mb-4">
          <span className="text-xs font-semibold text-dark-400 uppercase tracking-wider">{title}</span>
          <span className={`w-8 h-8 rounded-lg ${iconBgMap[color]} flex items-center justify-center text-sm`}>
            {icon}
          </span>
        </div>
        <div className="flex items-baseline gap-2 mb-2">
          <span className="text-2xl font-bold text-white">{value}</span>
          {unit && <span className="text-sm text-dark-400">{unit}</span>}
        </div>
        {change != null && (
          <div className="flex items-center gap-2">
            <span className={`badge ${isPositive ? 'badge-up' : isNegative ? 'badge-down' : 'text-dark-400 bg-dark-700/50'}`}>
              {isPositive ? '▲' : isNegative ? '▼' : '−'}
              {' '}{Math.abs(change).toFixed(1)}{changeLabel || '% YoY'}
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
