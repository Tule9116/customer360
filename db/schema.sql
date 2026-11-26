-- ============================================================
-- Customer 360 – Supabase Schema
-- ============================================================
-- Chạy file này trong Supabase SQL Editor

-- 1. Bảng khách hàng (fake data 10-20 người)
CREATE TABLE IF NOT EXISTS dim_customer (
    user_id         TEXT PRIMARY KEY,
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

-- 2. Hành vi tìm kiếm (từ etl_log_search)
CREATE TABLE IF NOT EXISTS fact_search_behavior (
    id              BIGSERIAL PRIMARY KEY,
    user_id         TEXT REFERENCES dim_customer(user_id),
    most_search_t6  TEXT,
    category_t6     TEXT,
    most_search_t7  TEXT,
    category_t7     TEXT,
    type            TEXT CHECK (type IN ('Same', 'Changed')),
    "group"         TEXT,
    etl_date        DATE DEFAULT CURRENT_DATE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- 3. Hành vi xem nội dung (từ etl_log_content)
CREATE TABLE IF NOT EXISTS fact_content_behavior (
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

-- 4. Bảng mapping keyword → category (output của etl_keyword_category)
CREATE TABLE IF NOT EXISTS dim_keyword_category (
    keyword     TEXT PRIMARY KEY,
    category    TEXT NOT NULL,
    source      TEXT CHECK (source IN ('dictionary', 'regex', 'ollama')),
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- 5. View tổng hợp Customer 360 (join tất cả)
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
