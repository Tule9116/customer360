import Overview from './components/Overview'
import Pipeline from './components/Pipeline'
import CustomerLookup from './components/CustomerLookup'
import { GITHUB_URL, GRAFANA_URL } from './lib/links'
import './App.css'

const external = { target: '_blank', rel: 'noreferrer' }

export default function App() {
  return (
    <div className="page">
      <header className="masthead">
        <div>
          <h1>Customer 360</h1>
          <p className="lead">
            Khách hàng truyền hình xem gì và tìm gì, từ 1.7 triệu hợp đồng và 118 nghìn user tìm kiếm.
            Dự án data engineering từ log thô đến dashboard.
          </p>
        </div>
        <div className="actions">
          <a className="button primary" href={GRAFANA_URL} {...external}>Mở dashboard Grafana</a>
          <a className="button" href={GITHUB_URL} {...external}>Xem mã nguồn</a>
        </div>
      </header>

      <nav className="toc" aria-label="Các phần của trang">
        <a href="#ket-qua">Kết quả</a>
        <a href="#grafana">Grafana</a>
        <a href="#pipeline">Pipeline</a>
        <a href="#khach-hang">Tra cứu khách hàng</a>
      </nav>

      <main>
        <section id="ket-qua" aria-label="Kết quả">
          <Overview />
        </section>

        <section id="grafana">
          <h2>Dashboard Grafana</h2>
          <p className="section-sub">
            Grafana Cloud không cho nhúng dashboard vào trang khác, nên đây là ảnh chụp.
            Bấm vào ảnh để mở bản đang chạy, không cần đăng nhập.
          </p>
          <a className="shot" href={GRAFANA_URL} {...external}>
            <img
              src="/grafana_dashboard.jpg"
              width="2000"
              height="1053"
              loading="lazy"
              alt="Dashboard Grafana gồm 3 chỉ số tổng, giờ xem theo thể loại, top 10 thể loại tìm kiếm và bảng dịch chuyển sở thích"
            />
          </a>
        </section>

        <section id="pipeline">
          <h2>Dữ liệu đi qua những bước nào</h2>
          <Pipeline />
        </section>

        <section id="khach-hang">
          <h2>Tra cứu một khách hàng</h2>
          <CustomerLookup />
        </section>
      </main>
    </div>
  )
}
