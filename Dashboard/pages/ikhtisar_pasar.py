"""Beranda - Project Overview, Data Overview, navigasi cepat, dan ringkasan visual pasar DKI Jakarta."""

from __future__ import annotations

import base64
import html
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.data_loader import load_combined_archive
from src.market_segments import cluster_market_segments
from src.styles import apply_theme
from src.ui import format_rupiah_compact
from src.ui_components import (
    ASSETS_DIR,
    apply_chart_theme,
    get_lucide_icon,
)

apply_theme()


def _load_bmw_bg_css() -> str:
    """Return CSS background-image property for the BMW CTA card if asset exists."""
    img_path = ASSETS_DIR / "hero-bmw.jpg"
    if not img_path.exists():
        return "background: linear-gradient(135deg, #E6F7F5 0%, #FFFFFF 100%) !important;"
    b64 = base64.b64encode(img_path.read_bytes()).decode()
    return (
        "background-image: linear-gradient(110deg, rgba(240,253,250,0.97) 0%, "
        "rgba(255,255,255,0.93) 54%, rgba(230,247,245,0.42) 100%), "
        f"url('data:image/jpeg;base64,{b64}') !important;"
        "background-size: cover !important;"
        "background-position: right center !important;"
        "background-repeat: no-repeat !important;"
    )


def _svg_line_sparkline(values: list[float], width: int = 152, height: int = 56) -> str:
    """Build a crisp inline SVG area-line sparkline from real numerical values."""
    if len(values) < 2:
        return ""
    min_v = min(values)
    max_v = max(values)
    span = (max_v - min_v) if max_v > min_v else 1.0
    pad_x = 4.0
    pad_y = 5.0
    usable_w = width - pad_x * 2
    usable_h = height - pad_y * 2
    pts = []
    for i, val in enumerate(values):
        x = pad_x + (i / (len(values) - 1)) * usable_w
        y = pad_y + usable_h - ((val - min_v) / span) * usable_h
        pts.append((x, y))
    line_pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area_pts = f"{pts[0][0]:.1f},{height - 2:.1f} {line_pts} {pts[-1][0]:.1f},{height - 2:.1f}"
    last_x, last_y = pts[-1]
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" xmlns="http://www.w3.org/2000/svg" style="flex-shrink:0;">'
        f'<defs><linearGradient id="amSparkGrad" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="#019F90" stop-opacity="0.28"/>'
        f'<stop offset="100%" stop-color="#019F90" stop-opacity="0.02"/>'
        f'</linearGradient></defs>'
        f'<polygon points="{area_pts}" fill="url(#amSparkGrad)"/>'
        f'<polyline points="{line_pts}" stroke="#019F90" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
        f'<circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="3" fill="#019F90" stroke="#FFFFFF" stroke-width="1.5"/>'
        f'</svg>'
    )


def _svg_bar_sparkline(values: list[float], width: int = 152, height: int = 56) -> str:
    """Build a crisp inline SVG mini bar chart from real brand counts."""
    if not values:
        return ""
    max_v = max(values) if max(values) > 0 else 1.0
    n = len(values)
    gap = 4.0
    bar_w = max(6.0, (width - gap * (n - 1) - 4.0) / n)
    bars = []
    for i, val in enumerate(values):
        bh = max(5.0, (val / max_v) * (height - 8.0))
        x = 2.0 + i * (bar_w + gap)
        y = height - bh - 2.0
        color = "#019F90" if i == 0 else ("#0D1E38" if i == 1 else "#94A3B8")
        bars.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3" fill="{color}"/>')
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" style="flex-shrink:0;">'
        + "".join(bars)
        + "</svg>"
    )


