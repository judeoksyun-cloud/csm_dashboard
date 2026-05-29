import { useState, useEffect, useMemo } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { BarChart, Bar, LineChart, Line, PieChart, Pie, Cell, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine } from 'recharts'
import { fetchApi } from '../utils/api'
import { formatTrillion, formatBillion, formatPercent } from '../utils/formatters'
import KPICard from '../components/KPICard'

export default function CompanyDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [company, setCompany] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [csmData, setCsmData] = useState(null);
  const [rollforwardData, setRollforwardData] = useState(null);
  const [scenario, setScenario] = useState('');
  const [kicsData, setKicsData] = useState([]);
  const [pnlData, setPnlData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [syncStatus, setSyncStatus] = useState(null);

  useEffect(() => {
    if (!id) return;
    console.log("Fetching data for company ID:", id);
    setLoading(true);
    
    Promise.all([
      fetchApi('/companies').catch(e => { console.error("Companies fetch failed", e); return []; }),
      fetchApi(`/companies/${id}/metrics`).catch(e => { console.error("Metrics fetch failed", e); return {}; }),
      fetchApi(`/companies/${id}/csm`).catch(e => { console.error("CSM fetch failed", e); return { historical_waterfalls: [], time_series: [] }; }),
      fetchApi(`/companies/${id}/forecasts/rollforward`).catch(e => { console.error("Rollforward fetch failed", e); return {}; }),
      fetchApi(`/companies/${id}/kics`).catch(e => { console.error("KICS fetch failed", e); return []; }),
      fetchApi(`/companies/${id}/pnl`).catch(e => { console.error("PNL fetch failed", e); return []; }),
    ]).then(([companies, m, c, rf, k, p]) => {
      console.log("Data loaded successfully", { companyCount: companies?.length, hasMetrics: !!m, hasCsm: !!c });
      
      if (Array.isArray(companies)) {
        const found = companies.find(co => co.id === Number(id));
        setCompany(found);
      }
      
      setMetrics(m || {});
      setCsmData(c || { historical_waterfalls: [], time_series: [] });
      setRollforwardData(rf?.rollforward || rf || {});
      setKicsData(k || []);
      setPnlData(p || []);
      setLoading(false);
    }).catch(err => {
      console.error("Critical error in Promise.all:", err);
      setLoading(false);
    });

    // 동기화 상태 폴링 로직 추가
    let interval;
    const checkStatus = async () => {
      try {
        const res = await fetchApi('/companies/sync/status');
        setSyncStatus(res);
      } catch (e) {
        console.error("Sync status check error:", e);
      }
    };
    checkStatus();
    interval = setInterval(checkStatus, 3000);
    return () => clearInterval(interval);
  }, [id]);

  const historicalPeriods = useMemo(() => {
    return csmData?.historical_waterfalls?.map(w => w.period) || [];
  }, [csmData]);

  useEffect(() => {
    if (!scenario && (historicalPeriods.length > 0 || (rollforwardData && Object.keys(rollforwardData).length > 0))) {
      if (historicalPeriods.length > 0) {
        setScenario(historicalPeriods[historicalPeriods.length - 1]);
      } else if (rollforwardData?.Base || rollforwardData?.Worst) {
        setScenario('Base');
      }
    }
  }, [historicalPeriods, rollforwardData, scenario]);

  const handleSync = async () => {
    setSyncing(true);
    try {
      await fetchApi(`/companies/sync?company_id=${id}`, { method: 'POST' });
      // 요청 성공 - 상단 진행 상태 표시로 자동 반영됨
    } catch (error) {
      console.error('동기화 요청 실패:', error);
    }
    setSyncing(false);
  };

  if (loading) {
    return <div className="flex items-center justify-center h-96 text-dark-400">데이터 로딩 중...</div>;
  }

  if (!company && !loading) {
    return (
      <div className="flex flex-col items-center justify-center h-96 text-dark-400 gap-4">
        <p>해당 보험사 정보를 찾을 수 없습니다. (ID: {id})</p>
        <button onClick={() => navigate('/')} className="text-indigo-400 hover:underline">대시보드로 돌아가기</button>
      </div>
    );
  }

  const isHistorical = historicalPeriods.includes(scenario);
  const activeHistorical = isHistorical ? csmData?.historical_waterfalls?.find(w => w.period === scenario) : null;
  const activeRollforward = !isHistorical && rollforwardData ? (rollforwardData[scenario]?.[0] || null) : null;

  const waterfallData = activeRollforward ? [
    { name: '기시잔액', value: activeRollforward.beg_csm, fill: '#6366f1' },
    { name: '신계약', value: activeRollforward.new_biz, fill: '#34d399' },
    { name: '이자부리', value: activeRollforward.interest, fill: '#2dd4bf' },
    { name: '조정', value: activeRollforward.adjustment, fill: '#fbbf24' },
    { name: '상각', value: -(activeRollforward.amort || 0), fill: '#f87171' },
    { name: '기말잔액', value: activeRollforward.end_csm, fill: '#818cf8' },
  ] : (activeHistorical ? [
    { name: '기초잔액', value: activeHistorical.opening_balance, fill: '#6366f1' },
    { name: '신계약', value: activeHistorical.new_business, fill: '#34d399' },
    { name: '이자부리', value: activeHistorical.interest || 0, fill: '#2dd4bf' },
    { name: '조정', value: activeHistorical.adjustment || 0, fill: '#fbbf24' },
    { name: '상각', value: activeHistorical.amortization || 0, fill: '#f87171' },
    { name: '기말잔액', value: activeHistorical.closing_balance, fill: '#818cf8' },
  ] : []);

  const pbd = activeHistorical?.product_breakdown;
  const productData = (pbd && typeof pbd === 'object') ? [
    { name: '사망', value: pbd.death || 0 },
    { name: '건강', value: pbd.health || 0 },
    { name: '금융/저축', value: pbd.finance || 0 },
  ].filter(d => d.value > 0) : null;
  const productColors = ['#f43f5e', '#10b981', '#3b82f6'];

  return (
    <div className="space-y-8 animate-fade-in-up p-2">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <button onClick={() => navigate('/')} className="text-dark-400 hover:text-white transition-colors text-sm">
            ← 현황판
          </button>
          <div>
            <h1 className="text-2xl font-bold text-white">{company?.company_name}</h1>
            <p className="text-sm text-dark-400 mt-1">
              {company?.sector === 'life' ? '생명보험' : '손해보험'}
              {company?.ticker && ` · ${company.ticker}`}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {syncStatus?.is_running && (
            <div className="flex flex-col items-end">
              <span className="text-[10px] text-primary-400 font-semibold animate-pulse">동기화 진행 중...</span>
              <span className="text-[11px] text-dark-400">{syncStatus.company_name} {syncStatus.period}</span>
            </div>
          )}
          <button 
            onClick={handleSync}
            disabled={syncing || syncStatus?.is_running}
            className={`px-4 py-2 rounded-lg font-medium transition-all text-sm flex items-center gap-2 ${
              syncStatus?.is_running 
              ? 'bg-primary-900/10 text-primary-500 border border-primary-500/20 cursor-not-allowed'
              : 'bg-indigo-600/20 text-indigo-400 border border-indigo-500/30 hover:bg-indigo-600/30'
            }`}
          >
            {syncing ? '요청 중...' : syncStatus?.is_running ? '🔄 업데이트 중' : '🔄 개별 데이터 업데이트'}
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      {metrics && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
          <KPICard title="보유 CSM" value={metrics.csm_balance ? Math.round(metrics.csm_balance * 10000).toLocaleString() : '-'} unit="억원" change={metrics.yoy?.csm_balance} icon="📦" color="primary" />
          <KPICard title="K-ICS 비율" value={metrics.kics_ratio?.toFixed(1)} unit="%" change={metrics.yoy?.kics_ratio} changeLabel="%p YoY" icon="🛡️" color="amber" />
          <KPICard title="보험손익" value={formatBillion(metrics.insurance_profit)} change={metrics.yoy?.insurance_profit} icon="💰" color="emerald" />
          <KPICard title="당기순이익" value={formatBillion(metrics.net_income)} change={metrics.yoy?.net_income} icon="📊" color="rose" />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Waterfall Chart */}
        <div className="glass-card p-6">
          <div className="flex justify-between items-center mb-4 flex-wrap gap-2">
            <div>
              <h2 className="text-lg font-bold text-white mb-1">CSM 워터폴 분석</h2>
              <p className="text-xs text-dark-400">{isHistorical ? activeHistorical?.period : activeRollforward?.year} 기준</p>
            </div>
            <div className="flex bg-slate-800/50 rounded-lg p-1 border border-slate-700/50 overflow-x-auto">
              {historicalPeriods.map(p => (
                <button 
                  key={p}
                  className={`px-3 py-1 text-xs rounded-md transition-colors whitespace-nowrap ${scenario === p ? 'bg-indigo-500 text-white font-medium' : 'text-slate-400 hover:text-white'}`}
                  onClick={() => setScenario(p)}
                >{p}</button>
              ))}
              {rollforwardData && (rollforwardData.Base || rollforwardData.Worst) && (
                <>
                  <button 
                    className={`px-3 py-1 text-xs rounded-md transition-colors whitespace-nowrap ${scenario === 'Base' ? 'bg-emerald-500 text-white font-medium' : 'text-slate-400 hover:text-white'}`}
                    onClick={() => setScenario('Base')}
                  >Base 전망</button>
                  <button 
                    className={`px-3 py-1 text-xs rounded-md transition-colors whitespace-nowrap ${scenario === 'Worst' ? 'bg-rose-500 text-white font-medium' : 'text-slate-400 hover:text-white'}`}
                    onClick={() => setScenario('Worst')}
                  >Worst 전망</button>
                </>
              )}
            </div>
          </div>
          
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={waterfallData} margin={{ top: 5, right: 20, left: 20, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(99,102,241,0.1)" />
              <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 11 }} />
              <YAxis tick={{ fill: '#94a3b8', fontSize: 12 }} />
              <Tooltip
                contentStyle={{ background: 'rgba(15,23,42,0.95)', border: '1px solid rgba(99,102,241,0.3)', borderRadius: 12 }}
                formatter={(v) => [`${Math.round(v * 10000).toLocaleString()}억`, '']}
              />
              <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                {waterfallData.map((entry, i) => (
                  <Cell key={i} fill={entry.fill} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          
          {activeRollforward ? (
            <div className="mt-4 p-3 bg-indigo-900/20 border border-indigo-500/20 rounded-lg">
              <div className="flex items-start gap-2">
                <span className="text-xl">💡</span>
                <div>
                  <p className="text-xs font-semibold text-indigo-300 mb-1">전망 산출 근거 (Rationale)</p>
                  <p className="text-sm text-slate-300 leading-relaxed">{activeRollforward.rationale}</p>
                </div>
              </div>
            </div>
          ) : (
            <div className="mt-4 p-3 bg-slate-800/50 border border-slate-700/50 rounded-lg flex items-center justify-between">
               <div>
                  <p className="text-xs font-semibold text-slate-300 mb-1">과거 실적 기준</p>
                  <p className="text-sm text-slate-400">공시된 결산 보고서 수치입니다.</p>
               </div>
               {productData && (
                 <div className="w-32 h-20 relative -mt-6">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={productData}
                          cx="50%" cy="100%"
                          startAngle={180} endAngle={0}
                          innerRadius={25} outerRadius={40}
                          paddingAngle={2}
                          dataKey="value"
                        >
                          {productData.map((entry, index) => (
                            <Cell key={`cell-${index}`} fill={productColors[index % productColors.length]} />
                          ))}
                        </Pie>
                        <Tooltip formatter={(v) => [`${Math.round(v).toLocaleString()}백만원`, '']} />
                      </PieChart>
                    </ResponsiveContainer>
                 </div>
               )}
            </div>
          )}
        </div>

        {/* K-ICS Chart */}
        <div className="glass-card p-6">
          <h2 className="text-lg font-bold text-white mb-1">K-ICS 비율 추이</h2>
          <p className="text-xs text-dark-400 mb-6">규제 최저선 150%</p>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={kicsData}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(99,102,241,0.1)" />
              <XAxis dataKey="period" tick={{ fill: '#94a3b8', fontSize: 12 }} />
              <YAxis tick={{ fill: '#94a3b8', fontSize: 12 }} domain={['auto', 'auto']} />
              <Tooltip contentStyle={{ background: 'rgba(15,23,42,0.95)', border: '1px solid rgba(99,102,241,0.3)', borderRadius: 12 }} />
              <ReferenceLine y={150} stroke="#f87171" strokeDasharray="8 4" />
              <Line type="monotone" dataKey="kics_ratio" stroke="#fbbf24" strokeWidth={3} dot={{ fill: '#fbbf24', r: 5 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* PnL Chart */}
      <div className="glass-card p-6">
        <h2 className="text-lg font-bold text-white mb-1">손익 구성 추이</h2>
        <p className="text-xs text-dark-400 mb-6">보험손익 · 투자손익 · 당기순이익</p>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={pnlData}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(99,102,241,0.1)" />
            <XAxis dataKey="period" tick={{ fill: '#94a3b8', fontSize: 12 }} />
            <YAxis tick={{ fill: '#94a3b8', fontSize: 12 }} />
            <Tooltip
              contentStyle={{ background: 'rgba(15,23,42,0.95)', border: '1px solid rgba(99,102,241,0.3)', borderRadius: 12 }}
              formatter={(v) => v ? `${v.toLocaleString()}억` : '-'}
            />
            <Bar dataKey="insurance_profit" fill="#6366f1" radius={[4, 4, 0, 0]} />
            <Bar dataKey="investment_profit" fill="#34d399" radius={[4, 4, 0, 0]} />
            <Bar dataKey="net_income" fill="#a78bfa" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
