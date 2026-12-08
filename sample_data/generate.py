"""Generates realistic sample bakery datasets (Arabic + English column names). Run: python sample_data/generate.py"""
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
OUT = Path(__file__).parent
days = pd.date_range("2026-06-01", "2026-11-30", freq="D")
branches = ["مدينة نصر", "المعادي", "الشيخ زايد", "التجمع الخامس", "الإسكندرية"]
products = {"عيش بلدي": 3.0, "عيش فينو": 2.0, "توست": 28.0, "كرواسون": 12.0, "كحك": 85.0, "بسكويت": 35.0, "جاتوه": 120.0, "فطير": 60.0}


def save(df, dept, name):
    p = OUT / dept
    p.mkdir(exist_ok=True)
    df.to_csv(p / name, index=False, encoding="utf-8-sig")


# ---------------- production (Arabic columns)
rows = []
for d in days:
    for line in ["خط 1", "خط 2", "خط 3"]:
        for shift in ["صباحية", "مسائية"]:
            for prod in rng.choice(list(products), 2, replace=False):
                planned = int(rng.normal(2400, 250) * (1.25 if d.weekday() in (3, 4) else 1))
                produced = int(planned * rng.uniform(0.9, 1.0))
                waste = int(produced * rng.uniform(0.01, 0.04))
                down = int(max(0, rng.normal(18, 10)))
                if line == "خط 3" and d >= pd.Timestamp("2026-11-10"):
                    down += int(rng.integers(40, 90))      # planted issue: line 3 degrading
                if d == pd.Timestamp("2026-09-17") and line == "خط 2":
                    waste *= 6                              # planted anomaly
                rows.append([d.date(), line, prod, shift, planned, produced, waste, down])
prod = pd.DataFrame(rows, columns=["التاريخ", "الخط", "المنتج", "الوردية", "الكمية_المخططة", "الكمية_المنتجة", "الهالك", "دقائق_توقف_الماكينة"])
save(prod, "production", "production_log_ar.csv")

# ---------------- sales (English columns, Arabic values)
rows = []
for d in days:
    for i, b in enumerate(branches):
        trend = 1 - (0.004 * (d - days[0]).days if b == "المعادي" else 0) + (0.002 * (d - days[0]).days if b == "التجمع الخامس" else 0)
        for prod_name, price in products.items():
            units = max(0, int(rng.normal(120, 30) * (1.1 - 0.05 * i) * trend * (1.3 if d.weekday() in (3, 4) else 1) * (2 if price < 5 else 1)))
            rows.append([d.date(), b, prod_name, "مخبوزات" if price < 40 else "حلويات", units, price, round(units * price, 2), int(units * rng.uniform(0, 0.03))])
sales = pd.DataFrame(rows, columns=["date", "branch", "product", "category", "units_sold", "unit_price", "revenue", "returns"])
save(sales, "sales", "sales_by_branch_en.csv")

# ---------------- procurement (Arabic)
items = [("دقيق 1000 كجم", "كجم", "مطاحن النيل", 14.5, 20000), ("سكر", "كجم", "السكر المصرية", 28.0, 5000), ("زبدة", "كجم", "ألبان الدلتا", 210.0, 800),
         ("خميرة", "كجم", "مطاحن النيل", 95.0, 300), ("أكياس تعبئة", "قطعة", "بلاست مصر", 0.9, 40000), ("علب كرتون", "قطعة", "بلاست مصر", 4.5, 8000)]
inv = pd.DataFrame([[n, int(rt * rng.uniform(0.7, 1.6)), rt, u, s, p, "2026-11-" + str(int(rng.integers(10, 29)))] for n, u, s, p, rt in items],
                   columns=["المادة", "الكمية_الحالية", "حد_إعادة_الطلب", "الوحدة", "المورد", "سعر_الوحدة", "آخر_تاريخ_توريد"])
inv.loc[inv["المادة"] == "زبدة", "الكمية_الحالية"] = 520   # below reorder point
inv.loc[inv["المادة"] == "علب كرتون", "الكمية_الحالية"] = 6100
save(inv, "procurement", "inventory_ar.csv")
rows = []
for d in pd.date_range("2026-06-01", "2026-11-30", freq="3D"):
    for n, u, s, p, rt in items:
        price = p * (1 + (0.35 * (d - days[0]).days / 183 if "دقيق" in n else 0.02 * rng.normal()))
        qty = int(rt * rng.uniform(0.2, 0.5))
        rows.append([d.date(), n, s, qty, round(price, 2), round(qty * price, 2)])
save(pd.DataFrame(rows, columns=["التاريخ", "المادة", "المورد", "الكمية", "سعر_الوحدة", "الإجمالي"]), "procurement", "purchases_ar.csv")

