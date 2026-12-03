"""Beranda - Project Overview, Data Overview, navigasi cepat, dan ringkasan visual pasar DKI Jakarta."""

from __future__ import annotations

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
    apply_chart_theme,
    hero_banner,
    kpi_card,
    section_card,
)

apply_theme()

# ---------------------------------------------------------------------------
# 1. Hero Banner Terpadu (Judul, Latar Belakang & Tujuan tanpa label eksplisit)
# ---------------------------------------------------------------------------
hero_desc_html = (
    "Harga penawaran mobil bekas di DKI Jakarta sangat bervariasi antarwilayah dan spesifikasi, "
    "sehingga pembeli membutuhkan acuan terukur untuk menilai kewajaran harga sebuah iklan."
    '<ul style="margin:0.5rem 0 0; padding-left:1.15rem; font-size:0.84rem; color:#334155; line-height:1.5; list-style:disc;">'
    "<li>Memetakan sebaran stok, merek, dan struktur harga pada <b>6.301 iklan</b> di 5 kota DKI Jakarta.</li>"
    "<li>Mengelompokkan pasar menjadi 4 segmen kendaraan menggunakan <b>K-Means Clustering</b>.</li>"
    "<li>Mengevaluasi kewajaran harga iklan secara objektif dengan <b>Random Forest Regressor</b>.</li>"
    "</ul>"
)

hero_banner(
    title="AutoMatch",
    subtitle="Dashboard Analitik Pasar & Kewajaran Harga Mobil Bekas DKI Jakarta",
    description=hero_desc_html,
)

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

# ---------------------------------------------------------------------------
# 2. Data Overview (4 KPI Utama)
# ---------------------------------------------------------------------------
total_listings = int(archive["listing_id"].nunique() if "listing_id" in archive else len(archive))
total_makes = int(archive["make"].dropna().replace("", pd.NA).dropna().nunique()) if "make" in archive else 0
total_models = int(archive["model"].dropna().replace("", pd.NA).dropna().nunique()) if "model" in archive else 0

fuel_series = archive["fuel_type"].dropna().replace("", pd.NA).dropna()
fuel_counts = fuel_series.value_counts()
total_fuels = int(len(fuel_counts))
fuel_summary_text = " · ".join(fuel_counts.index.tolist()[:4]) if not fuel_counts.empty else "-"
top_make = archive["make"].value_counts().index[0] if not archive["make"].empty else "Toyota"

kpi_cols = st.columns(4, gap="medium")

with kpi_cols[0]:
    kpi_card(
        label="Iklan Tersedia",
        value=f"{total_listings:,}".replace(",", "."),
        icon="car",
        subtext="Unit terverifikasi di 5 kota DKI",
        help_text="Jumlah iklan mobil bekas unik yang dianalisis di wilayah DKI Jakarta.",
    )
with kpi_cols[1]:
    kpi_card(
        label="Total Merek",
        value=f"{total_makes:,}".replace(",", "."),
        icon="tag",
        subtext=f"Merek terbanyak: {top_make}",
        help_text="Banyaknya merek kendaraan roda empat yang tersedia di pasar.",
    )
with kpi_cols[2]:
    kpi_card(
        label="Variasi Model",
        value=f"{total_models:,}".replace(",", "."),
        icon="layers",
        subtext="Lintas tipe bodi & segmen harga",
        help_text="Jumlah model unik kendaraan di pasar DKI Jakarta.",
    )
with kpi_cols[3]:
    kpi_card(
        label="Jenis Bahan Bakar",
        value=f"{total_fuels} Jenis",
        icon="zap",
        subtext=fuel_summary_text,
        help_text="Kategori sistem bahan bakar kendaraan di pasar.",
    )

st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 3. Tombol Navigasi Cepat Rata Penuh (Di bawah KPI, di atas Grafik)
# ---------------------------------------------------------------------------
cta_c1, cta_c2 = st.columns(2, gap="medium")
with cta_c1:
    if st.button("Jelajahi Eksplorasi Data (EDA)", type="primary", use_container_width=True, key="btn_home_to_eda"):
        st.switch_page("pages/eksplorasi_data.py")
with cta_c2:
    if st.button("Buka Cek Mobil dan Harga", use_container_width=True, key="btn_home_to_cek"):
        st.switch_page("pages/cek_harga_iklan.py")

st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 4. Ringkasan Visual Pasar (2 Kolom Sejajar dengan Tombol di Atas)
# ---------------------------------------------------------------------------
vis_c1, vis_c2 = st.columns(2, gap="medium")

with vis_c1:
    with section_card("Sebaran Stok Iklan per Kota DKI Jakarta"):
        reg_counts = archive["location_display"].value_counts().reset_index()
        reg_counts.columns = ["Wilayah", "Unit"]
        reg_counts = reg_counts.sort_values("Unit", ascending=True)
        max_u = float(reg_counts["Unit"].max()) if not reg_counts.empty else 100.0

        fig_reg = go.Figure(
            go.Bar(
                x=reg_counts["Unit"],
                y=reg_counts["Wilayah"],
                orientation="h",
                marker=dict(color="#019F90", cornerradius=5),
                text=[f"{v:,} ({v/total_listings*100:.1f}%)".replace(",", ".") for v in reg_counts["Unit"]],
                textposition="outside",
                cliponaxis=False,
                hovertemplate="<b>%{y}</b><br>Jumlah: <b>%{x:,} unit</b><extra></extra>",
            )
        )
        apply_chart_theme(fig_reg)
        fig_reg.update_layout(
            height=230,
            margin=dict(l=10, r=60, t=8, b=8),
            xaxis=dict(title=None, showgrid=True, gridcolor="#F1F5F9", range=[0, max_u * 1.35]),
            yaxis=dict(title=None, showgrid=False, tickfont=dict(size=11, color="#0D1E38")),
        )
        st.plotly_chart(fig_reg, width="stretch", config={"displayModeBar": False}, key="home_region_bar")

with vis_c2:
    with section_card("Struktur 4 Segmen Pasar (K-Means)"):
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
            height=230,
            margin=dict(l=10, r=90, t=8, b=8),
            xaxis=dict(title=None, showgrid=True, gridcolor="#F1F5F9", range=[0, max_s * 1.55]),
            yaxis=dict(title=None, showgrid=False, tickfont=dict(size=11, color="#0D1E38")),
        )
        st.plotly_chart(fig_seg, width="stretch", config={"displayModeBar": False}, key="home_seg_bar")
