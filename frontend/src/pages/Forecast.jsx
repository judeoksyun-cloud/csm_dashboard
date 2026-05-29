import { useState, useEffect } from 'react'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell, ReferenceLine } from 'recharts'
import { fetchApi } from '../utils/api'

export default function Forecast() {
  const [companies, setCompanies] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [forecasts, setForecasts] = useState(null);
  const [biasData, setBiasData] = useState(null);
  const [selectedField, setSelectedField] = useState('insurance_profit');
  const [showDetail, setShowDetail] = useState(false);

  const FIELD_LABELS = {
    csm_balance: { label: 'CSM 잔액', unit: '억원' },
    insurance_profit: { label: '보험손익', unit: '억원' },
    net_income: { label: '당기순이익', unit: '억원' },
    kics_ratio: { label: 'K-ICS 비율', unit: '%' },
  };

  useEffect(() => {
    fetchApi('/companies').then(data => {
      setCompanies(data);
      // 전망 데이터가 있는 삼성생명을 기본 선택 (seed data 기준)
      const preferred = data.find(c => c.company_name === '삼성생명');
      if (preferred) setSelectedId(preferred.id);
      else if (data.length > 0) setSelectedId(data[0].id);
    });
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    Promise.all([
      fetchApi(`/companies/${selectedId}/forecasts`).catch(() => null),
      fetchApi(`/companies/${selectedId}/bias-correction`).catch(() => null),
    ]).then(([f, b]) => {
      setForecasts(f);
      setBiasData(b);
    });
  }, [selectedId]);

  const selectedCompany = companies.find(c => c.id === selectedId);

  // 선택된 필드의 연도별 시나리오 데이터
  const scenarioData = [];
  if (forecasts?.forecasts) {
    Object.entries(forecasts.forecasts).forEach(([year, fields]) => {
      const fieldData = fields[selectedField];
      if (fieldData) {
        scenarioData.push({
          year: `${year}E`,
          raw: fieldData.raw_consensus,
          base: fieldData.adj_consensus,
          bull: fieldData.bull,
          bear: fieldData.bear,
          discount: fieldData.avg_discount,
          count: fieldData.report_count,
        });
      }
    });
  }

  return (
    <div className="space-y-8 animate-fade-in-up">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">전망 & 컨센서스</h1>
          <p className="text-sm text-dark-400 mt-1">애널리스트 전망치 편향 보정 분석</p>
        </div>
        <select
          id="forecast-company-select"
          value={selectedId || ''}
          onChange={e => setSelectedId(Number(e.target.value))}
          className="bg-dark-800/80 border border-primary-800/30 text-white rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500/50"
        >
          {companies.map(c => (
            <option key={c.id} value={c.id}>{c.company_name}</option>
          ))}
        </select>
      </div>

      {/* 필드 선택 */}
      <div className="flex gap-2">
        {Object.entries(FIELD_LABELS).map(([field, { label }]) => (
          <button
            key={field}
            onClick={() => setSelectedField(field)}
            className={`px-4 py-2 rounded-xl text-sm font-medium transition-all ${
              selectedField === field
                ? 'bg-primary-500/20 text-primary-300 border border-primary-400/30'
                : 'text-dark-400 hover:text-dark-300 bg-dark-800/40 border border-dark-700/30'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {scenarioData.length > 0 ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* 시나리오 비교 차트 */}
          <div className="lg:col-span-2 glass-card p-6">
            <h2 className="text-lg font-bold text-white mb-1">
              {selectedCompany?.company_name} {FIELD_LABELS[selectedField]?.label} 전망
            </h2>
            <p className="text-xs text-dark-400 mb-6">원본 컨센서스 vs 편향 보정 시나리오</p>

            <ResponsiveContainer width="100%" height={350}>
              <BarChart data={scenarioData} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(99,102,241,0.1)" />
                <XAxis dataKey="year" tick={{ fill: '#94a3b8', fontSize: 12 }} axisLine={{ stroke: 'rgba(99,102,241,0.2)' }} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 12 }} axisLine={{ stroke: 'rgba(99,102,241,0.2)' }} />
                <Tooltip
                  contentStyle={{ background: 'rgba(15,23,42,0.95)', border: '1px solid rgba(99,102,241,0.3)', borderRadius: 12, color: '#e2e8f0' }}
                  formatter={(v, name) => {
                    const labels = { raw: '원본 컨센서스', base: 'Base (편향보정)', bull: 'Bull (25%)', bear: 'Bear (25%)' };
                    const unit = FIELD_LABELS[selectedField]?.unit || '';
                    let displayVal = v;
                    if (selectedField === 'csm_balance' && v != null) {
                      displayVal = Math.round(v * 10000);
                    }
                    return [displayVal != null ? `${displayVal.toLocaleString()} ${unit}` : '-', labels[name] || name];
                  }}
                />
                <Bar dataKey="raw" fill="#475569" radius={[4, 4, 0, 0]} name="raw" />
                <Bar dataKey="base" fill="#6366f1" radius={[4, 4, 0, 0]} name="base" />
                <Bar dataKey="bull" fill="#34d399" radius={[4, 4, 0, 0]} name="bull" />
                <Bar dataKey="bear" fill="#f87171" radius={[4, 4, 0, 0]} name="bear" />
              </BarChart>
            </ResponsiveContainer>

            <div className="flex items-center gap-6 mt-4 justify-center flex-wrap">
              <div className="flex items-center gap-2"><div className="w-3 h-3 rounded bg-dark-600" /><span className="text-xs text-dark-400">원본 컨센서스</span></div>
              <div className="flex items-center gap-2"><div className="w-3 h-3 rounded bg-primary-500" /><span className="text-xs text-dark-400">Base (편향보정)</span></div>
              <div className="flex items-center gap-2"><div className="w-3 h-3 rounded bg-emerald-400" /><span className="text-xs text-dark-400">Bull (25%)</span></div>
              <div className="flex items-center gap-2"><div className="w-3 h-3 rounded bg-red-400" /><span className="text-xs text-dark-400">Bear (25%)</span></div>
            </div>
          </div>

          {/* 전망 상세 패널 */}
          <div className="glass-card p-6 space-y-6">
            {scenarioData.map(s => (
              <div key={s.year} className="space-y-3">
                <h3 className="text-sm font-bold text-white">{s.year} 전망</h3>
                <div className="space-y-2">
                  {[
                    { label: '원본 컨센서스', value: s.raw, color: 'text-dark-400' },
                    { label: 'Base (권장)', value: s.base, color: 'text-primary-300', bold: true },
                    { label: 'Bull (25%)', value: s.bull, color: 'text-emerald-300' },
                    { label: 'Bear (25%)', value: s.bear, color: 'text-red-300' },
                  ].map(item => (
                    <div key={item.label} className="flex items-center justify-between">
                      <span className={`text-xs ${item.color}`}>{item.label}</span>
                      <span className={`text-sm font-mono ${item.color} ${item.bold ? 'font-bold' : ''}`}>
                        {item.value != null ? `${(selectedField === 'csm_balance' ? Math.round(item.value * 10000) : item.value).toLocaleString()}` : '-'} <span className="text-xs text-dark-500">{FIELD_LABELS[selectedField]?.unit}</span>
                      </span>
                    </div>
                  ))}
                </div>
                <div className="pt-2 border-t border-dark-700/50">
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-amber-400">⚠ 편향 보정률</span>
                    <span className="text-xs font-mono text-amber-300">-{s.discount?.toFixed(1)}%</span>
                  </div>
                  <div className="flex items-center justify-between mt-1">
                    <span className="text-xs text-dark-400">📊 반영 리포트</span>
                    <span className="text-xs text-dark-300">{s.count}개</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="glass-card p-12 text-center">
          <p className="text-dark-400">선택한 보험사의 전망 데이터가 없습니다.</p>
          <p className="text-xs text-dark-500 mt-2">애널리스트 리포트 업로드 후 확인할 수 있습니다.</p>
        </div>
      )}

      {/* 편향 보정 상세 */}
      {biasData && (
        <div className="glass-card p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-bold text-white">편향 보정 근거</h2>
            <button onClick={() => setShowDetail(!showDetail)} className="text-xs text-primary-400 hover:text-primary-300 transition-colors">
              {showDetail ? '접기 ▲' : '상세보기 ▼'}
            </button>
          </div>
          {showDetail && (
            <div className="space-y-4 animate-fade-in-up">
              <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
                {Object.entries(biasData.bias_factors || {}).map(([field, factor]) => (
                  <div key={field} className="p-3 rounded-xl bg-dark-800/50 text-center">
                    <p className="text-xs text-dark-400 mb-1">{field.replace(/_/g, ' ')}</p>
                    <p className="text-lg font-bold text-primary-300">{((1 - factor) * 100).toFixed(0)}%</p>
                    <p className="text-xs text-dark-500">하향 보정</p>
                  </div>
                ))}
              </div>
              <div className="p-4 rounded-xl bg-dark-800/30 border border-amber-500/10">
                <p className="text-xs text-amber-400 mb-2">⚠ 보정 원칙</p>
                <ul className="text-xs text-dark-400 space-y-1">
                  <li>• 항목별 보정: 문헌 기반 업계 평균 편향 계수 적용</li>
                  <li>• 전망기간 할인: 불확실성 증가 반영 (1년 후 -3%, 2년 후 -6%)</li>
                  <li>• 낙관도 할인: 리포트별 낙관 편향 점수(1~5점) 기반 추가 할인</li>
                  <li>• 실적 공시 후 EMA(α=0.3) 방식으로 편향 계수 자동 갱신</li>
                </ul>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
