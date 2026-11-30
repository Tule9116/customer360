import { useEffect, useState } from 'react'
import { loadOverview } from '../lib/data'
import { int, pct, signedPct, thousandHours } from '../lib/format'

function Kpi({ value, label, note }) {
  return (
    <div className="kpi">
      <dt>{label}</dt>
      <dd className="kpi-value">{value}</dd>
      <dd className="kpi-note">{note}</dd>
    </div>
  )
}

function SearchPanel({ rows }) {
  const max = Math.max(...rows.flatMap((r) => [r.T6, r.T7]))
  const ranked = rows.filter((r) => r.change !== null).sort((a, b) => b.change - a.change)
  const up = ranked[0]
  const down = ranked.at(-1)

  return (
    <article className="panel">
      <h3>1–2/7 so với 1–2/6: {up.category} {signedPct(up.change)}, {down.category} {signedPct(down.change)}</h3>
      <p className="panel-sub">
        Số user theo thể loại họ tìm nhiều nhất. Top 10 của kỳ 1–2/7, đã bỏ nhóm “Other” (chưa rõ thể loại).
      </p>
      <div className="legend">
        <span><i className="swatch before" />1–2/6/2022</span>
        <span><i className="swatch after" />1–2/7/2022</span>
      </div>
      <ul className="compare">
        {rows.map((r) => (
          <li key={r.category} className="has-tip" tabIndex={0}>
            <span className="compare-name">{r.category}</span>
            <div className="compare-bars">
              {[['before', r.T6], ['after', r.T7]].map(([kind, value]) => (
                <div className="bar-line" key={kind}>
                  <div className={`bar ${kind}`} style={{ width: `${(82 * value) / max}%` }} />
                  <span className="bar-num">{int(value)}</span>
                </div>
              ))}
            </div>
            <span className="compare-change">{r.change === null ? 'mới' : signedPct(r.change)}</span>
            <span className="tip" role="tooltip">
              <strong>{pct(r.shareT6)} → {pct(r.shareT7)}</strong> số user của mỗi kỳ
            </span>
          </li>
        ))}
      </ul>
    </article>
  )
}

function WatchPanel({ rows }) {
  const [lead, ...rest] = rows
  const max = rest[0].hours

  return (
    <article className="panel">
      <h3>{lead.name} chiếm {pct(lead.share)} giờ xem</h3>
      <p className="panel-sub">
        {thousandHours(lead.hours)} trong kỳ 1–7/4/2022. Bốn thể loại còn lại có thang đo riêng bên dưới.
      </p>
      <ul className="ranked">
        {rest.map((r) => (
          <li key={r.name} className="has-tip" tabIndex={0}>
            <span>{r.name}</span>
            <div className="bar-line">
              <div className="bar single" style={{ width: `${(64 * r.hours) / max}%` }} />
              <span className="bar-num">{thousandHours(r.hours)}</span>
            </div>
            <span className="tip" role="tooltip"><strong>{pct(r.share, 2)}</strong> tổng giờ xem</span>
          </li>
        ))}
      </ul>
    </article>
  )
}

function TransitionPanel({ rows }) {
  return (
    <article className="panel">
      <h3>{rows[0].category_t6} → {rows[0].category_t7} là hướng chuyển phổ biến nhất</h3>
      <p className="panel-sub">
        Chỉ tính user tìm kiếm ở cả hai kỳ. Bảng đã bỏ “Other”, nhưng % vẫn chia cho mọi user
        của thể loại gốc, kể cả người chuyển sang “Other”.
      </p>
      <table>
        <thead>
          <tr>
            <th scope="col">1–2/6</th>
            <th scope="col">1–2/7</th>
            <th scope="col" className="num">User</th>
            <th scope="col" className="num">% nhóm gốc</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={`${r.category_t6}|${r.category_t7}`}>
              <td>{r.category_t6}</td>
              <td>{r.category_t7}</td>
              <td className="num">{int(r.n_users)}</td>
              <td className="num">{pct(r.pct_of_t6)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </article>
  )
}

export default function Overview() {
  const [data, setData] = useState(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let active = true
    loadOverview()
      .then((result) => active && setData(result))
      .catch((error) => {
        console.error(error)
        if (active) setFailed(true)
      })
    return () => { active = false }
  }, [])

  if (failed) {
    return (
      <p className="notice" role="alert">
        Không tải được số liệu từ Supabase. Hãy tải lại trang, hoặc xem ảnh dashboard ở phần dưới.
      </p>
    )
  }
  if (!data) return <p className="notice overview-loading" role="status">Đang tải số liệu…</p>

  return (
    <>
      <dl className="kpis">
        <Kpi label="Hợp đồng có xem" value={int(data.contracts)} note="Ít nhất 1 ngày trong kỳ 1–7/4/2022" />
        <Kpi label="User có tìm kiếm" value={int(data.users)} note="Ngày 1–2/6 và 1–2/7/2022" />
        <Kpi
          label="Đổi thể loại tìm kiếm"
          value={pct(data.changedPct)}
          note={`Trong ${int(data.usersKnown)} user có thể loại rõ ở cả hai kỳ`}
        />
      </dl>
      <div className="findings">
        <SearchPanel rows={data.search} />
        <div className="findings-side">
          <WatchPanel rows={data.watch} />
          <TransitionPanel rows={data.transitions} />
        </div>
      </div>
      <p className="caveat">
        Mỗi kỳ tìm kiếm chỉ gồm 2 ngày log, nên mức tăng giảm của từng thể loại chưa đủ để kết luận xu hướng.
        Khi chạy thử 7 ngày mỗi kỳ, tỉ lệ đổi thể loại vẫn là 66.7% trên các từ khoá đã phân loại.
        Bản đó chưa được dùng vì nhóm “Other” tăng lên khoảng 30%.
      </p>
    </>
  )
}
