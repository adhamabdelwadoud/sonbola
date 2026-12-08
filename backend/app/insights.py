"""Deterministic analysis for the automatic insights report: KPIs, charts, anomalies.
All numbers here are computed with pandas; the LLM only writes the narrative around them."""
import re

import numpy as np
import pandas as pd

from . import charts
from .datasets import col_kind, is_id_like, prepare, profile

_RATIO = re.compile(r"%|rate|ratio|avg|average|mean|score|price|سعر|نسبة|معدل|متوسط|تقييم|كفاءة|yield|severity|خطورة|resolved|resolution|حل|salary|راتب", re.I)
_PREF_CAT = re.compile(r"product|item|branch|منتج|صنف|فرع|مادة|supplier|مورد|machine|ماكينة|dept|department|قسم|type|نوع", re.I)


def tr(lang: str, ar: str, en: str) -> str:
    return ar if lang == "ar" else en


def agg_for(col: str, kpi: dict | None) -> str:
    if kpi and kpi.get("agg"):
        return kpi["agg"]
    return "mean" if _RATIO.search(col) else "sum"


def _agg(s: pd.Series, how: str) -> float:
    s = s.dropna()
    if s.empty:
        return float("nan")
    return float(s.mean() if how == "mean" else s.sum())


def period_delta(df: pd.DataFrame, date_col: str | None, col: str, how: str):
    """(last period value, change % vs previous period, period label)."""
    if not date_col:
        return None, None, None
    d = df[[date_col, col]].dropna()
    if d.empty:
        return None, None, None
    end, start = d[date_col].max(), d[date_col].min()
    span = (end - start).days + 1
    win = pd.Timedelta(days=30) if span >= 60 else pd.Timedelta(days=max(span // 2, 1))
    cur = d[d[date_col] > end - win][col]
    prev = d[(d[date_col] <= end - win) & (d[date_col] > end - 2 * win)][col]
    if prev.empty or cur.empty:
        return None, None, None
    a, b = _agg(cur, how), _agg(prev, how)
    pct = None if b == 0 or np.isnan(b) else round((a - b) / abs(b) * 100, 1)
    return a, pct, int(win.days)


def pick_numeric(df, kinds) -> list[str]:
    return [c for c, k in kinds.items() if k == "numeric" and not is_id_like(c, df[c]) and df[c].notna().any()]


def map_kpis(numeric: list[str], dept: dict, lang: str) -> list[dict]:
    """Map department KPI definitions to columns by keyword. `multi` KPIs sum ALL matching columns
    (wide layouts such as one column per month); other KPIs take the first match. Fill with other numerics."""
    used, found = set(), {}
    for kpi in dept["kpis"]:
        if kpi.get("ratio_of"):
            continue
        kws = [k.lower() for k in kpi["keywords"]]
        ex = [e.lower() for e in kpi.get("exclude", [])]
        cols = [c for c in numeric if c not in used and any(k in c.lower() for k in kws) and not any(e in c.lower() for e in ex)]
        if not cols:
            continue
        if not kpi.get("multi"):  # earlier keyword = higher priority
            cols = sorted(cols, key=lambda c: min(i for i, k in enumerate(kws) if k in c.lower()))[:1]
        used.update(cols)
        found[kpi["id"]] = {"id": kpi["id"], "cols": cols, "label": kpi["name"][lang], "kpi": kpi}
    out = []
    for kpi in dept["kpis"]:
        if kpi["id"] in found:
            out.append(found[kpi["id"]])
        elif kpi.get("ratio_of") and all(i in found for i in kpi["ratio_of"]):
            out.append({"id": kpi["id"], "cols": [], "label": kpi["name"][lang], "kpi": kpi})
    for c in numeric:
        if len(out) >= 4:
            break
        if c not in used:
            used.add(c)
            out.append({"id": c, "cols": [c], "label": c, "kpi": None})
    return out[:4]


def _month(col: str) -> str:
    """'تحصيل شهر نوفمبر' -> 'نوفمبر' (column label without the metric prefix)."""
    return re.sub(r"^(مبيعات|تحصيل شهر|تحصيل|sales|collection)\s*", "", col.strip(), flags=re.I) or col


def series_of(df: pd.DataFrame, m: dict, how: str) -> pd.Series:
    cols = m["cols"]
    return df[cols[0]] if len(cols) == 1 else df[cols].sum(axis=1, min_count=1)


def analyze(df: pd.DataFrame, dept: dict, name: str, lang: str = "ar") -> dict:
    df = prepare(df)
    prof = profile(df, name)
    kinds = {c["name"]: c["kind"] for c in prof["columns"]}
    date_col = prof["date_col"]
    numeric = pick_numeric(df, kinds)
    cats = [c for c, k in kinds.items() if k == "category"]
    cats.sort(key=lambda c: (0 if _PREF_CAT.search(c) else 1, df[c].nunique()))
    mapped = map_kpis(numeric, dept, lang)
    by_id = {m["id"]: m for m in mapped}

    kpis, totals = [], {}
    for m in mapped:
        kpi = m["kpi"] or {}
        dlabel = None
        if kpi.get("ratio_of"):
            num, den = (totals.get(i) for i in kpi["ratio_of"])
            val = (num / den * 100) if num is not None and den else float("nan")
            pct = None
            unit = "%"
        else:
            how = agg_for(m["cols"][0], m["kpi"])
            if how == "mean":
                val = _agg(pd.concat([df[c] for c in m["cols"]]), "mean")
            else:
                val = float(sum(df[c].sum() for c in m["cols"]))
            totals[m["id"]] = val
            unit = ""
            if len(m["cols"]) > 1:  # wide layout: last non-empty column vs the one before it
                cols_ = list(m["cols"])
                fill = [df[c].notna().mean() for c in cols_]
                while len(cols_) > 2 and (fill[len(cols_) - 1] < 0.5 * fill[len(cols_) - 2] or fill[len(cols_) - 1] == 0):
                    cols_.pop()  # trailing partial/empty month (e.g. current month) would distort the change
                col_tot = [float(df[c].sum()) for c in cols_]
                nz = [x for x in col_tot if abs(x) > 1e-9]
                pct = round((nz[-1] - nz[-2]) / abs(nz[-2]) * 100, 1) if len(nz) >= 2 and nz[-2] else None
                nzc = [c for c, x in zip(cols_, col_tot) if abs(x) > 1e-9]
                if pct is not None:
                    dlabel = tr(lang, f"{_month(nzc[-1])} مقابل {_month(nzc[-2])}", f"{_month(nzc[-1])} vs {_month(nzc[-2])}")
            else:
                _, pct, _w = period_delta(df, date_col, m["cols"][0], how)
                if pct is not None:
                    dlabel = tr(lang, f"آخر {_w} يوم مقابل ما قبلها", f"last {_w} days vs the {_w} before")
        kpis.append({"label": m["label"], "column": ", ".join(m["cols"][:2]), "value": None if np.isnan(val) else round(val, 2),
                     "agg": "sum", "delta_pct": pct, "delta_label": dlabel, "delta_days": None, "good": kpi.get("good"), "unit": unit})

    chart_blocks, top_facts = [], []
    real = [m for m in mapped if m["cols"]]
    focus = next((m for m in real if (m["kpi"] or {}).get("rank")), real[0] if real else None)

    # wide layout (one column per month): per-column totals of every multi-column KPI
    multi = [m for m in real if len(m["cols"]) >= 3]
    if multi:
        n = len(multi[0]["cols"])
        series = {m["label"]: [round(float(df[c].sum()), 2) for c in m["cols"]] for m in multi}
        labels = list(multi[0]["cols"])
        for m in multi[1:]:
            n = max(n, len(m["cols"]))
        keep = max((i for i in range(len(labels)) if any(abs(v[i]) > 1e-9 for v in series.values() if i < len(v))), default=len(labels) - 1)
        short = lambda c, m: re.sub(r"^(مبيعات|تحصيل شهر|تحصيل|sales|collection)\s*", "", c.strip(), flags=re.I) or c
        labels = [short(c, multi[0]) for c in multi[0]["cols"]][: keep + 1]
        chart_blocks.append(charts.multi_line(tr(lang, "الاتجاه الشهري", "Monthly trend"), labels, {k: v[: keep + 1] for k, v in series.items()}))

    if focus:
        fm = "__metric__"
        df[fm] = series_of(df, focus, "sum")
        how = "mean" if (focus["kpi"] or {}).get("agg") == "mean" else "sum"
        flabel = focus["label"]
        if date_col and not multi:
            span = (df[date_col].max() - df[date_col].min()).days
            per = df[date_col].dt.to_period("D" if span <= 62 else "M").dt.to_timestamp()
            ts = df.groupby(per)[fm].agg(how)
            if len(ts) >= 2:
                chart_blocks.append(charts.line(tr(lang, f"{flabel} عبر الزمن", f"{flabel} over time"),
                                                [d.date().isoformat() for d in ts.index], [round(float(v), 2) for v in ts.values], flabel))
        # top entities (e.g. customers) by the ranked KPI
        ent = next((c for c, k in kinds.items() if k == "text" and df[c].nunique() >= 0.5 * len(df) and df[c].map(lambda v: isinstance(v, str)).mean() > .8), None)
        if ent and (focus["kpi"] or {}).get("rank"):
            top = df[[ent, fm]].dropna().sort_values(fm, ascending=False).head(10)
            chart_blocks.append(charts.bar(tr(lang, f"أعلى 10 ({ent}) حسب {flabel}", f"Top 10 {ent} by {flabel}"),
                                           [str(i)[:32] for i in top[ent]], [round(float(v), 2) for v in top[fm]]))
            top_facts.append({"by": ent, "metric": flabel, "top": {str(r[ent]): round(float(r[fm]), 2) for _, r in top.head(5).iterrows()}})
        if cats:
            g = df.groupby(cats[0])[fm].agg(how).sort_values(ascending=False)
            title = tr(lang, f"{flabel} حسب {cats[0]}", f"{flabel} by {cats[0]}")
            if 2 <= len(g) <= 6 and how == "sum" and (g >= 0).all():
                chart_blocks.append(charts.pie(title, [str(i) for i in g.index], [round(float(v), 2) for v in g.values]))
            else:
                top = g.head(8)
                chart_blocks.append(charts.bar(tr(lang, f"أعلى {cats[0]} حسب {flabel}", f"Top {cats[0]} by {flabel}"),
                                               [str(i) for i in top.index], [round(float(v), 2) for v in top.values]))
            top_facts.append({"by": cats[0], "metric": flabel, "top": {str(i): round(float(v), 2) for i, v in g.head(5).items()},
                              "bottom": {str(i): round(float(v), 2) for i, v in g.tail(3).items()}})
        if len(cats) > 1 and len(chart_blocks) < 4:
            g2 = df.groupby(cats[1])[fm].agg(how).sort_values(ascending=False).head(8)
            chart_blocks.append(charts.bar(tr(lang, f"{flabel} حسب {cats[1]}", f"{flabel} by {cats[1]}"),
                                           [str(i) for i in g2.index], [round(float(v), 2) for v in g2.values], horizontal=False))
            top_facts.append({"by": cats[1], "metric": flabel, "top": {str(i): round(float(v), 2) for i, v in g2.head(5).items()}})

    # ---- anomalies & risks
    anomalies = []
    wide_cols = {c for m in real if len(m["cols"]) > 1 for c in m["cols"]}  # blank month cell = no activity, not missing data
    for c in prof["columns"]:
        pct = 100 * c["missing"] / max(prof["rows"], 1)
        if pct >= 40 and c["kind"] != "text" and c["name"] not in wide_cols:
            anomalies.append(tr(lang, f"العمود «{c['name']}» به {pct:.0f}% قيم ناقصة", f"Column '{c['name']}' has {pct:.0f}% missing values"))
    ent_col = next((c for c, k in kinds.items() if k == "text" and df[c].nunique() >= 0.5 * len(df) and df[c].map(lambda v: isinstance(v, str)).mean() > .8), None)
    if ent_col:
        dn = df[ent_col][df[ent_col].duplicated(keep=False)].dropna()
        if dn.nunique():
            ex = "، ".join(str(x) for x in dn.unique()[:2])
            anomalies.append(tr(lang, f"{dn.nunique()} اسم مكرر في «{ent_col}» (مثل: {ex}): تأكد هل هي حسابات مختلفة أم تكرار",
                                f"{dn.nunique()} duplicated names in '{ent_col}' (e.g. {ex}): check whether they are separate accounts"))
    if prof["duplicates"]:
        anomalies.append(tr(lang, f"يوجد {prof['duplicates']} صف مكرر", f"{prof['duplicates']} duplicate rows found"))
    if focus and "__metric__" in df:
        s = df["__metric__"].dropna()
        neg = int((s < 0).sum())
        if neg and (focus["kpi"] or {}).get("good") == "down":
            anomalies.append(tr(lang, f"{neg} صف برصيد سالب (دائن) في «{focus['label']}»: مبالغ مدفوعة مقدماً أو أخطاء قيد", f"{neg} rows with a negative (credit) value in '{focus['label']}': advances or posting errors"))
        if len(s) > 10 and s.std() > 0:
            z = (s - s.mean()) / s.std()
            n = int((z.abs() > 3).sum())
            if n:
                anomalies.append(tr(lang, f"«{focus['label']}»: {n} قيمة شاذة، أقصاها {s.loc[z.abs().idxmax()]:,.0f}", f"'{focus['label']}': {n} outliers, max {s.loc[z.abs().idxmax()]:,.0f}"))
    for k in kpis:
        if k["delta_pct"] is not None and k["good"] and abs(k["delta_pct"]) >= 10:
            bad = (k["good"] == "up" and k["delta_pct"] < 0) or (k["good"] == "down" and k["delta_pct"] > 0)
            if bad:
                anomalies.append(tr(lang, f"«{k['label']}» تغيّر {k['delta_pct']:+.1f}% عن الفترة السابقة (اتجاه غير مرغوب)",
                                    f"'{k['label']}' moved {k['delta_pct']:+.1f}% vs previous period (unfavourable)"))
    df.drop(columns=["__metric__"], errors="ignore", inplace=True)
    return {"profile": prof, "kpis": kpis, "charts": chart_blocks, "anomalies": anomalies[:8], "top": top_facts}


def fallback_narrative(facts: list[dict], dept: dict, lang: str) -> str:
    """Report text without an LLM (used when the provider is unreachable)."""
    L = []
    L.append("### " + tr(lang, "الملخص التنفيذي", "Executive summary"))
    for f in facts:
        p = f["profile"]
        rng = f" ({p['date_range'][0]} → {p['date_range'][1]})" if p["date_range"] else ""
        L.append("- " + tr(lang, f"**{p['name']}**: {p['rows']:,} صف و{p['cols']} عمود{rng}", f"**{p['name']}**: {p['rows']:,} rows, {p['cols']} columns{rng}"))
        for k in f["kpis"][:3]:
            d = f" ({k['delta_pct']:+.1f}%)" if k["delta_pct"] is not None else ""
            L.append(f"  - {k['label']}: {k['value']:,.2f}{d}" if k["value"] is not None else f"  - {k['label']}: —")
        for t in f["top"][:1]:
            best = next(iter(t["top"].items()), None)
            if best:
                L.append("  - " + tr(lang, f"الأعلى في {t['by']}: {best[0]} ({best[1]:,.0f})", f"Top {t['by']}: {best[0]} ({best[1]:,.0f})"))
    L.append("\n### " + tr(lang, "المخاطر والشذوذ", "Anomalies & risks"))
    an = [a for f in facts for a in f["anomalies"]]
    L += [f"- {a}" for a in an] or ["- " + tr(lang, "لم تظهر مشاكل واضحة في جودة البيانات.", "No obvious data-quality issues found.")]
    L.append("\n### " + tr(lang, "توصيات", "Recommendations"))
    L += [
        "- " + tr(lang, "راجع المؤشرات التي تحركت في اتجاه غير مرغوب وحدّد السبب الجذري.", "Review the KPIs that moved unfavourably and find the root cause."),
        "- " + tr(lang, "عالج القيم الناقصة والمكررة قبل اعتماد التقارير.", "Fix missing and duplicate values before relying on reports."),
        "- " + tr(lang, "قارن الأفضل والأضعف أداءً وانقل الممارسات الجيدة.", "Compare best and worst performers and replicate good practice."),
    ]
    L.append("\n### " + tr(lang, "أسئلة يمكنني الإجابة عنها", "Questions I can answer next"))
    L += [f"- {q}" for q in dept["starters"][lang][:3]]
    return "\n".join(L)
