export function formatTrillion(value) {
  if (value == null) return '-';
  return `${value.toFixed(1)}조`;
}

export function formatBillion(value) {
  if (value == null) return '-';
  if (Math.abs(value) >= 10000) return `${(value / 10000).toFixed(1)}조`;
  return `${value.toLocaleString()}억`;
}

export function formatPercent(value) {
  if (value == null) return '-';
  return `${value.toFixed(1)}%`;
}

export function formatYoY(value) {
  if (value == null) return '';
  const prefix = value > 0 ? '▲' : value < 0 ? '▼' : '';
  const sign = value > 0 ? '+' : '';
  return `${prefix} ${sign}${value.toFixed(1)}%`;
}

export function formatYoYPoints(value) {
  if (value == null) return '';
  const prefix = value > 0 ? '▲' : value < 0 ? '▼' : '';
  const sign = value > 0 ? '+' : '';
  return `${prefix} ${sign}${value.toFixed(1)}%p`;
}

export function getSectorLabel(sector) {
  return sector === 'life' ? '생명보험' : '손해보험';
}

export function getSectorColor(sector) {
  return sector === 'life' ? '#818cf8' : '#34d399';
}
