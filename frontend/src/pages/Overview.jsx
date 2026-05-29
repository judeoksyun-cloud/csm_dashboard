import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Area, ComposedChart } from 'recharts'
import { fetchApi } from '../utils/api'
import { formatTrillion, formatBillion, formatPercent } from '../utils/formatters'
import KPICard from '../components/KPICard'

export default function Overview() {
  const navigate = useNavigate();
  const [companies, setCompanies] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [csmData, setCsmData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [isSyncing, setIsSyncing] = useState(false);
  const [syncMsg, setSyncMsg] = useState('');

  useEffect(() => {
    fetchApi('/companies').then(data => {
      setCompanies(data);
      const preferred = data.find(c => c.company_name === '삼성생명');
      if (preferred) setSelectedId(preferred.id);
      else if (data.length > 0) setSelectedId(data[0].id);
    });
  }, []);

  useEffect(() => {
    let interval;
    const checkStatus = async () => {
      try {
        const res = await fetchApi('/companies/sync/status');
        if (res.is_running) {
          setIsSyncing(true);
          setSyncMsg(`[${res.company_name} ${res.period}] 파싱 중... (${res.current_company_idx}/${res.total_companies})`);
        } else {
          setIsSyncing(false);
          if (res.message && res.message !== "동기화가 중지되었습니다." && res.message !== "전체 파이프라인 실행 완료") {
            setSyncMsg(res.message);
          } else if (!isSyncing && res.message) {
            setSyncMsg(res.message);
            setTimeout(() => setSyncMsg(''), 5000);
          }
        }
      } catch (e) {
        console.error(e);
      }
    };

    checkStatus();
    if (isSyncing) {
      interval = setInterval(checkStatus, 2000);
    }
    return () => clearInterval(interval);
  }, [isSyncing]);

  useEffect(() => {
    if (!selectedId) return;
    setLoading(true);
    Promise.all([
      fetchApi(`/companies/${selectedId}/metrics`),
      fetchApi(`/companies/${selectedId}/csm`),
    ]).then(([m, c]) => {
      setMetrics(m);
      setCsmData(c);
      setLoading(false);
    }).catch(() => setLoading(false));
  }, [selectedId]);

  const selectedCompany = companies.find(c => c.id === selectedId);

  const handleSync = async () => {
    try {
      setIsSyncing(true);
      setSyncMsg('동기화 시작 중...');
      const res = await fetchApi('/companies/sync', { method: 'POST' });
      if (res.message === "이미 동기화가 진행 중입니다.") {
        setSyncMsg(res.message);
      }
    } catch (e) {
      setSyncMsg('동기화 요청 실패');
      setTimeout(() => setSyncMsg(''), 3000);
      setIsSyncing(false);
    }
  };

  const handleStopSync = async () => {
    try {
      await fetchApi('/companies/sync/stop', { method: 'POST' });
      setSyncMsg('중지 요청 접수됨...');
    } catch (e) {
      console.error(e);
    }
  };

  return (
    <div className="space-y-8 animate-fade-in-up">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">종합 현황판</h1>
          <p className="text-sm text-dark-400 mt-1">IFRS17 기반 보험사 계리 핵심 지표</p>
        </div>
        <div className="flex items-center gap-3">
          {syncMsg && <span className="text-xs font-medium text-primary-400 bg-primary-500/10 px-3 py-1.5 rounded-lg border border-primary-500/20">{syncMsg}</span>}
          
          {isSyncing ? (
            <button
              onClick={handleStopSync}
              className="flex items-center gap-2 bg-rose-500/20 hover:bg-rose-500/30 border border-rose-500/50 text-rose-200 rounded-xl px-4 py-2.5 text-sm transition-all shadow-sm shadow-rose-900/20"
            >
              🛑 중지
            </button>
          ) : (
            <button
              onClick={handleSync}
              className="flex items-center gap-2 bg-dark-800/80 hover:bg-dark-700/80 border border-primary-800/50 text-white rounded-xl px-4 py-2.5 text-sm transition-all shadow-sm shadow-primary-900/20"
            >
              🔄 DART 전체 지표 업데이트
            </button>
          )}
          <select
            id="company-select"
            value={selectedId || ''}
            onChange={e => setSelectedId(Number(e.target.value))}
            className="bg-dark-800/80 border border-primary-800/30 text-white rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500/50 backdrop-blur-lg"
          >
            {companies.map(c => (
              <option key={c.id} value={c.id}>{c.company_name} ({c.sector === 'life' ? '생명' : '손보'})</option>
            ))}
          </select>
        </div>
      </div>

      {/* KPI Cards */}
      {metrics && (
        <div className="grid grid-cols-1 md:grid-cols-3 xl:grid-cols-5 gap-5">
          <KPICard
            title="보유 CSM"
            value={metrics.csm_balance ? Math.round(metrics.csm_balance * 10000).toLocaleString() : '-'}
            unit="억원"
            change={metrics.yoy?.csm_balance}
            icon="📦"
            color="primary"
          />
          <KPICard
            title="신계약 CSM"
            value={metrics.csm_new_biz ? Math.round(metrics.csm_new_biz * 10000).toLocaleString() : '-'}
            unit="억원"
            change={null}
            icon="🆕"
            color="emerald"
          />
          <KPICard
            title="K-ICS 비율"
            value={metrics.kics_ratio?.toFixed(1)}
            unit="%"
            change={metrics.yoy?.kics_ratio}
            changeLabel="%p YoY"
            icon="🛡️"
            color="amber"
          />
          <KPICard
            title="보험손익"
            value={formatBillion(metrics.insurance_profit)}
            change={metrics.yoy?.insurance_profit}
            icon="💰"
            color="rose"
          />
          <KPICard
            title="투자손익"
            value={formatBillion(metrics.investment_profit)}
            change={null}
            icon="📈"
            color="emerald"
          />
        </div>
      )}

      {/* CSM 추이 차트 */}
      {csmData && (
        <div className="glass-card p-6">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h2 className="text-lg font-bold text-white">CSM 추이</h2>
              <p className="text-xs text-dark-400 mt-1">실적(실선) + 편향보정 전망(점선+밴드)</p>
            </div>
            <button
              onClick={() => navigate(`/company/${selectedId}`)}
              className="text-xs text-primary-400 hover:text-primary-300 transition-colors font-medium"
            >
              상세 보기 →
            </button>
          </div>
          <ResponsiveContainer width="100%" height={350}>
            <ComposedChart data={csmData.time_series} margin={{ top: 5, right: 30, left: 20, bottom: 5 }}>
              <defs>
                <linearGradient id="csmGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#6366f1" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="bandGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#a78bfa" stopOpacity={0.15} />
                  <stop offset="95%" stopColor="#a78bfa" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(99,102,241,0.1)" />
              <XAxis dataKey="period" tick={{ fill: '#94a3b8', fontSize: 12 }} axisLine={{ stroke: 'rgba(99,102,241,0.2)' }} />
              <YAxis tick={{ fill: '#94a3b8', fontSize: 12 }} axisLine={{ stroke: 'rgba(99,102,241,0.2)' }} />
              <Tooltip
                contentStyle={{ background: 'rgba(15,23,42,0.95)', border: '1px solid rgba(99,102,241,0.3)', borderRadius: 12, color: '#e2e8f0' }}
                formatter={(value, name) => {
                  const labels = { actual: '실적', forecast_base: 'Base 전망', forecast_bull: 'Bull', forecast_bear: 'Bear' };
                  return [value ? `${Math.round(value * 10000).toLocaleString()}억` : '-', labels[name] || name];
                }}
              />
              {/* Bear 밴드 */}
              <Area type="monotone" dataKey="forecast_bear" stroke="none" fill="url(#bandGrad)" fillOpacity={1} />
              {/* Bull 밴드 */}
              <Area type="monotone" dataKey="forecast_bull" stroke="none" fill="url(#bandGrad)" fillOpacity={1} />
              {/* 실적 실선 */}
              <Line type="monotone" dataKey="actual" stroke="#6366f1" strokeWidth={3} dot={{ fill: '#6366f1', r: 5, strokeWidth: 2, stroke: '#1e1b4b' }} />
              {/* Base 전망 점선 */}
              <Line type="monotone" dataKey="forecast_base" stroke="#a78bfa" strokeWidth={2} strokeDasharray="8 4" dot={{ fill: '#a78bfa', r: 4, strokeWidth: 2, stroke: '#1e1b4b' }} />
            </ComposedChart>
          </ResponsiveContainer>
          <div className="flex items-center gap-6 mt-4 justify-center">
            <div className="flex items-center gap-2">
              <div className="w-6 h-0.5 bg-primary-500 rounded" />
              <span className="text-xs text-dark-400">실적 공시</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-6 h-0.5 bg-primary-300 rounded" style={{ borderBottom: '2px dashed #a78bfa' }} />
              <span className="text-xs text-dark-400">편향보정 전망</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-6 h-3 bg-primary-300/10 rounded" />
              <span className="text-xs text-dark-400">Bull/Bear 밴드</span>
            </div>
          </div>
        </div>
      )}

      {/* 회사 목록 테이블 */}
      <div className="glass-card overflow-hidden">
        <div className="p-6 border-b border-primary-900/20">
          <h2 className="text-lg font-bold text-white">커버리지 보험사</h2>
          <p className="text-xs text-dark-400 mt-1">클릭하여 상세 분석 보기</p>
        </div>
        <div className="overflow-x-auto">
          <table className="data-table">
            <thead>
              <tr>
                <th>보험사</th>
                <th>업종</th>
                <th>종목코드</th>
                <th>상장여부</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {companies.map(c => (
                <tr
                  key={c.id}
                  className="cursor-pointer"
                  onClick={() => { setSelectedId(c.id); navigate(`/company/${c.id}`); }}
                >
                  <td className="font-medium text-white">{c.company_name}</td>
                  <td>
                    <span className={`badge ${c.sector === 'life' ? 'bg-primary-500/15 text-primary-300' : 'bg-emerald-500/15 text-emerald-300'}`}>
                      {c.sector === 'life' ? '생명' : '손보'}
                    </span>
                  </td>
                  <td className="text-dark-400 font-mono text-xs">{c.ticker || '-'}</td>
                  <td>{c.listed ? <span className="text-emerald-400">●</span> : <span className="text-dark-500">○</span>}</td>
                  <td className="text-primary-400">→</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
