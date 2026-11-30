import { useEffect, useRef, useState } from 'react'
import { loadCustomers, loadProfile, loadSampleProfile } from '../lib/data'
import CustomerCard from './CustomerCard'

// Bỏ dấu để gõ "nguyen" vẫn tìm thấy "Nguyễn"
const plain = (text) =>
  (text ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/gi, 'd').toLowerCase()

export default function CustomerLookup() {
  const [customers, setCustomers] = useState([])
  const [query, setQuery] = useState('')
  const [profile, setProfile] = useState(null)
  const [failed, setFailed] = useState(false)
  const lastRequest = useRef(0)

  // Chỉ nhận kết quả của lần gọi mới nhất, tránh kết quả về trễ ghi đè khách vừa chọn
  function show(request) {
    const id = ++lastRequest.current
    request
      .then((data) => {
        if (id !== lastRequest.current) return
        setProfile(data)
        setFailed(false)
      })
      .catch((error) => {
        console.error(error)
        if (id === lastRequest.current) setFailed(true)
      })
  }

  useEffect(() => {
    show(loadSampleProfile())
    loadCustomers().then(setCustomers).catch((error) => {
      console.error(error)
      setFailed(true)
    })
  }, [])

  const term = plain(query.trim())
  const matches = term
    ? customers.filter((c) => plain(`${c.full_name} ${c.city} ${c.user_id}`).includes(term)).slice(0, 6)
    : []

  function choose(userId) {
    setQuery('')
    show(loadProfile(userId))
  }

  return (
    <div className="lookup">
      <div className="lookup-search">
        <label htmlFor="customer-search">Tìm theo tên, thành phố hoặc mã khách hàng</label>
        <input
          id="customer-search"
          type="search"
          autoComplete="off"
          placeholder="Ví dụ: Nguyễn"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        {term && (
          <ul className="matches">
            {matches.map((c) => (
              <li key={c.user_id}>
                <button type="button" onClick={() => choose(c.user_id)}>
                  <span>{c.full_name}</span>
                  <small>{c.city} · {c.package}</small>
                </button>
              </li>
            ))}
            {matches.length === 0 && <li className="no-match">Không có khách hàng nào khớp.</li>}
          </ul>
        )}
        <p className="lookup-note">
          1,000 hồ sơ khách hàng là dữ liệu giả lập. Việc ghép user tìm kiếm với hợp đồng xem cũng là giả lập.
          Hành vi xem và tìm kiếm được lấy từ kết quả ETL.
        </p>
      </div>
      <div>
        {failed && <p className="notice" role="alert">Không tải được dữ liệu khách hàng. Hãy tải lại trang.</p>}
        {!failed && !profile && <p className="notice" role="status">Đang tải hồ sơ…</p>}
        {!failed && profile && <CustomerCard data={profile} />}
      </div>
    </div>
  )
}
