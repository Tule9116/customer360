const STEPS = [
  { name: 'Log thô', tech: 'Parquet, JSON', text: 'Log tìm kiếm (Parquet) và log xem nội dung (JSON).' },
  { name: 'ETL', tech: 'PySpark', text: 'Gộp theo user và hợp đồng, gán thể loại cho từ khoá.' },
  { name: 'Mart', tech: 'pandas, SQL view', text: 'Ba mart, mỗi mart trả lời một câu hỏi và có grain rõ ràng.' },
  { name: 'Kho dữ liệu', tech: 'Supabase Postgres', text: 'Nạp trong một transaction, rồi đối chiếu số dòng của 6 bảng.' },
  { name: 'Hiển thị', tech: 'Grafana, React', text: 'Grafana chỉ được đọc 3 mart. Key công khai của web bị giới hạn bằng RLS.' },
]

const FIXES = [
  {
    result: '98.9% → 71.6%',
    title: 'NULL bị tính là đổi sở thích',
    text: 'User chỉ tìm kiếm ở một kỳ bị xếp vào nhóm Changed. Sau khi tách riêng nhóm này, tỉ lệ còn 71.6%. Bỏ tiếp “Other” thì còn 66.7%, là con số dùng ở phần Kết quả.',
  },
  {
    result: '12,788 ID',
    title: 'Mã user mất số 0 ở đầu',
    text: 'pandas tự đoán user_id là số nguyên. Dữ liệu được dựng lại từ log gốc và giữ ID ở dạng chữ.',
  },
  {
    result: '3 user trùng',
    title: 'Join làm nhân đôi dòng',
    text: 'Bảng phân loại có một từ khoá bị lặp. Đã khử trùng trước khi join, và pipeline sẽ dừng nếu còn user trùng.',
  },
]

export default function Pipeline() {
  return (
    <>
      <ol className="steps">
        {STEPS.map((s) => (
          <li key={s.name}>
            <strong>{s.name}</strong>
            <code>{s.tech}</code>
            <p>{s.text}</p>
          </li>
        ))}
      </ol>
      <h3 className="fixes-title">Ba lỗi dữ liệu đã xử lý</h3>
      <ul className="fixes">
        {FIXES.map((f) => (
          <li key={f.title}>
            <span className="fix-result">{f.result}</span>
            <div>
              <strong>{f.title}</strong>
              <p>{f.text}</p>
            </div>
          </li>
        ))}
      </ul>
    </>
  )
}
