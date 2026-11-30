import { supabase } from '../supabase'

async function rows(query) {
  const { data, error } = await query
  if (error) throw error
  return data
}

const sumUsers = (list) => list.reduce((total, r) => total + r.n_users, 0)

// T6 và T7 là mã kỳ trong database: T6 = 1–2/6/2022, T7 = 1–2/7/2022.
// Các con số ở phần tổng quan lấy từ mart, riêng M2 được đọc qua một view tổng hợp.
export async function loadOverview() {
  const [top, transitions, totals] = await Promise.all([
    rows(supabase.from('mart_search_top_category').select('*')),
    rows(supabase.from('mart_search_transition').select('*')),
    // M2 bật RLS và không mở cho anon, nên trang web đọc qua view này
    rows(supabase.from('vw_content_totals').select('*').single()),
  ])
  if (!top.length || !transitions.length) throw new Error('Mart không trả về dòng nào')

  const usersT6 = sumUsers(top.filter((r) => r.month === 'T6'))
  const usersT7 = sumUsers(top.filter((r) => r.month === 'T7'))
  const usersBoth = sumUsers(transitions)

  // Other nghĩa là chưa rõ thể loại, nên không thể kết luận user đã đổi hay giữ nguyên
  const known = transitions.filter((r) => r.category_t6 !== 'Other' && r.category_t7 !== 'Other')
  const moved = known.filter((r) => r.category_t6 !== r.category_t7)
  const usersKnown = sumUsers(known)

  // Xoay M1 từ dạng long (kỳ, thể loại) sang wide (mỗi thể loại một dòng)
  const byCategory = {}
  for (const r of top) {
    byCategory[r.category] ??= { category: r.category, T6: 0, T7: 0 }
    byCategory[r.category][r.month] = r.n_users
  }
  const search = Object.values(byCategory)
    .filter((r) => r.category !== 'Other')
    .sort((a, b) => b.T7 - a.T7)
    .slice(0, 10)
    .map((r) => ({
      ...r,
      change: r.T6 ? (100 * (r.T7 - r.T6)) / r.T6 : null,
      shareT6: (100 * r.T6) / usersT6,
      shareT7: (100 * r.T7) / usersT7,
    }))

  const watch = [
    { name: 'Truyền hình', hours: Number(totals.truyen_hinh_k) },
    { name: 'Phim truyện', hours: Number(totals.phim_truyen_k) },
    { name: 'Thể thao', hours: Number(totals.the_thao_k) },
    { name: 'Thiếu nhi', hours: Number(totals.thieu_nhi_k) },
    { name: 'Giải trí', hours: Number(totals.giai_tri_k) },
  ]
  const allHours = watch.reduce((total, r) => total + r.hours, 0)

  return {
    contracts: totals.total_records,
    // Bao hàm–loại trừ: user tìm ở cả hai kỳ bị đếm hai lần trong M1
    users: usersT6 + usersT7 - usersBoth,
    usersKnown,
    changedPct: (100 * sumUsers(moved)) / usersKnown,
    search,
    watch: watch
      .map((r) => ({ ...r, share: (100 * r.hours) / allHours }))
      .sort((a, b) => b.hours - a.hours),
    transitions: [...moved].sort((a, b) => b.n_users - a.n_users).slice(0, 5),
  }
}

export const loadCustomers = () =>
  rows(supabase.from('dim_customer').select('user_id, full_name, city, package').order('full_name'))

export const loadProfile = (userId) =>
  rows(supabase.from('vw_customer_360').select('*').eq('user_id', userId).single())

// Khách mẫu hiện sẵn: có tìm kiếm ở cả hai kỳ nên thẻ có đủ thông tin
export const loadSampleProfile = () =>
  rows(
    supabase.from('vw_customer_360').select('*')
      .eq('search_type', 'Changed').not('most_watch', 'is', null)
      .order('user_id').limit(1).single(),
  )
