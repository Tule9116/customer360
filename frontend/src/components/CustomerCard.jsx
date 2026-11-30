import { contentLabel } from '../lib/format'

// Only_T6 / Only_T7 chỉ có dữ liệu một kỳ, không thể kết luận là "đổi"
const SEARCH_TYPES = {
  Same: 'Giữ nguyên thể loại',
  Changed: 'Đã đổi thể loại',
  Only_T6: 'Chỉ tìm kiếm ở kỳ 1–2/6',
  Only_T7: 'Chỉ tìm kiếm ở kỳ 1–2/7',
}

const ACTIVE_LEVELS = { High: 'Cao (trên 4/7 ngày)', Low: 'Thấp (tối đa 4/7 ngày)' }

const hours = (seconds) => {
  const h = seconds / 3600
  return h < 0.1 ? 'dưới 0.1 giờ' : `${h.toFixed(1)} giờ`
}

function Fact({ label, children }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  )
}

function SearchPeriod({ label, keyword, category }) {
  return (
    <div className="period">
      <span>{label}</span>
      <strong>{keyword ?? 'Không tìm kiếm'}</strong>
      {category && <span>{category}</span>}
    </div>
  )
}

export default function CustomerCard({ data }) {
  const watched = [
    { name: 'Truyền hình', seconds: data.total_truyen_hinh },
    { name: 'Phim truyện', seconds: data.total_phim_truyen },
    { name: 'Thể thao', seconds: data.total_the_thao },
    { name: 'Thiếu nhi', seconds: data.total_thieu_nhi },
    { name: 'Giải trí', seconds: data.total_giai_tri },
  ].filter((r) => r.seconds > 0).sort((a, b) => b.seconds - a.seconds)

  return (
    <article className="panel customer">
      <header>
        <h3>{data.full_name}</h3>
        <p className="panel-sub">
          {data.city} · Gói {data.package} · {data.is_active ? 'Đang hoạt động' : 'Ngừng hoạt động'}
        </p>
      </header>

      <dl className="facts">
        <Fact label="Mã khách hàng">{data.user_id}</Fact>
        <Fact label="Tuổi">{data.age}</Fact>
        <Fact label="Giới tính">{{ Male: 'Nam', Female: 'Nữ', Other: 'Khác' }[data.gender] ?? '—'}</Fact>
        <Fact label="Ngày tham gia">{data.joined_date}</Fact>
      </dl>

      <section>
        <h4>Tìm kiếm: {SEARCH_TYPES[data.search_type] ?? 'Chưa có dữ liệu'}</h4>
        <div className="periods">
          <SearchPeriod label="1–2/6/2022" keyword={data.most_search_t6} category={data.category_t6} />
          <SearchPeriod label="1–2/7/2022" keyword={data.most_search_t7} category={data.category_t7} />
        </div>
      </section>

      <section>
        <h4>Xem trong kỳ 1–7/4/2022</h4>
        <dl className="facts three">
          <Fact label="Xem nhiều nhất">{contentLabel(data.most_watch)}</Fact>
          <Fact label="Các thể loại đã xem">{contentLabel(data.taste)}</Fact>
          <Fact label="Mức độ xem">{ACTIVE_LEVELS[data.active] ?? 'Chưa có dữ liệu'}</Fact>
        </dl>
        {watched.length > 0 && (
          <ul className="ranked">
            {watched.map((r) => (
              <li key={r.name}>
                <span>{r.name}</span>
                <div className="bar-line">
                  <div className="bar single" style={{ width: `${(70 * r.seconds) / watched[0].seconds}%` }} />
                  <span className="bar-num">{hours(r.seconds)}</span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </article>
  )
}
