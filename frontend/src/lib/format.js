export const int = (n) => Number(n).toLocaleString('en-US')

export const pct = (n, digits = 1) => `${Number(n).toFixed(digits)}%`

export const signedPct = (n) => {
  const v = Math.round(n)
  return `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v)}%`
}

// Đầu vào là nghìn giờ (đơn vị của vw_content_totals)
export const thousandHours = (k) => (k >= 1000 ? `${(k / 1000).toFixed(1)}M giờ` : `${k.toFixed(0)}K giờ`)

const CATEGORY_LABELS = {
  Truyen_Hinh: 'Truyền hình',
  Phim_Truyen: 'Phim truyện',
  The_Thao: 'Thể thao',
  Thieu_Nhi: 'Thiếu nhi',
  Giai_Tri: 'Giải trí',
}

// "Truyen_Hinh-Phim_Truyen" → "Truyền hình, Phim truyện"
export const contentLabel = (value) =>
  value ? value.split('-').map((v) => CATEGORY_LABELS[v] ?? v).join(', ') : 'Chưa có dữ liệu'