# Scoped CSS strictly for Beranda (.am-home-* and home_* keys) so other pages remain untouched.
bmw_bg_rule = _load_bmw_bg_css()
home_css = (
    "<style>"
    "[data-testid='stColumn']:has(.am-home-anchor) [data-testid='stElementContainer']:has(.am-home-anchor),"
    "[data-testid='stColumn']:has(.am-home-anchor) [data-testid='stMarkdownContainer']:has(.am-home-anchor){height:100% !important;}"
    ".am-home-anchor{height:100%;display:flex;flex-direction:column;justify-content:space-between;background:linear-gradient(165deg,#E6F7F5 0%,#F2FCFA 48%,#FFFFFF 100%);border:1px solid #BCE5DF;border-radius:14px;padding:1.35rem 1.35rem 1.15rem;box-sizing:border-box;}"
    ".am-home-badge{display:inline-flex;align-items:center;gap:0.35rem;padding:0.24rem 0.65rem;border-radius:999px;background:#FFFFFF;border:1px solid #B7E4DF;color:#008276;font-size:0.72rem;font-weight:700;margin-bottom:0.65rem;}"
    ".am-home-title{font-family:'Plus Jakarta Sans',Inter,sans-serif;font-size:1.75rem;font-weight:800;color:#0D1E38;letter-spacing:-0.025em;line-height:1.15;margin-bottom:0.25rem;}"
    ".am-home-sub{font-family:'Plus Jakarta Sans',Inter,sans-serif;font-size:0.92rem;font-weight:700;color:#019F90;line-height:1.35;margin-bottom:0.65rem;}"
    ".am-home-desc{font-size:0.82rem;color:#334155;line-height:1.55;margin-bottom:0.75rem;}"
    ".am-home-goals{display:flex;flex-direction:column;gap:0.42rem;margin-bottom:0.95rem;}"
    ".am-home-goal-item{display:flex;align-items:flex-start;gap:0.45rem;font-size:0.79rem;color:#1E293B;line-height:1.42;}"
    ".am-home-divider{border-top:1px solid #D5ECE9;margin:0.55rem 0 0.75rem;}"
    ".am-home-city-hdr{display:flex;justify-content:space-between;align-items:center;margin-bottom:0.55rem;font-size:0.78rem;font-weight:700;color:#0D1E38;}"
    ".am-home-city-list{display:flex;flex-direction:column;gap:0.45rem;}"
    ".am-home-city-row{display:flex;align-items:center;justify-content:space-between;gap:0.5rem;padding:0.48rem 0.65rem;background:#FFFFFF;border:1px solid #E2E8F0;border-radius:10px;}"
    ".am-home-city-left{display:flex;align-items:center;gap:0.5rem;min-width:0;}"
    ".am-home-city-icon{width:28px;height:28px;border-radius:8px;background:#E6F7F5;display:flex;align-items:center;justify-content:center;flex-shrink:0;}"
    ".am-home-city-name{font-size:0.8rem;font-weight:600;color:#0D1E38;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}"
    ".am-home-city-med{font-size:0.71rem;color:#64748B;line-height:1.2;}"
    ".am-home-city-right{text-align:right;flex-shrink:0;}"
    ".am-home-city-cnt{font-size:0.8rem;font-weight:700;color:#0D1E38;line-height:1.2;}"
    ".am-home-city-pct{display:inline-block;margin-top:0.1rem;padding:0.08rem 0.42rem;border-radius:999px;background:#E6F7F5;color:#008276;font-size:0.68rem;font-weight:700;}"
    ".am-home-kpi-stack{height:100%;display:flex;flex-direction:column;gap:0.75rem;margin-bottom:0 !important;}"
    "[data-testid='stColumn']:has(.am-home-kpi-stack) [data-testid='stElementContainer']:has(.am-home-kpi-stack),"
    "[data-testid='stColumn']:has(.am-home-kpi-stack) [data-testid='stMarkdownContainer']:has(.am-home-kpi-stack){height:100% !important;}"
    ".am-home-kpi{flex:1;background:#FFFFFF;border:1px solid #E2E8F0;border-radius:14px;padding:1rem 1.2rem;display:flex;align-items:center;justify-content:space-between;gap:0.65rem;box-sizing:border-box;}"
    ".am-home-kpi-title{font-family:'Plus Jakarta Sans',Inter,sans-serif;font-size:0.88rem;font-weight:700;color:#0D1E38;line-height:1.25;}"
    ".am-home-kpi-sub{font-size:0.74rem;color:#64748B;margin-bottom:0.45rem;}"
    ".am-home-kpi-val{font-family:'Plus Jakarta Sans',Inter,sans-serif;font-size:1.55rem;font-weight:800;color:#0D1E38;letter-spacing:-0.025em;line-height:1.1;margin-bottom:0.35rem;}"
    ".am-home-kpi-val span{font-size:0.86rem;font-weight:600;color:#475569;margin-left:0.2rem;}"
    ".am-home-kpi-pill{display:inline-flex;align-items:center;gap:0.25rem;padding:0.15rem 0.5rem;border-radius:999px;background:#E6F7F5;color:#008276;font-size:0.71rem;font-weight:700;}"
    f"div[class*='st-key-home_bmw_cta']{{{bmw_bg_rule}border:1px solid #B7E4DF !important;border-radius:14px !important;padding:1.1rem 1.2rem !important;margin-bottom:0 !important;}}"
    ".am-home-cta-eyebrow{display:inline-block;padding:0.18rem 0.58rem;border-radius:999px;background:#E6F7F5;color:#008276;font-size:0.7rem;font-weight:700;margin-bottom:0.45rem;}"
    ".am-home-cta-title{font-family:'Plus Jakarta Sans',Inter,sans-serif;font-size:1.18rem;font-weight:800;color:#0D1E38;line-height:1.25;margin-bottom:0.32rem;max-width:250px;}"
    ".am-home-cta-desc{font-size:0.79rem;color:#334155;line-height:1.45;margin-bottom:0.75rem;max-width:265px;}"
    ".am-home-card-hdr{display:flex;flex-direction:column;gap:0.1rem;margin-bottom:0.4rem;}"
    ".am-home-card-title{font-family:'Plus Jakarta Sans',Inter,sans-serif;font-size:1.02rem;font-weight:700;color:#0D1E38;letter-spacing:-0.015em;}"
    ".am-home-card-sub{font-size:0.76rem;color:#64748B;}"
    ".am-home-tbl{width:100%;border-collapse:collapse;margin-top:0.35rem;}"
    ".am-home-tbl th{text-align:left;font-size:0.73rem;font-weight:600;color:#64748B;padding:0.5rem 0.6rem;border-bottom:1px solid #E2E8F0;background:#F8FAFC;}"
    ".am-home-tbl td{padding:0.58rem 0.6rem;border-bottom:1px solid #F1F5F9;font-size:0.81rem;color:#0D1E38;vertical-align:middle;}"
    ".am-home-tbl tr:last-child td{border-bottom:none;}"
    ".am-home-av{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:8px;background:#E6F7F5;color:#008276;font-size:0.7rem;font-weight:800;margin-right:0.5rem;flex-shrink:0;}"
    ".am-home-prod-cell{display:flex;align-items:center;}"
    ".am-home-pill-ok{display:inline-block;padding:0.16rem 0.55rem;border-radius:999px;background:#E6F7F5;color:#008276;font-size:0.71rem;font-weight:700;}"
    ".am-home-pill-mid{display:inline-block;padding:0.16rem 0.55rem;border-radius:999px;background:#F1F5F9;color:#334155;font-size:0.71rem;font-weight:700;}"
    ".am-home-fuel-list{display:flex;flex-direction:column;gap:0.42rem;margin-top:0.25rem;}"
    ".am-home-fuel-row{display:flex;align-items:center;justify-content:space-between;padding:0.42rem 0.15rem;border-bottom:1px solid #F1F5F9;}"
    ".am-home-fuel-row:last-child{border-bottom:none;}"
    ".am-home-fuel-l{display:flex;align-items:center;gap:0.5rem;}"
    ".am-home-fuel-dot{width:9px;height:9px;border-radius:999px;flex-shrink:0;}"
    ".am-home-fuel-name{font-size:0.81rem;font-weight:600;color:#0D1E38;}"
    ".am-home-fuel-med{font-size:0.71rem;color:#64748B;}"
    ".am-home-fuel-r{display:flex;align-items:center;gap:0.5rem;}"
    ".am-home-fuel-pct{font-size:0.82rem;font-weight:700;color:#0D1E38;}"
    ".am-home-fuel-cnt{padding:0.12rem 0.48rem;border-radius:999px;background:#E6F7F5;color:#008276;font-size:0.7rem;font-weight:700;}"
    "</style>"
)
st.markdown(home_css, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Load & Prepare Data (DKI Jakarta 5 Kota)
# ---------------------------------------------------------------------------
archive = load_combined_archive()
if archive.empty:
    st.warning("Belum ada data pasar mobil bekas yang tersedia.", icon=":material/warning:")
    st.stop()

for col in ("price", "year", "mileage_km", "engine_cc"):
    if col in archive:
        archive[col] = pd.to_numeric(archive[col], errors="coerce")

archive["location_display"] = archive["location_normalized"].fillna("").astype(str).str.title()
dki_5 = ["Jakarta Selatan", "Jakarta Utara", "Jakarta Pusat", "Jakarta Barat", "Jakarta Timur"]
archive = archive[archive["location_display"].isin(dki_5)].copy()

total_listings = int(archive["listing_id"].nunique() if "listing_id" in archive else len(archive))
total_makes = int(archive["make"].dropna().replace("", pd.NA).dropna().nunique()) if "make" in archive else 0
total_models = int(archive["model"].dropna().replace("", pd.NA).dropna().nunique()) if "model" in archive else 0

make_counts = archive["make"].dropna().replace("", pd.NA).dropna().value_counts()
top_make = str(make_counts.index[0]) if not make_counts.empty else "Toyota"
top_make_pct = (float(make_counts.iloc[0]) / total_listings * 100.0) if (not make_counts.empty and total_listings) else 0.0

fuel_series = archive["fuel_type"].dropna().replace("", pd.NA).dropna()
fuel_counts = fuel_series.value_counts()
total_fuels = int(len(fuel_counts))

reg_stats = (
    archive.groupby("location_display", as_index=False)
    .agg(unit=("price", "count"), median_price=("price", "median"))
    .sort_values("unit", ascending=False)
)
top_city = str(reg_stats.iloc[0]["location_display"]) if not reg_stats.empty else "Jakarta Selatan"
top_city_pct = (float(reg_stats.iloc[0]["unit"]) / total_listings * 100.0) if (not reg_stats.empty and total_listings) else 0.0

# Sparkline 1: real yearly volume (2015-2025)
yr_series = archive["year"].dropna().astype(int)
yr_recent = yr_series[(yr_series >= 2015) & (yr_series <= 2025)].value_counts().sort_index()
spark_yr_vals = [float(v) for v in yr_recent.tolist()]

# Sparkline 2: real top 6 make counts
spark_make_vals = [float(v) for v in make_counts.head(6).tolist()]

# ---------------------------------------------------------------------------
# ROW 1 (Aurora Top Grid): Left Anchor Panel + Right (2 KPI + BMW CTA + Wide Bar Chart)
# ---------------------------------------------------------------------------
top_left, top_right = st.columns([1.05, 2.25], gap="medium")

with top_left:
    check_svg = get_lucide_icon("check-circle", size=14, color="#019F90")
    pin_svg = get_lucide_icon("map-pin", size=14, color="#019F90")
    city_rows_html = []
    for _, row in reg_stats.iterrows():
        cname = html.escape(str(row["location_display"]))
        ucnt = int(row["unit"])
        upct = (ucnt / total_listings * 100.0) if total_listings else 0.0
        umed = format_rupiah_compact(float(row["median_price"]))
        ucnt_fmt = f"{ucnt:,}".replace(",", ".")
        city_rows_html.append(
            f'<div class="am-home-city-row">'
            f'<div class="am-home-city-left">'
            f'<div class="am-home-city-icon">{pin_svg}</div>'
            f'<div style="min-width:0;"><div class="am-home-city-name">{cname}</div>'
            f'<div class="am-home-city-med">Median {umed}</div></div></div>'
            f'<div class="am-home-city-right">'
            f'<div class="am-home-city-cnt">{ucnt_fmt} unit</div>'
            f'<div class="am-home-city-pct">{upct:.1f}%</div>'
            f'</div></div>'
        )

    anchor_html = (
        '<div class="am-home-anchor">'
        '<div>'
        '<div class="am-home-badge">Project Overview · DKI Jakarta</div>'
        '<div class="am-home-title">AutoMatch</div>'
        '<div class="am-home-sub">Analitik Pasar & Kewajaran Harga Mobil Bekas</div>'
        '<div class="am-home-desc">'
        'Harga mobil bekas di DKI Jakarta sangat bervariasi antarwilayah, usia, dan spesifikasi mesin. '
        'Dashboard ini menyediakan acuan kuantitatif untuk menilai kewajaran harga iklan secara objektif.'
        '</div>'
        '<div class="am-home-goals">'
        f'<div class="am-home-goal-item">{check_svg}<span>Memetakan sebaran stok, merek, dan tren tahun pada <b>{total_listings:,} iklan</b> di 5 kota DKI.</span></div>'.replace(",", ".")
        + f'<div class="am-home-goal-item">{check_svg}<span>Mengelompokkan pasar menjadi 4 segmen menggunakan <b>K-Means Clustering</b>.</span></div>'
        f'<div class="am-home-goal-item">{check_svg}<span>Memprediksi harga wajar iklan lewat model <b>Random Forest Regressor</b>.</span></div>'
        '</div>'
        '</div>'
        '<div>'
        '<div class="am-home-divider"></div>'
        f'<div class="am-home-city-hdr"><span>Sebaran Stok 5 Kota DKI</span><span style="color:#019F90;">{total_listings:,} unit</span></div>'.replace(",", ".")
        + '<div class="am-home-city-list">'
        + "".join(city_rows_html)
        + '</div>'
        '</div>'
        '</div>'
    )
    st.markdown(anchor_html, unsafe_allow_html=True)

with top_right:
    kpi_col, cta_col = st.columns([1, 1.08], gap="medium")

    with kpi_col:
        line_svg = _svg_line_sparkline(spark_yr_vals)
        bars_svg = _svg_bar_sparkline(spark_make_vals)
        listings_fmt = f"{total_listings:,}".replace(",", ".")
        makes_fmt = f"{total_makes:,}".replace(",", ".")
        models_fmt = f"{total_models:,}".replace(",", ".")

        kpi_stack_html = (
            '<div class="am-home-kpi-stack">'
            '<div class="am-home-kpi">'
            '<div>'
            '<div class="am-home-kpi-title">Total Iklan Tersedia</div>'
            '<div class="am-home-kpi-sub">Unit terverifikasi di 5 kota DKI</div>'
            f'<div class="am-home-kpi-val">{listings_fmt}<span>Unit</span></div>'
            f'<div class="am-home-kpi-pill">{top_city_pct:.1f}% di {html.escape(top_city)}</div>'
            '</div>'
            f'{line_svg}'
            '</div>'
            '<div class="am-home-kpi">'
            '<div>'
            '<div class="am-home-kpi-title">Ragam Merek & Model</div>'
            f'<div class="am-home-kpi-sub">{total_fuels} jenis BBM · lintas tipe bodi</div>'
            f'<div class="am-home-kpi-val">{makes_fmt}<span>Merek</span> · {models_fmt}<span>Model</span></div>'
            f'<div class="am-home-kpi-pill">{html.escape(top_make)} terlaris ({top_make_pct:.1f}%)</div>'
            '</div>'
            f'{bars_svg}'
            '</div>'
            '</div>'
        )
        st.markdown(kpi_stack_html, unsafe_allow_html=True)

    with cta_col:
        with st.container(border=True, key="home_bmw_cta"):
            cta_text_html = (
                '<div class="am-home-cta-eyebrow">Akses Cepat Analisis</div>'
                '<div class="am-home-cta-title">Jelajahi Pasar & Cek Harga Mobil</div>'
                '<div class="am-home-cta-desc">'
                'Buka peta interaktif 5 wilayah DKI Jakarta atau hitung estimasi harga wajar iklan pilihan Anda.'
                '</div>'
            )
            st.markdown(cta_text_html, unsafe_allow_html=True)
            if st.button("Jelajahi Analisis Pasar", type="primary", use_container_width=True, key="btn_home_to_eda"):
                st.switch_page("pages/eksplorasi_data.py")
            if st.button("Buka Cek Mobil dan Harga", type="secondary", use_container_width=True, key="btn_home_to_cek"):
                st.switch_page("pages/cek_harga_iklan.py")

    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

    # Wide Bar Chart below KPI + BMW CTA
    with st.container(border=True, key="home_year_chart_card"):
        hdr_l, hdr_r = st.columns([1.45, 1], gap="small")
        with hdr_r:
            chart_mode = st.segmented_control(
                "Tampilan Grafik Utama",
                options=["Tahun Produksi", "4 Segmen K-Means"],
                default="Tahun Produksi",
                label_visibility="collapsed",
                key="home_main_chart_mode",
            )
        if not chart_mode:
            chart_mode = "Tahun Produksi"

        if chart_mode == "Tahun Produksi":
            with hdr_l:
                med_year = int(yr_series.median()) if not yr_series.empty else 2021
                st.markdown(
                    '<div class="am-home-card-hdr">'
                    '<div class="am-home-card-title">Sebaran Mobil Berdasarkan Tahun Produksi</div>'
                    f'<div class="am-home-card-sub">Komposisi jumlah unit dari sebelum 2015 (&lt;2015) hingga keluaran terbaru (median tahun {med_year})</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

            df_yr = archive.dropna(subset=["year", "price"]).copy()
            df_yr["year_bucket"] = df_yr["year"].astype(int).map(lambda y: "<2015" if y < 2015 else str(y))
            yr_agg = (
                df_yr.groupby("year_bucket", as_index=False)
                .agg(unit=("price", "count"), median_price=("price", "median"))
            )
            bucket_order = ["<2015"] + sorted(
                [b for b in yr_agg["year_bucket"].tolist() if b != "<2015"],
                key=lambda x: int(x),
            )
            yr_agg["year_bucket"] = pd.Categorical(yr_agg["year_bucket"], categories=bucket_order, ordered=True)
            yr_agg = yr_agg.sort_values("year_bucket")
            max_yr_u = float(yr_agg["unit"].max()) if not yr_agg.empty else 100.0
            bar_colors = [
                "#019F90" if u == max_yr_u else ("#0D1E38" if b in ("2022", "2023", "2024", "2025") else "#66C5BC")
                for b, u in zip(yr_agg["year_bucket"], yr_agg["unit"])
            ]

            fig_yr = go.Figure(
                go.Bar(
                    x=yr_agg["year_bucket"].astype(str),
                    y=yr_agg["unit"],
                    marker=dict(color=bar_colors, cornerradius=5),
                    text=[f"{int(u):,}".replace(",", ".") for u in yr_agg["unit"]],
                    textposition="outside",
                    cliponaxis=False,
                    customdata=[format_rupiah_compact(float(m)) for m in yr_agg["median_price"]],
                    hovertemplate="<b>Tahun %{x}</b><br>Jumlah: <b>%{y:,} unit</b><br>Median Harga: <b>%{customdata}</b><extra></extra>",
                )
            )
            apply_chart_theme(fig_yr)
            fig_yr.update_layout(
                height=335,
                margin=dict(l=8, r=8, t=14, b=8),
                xaxis=dict(title=None, showgrid=False, tickfont=dict(size=11, color="#0D1E38")),
                yaxis=dict(title=None, showgrid=True, gridcolor="#F1F5F9", range=[0, max_yr_u * 1.18]),
            )
            st.plotly_chart(fig_yr, width="stretch", config={"displayModeBar": False}, key="home_year_bar")
        else:
            with hdr_l:
                st.markdown(
                    '<div class="am-home-card-hdr">'
                    '<div class="am-home-card-title">Struktur 4 Segmen Pasar (K-Means)</div>'
                    '<div class="am-home-card-sub">Pengelompokan otomatis berdasarkan harga, usia, jarak tempuh, dan kapasitas mesin</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

            @st.cache_data(show_spinner=False)
            def _home_segments(df: pd.DataFrame) -> pd.DataFrame:
                _, summary_df = cluster_market_segments(df)
                return summary_df

            seg_sum = _home_segments(archive).copy()
            seg_names = {
                "Segmen 1": "Segmen 1 (Ekonomis)",
                "Segmen 2": "Segmen 2 (Keluarga)",
                "Segmen 3": "Segmen 3 (Eksekutif)",
                "Segmen 4": "Segmen 4 (Flagship)",
            }
            seg_sum["Label"] = seg_sum["market_segment"].map(lambda s: seg_names.get(s, s))
            seg_sum = seg_sum.sort_values("listings", ascending=True)
            max_s = float(seg_sum["listings"].max()) if not seg_sum.empty else 100.0

            fig_seg = go.Figure(
                go.Bar(
                    x=seg_sum["listings"],
                    y=seg_sum["Label"],
                    orientation="h",
                    marker=dict(color=["#64748B", "#0D1E38", "#00B8A9", "#019F90"][: len(seg_sum)], cornerradius=5),
                    text=[
                        f"{int(u):,} unit (Median {format_rupiah_compact(mp)})".replace(",", ".")
                        for u, mp in zip(seg_sum["listings"], seg_sum["median_price"])
                    ],
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate="<b>%{y}</b><br>Jumlah: <b>%{x:,} unit</b><extra></extra>",
                )
            )
            apply_chart_theme(fig_seg)
            fig_seg.update_layout(
                height=335,
                margin=dict(l=8, r=105, t=10, b=8),
                xaxis=dict(title=None, showgrid=True, gridcolor="#F1F5F9", range=[0, max_s * 1.48]),
                yaxis=dict(title=None, showgrid=False, tickfont=dict(size=11, color="#0D1E38")),
            )
            st.plotly_chart(fig_seg, width="stretch", config={"displayModeBar": False}, key="home_seg_bar")

st.markdown("<div style='height: 6px;'></div>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# ROW 2 (Aurora Bottom Grid): Top Mobil / Merek Table + Proporsi Bahan Bakar Donut
# ---------------------------------------------------------------------------
bot_left, bot_right = st.columns([1.68, 1], gap="medium")

with bot_left:
    with st.container(border=True, key="home_top_products_card"):
        tbl_l, tbl_r = st.columns([1, 1.35], gap="small")
        with tbl_l:
            st.markdown(
                '<div class="am-home-card-hdr">'
                '<div class="am-home-card-title">Peringkat Pasar DKI Jakarta</div>'
                '<div class="am-home-card-sub">Pilih tampilan berdasarkan merek terbanyak atau rentang harga</div>'
                '</div>',
                unsafe_allow_html=True,
            )
        with tbl_r:
            tbl_mode = st.segmented_control(
                "Mode Tabel",
                options=["Merek Terbanyak", "Harga Tertinggi", "Paling Terjangkau"],
                default="Merek Terbanyak",
                label_visibility="collapsed",
                key="home_top_table_mode",
            )
        if not tbl_mode:
            tbl_mode = "Merek Terbanyak"

        if tbl_mode == "Merek Terbanyak":
            top_m_df = (
                archive.dropna(subset=["make", "price"])
                .groupby("make", as_index=False)
                .agg(
                    unit=("price", "count"),
                    median_price=("price", "median"),
                    top_model=("model", lambda s: s.mode().iloc[0] if not s.mode().empty else "-"),
                )
                .sort_values("unit", ascending=False)
                .head(7)
            )
            rows_html = []
            for idx, r in enumerate(top_m_df.itertuples(index=False)):
                mk = str(r.make)
                initials = html.escape(mk[:2].upper())
                mk_esc = html.escape(mk)
                mdl_esc = html.escape(str(r.top_model))
                med_fmt = format_rupiah_compact(float(r.median_price))
                share_pct = (int(r.unit) / total_listings * 100.0) if total_listings else 0.0
                unit_fmt = f"{int(r.unit):,}".replace(",", ".")
                badge_cls = "am-home-pill-ok" if idx < 2 else "am-home-pill-mid"
                badge_txt = "Sangat Likuid" if idx < 2 else "Populer"
                rows_html.append(
                    f'<tr>'
                    f'<td><div class="am-home-prod-cell"><span class="am-home-av">{initials}</span><b>{mk_esc}</b></div></td>'
                    f'<td>{mdl_esc}</td>'
                    f'<td><b>{med_fmt}</b></td>'
                    f'<td>{unit_fmt} unit ({share_pct:.1f}%)</td>'
                    f'<td><span class="{badge_cls}">{badge_txt}</span></td>'
                    f'</tr>'
                )
            table_html = (
                '<table class="am-home-tbl">'
                '<thead><tr><th>Merek</th><th>Model Terbanyak</th><th>Median Harga</th><th>Stok Unit</th><th>Status</th></tr></thead>'
                '<tbody>' + "".join(rows_html) + '</tbody></table>'
            )
            footer_txt = f"Menampilkan 7 merek teratas dari {total_makes} merek di DKI Jakarta"
        else:
            valid_cars = archive.dropna(subset=["make", "model", "price", "year"]).copy()
            valid_cars = valid_cars[valid_cars["price"] > 0]
            asc_flag = tbl_mode == "Paling Terjangkau"
            car_top = valid_cars.sort_values("price", ascending=asc_flag).head(7)
            rows_html = []
            for r in car_top.itertuples(index=False):
                mk = str(r.make)
                initials = html.escape(mk[:2].upper())
                car_name = html.escape(f"{mk} {r.model} ({int(r.year)})")
                city_esc = html.escape(str(r.location_display))
                price_fmt = format_rupiah_compact(float(r.price))
                km_val = pd.to_numeric(getattr(r, "mileage_km", None), errors="coerce")
                km_fmt = f"{int(km_val):,} km".replace(",", ".") if pd.notna(km_val) else "-"
                fuel_esc = html.escape(str(getattr(r, "fuel_type", "-") or "-"))
                rows_html.append(
                    f'<tr>'
                    f'<td><div class="am-home-prod-cell"><span class="am-home-av">{initials}</span><b>{car_name}</b></div></td>'
                    f'<td>{city_esc}</td>'
                    f'<td><b style="color:#019F90;">{price_fmt}</b></td>'
                    f'<td>{km_fmt}</td>'
                    f'<td><span class="am-home-pill-mid">{fuel_esc}</span></td>'
                    f'</tr>'
                )
            table_html = (
                '<table class="am-home-tbl">'
                '<thead><tr><th>Mobil</th><th>Wilayah</th><th>Harga Iklan</th><th>Kilometer</th><th>BBM</th></tr></thead>'
                '<tbody>' + "".join(rows_html) + '</tbody></table>'
            )
            mode_label = "termurah" if asc_flag else "termahal"
            footer_txt = f"Menampilkan 7 unit {mode_label} dari {total_listings:,} iklan DKI Jakarta".replace(",", ".")

        st.markdown(table_html, unsafe_allow_html=True)
        ft_l, ft_r = st.columns([1.4, 1], gap="small")
        with ft_l:
            st.caption(footer_txt)
        with ft_r:
            st.page_link("pages/cek_harga_iklan.py", label="Lihat semua di Cek Mobil", icon=":material/arrow_forward:")

with bot_right:
    with st.container(border=True, key="home_fuel_share_card"):
        st.markdown(
            '<div class="am-home-card-hdr">'
            '<div class="am-home-card-title">Proporsi Bahan Bakar Terbanyak</div>'
            '<div class="am-home-card-sub">Komposisi & median harga per jenis bahan bakar</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        fuel_agg = (
            archive.dropna(subset=["fuel_type", "price"])
            .groupby("fuel_type", as_index=False)
            .agg(unit=("price", "count"), median_price=("price", "median"))
            .sort_values("unit", ascending=False)
        )
        fuel_colors = ["#019F90", "#0D1E38", "#00B8A9", "#38D9A9", "#94A3B8"][: len(fuel_agg)]
        total_fuel_units = int(fuel_agg["unit"].sum()) if not fuel_agg.empty else total_listings

        fig_fuel = go.Figure(
            go.Pie(
                labels=fuel_agg["fuel_type"],
                values=fuel_agg["unit"],
                hole=0.68,
                sort=False,
                marker=dict(colors=fuel_colors, line=dict(color="#FFFFFF", width=2)),
                textinfo="none",
                hovertemplate="<b>%{label}</b><br>Jumlah: <b>%{value:,} unit</b> (%{percent})<extra></extra>",
            )
        )
        apply_chart_theme(fig_fuel)
        fig_fuel.update_layout(
            height=195,
            showlegend=False,
            margin=dict(l=8, r=8, t=8, b=8),
            annotations=[
                dict(
                    text=(
                        f"<b style='font-size:20px;color:#0D1E38;'>{total_fuel_units:,}</b><br>"
                        f"<span style='font-size:11px;color:#64748B;'>Total Unit</span>"
                    ).replace(",", "."),
                    x=0.5,
                    y=0.5,
                    showarrow=False,
                )
            ],
        )
        st.plotly_chart(fig_fuel, width="stretch", config={"displayModeBar": False}, key="home_fuel_donut")

        fuel_rows = []
        for color_hex, row in zip(fuel_colors, fuel_agg.itertuples(index=False)):
            fname = html.escape(str(row.fuel_type))
            ucnt = int(row.unit)
            upct = (ucnt / total_fuel_units * 100.0) if total_fuel_units else 0.0
            umed = format_rupiah_compact(float(row.median_price))
            ucnt_fmt = f"{ucnt:,}".replace(",", ".")
            fuel_rows.append(
                f'<div class="am-home-fuel-row">'
                f'<div class="am-home-fuel-l">'
                f'<span class="am-home-fuel-dot" style="background:{color_hex};"></span>'
                f'<div><div class="am-home-fuel-name">{fname}</div>'
                f'<div class="am-home-fuel-med">Median {umed}</div></div>'
                f'</div>'
                f'<div class="am-home-fuel-r">'
                f'<span class="am-home-fuel-pct">{upct:.1f}%</span>'
                f'<span class="am-home-fuel-cnt">{ucnt_fmt}</span>'
                f'</div>'
                f'</div>'
            )
        st.markdown('<div class="am-home-fuel-list">' + "".join(fuel_rows) + "</div>", unsafe_allow_html=True)
