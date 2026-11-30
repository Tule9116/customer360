# Customer 360: Kiến trúc

## Phạm vi dữ liệu

| Dữ liệu | Khoảng thời gian | Quy mô | Ghi chú |
|---|---|---|---|
| **Tìm kiếm, kỳ T6** | 1–2/6/2022 (2 ngày) | 61,995 user | `T6` là tên kỳ, không phải cả tháng 6 |
| **Tìm kiếm, kỳ T7** | 1–2/7/2022 (2 ngày) | 61,070 user | `T7` là tên kỳ, không phải cả tháng 7 |
| **Tìm kiếm, cả hai kỳ** | 4 ngày | 118,670 user, trong đó 4,395 user có ở cả hai kỳ | |
| **Xem nội dung** | 1–7/4/2022 (7 ngày) | 1,709,079 hợp đồng xem ít nhất 1 ngày | Không dùng mapping từ khoá |
| **Hồ sơ khách hàng** | | 1,000 hồ sơ | **Giả lập**, kể cả việc ghép user tìm kiếm với hợp đồng xem |

Tên `T6`/`T7` trong code và database (`category_t6`, `Only_T6`, `month = 'T6'`...) là mã kỳ nội bộ.
Dashboard và trang web dùng ngày cụ thể.

### Vì sao tìm kiếm chỉ dùng 2 ngày mỗi kỳ?

Thể loại của từ khoá lấy từ `dim_keyword_category`, được tạo cho từ khoá của 4 ngày trên. Kết quả chạy thử 7 ngày mỗi kỳ:

| | 2 ngày/kỳ (đang dùng) | 7 ngày/kỳ (chạy thử) |
|---|---|---|
| User | 118,670 | 339,082 |
| Từ khoá chưa có mapping | 1 / 40,482 | 58,260 / 95,679 |
| User thuộc nhóm `Other` (T6 / T7) | 14.6% / 14.6% | 28.6% / 31.3% |
| % user đổi thể loại, không tính `Other` | 66.7% (3,157 user) | 66.7% (15,554 user) |

Bản 7 ngày chưa được nạp vì phần thiếu có thể làm lệch so sánh. Ví dụ, hai từ khoá thiếu nhiều user nhất đều về
trận đấu của U19 Việt Nam, nên Sports bị đếm thiếu.

### Định nghĩa "% user đổi thể loại"

- **Mẫu số:** user tìm kiếm ở cả hai kỳ và có thể loại khác `Other` ở cả hai kỳ (3,157 user).
- **Tử số:** những user trong nhóm đó có thể loại ở hai kỳ khác nhau. Kết quả là **66.7%**.
- Thể loại của một user là thể loại của **từ khoá họ tìm nhiều nhất** trong kỳ.
- Nếu tính cả `Other`, tỉ lệ là 71.6% trên 4,395 user. Con số này không dùng để báo cáo, vì `Other` có nghĩa là chưa rõ thể loại.

### Giới hạn

- Hai ngày mỗi kỳ chưa đủ để kết luận xu hướng theo tháng. Chênh lệch giữa các thể loại có thể do lịch phim hoặc lịch thể thao.
- Dữ liệu xem (tháng 4) và dữ liệu tìm kiếm (tháng 6, 7) thuộc các thời điểm khác nhau.
- Nhãn thể loại chủ yếu do AI gán và có thể sai. Thể loại `TV Channel` và `Truyền hình` chưa được gộp.

## Tổng quan hệ thống

```
log_search (Parquet)                log_content (JSON)
        │                                   │
        ▼                                   ▼
etl_log_search.py (PySpark)      etl_log_content.py (PySpark)
  + mapping từ khoá → thể loại              │
        │                                   ├──► build_marts.py (pandas) ──► M2
        └──────────────┬────────────────────┘
                       ▼
     load_to_supabase.py: 1 transaction, đối chiếu số dòng 6 bảng
                       ▼
     Supabase Postgres: bảng dim/fact, M2 (bảng), M1 và M3 (view)
              │                               │
   role grafana_reader                  role anon (RLS)
     chỉ đọc 3 mart                  đọc view và dim_customer
              ▼                               ▼
       Grafana Cloud                    React (Vercel)
```

## Bảng và view

| Tên | Grain (1 dòng là gì) |
|---|---|
| `dim_user` | 1 user có tìm kiếm |
| `dim_customer` | 1 khách hàng giả lập, liên kết tới `dim_user` |
| `dim_keyword_category` | 1 từ khoá |
| `fact_search_behavior` | 1 user, gồm kết quả của cả hai kỳ |
| `fact_content_behavior` | 1 hợp đồng của khách giả lập (999 dòng) |
| M1 `mart_search_top_category` | 1 kỳ × 1 thể loại |
| M2 `mart_content_category` | 1 thể loại × 1 kỳ xem (tính trên 1.7M hợp đồng) |
| M3 `mart_search_transition` | 1 cặp thể loại kỳ T6 → kỳ T7 |
| `vw_customer_360` | 1 khách hàng giả lập |

Cấu trúc bảng và view nằm ở `db/schema.sql`, phân quyền ở `db/access.sql`, dashboard ở `dashboards/customer360_grafana.json`.

## Chạy lại pipeline

Chạy trong thư mục `customer360/`, sau khi đã tạo `.env` từ `.env.example`. Cần có sẵn `data/dim_keyword_category.csv`
(file này không nằm trong git). Thay `/path/to/python` bằng Python đã cài các thư viện của dự án.

```bash
export PYSPARK_PYTHON=/path/to/python      # driver và worker phải dùng cùng phiên bản Python

KEYWORD_MAPPING_CACHE=data/dim_keyword_category.csv $PYSPARK_PYTHON etl/etl_log_search.py
$PYSPARK_PYTHON etl/etl_log_content.py
$PYSPARK_PYTHON etl/build_marts.py
$PYSPARK_PYTHON etl/load_to_supabase.py
```

Để chạy thử mà không ghi đè `data/`, thêm `OUTPUT_PATH=/tmp/c360_test` trước lệnh ETL.