# ---------------- HR (English)
depts = ["Production", "Sales", "Logistics", "Quality", "Admin"]
emp = []
for i in range(1, 121):
    dep = rng.choice(depts, p=[.45, .25, .15, .08, .07])
    hire = pd.Timestamp("2019-01-01") + pd.Timedelta(days=int(rng.integers(0, 2700)))
    left = (hire + pd.Timedelta(days=int(rng.integers(100, 1500)))) if rng.random() < 0.14 else None
    left = left if left is not None and left < pd.Timestamp("2026-12-01") else None
    emp.append([1000 + i, dep, hire.date(), left.date() if left is not None else None, int(rng.normal(9500, 2500) if dep != "Admin" else rng.normal(14000, 3000))])
emp = pd.DataFrame(emp, columns=["employee_id", "department", "hire_date", "termination_date", "monthly_salary"])
save(emp, "hr", "employees_en.csv")
rows = []
for d in pd.date_range("2026-09-01", "2026-11-30"):
    if d.weekday() == 4:
        continue
    for _, e in emp[emp.termination_date.isna()].iterrows():
        absent_p = 0.12 if e.department == "Production" else 0.04
        st = "Absent" if rng.random() < absent_p else ("Late" if rng.random() < 0.08 else "Present")
        rows.append([d.date(), e.employee_id, e.department, st, round(float(rng.exponential(1.2)) if st != "Absent" and e.department == "Production" else 0, 1)])
save(pd.DataFrame(rows, columns=["date", "employee_id", "department", "status", "overtime_hours"]), "hr", "attendance_en.csv")

# ---------------- finance (Arabic)
rows = []
for d in days:
    for b in branches:
        rev = rng.normal(52000, 9000) * (1.25 if d.weekday() in (3, 4) else 1) * (1 + 0.0015 * (d - days[0]).days)
        mats = rev * rng.uniform(0.34, 0.40) * (1 + 0.1 * (d - days[0]).days / 183)
        sal, rent, other = rev * 0.17, 1200, rev * rng.uniform(0.04, 0.08)
        rows.append([d.date(), b, round(rev, 2), round(mats, 2), round(sal, 2), rent, round(other, 2), round(rev - mats - sal - rent - other, 2)])
save(pd.DataFrame(rows, columns=["التاريخ", "الفرع", "الإيرادات", "تكلفة_المواد", "الرواتب", "الإيجار", "مصروفات_أخرى", "صافي_الربح"]), "finance", "branch_pnl_ar.csv")

# ---------------- quality (English columns) + policy document
types = ["Stale product", "Wrong weight", "Foreign object", "Packaging damage", "Taste", "Late delivery"]
rows = []
for d in days:
    for _ in range(int(rng.poisson(2.2))):
        t = rng.choice(types, p=[.28, .12, .05, .2, .2, .15])
        b = rng.choice(branches, p=[.2, .3, .15, .15, .2])
        rows.append([d.date(), b, rng.choice(list(products)), t, 3 if t == "Foreign object" else int(rng.choice([1, 2], p=[.7, .3])),
                     int(rng.integers(1, 9)), int(rng.integers(0, 25))])
save(pd.DataFrame(rows, columns=["date", "branch", "product", "complaint_type", "severity", "days_to_resolve", "returned_units"]), "quality", "complaints_en.csv")
(OUT / "quality" / "quality_policy.txt").write_text("""سياسة الجودة وسلامة الغذاء - مخابز الوفرة

1. الشكاوى: يجب تسجيل كل شكوى خلال ساعة من استلامها. شكاوى سلامة الغذاء (جسم غريب، تسمم محتمل) درجة الخطورة 3 وتُصعّد فوراً لمدير الجودة.
2. المهلة: شكاوى الخطورة 3 تُغلق خلال 24 ساعة. الشكاوى العادية تُغلق خلال 5 أيام عمل.
3. المرتجعات: يتم سحب أي دفعة تتجاوز نسبة المرتجعات فيها 2% من الإنتاج وفحصها قبل الإفراج عنها.
4. الفحص: يتم فحص عينة من كل تشغيلة للوزن والشكل والطعم قبل الخروج من المصنع.

Quality & Food Safety Policy - Alwafra Bakery
- Food-safety complaints (foreign object, suspected illness) are severity 3 and must be escalated to the Quality Manager immediately and closed within 24 hours.
- Standard complaints must be closed within 5 working days.
- A batch whose return rate exceeds 2% of output must be quarantined and inspected before release.
""", encoding="utf-8")
print("sample data written to", OUT)
