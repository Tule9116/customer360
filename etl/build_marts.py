"""Tính sẵn các mart ở local — content đầy đủ (1.7M dòng) không nạp lên Supabase."""
import os
import pandas as pd

DATA = os.getenv("OUTPUT_PATH", "/Users/TuLe/Data_Engineer/customer360/data")
CATS = ["Truyen_Hinh", "Phim_Truyen", "The_Thao", "Thieu_Nhi", "Giai_Tri"]


def build_mart_content_category(df: pd.DataFrame) -> pd.DataFrame:
    # grain = 1 thể loại × 1 kỳ → file phải chỉ có đúng 1 kỳ
    assert df["period_start"].nunique() == 1, "CSV có nhiều kỳ — cần groupBy theo kỳ"

    rows = []
    for c in CATS:
        col = f"Total_{c}"
        rows.append({
            "category": c,
            "period_start": df["period_start"].iloc[0],
            "period_end": df["period_end"].iloc[0],
            "n_contracts_watched": df[col].notna().sum(),     # số hợp đồng CÓ xem (ô không trống)   
            "total_hours": round(df[col].sum()/3600,2),             # tổng giây → giờ, làm tròn 2 chữ số  
            "n_contracts_most_watch": (df["MostWatch"]==c).sum(),  # số hợp đồng có MostWatch là c
        })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    content = pd.read_csv(os.path.join(DATA, "fact_content_behavior.csv"), dtype={"Contract": str})
    mart = build_mart_content_category(content)
    print(mart.to_string())
    mart.to_csv(os.path.join(DATA, "mart_content_category.csv"), index=False)