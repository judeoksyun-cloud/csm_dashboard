import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar, ResponsiveContainer, Tooltip } from 'recharts'
import { fetchApi } from '../utils/api'

const RADAR_FIELDS = [
  { key: 'csm_norm', label: 'CSM' },
  { key: 'profit_norm', label: '보험손익' },
  { key: 'kics_norm', label: 'K-ICS' },
  { key: 'roe_norm', label: 'ROE' },
  { key: 'income_norm', label: '순이익' },
];

const COLORS = ['#6366f1', '#34d399', '#fbbf24', '#f87171', '#a78bfa', '#818cf8', '#38bdf8', '#fb923c', '#e879f9', '#2dd4bf'];

export default function Comparison() {
  const navigate = useNavigate();
  const [ranking, setRanking] = useState([]);
  const [radarData, setRadarData] = useState([]);
  const [selectedCompanies, setSelectedCompanies] = useState([]);
  const [sortField, setSortField] = useState('csm_balance');

  useEffect(() => {
    Promise.all([
      fetchApi('/comparison/ranking'),
      fetchApi('/comparison/radar'),
    ]).then(([r, rd]) => {
      setRanking(r);
      setRadarData(rd);
      setSelectedCompanies(rd.slice(0, 4).map(d => d.company_name));
    });
  }, []);

  const sortedRanking = [...ranking].sort((a, b) => (b[sortField] || 0) - (a[sortField] || 0)).map((r, i) => ({ ...r, rank: i + 1 }));

  // 레이더 차트용 데이터 변환
  const radarChartData = RADAR_FIELDS.map(f => {
    const point = { field: f.label };
    radarData.filter(d => selectedCompanies.includes(d.company_name)).forEach(d => {
      point[d.company_name] = d[f.key];
    });
    return point;
  });

  const toggleCompany = (name) => {
    setSelectedCompanies(prev =>
      prev.includes(name) ? prev.filter(n => n !== name) : [...prev, name]
    );
  };

  return (
    <div className="space-y-8 animate-fade-in-up">
      <div>
        <h1 className="text-2xl font-bold text-white">회사 간 비교</h1>
        <p className="text-sm text-dark-400 mt-1">주요 지표 순위 및 다차원 비교</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* 레이더 차트 */}
        <div className="glass-card p-6">
          <h2 className="text-lg font-bold text-white mb-2">다차원 비교</h2>
          <div className="flex flex-wrap gap-2 mb-4">
            {radarData.map((d, i) => (
              <button
                key={d.company_name}
                onClick={() => toggleCompany(d.company_name)}
                className={`text-xs px-3 py-1.5 rounded-full border transition-all ${
                  selectedCompanies.includes(d.company_name)
                    ? 'border-primary-400 bg-primary-500/20 text-primary-200'
                    : 'border-dark-600 bg-dark-800/50 text-dark-400 hover:border-dark-500'
                }`}
              >
                {d.company_name}
              </button>
            ))}
          </div>
          <ResponsiveContainer width="100%" height={350}>
            <RadarChart data={radarChartData}>
              <PolarGrid stroke="rgba(99,102,241,0.15)" />
              <PolarAngleAxis dataKey="field" tick={{ fill: '#94a3b8', fontSize: 12 }} />
              <PolarRadiusAxis angle={90} domain={[0, 100]} tick={{ fill: '#64748b', fontSize: 10 }} />
              {radarData
                .filter(d => selectedCompanies.includes(d.company_name))
                .map((d, i) => (
                  <Radar
                    key={d.company_name}
                    name={d.company_name}
                    dataKey={d.company_name}
                    stroke={COLORS[i % COLORS.length]}
                    fill={COLORS[i % COLORS.length]}
                    fillOpacity={0.1}
                    strokeWidth={2}
                  />
                ))
              }
              <Tooltip
                contentStyle={{ background: 'rgba(15,23,42,0.95)', border: '1px solid rgba(99,102,241,0.3)', borderRadius: 12, color: '#e2e8f0' }}
              />
            </RadarChart>
          </ResponsiveContainer>
        </div>

        {/* 순위 요약 카드 */}
        <div className="glass-card p-6">
          <h2 className="text-lg font-bold text-white mb-4">지표별 1위</h2>
          <div className="space-y-3">
            {[
              { label: 'CSM 규모', field: 'csm_balance', unit: '조', icon: '📦' },
              { label: '보험손익', field: 'insurance_profit', unit: '억', icon: '💰' },
              { label: 'K-ICS 비율', field: 'kics_ratio', unit: '%', icon: '🛡️' },
              { label: 'ROE', field: 'roe', unit: '%', icon: '📈' },
              { label: '당기순이익', field: 'net_income', unit: '억', icon: '🏆' },
            ].map(item => {
              const sorted = [...ranking].sort((a, b) => (b[item.field] || 0) - (a[item.field] || 0));
              const top = sorted[0];
              return top ? (
                <div key={item.field} className="flex items-center justify-between p-3 rounded-xl bg-dark-800/40 hover:bg-dark-800/60 transition-colors">
                  <div className="flex items-center gap-3">
                    <span className="text-lg">{item.icon}</span>
                    <div>
                      <p className="text-xs text-dark-400">{item.label}</p>
                      <p className="text-sm font-bold text-white">{top.company_name}</p>
                    </div>
                  </div>
                  <span className="text-sm font-mono text-primary-300">
                    {item.unit === '억' ? top[item.field]?.toLocaleString() : top[item.field]?.toFixed(1)}{item.unit}
                  </span>
                </div>
              ) : null;
            })}
          </div>
        </div>
      </div>

      {/* 순위 테이블 */}
      <div className="glass-card overflow-hidden">
        <div className="p-6 border-b border-primary-900/20 flex items-center justify-between">
          <h2 className="text-lg font-bold text-white">전체 순위</h2>
          <div className="flex gap-2">
            {[
              { field: 'csm_balance', label: 'CSM' },
              { field: 'insurance_profit', label: '보험손익' },
              { field: 'kics_ratio', label: 'K-ICS' },
              { field: 'roe', label: 'ROE' },
            ].map(s => (
              <button
                key={s.field}
                onClick={() => setSortField(s.field)}
                className={`text-xs px-3 py-1.5 rounded-lg transition-all ${
                  sortField === s.field
                    ? 'bg-primary-500/20 text-primary-300 border border-primary-400/30'
                    : 'text-dark-400 hover:text-dark-300 border border-transparent'
                }`}
              >
                {s.label}
              </button>
            ))}
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="data-table">
            <thead>
              <tr>
                <th>#</th>
                <th>보험사</th>
                <th>업종</th>
                <th>CSM (조)</th>
                <th>보험손익 (억)</th>
                <th>K-ICS (%)</th>
                <th>ROE (%)</th>
                <th>순이익 (억)</th>
              </tr>
            </thead>
            <tbody>
              {sortedRanking.map(r => (
                <tr key={r.company_id} className="cursor-pointer" onClick={() => navigate(`/company/${r.company_id}`)}>
                  <td>
                    <span className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${
                      r.rank <= 3 ? 'bg-primary-500/20 text-primary-300' : 'text-dark-500'
                    }`}>
                      {r.rank}
                    </span>
                  </td>
                  <td className="font-medium text-white">{r.company_name}</td>
                  <td><span className={`badge ${r.sector === 'life' ? 'bg-primary-500/15 text-primary-300' : 'bg-emerald-500/15 text-emerald-300'}`}>{r.sector === 'life' ? '생명' : '손보'}</span></td>
                  <td className="font-mono">{r.csm_balance?.toFixed(1)}</td>
                  <td className="font-mono">{r.insurance_profit?.toLocaleString()}</td>
                  <td className="font-mono">{r.kics_ratio?.toFixed(1)}</td>
                  <td className="font-mono">{r.roe?.toFixed(1)}</td>
                  <td className="font-mono">{r.net_income?.toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
