# Customer 360 – Architecture

## Tổng quan hệ thống

```
┌─────────────────────────────────────────────────────────┐
│                    DATA SOURCES                         │
│  log_search/ (parquet)    log_content/ (JSON)           │
└────────────────┬──────────────────┬─────────────────────┘
                 │                  │
                 ▼                  ▼
┌─────────────────────────────────────────────────────────┐
│                    ETL LAYER (PySpark)                  │
│                                                         │
│  etl_keyword_category.py   ← module dùng chung         │
│         │                                               │
│  etl_log_search.py ────────┘   etl_log_content.py      │
│         │                              │                │
│         └──────────────┬───────────────┘                │
│                        ▼                                │
│              load_to_supabase.py                        │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│                  DATABASE (Supabase)                    │
│                                                         │
│  dim_customer              ← 10-20 fake users           │
│  dim_keyword_category      ← keyword → category         │
│  fact_search_behavior      ← most_search t6/t7          │
│  fact_content_behavior     ← most_watch, taste, active  │
│  vw_customer_360           ← VIEW join tất cả           │
└───────────────┬─────────────────────────────────────────┘
                │
        ┌───────┴────────┐
        ▼                ▼
┌───────────────┐  ┌─────────────────┐
│  React FE     │  │  Power BI       │
│  (Vercel)     │  │  (connect PG)   │
│               │  │                 │
│ /customer/:id │  │  Dashboard      │
│  → gọi        │  │  - search trend │
│  Supabase JS  │  │  - watch trend  │
│  client       │  │  - customer seg │
└───────────────┘  └─────────────────┘
```

## Cấu trúc thư mục

```
customer360/
├── etl/
│   ├── etl_keyword_category.py  # Module mapping keyword→category (dùng chung)
│   ├── etl_log_search.py        # ETL search behavior (t6, t7)
│   ├── etl_log_content.py       # ETL content behavior (30 ngày)
│   └── load_to_supabase.py      # Load CSV → Supabase
├── db/
│   └── schema.sql               # Supabase schema (chạy 1 lần)
├── data/
│   ├── fake_customers.csv       # 20 fake users
│   ├── dim_keyword_category.csv # Output mapping
│   ├── fact_search_behavior.csv # Output search ETL
│   └── fact_content_behavior.csv# Output content ETL
└── docs/
    └── ARCHITECTURE.md          # File này
```

## Luồng chạy ETL

### Lần đầu setup
```bash
# 1. Tạo schema Supabase
# → Copy nội dung db/schema.sql vào Supabase SQL Editor, chạy

# 2. Cài dependencies
pip install pyspark pandas requests psycopg2-binary python-dotenv

# 3. Tạo file .env
cp .env.example .env
# → Điền SUPABASE_HOST, SUPABASE_PASSWORD vào .env
```

### Chạy ETL hàng ngày/tháng
```bash
# Bước 1: ETL search behavior
PYSPARK_PYTHON=/opt/homebrew/bin/python3.11 \
PYSPARK_DRIVER_PYTHON=/opt/homebrew/bin/python3.11 \
spark-submit etl/etl_log_search.py

# Bước 2: ETL content behavior
PYSPARK_PYTHON=/opt/homebrew/bin/python3.11 \
PYSPARK_DRIVER_PYTHON=/opt/homebrew/bin/python3.11 \
spark-submit etl/etl_log_content.py

# Bước 3: Load lên Supabase
python etl/load_to_supabase.py
```

## Database Schema

| Table | Mô tả |
|-------|-------|
| `dim_customer` | Profile 20 fake customers (user_id ↔ contract_id) |
| `dim_keyword_category` | Mapping keyword → category (14 loại) |
| `fact_search_behavior` | Most search t6/t7, type, group per user |
| `fact_content_behavior` | Most watch, taste, active per contract |
| `vw_customer_360` | VIEW join tất cả, FE query vào đây |

## Frontend React (Vercel)

```
/ → Trang chủ: search customer
/customer/:user_id → Customer 360 profile
  - Thông tin cá nhân (dim_customer)
  - Search behavior: most search t6/t7, category change
  - Content behavior: most watch, taste, active level
  - Visual: bar chart thời gian xem theo category
```

## Power BI

Kết nối trực tiếp Supabase qua PostgreSQL connector:
- Host: db.xxxx.supabase.co:5432
- Database: postgres
- Query vào `vw_customer_360`

## Roadmap

- [x] ETL log_search (t6/t7)
- [x] ETL log_content (30 ngày)
- [x] Keyword-category mapping (tách module)
- [x] Schema Supabase
- [x] Load to Supabase
- [ ] React FE – Customer 360 UI
- [ ] Deploy Vercel
- [ ] Power BI Dashboard
- [ ] Azure Blob Storage integration
