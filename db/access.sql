-- ============================================================
-- Phân quyền (least privilege). Chạy trong Supabase SQL Editor.
-- Thay __GRAFANA_PASSWORD__ bằng GRAFANA_DB_PASSWORD trong .env NGAY TRONG EDITOR — không sửa file này.
-- ============================================================

-- G2a. Grafana: chỉ đọc các mart
CREATE ROLE grafana_reader WITH LOGIN PASSWORD '__GRAFANA_PASSWORD__';
GRANT USAGE ON SCHEMA public TO grafana_reader;
GRANT SELECT ON mart_search_top_category, mart_content_category, mart_search_transition TO grafana_reader;

-- Đổi mật khẩu (rotate) khi lộ hoặc định kỳ — quyền GRANT giữ nguyên, không cần chạy lại các dòng trên:
-- ALTER ROLE grafana_reader WITH PASSWORD '__GRAFANA_PASSWORD__';

-- G2b. Trang Vercel dùng role anon (key công khai trong JS): bật RLS → mặc định chặn hết, chỉ mở quyền ĐỌC cần thiết
ALTER TABLE dim_user              ENABLE ROW LEVEL SECURITY;
ALTER TABLE dim_customer          ENABLE ROW LEVEL SECURITY;
ALTER TABLE dim_keyword_category  ENABLE ROW LEVEL SECURITY;
ALTER TABLE fact_content_behavior ENABLE ROW LEVEL SECURITY;
ALTER TABLE fact_search_behavior  ENABLE ROW LEVEL SECURITY;
ALTER TABLE mart_content_category ENABLE ROW LEVEL SECURITY;

-- Frontend đọc TRỰC TIẾP bảng dim_customer (App.jsx, Dashboard.jsx) → mở quyền đọc cho anon
CREATE POLICY anon_read_customer ON dim_customer FOR SELECT TO anon USING (true);