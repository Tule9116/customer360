-- ============================================================
-- Customer 360 – Supabase Schema
-- ============================================================
-- Chạy file này trong Supabase SQL Editor
-- Phạm vi dữ liệu: tìm kiếm T6 = 1–2/6/2022, T7 = 1–2/7/2022 (2 ngày mỗi kỳ, không phải cả tháng);
--                  xem nội dung = 1–7/4/2022
-- 0. Xoá bản cũ (dữ liệu sẽ nạp lại từ CSV). CASCADE: xoá kèm FK/view phụ thuộc
DROP VIEW  IF EXISTS vw_customer_360;
DROP TABLE IF EXISTS fact_content_behavior, fact_search_behavior, dim_customer,
                     dim_user, dim_keyword_category, mart_content_category CASCADE;

-- 1. Mọi user có tìm kiếm (thin dimension)
CREATE TABLE dim_user (
    user_id     TEXT PRIMARY KEY
);

-- 2. Khách đã ký hợp đồng (1000 khách giả lập) — mỗi customer là 1 user
CREATE TABLE dim_customer (
    user_id         TEXT PRIMARY KEY REFERENCES dim_user(user_id),
    contract_id     TEXT UNIQUE,          -- link sang log_content
    full_name       TEXT NOT NULL,
    age             INT,
    gender          TEXT CHECK (gender IN ('Male', 'Female', 'Other')),
    city            TEXT,
    package         TEXT,                 -- gói cước: Basic, Standard, Premium
    joined_date     DATE,
    is_active       BOOLEAN DEFAULT TRUE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- 3. Hành vi tìm kiếm (từ etl_log_search) — toàn bộ user, FK sang dim_user
CREATE TABLE fact_search_behavior (
    id              BIGSERIAL PRIMARY KEY,
    user_id         TEXT REFERENCES dim_user(user_id),
    most_search_t6  TEXT,
    category_t6     TEXT,
    most_search_t7  TEXT,
    category_t7     TEXT,
    type            TEXT CHECK (type IN ('Only_T6', 'Only_T7', 'Same', 'Changed')),
    "group"         TEXT,
    etl_date        DATE DEFAULT CURRENT_DATE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- 4. Hành vi xem nội dung (từ etl_log_content) — chỉ hợp đồng của dim_customer
CREATE TABLE fact_content_behavior (
    id                  BIGSERIAL PRIMARY KEY,
    contract_id         TEXT REFERENCES dim_customer(contract_id),
    total_truyen_hinh   BIGINT DEFAULT 0,
    total_phim_truyen   BIGINT DEFAULT 0,
    total_the_thao      BIGINT DEFAULT 0,
    total_thieu_nhi     BIGINT DEFAULT 0,
    total_giai_tri      BIGINT DEFAULT 0,
    most_watch          TEXT,
    taste               TEXT,
    active              TEXT CHECK (active IN ('High', 'Low')),
    period_start        DATE,
    period_end          DATE,
    etl_date            DATE DEFAULT CURRENT_DATE,
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

-- 5. Bảng mapping keyword → category (output của etl_keyword_category)
CREATE TABLE dim_keyword_category (
    keyword     TEXT PRIMARY KEY,
    category    TEXT NOT NULL,
    source      TEXT CHECK (source IN ('dictionary', 'regex', 'ollama', 'Claude')),
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- 6. M2 — mart tính sẵn bằng Python (content đầy đủ chỉ có ở local); PK = grain
CREATE TABLE mart_content_category (
    category TEXT,
    period_start DATE,
    period_end DATE,
    n_contracts_watched INT,
    total_hours NUMERIC(12,2),
    n_contracts_most_watch INT,
    PRIMARY KEY (category,period_start,period_end)
);

-- 7. View tổng hợp Customer 360 (join tất cả)
CREATE OR REPLACE VIEW vw_customer_360 AS
SELECT
    c.user_id,
    c.contract_id,
    c.full_name,
    c.age,
    c.gender,
    c.city,
    c.package,
    c.joined_date,
    c.is_active,
    -- Search behavior
    s.most_search_t6,
    s.category_t6,
    s.most_search_t7,
    s.category_t7,
    s.type        AS search_type,
    s.group       AS search_group,
    -- Content behavior
    b.most_watch,
    b.taste,
    b.active,
    b.total_truyen_hinh,
    b.total_phim_truyen,
    b.total_the_thao,
    b.total_thieu_nhi,
    b.total_giai_tri
FROM dim_customer c
LEFT JOIN fact_search_behavior  s ON c.user_id     = s.user_id
LEFT JOIN fact_content_behavior b ON c.contract_id = b.contract_id;

-- Index để query nhanh
CREATE INDEX IF NOT EXISTS idx_search_user_id   ON fact_search_behavior(user_id);
CREATE INDEX IF NOT EXISTS idx_content_contract ON fact_content_behavior(contract_id);

-- 8. M1 — thể loại được nhiều user tìm nhất, theo kỳ (grain: 1 kỳ × 1 category; cột month: 'T6' = 1–2/6, 'T7' = 1–2/7)
CREATE OR REPLACE VIEW mart_search_top_category AS
SELECT 'T6' AS month, category_t6 AS category, COUNT(*) AS n_users
FROM fact_search_behavior
WHERE category_t6 IS NOT NULL
GROUP BY category_t6
UNION ALL
SELECT 'T7' AS month, category_t7 AS category, COUNT(*) AS n_users
FROM fact_search_behavior
WHERE category_t7 IS NOT NULL
GROUP BY category_t7;

-- 9. M3 — dịch chuyển 1–2/6 → 1–2/7 (grain: 1 cặp category_t6 → category_t7)
--    Gồm cả cặp có 'Other' (chưa rõ thể loại): loại Other trước khi tính % user đổi thể loại
CREATE OR REPLACE VIEW mart_search_transition AS
SELECT
    category_t6,
    category_t7,
    COUNT(*) AS n_users,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY category_t6), 1) AS pct_of_t6
FROM fact_search_behavior
WHERE type IN ('Same', 'Changed')
GROUP BY category_t6,category_t7;

-- ============================================================
-- 10. View cho trang React. Trang hiện tại (frontend/src/lib/data.js) chỉ dùng vw_content_totals trong mục này.
--     4 view còn lại (trả về {name, value}) là của trang cũ, hiện không dùng.
--     (trước đây tạo tay trên Supabase, không lưu trong repo → bị DROP ... CASCADE xoá mất; nay lưu tại đây)
-- ============================================================

-- Tổng giờ xem theo thể loại (nghìn giờ) — từ M2 = toàn bộ 1.7M hợp đồng, 1 dòng
CREATE OR REPLACE VIEW vw_content_totals AS
SELECT
    ROUND(SUM(CASE WHEN category = 'Truyen_Hinh' THEN total_hours END) / 1000, 1) AS truyen_hinh_k,
    ROUND(SUM(CASE WHEN category = 'Phim_Truyen' THEN total_hours END) / 1000, 1) AS phim_truyen_k,
    ROUND(SUM(CASE WHEN category = 'The_Thao'    THEN total_hours END) / 1000, 1) AS the_thao_k,
    ROUND(SUM(CASE WHEN category = 'Thieu_Nhi'   THEN total_hours END) / 1000, 1) AS thieu_nhi_k,
    ROUND(SUM(CASE WHEN category = 'Giai_Tri'    THEN total_hours END) / 1000, 1) AS giai_tri_k,
    SUM(n_contracts_most_watch) AS total_records      -- mỗi hợp đồng có đúng 1 MostWatch → tổng = số hợp đồng
FROM mart_content_category;

-- Số hợp đồng theo thể loại xem nhiều nhất — từ M2 (toàn bộ dữ liệu)
CREATE OR REPLACE VIEW vw_most_watch AS
SELECT category AS name, n_contracts_most_watch AS value
FROM mart_content_category
ORDER BY value DESC;

-- Top 8 tổ hợp sở thích — trên 999 hợp đồng của khách (content đầy đủ không nạp lên Supabase)
CREATE OR REPLACE VIEW vw_taste AS
SELECT taste AS name, COUNT(*) AS value
FROM fact_content_behavior
GROUP BY taste
ORDER BY value DESC
LIMIT 8;

-- Mức độ hoạt động High/Low — trên 999 hợp đồng của khách; High trước (frontend tô xanh ô đầu, đỏ ô sau)
CREATE OR REPLACE VIEW vw_active_level AS
SELECT active AS name, COUNT(*) AS value
FROM fact_content_behavior
GROUP BY active
ORDER BY active;

-- Phân loại tìm kiếm 1–2/6 → 1–2/7 — toàn bộ 118,670 user
CREATE OR REPLACE VIEW vw_search_type AS
SELECT type AS name, COUNT(*) AS value
FROM fact_search_behavior
GROUP BY type
ORDER BY value DESC;