"""Data & Model - halaman terpadu pipa preprocessing, segmentasi K-Means, dan evaluasi model regresi.

Menampilkan secara berurutan dalam 1 halaman tanpa tab:
1. Pipa Pembersihan & Kualitas Data (Preprocessing Funnel & Missing Values)
2. Segmentasi Pasar Mobil Bekas (K-Means Clustering & Proyeksi PCA 2D)
3. Evaluasi & Performa Model Prediksi Harga (Random Forest Regressor, Actual vs Predicted,
   Residual Plot, Feature Importance, dan Perbandingan 6 Kandidat Model)
"""

from __future__ import annotations

import html
import os
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

# Public deployments can disable the in-app retrain button so anonymous visitors
# cannot trigger shared-CPU model refits. Set AUTOMATCH_DISABLE_RETRAIN=1 in the
# host's secrets/environment to turn the button off; default stays enabled.
RETRAIN_ENABLED = os.environ.get("AUTOMATCH_DISABLE_RETRAIN", "").strip().lower() not in {"1", "true", "yes"}

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

from src.data_loader import load_historical_data_with_audit, load_training_archive
from src.market_segments import cluster_market_segments
from src.modeling import (
    evaluate_regression_models,
    get_feature_importance,
    load_model_metadata,
    training_eligibility,
)
from src.styles import apply_theme
from src.ui import (
    build_preprocessing_funnel,
    format_km,
    format_rupiah,
    format_rupiah_compact,
)
from src.ui_components import (
    apply_chart_theme,
    kpi_card,
    page_header,
    section_card,
)

apply_theme()

DM_CSS = """
<style>
div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-dm_"]) {
    align-items: stretch !important;
}
div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-dm_"]) > [data-testid="stColumn"] > div[data-testid="stVerticalBlock"],
div[class*="st-key-dm_"] {
    height: 100%;
}
.am-dm-sec-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    flex-wrap: wrap;
    margin: 0.25rem 0 0.85rem;
}
.am-dm-sec-left {
    display: flex;
    align-items: center;
    gap: 0.65rem;
}
.am-dm-step-pill {
    display: inline-flex;
    align-items: center;
    padding: 0.22rem 0.62rem;
    border-radius: 999px;
    background: #E6F7F5;
    color: #008276;
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: 0.03em;
    text-transform: uppercase;
}
.am-dm-sec-title {
    font-family: "Plus Jakarta Sans", Inter, sans-serif;
    font-size: 1.18rem;
    font-weight: 800;
    color: #0D1E38;
    letter-spacing: -0.02em;
}
.am-dm-sec-sub {
    font-size: 0.8rem;
    color: #64748B;
}
.am-dm-funnel-list {
    display: flex;
    flex-direction: column;
    gap: 0.78rem;
    margin-top: 0.25rem;
}
.am-dm-funnel-item {
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 0.72rem 0.88rem;
}
.am-dm-funnel-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    margin-bottom: 0.42rem;
}
.am-dm-funnel-name {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.84rem;
    font-weight: 700;
    color: #0D1E38;
}
.am-dm-num-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 1.45rem;
    height: 1.45rem;
    border-radius: 6px;
    font-size: 0.7rem;
    font-weight: 800;
    color: #FFFFFF;
    flex-shrink: 0;
}
.am-dm-funnel-right {
    display: flex;
    align-items: center;
    gap: 0.45rem;
}
.am-dm-funnel-val {
    font-family: "Plus Jakarta Sans", Inter, sans-serif;
    font-size: 0.88rem;
    font-weight: 800;
    color: #0D1E38;
}
.am-dm-drop-pill {
    font-size: 0.71rem;
    font-weight: 700;
    padding: 0.14rem 0.5rem;
    border-radius: 999px;
    background: #FEF2F2;
    color: #B91C1C;
    border: 1px solid #FECACA;
}
.am-dm-base-pill {
    font-size: 0.71rem;
    font-weight: 700;
    padding: 0.14rem 0.5rem;
    border-radius: 999px;
    background: #E6F7F5;
    color: #008276;
    border: 1px solid #A7F3D0;
}
.am-dm-track {
    width: 100%;
    height: 7px;
    background: #E2E8F0;
    border-radius: 999px;
    overflow: hidden;
}
.am-dm-fill {
    height: 100%;
    border-radius: 999px;
}
.am-dm-funnel-foot {
    margin-top: 0.9rem;
    background: #E6F7F5;
    border: 1px solid #99F6E4;
    border-radius: 10px;
    padding: 0.65rem 0.9rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    font-size: 0.8rem;
    color: #0D1E38;
}
.am-dm-subhead {
    font-size: 0.75rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #64748B;
    margin: 0.1rem 0 0.55rem;
}
.am-dm-feat-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.6rem;
    margin-bottom: 0.95rem;
}
.am-dm-feat-item {
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 0.65rem 0.78rem;
}
.am-dm-feat-title {
    font-size: 0.8rem;
    font-weight: 700;
    color: #0D1E38;
    margin-bottom: 0.2rem;
}
.am-dm-feat-desc {
    font-size: 0.74rem;
    color: #475569;
    line-height: 1.42;
}
.am-dm-col-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.5rem 0.75rem;
}
.am-dm-col-item {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 0.45rem 0.65rem;
}
.am-dm-col-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.35rem;
    font-size: 0.75rem;
    margin-bottom: 0.28rem;
}
.am-dm-col-name {
    font-weight: 600;
    color: #0D1E38;
}
.am-dm-col-stat {
    font-weight: 700;
    font-size: 0.72rem;
}
.am-dm-note {
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-left: 3px solid #019F90;
    border-radius: 8px;
    padding: 0.58rem 0.82rem;
    font-size: 0.77rem;
    color: #475569;
    line-height: 1.48;
    margin-top: 0.65rem;
}
.am-dm-ex-list {
    display: flex;
    flex-direction: column;
    gap: 0.42rem;
    margin-top: 0.25rem;
}
.am-dm-ex-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 9px;
    padding: 0.5rem 0.78rem;
}
.am-dm-ex-name {
    font-size: 0.8rem;
    font-weight: 700;
    color: #0D1E38;
}
.am-dm-ex-meta {
    font-size: 0.72rem;
    color: #64748B;
}
.am-dm-ex-price {
    font-family: "Plus Jakarta Sans", Inter, sans-serif;
    font-size: 0.83rem;
    font-weight: 800;
    color: #019F90;
    text-align: right;
    white-space: nowrap;
}
.am-dm-seg-list {
    display: flex;
    flex-direction: column;
    gap: 0.62rem;
}
.am-dm-seg-card {
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 0.68rem 0.85rem;
}
.am-dm-seg-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    margin-bottom: 0.48rem;
}
.am-dm-seg-title {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    font-size: 0.84rem;
    font-weight: 700;
    color: #0D1E38;
}
.am-dm-seg-dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    flex-shrink: 0;
}
.am-dm-seg-pill {
    font-size: 0.72rem;
    font-weight: 700;
    padding: 0.16rem 0.56rem;
    border-radius: 999px;
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    color: #0D1E38;
    white-space: nowrap;
}
.am-dm-seg-metrics {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.4rem;
    margin-bottom: 0.48rem;
}
.am-dm-seg-m-lbl {
    font-size: 0.68rem;
    color: #64748B;
    line-height: 1.2;
}
.am-dm-seg-m-val {
    font-family: "Plus Jakarta Sans", Inter, sans-serif;
    font-size: 0.8rem;
    font-weight: 700;
    color: #0D1E38;
    margin-top: 0.08rem;
}
@media (max-width: 768px) {
    .am-dm-feat-grid,
    .am-dm-col-grid {
        grid-template-columns: 1fr;
    }
    .am-dm-seg-metrics {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}
</style>
"""
st.markdown(DM_CSS, unsafe_allow_html=True)


def _section_heading(step_label: str, title: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="am-dm-sec-head">'
        f'<div class="am-dm-sec-left">'
        f'<span class="am-dm-step-pill">{html.escape(step_label)}</span>'
        f'<div class="am-dm-sec-title">{html.escape(title)}</div>'
        f'</div>'
        f'<div class="am-dm-sec-sub">{html.escape(subtitle)}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


page_header(
    icon="settings",
    title="Data & Model",
    subtitle=(
        "Transparansi penuh pipa pembersihan data (preprocessing), pengelompokan segmen pasar (K-Means), "
        "dan evaluasi akurasi model Machine Learning dalam satu alur terpadu."
    ),
)

archive, audit = load_historical_data_with_audit()

if archive.empty:
    st.warning("Data arsip tidak dapat dimuat.", icon=":material/warning:")
    st.stop()

# ===========================================================================
# BAGIAN 1: PREPROCESSING & KUALITAS DATA
# ===========================================================================
_section_heading(
    "01 · Preprocessing",
    "Pipa Pembersihan & Kualitas Data",
    "Audit penyaringan listing mentah hingga kesiapan fitur pemodelan",
)

funnel_df = build_preprocessing_funnel(audit)
raw_n = int(audit.get("raw_rows", 10563))
clean_n = int(audit.get("clean_rows", len(archive)))
removed_n = max(0, raw_n - clean_n)
eff_pct = (clean_n / raw_n * 100) if raw_n else 0.0

core_cols = ["price", "mileage_km", "transmission", "fuel_type"]
core_present = [c for c in core_cols if c in archive.columns]
if core_present:
    core_missing_rates = [(archive[c].isna() | archive[c].eq("")).mean() * 100 for c in core_present]
    core_complete_pct = max(0.0, 100.0 - float(np.mean(core_missing_rates)))
else:
    core_complete_pct = 100.0

prep_kpis = st.columns(4, gap="medium")
with prep_kpis[0]:
    kpi_card(
        label="Data Mentah OLX",
        value=f"{raw_n:,}".replace(",", "."),
        icon="database",
        subtext="Total listing hasil pengumpulan awal",
    )
with prep_kpis[1]:
    kpi_card(
        label="Listing Tersaring",
        value=f"-{removed_n:,}".replace(",", "."),
        icon="sliders",
        subtext="Duplikat, luar DKI & outlier harga",
    )
with prep_kpis[2]:
    kpi_card(
        label="Data Bersih Siap Model",
        value=f"{clean_n:,}".replace(",", "."),
        icon="check-circle",
        subtext=f"Retensi {eff_pct:.1f}% dari total data awal",
    )
with prep_kpis[3]:
    kpi_card(
        label="Kelengkapan Fitur Inti",
        value=f"{core_complete_pct:.1f}%",
        icon="layers",
        subtext="Harga, KM, Transmisi & BBM bersih",
    )

st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)

col_funnel, col_feat = st.columns(2, gap="medium")

with col_funnel:
    with section_card("Alur Retensi & Penyaringan Data", key="dm_prep_left"):
        stage_rows = funnel_df.copy()
        if len(stage_rows) > 4:
            stage_rows = stage_rows.iloc[:4].copy()

        stage_colors = ["#0D1E38", "#007A6E", "#019F90", "#00B8A9"]
        funnel_items_html = []
        max_stage = max(float(raw_n), 1.0)
        for idx, row in enumerate(stage_rows.itertuples(index=False)):
            stage_name = html.escape(str(row[0]))
            remain = int(row[1])
            dropped = int(row[2]) if len(row) > 2 else 0
            bar_pct = max(4.0, min(100.0, remain / max_stage * 100.0))
            color = stage_colors[idx % len(stage_colors)]
            if idx == 0 or dropped <= 0:
                pill_html = '<span class="am-dm-base-pill">Basis Awal</span>'
            else:
                pill_html = f'<span class="am-dm-drop-pill">-{dropped:,} dibuang</span>'.replace(",", ".")
            remain_txt = f"{remain:,} unit".replace(",", ".")
            funnel_items_html.append(
                f'<div class="am-dm-funnel-item">'
                f'<div class="am-dm-funnel-top">'
                f'<div class="am-dm-funnel-name"><span class="am-dm-num-badge" style="background:{color};">0{idx + 1}</span><span>{stage_name}</span></div>'
                f'<div class="am-dm-funnel-right">{pill_html}<span class="am-dm-funnel-val">{remain_txt}</span></div>'
                f'</div>'
                f'<div class="am-dm-track"><div class="am-dm-fill" style="width:{bar_pct:.1f}%;background:{color};"></div></div>'
                f'</div>'
            )

        clean_fmt = f"{clean_n:,}".replace(",", ".")
        raw_fmt = f"{raw_n:,}".replace(",", ".")
        funnel_html = (
            '<div class="am-dm-funnel-list">'
            + "".join(funnel_items_html)
            + '</div>'
            + f'<div class="am-dm-funnel-foot">'
            f'<span><b>Dataset Final Siap Model</b> (K-Means &amp; Random Forest)</span>'
            f'<span><b>{clean_fmt}</b> / {raw_fmt} ({eff_pct:.1f}%)</span>'
            f'</div>'
        )
        st.markdown(funnel_html, unsafe_allow_html=True)

with col_feat:
    with section_card("Rekayasa Fitur & Kelengkapan Kolom", key="dm_prep_right"):
        inferred_cc = f"{int(audit.get('engine_cc_from_variant_rows', 217)):,}".replace(",", ".")
        feat_cards_html = (
            '<div class="am-dm-subhead">Standardisasi &amp; Ekstraksi Fitur</div>'
            '<div class="am-dm-feat-grid">'
            '<div class="am-dm-feat-item">'
            '<div class="am-dm-feat-title">1. Odometer (mileage_km)</div>'
            '<div class="am-dm-feat-desc">Rentang teks OLX dikonversi ke titik tengah numerik (mis. 20-25 rb ke 22.500 km).</div>'
            '</div>'
            '<div class="am-dm-feat-item">'
            '<div class="am-dm-feat-title">2. Kapasitas Mesin (engine_cc)</div>'
            f'<div class="am-dm-feat-desc">Mengisi {inferred_cc} nilai kosong otomatis dari informasi liter di judul iklan.</div>'
            '</div>'
            '<div class="am-dm-feat-item">'
            '<div class="am-dm-feat-title">3. Normalisasi Kategori</div>'
            '<div class="am-dm-feat-desc">Penamaan 5 kota DKI Jakarta, transmisi (Automatic/Manual), dan 4 jenis BBM diseragamkan.</div>'
            '</div>'
            '<div class="am-dm-feat-item">'
            '<div class="am-dm-feat-title">4. Kesiapan Fitur Inti</div>'
            '<div class="am-dm-feat-desc">Kolom Harga, Kilometer, Transmisi, dan BBM memiliki 0,0% nilai kosong sebelum modeling.</div>'
            '</div>'
            '</div>'
        )

        key_cols = {
            "price": "Harga",
            "mileage_km": "Kilometer",
            "transmission": "Transmisi",
            "fuel_type": "Bahan Bakar",
            "year": "Tahun Kendaraan",
            "variant": "Varian Iklan",
            "engine_cc": "Kapasitas Mesin",
            "body_type": "Tipe Bodi",
        }
        col_items_html = []
        for col, lbl in key_cols.items():
            if col in archive:
                miss_p = float((archive[col].isna() | archive[col].eq("")).mean() * 100)
            else:
                miss_p = 0.0
            comp_p = max(0.0, 100.0 - miss_p)
            bar_color = "#019F90" if miss_p < 0.05 else "#0D1E38"
            stat_txt = "100% terisi" if miss_p < 0.05 else f"{comp_p:.1f}% (kosong {miss_p:.1f}%)"
            stat_color = "#008276" if miss_p < 0.05 else "#475569"
            col_items_html.append(
                f'<div class="am-dm-col-item">'
                f'<div class="am-dm-col-top"><span class="am-dm-col-name">{html.escape(lbl)}</span>'
                f'<span class="am-dm-col-stat" style="color:{stat_color};">{stat_txt}</span></div>'
                f'<div class="am-dm-track" style="height:5px;"><div class="am-dm-fill" style="width:{comp_p:.1f}%;background:{bar_color};"></div></div>'
                f'</div>'
            )

        cols_html = (
            feat_cards_html
            + '<div class="am-dm-subhead">Tingkat Kelengkapan 8 Kolom Utama</div>'
            + '<div class="am-dm-col-grid">'
            + "".join(col_items_html)
            + '</div>'
        )
        st.markdown(cols_html, unsafe_allow_html=True)

st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)

# ===========================================================================
# BAGIAN 2: SEGMENTASI PASAR (K-MEANS CLUSTERING)
# ===========================================================================
_section_heading(
    "02 · Segmentasi",
    "Segmentasi Pasar Mobil Bekas (K-Means Clustering)",
    "Pemetaan 4 klaster harga-usia-odometer menggunakan PCA 2D dan profil persona pasar",
)


@st.cache_data(show_spinner=False)
def _get_clustering_artifacts(df: pd.DataFrame):
    segmented_data, summary_data = cluster_market_segments(df)

    valid_rows = segmented_data[segmented_data["market_segment"].ne("")].copy()
    feat = pd.DataFrame(index=valid_rows.index)
    feat["log_price"] = np.log1p(pd.to_numeric(valid_rows["price"], errors="coerce"))
    feat["year"] = pd.to_numeric(valid_rows["year"], errors="coerce")
    feat["log_km"] = np.log1p(pd.to_numeric(valid_rows["mileage_km"], errors="coerce").clip(lower=0))
    feat["log_cc"] = np.log1p(pd.to_numeric(valid_rows["engine_cc"], errors="coerce").clip(lower=0))

    imputed = SimpleImputer(strategy="median").fit_transform(feat)
    scaled = StandardScaler().fit_transform(imputed)

    pca_model = PCA(n_components=2, random_state=42)
    pca_coords = pca_model.fit_transform(scaled)

    valid_rows["pca_1"] = pca_coords[:, 0]
    valid_rows["pca_2"] = pca_coords[:, 1]

    return segmented_data, summary_data, valid_rows, pca_model.explained_variance_ratio_


segmented, summary, pca_df, exp_var = _get_clustering_artifacts(archive)

SEG_ORDER = ["Segmen 1", "Segmen 2", "Segmen 3", "Segmen 4"]
SEG_SPEC = {
    "Segmen 1": {
        "color": "#0D1E38",
        "title": "Ekonomis & Komuter Entry",
        "range": "< Rp 150 Jt",
    },
    "Segmen 2": {
        "color": "#019F90",
        "title": "Sweet Spot Keluarga & Komuter",
        "range": "Rp 200-500 Jt",
    },
    "Segmen 3": {
        "color": "#155E75",
        "title": "Eksekutif & SUV Premium",
        "range": "Rp 1-2,5 M",
    },
    "Segmen 4": {
        "color": "#F59E0B",
        "title": "Flagship, Supercar & Koleksi",
        "range": "> Rp 3 M",
    },
}
SEG_COLOR_MAP = {k: v["color"] for k, v in SEG_SPEC.items()}

col_pca, col_prof = st.columns(2, gap="medium")

with col_pca:
    with section_card("Visualisasi Segmentasi Pasar dengan PCA 2D", key="dm_seg_left"):
        plot_pca = pca_df.sample(min(1000, len(pca_df)), random_state=42) if len(pca_df) > 1000 else pca_df

        fig_pca = px.scatter(
            plot_pca,
            x="pca_1",
            y="pca_2",
            color="market_segment",
            category_orders={"market_segment": SEG_ORDER},
            color_discrete_map=SEG_COLOR_MAP,
            render_mode="svg",
            labels={
                "pca_1": f"Principal Component 1 ({exp_var[0]*100:.1f}% varians)",
                "pca_2": f"Principal Component 2 ({exp_var[1]*100:.1f}% varians)",
                "market_segment": "Segmen",
            },
            hover_data={"make": True, "model": True, "year": True, "pca_1": False, "pca_2": False},
        )
        apply_chart_theme(fig_pca)
        fig_pca.update_traces(marker=dict(size=5.5, opacity=0.72))
        fig_pca.update_layout(
            height=340,
            margin=dict(l=8, r=8, t=34, b=8),
            legend=dict(
                orientation="h",
                y=1.1,
                x=0.5,
                xanchor="center",
                title_text="",
                font=dict(size=10.5),
            ),
            xaxis=dict(title=f"PCA-1 ({exp_var[0]*100:.1f}%)", showgrid=True, gridcolor="#F1F5F9"),
            yaxis=dict(title=f"PCA-2 ({exp_var[1]*100:.1f}%)", showgrid=True, gridcolor="#F1F5F9"),
        )
        st.plotly_chart(fig_pca, width="stretch", config={"displayModeBar": False}, key="chart_pca_scatter")

        st.markdown(
            f'<div class="am-dm-note" style="margin-top:0.2rem;margin-bottom:0.65rem;">'
            f'Proyeksi PCA 2D mereduksi 4 dimensi fitur (Harga, Tahun, Odometer, CC) dengan total varians terjelaskan '
            f'<b>{(exp_var[0] + exp_var[1]) * 100:.1f}%</b> dari algoritma K-Means (Unsupervised Learning).'
            f'</div>',
            unsafe_allow_html=True,
        )

        seg_choice = st.selectbox(
            "Lihat 3 Contoh Mobil Nyata per Segmen:",
            SEG_ORDER,
            index=1,
            key="prep_seg_example_sel",
        )
        seg_ex_df = segmented[segmented["market_segment"].eq(seg_choice)].dropna(subset=["price"]).head(3)
        if not seg_ex_df.empty:
            ex_rows = []
            for _, ex in seg_ex_df.iterrows():
                yr_s = int(ex["year"]) if pd.notna(ex.get("year")) else "-"
                car_lbl = html.escape(f"{ex.get('make', '')} {ex.get('model', '')} ({yr_s})")
                sub_parts = [p for p in [str(ex.get("transmission", "") or ""), str(ex.get("fuel_type", "") or "")] if p]
                sub_lbl = html.escape(" · ".join(sub_parts) if sub_parts else "Data OLX DKI")
                price_lbl = html.escape(format_rupiah_compact(ex["price"]))
                km_lbl = html.escape(format_km(ex.get("mileage_km", 0)))
                ex_rows.append(
                    f'<div class="am-dm-ex-row">'
                    f'<div><div class="am-dm-ex-name">{car_lbl}</div><div class="am-dm-ex-meta">{sub_lbl}</div></div>'
                    f'<div style="text-align:right;"><div class="am-dm-ex-price">{price_lbl}</div><div class="am-dm-ex-meta">{km_lbl}</div></div>'
                    f'</div>'
                )
            st.markdown('<div class="am-dm-ex-list">' + "".join(ex_rows) + "</div>", unsafe_allow_html=True)

with col_prof:
    with section_card("Profil & Persona 4 Segmen Pasar", key="dm_seg_right"):
        ordered_summary = summary.copy()
        ordered_summary["_ord"] = ordered_summary["market_segment"].map({s: i for i, s in enumerate(SEG_ORDER)})
        ordered_summary = ordered_summary.sort_values("_ord").drop(columns=["_ord"])
        total_clustered = float(ordered_summary["listings"].sum()) if not ordered_summary.empty else 1.0

        seg_cards_html = []
        for _, s_row in ordered_summary.iterrows():
            s_name = str(s_row["market_segment"])
            spec = SEG_SPEC.get(s_name, {"color": "#019F90", "title": s_name, "range": "-"})
            s_color = spec["color"]
            s_unit = int(s_row["listings"])
            s_pct = (s_unit / total_clustered * 100.0) if total_clustered else 0.0
            s_price = html.escape(format_rupiah_compact(s_row["median_price"]))
            s_yr = str(int(s_row["median_year"])) if pd.notna(s_row["median_year"]) else "-"
            s_km = html.escape(format_km(s_row["median_mileage_km"]))
            unit_fmt = f"{s_unit:,}".replace(",", ".")

            seg_cards_html.append(
                f'<div class="am-dm-seg-card">'
                f'<div class="am-dm-seg-top">'
                f'<div class="am-dm-seg-title"><span class="am-dm-seg-dot" style="background:{s_color};"></span>'
                f'<span>{html.escape(s_name)} - {html.escape(spec["title"])}</span></div>'
                f'<span class="am-dm-seg-pill">{unit_fmt} unit · {s_pct:.1f}%</span>'
                f'</div>'
                f'<div class="am-dm-seg-metrics">'
                f'<div><div class="am-dm-seg-m-lbl">Median Harga</div><div class="am-dm-seg-m-val">{s_price}</div></div>'
                f'<div><div class="am-dm-seg-m-lbl">Rentang Umum</div><div class="am-dm-seg-m-val">{html.escape(spec["range"])}</div></div>'
                f'<div><div class="am-dm-seg-m-lbl">Tahun Median</div><div class="am-dm-seg-m-val">{s_yr}</div></div>'
                f'<div><div class="am-dm-seg-m-lbl">Odometer Median</div><div class="am-dm-seg-m-val">{s_km}</div></div>'
                f'</div>'
                f'<div class="am-dm-track" style="height:4px;"><div class="am-dm-fill" style="width:{max(3.0, s_pct):.1f}%;background:{s_color};"></div></div>'
                f'</div>'
            )

        prof_html = (
            '<div class="am-dm-seg-list">'
            + "".join(seg_cards_html)
            + '</div>'
            + '<div class="am-dm-note">'
            'Angka Tahun dan Odometer pada setiap kartu merupakan nilai <b>median</b> tiap klaster '
            '(Segmen 4 banyak berisi unit baru atau koleksi 0 km). Warna titik sinkron dengan legenda grafik PCA 2D.'
            '</div>'
        )
        st.markdown(prof_html, unsafe_allow_html=True)

st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)

# ===========================================================================
# BAGIAN 3: EVALUASI MODEL PREDIKSI HARGA (MACHINE LEARNING)
# ===========================================================================
_section_heading(
    "03 · Prediksi Harga",
    "Evaluasi Model Prediksi Harga (Machine Learning)",
    "Perbandingan 6 kandidat regresi dan performa Random Forest pada data uji 20%",
)

metadata = load_model_metadata()
models_dict = metadata.get("models", {}) if metadata else {}
best_model_name = metadata.get("best_model", "Random Forest Regressor") if metadata else "Random Forest Regressor"

if models_dict:
    model_metrics = models_dict.get(best_model_name, {})
    mae_val = model_metrics.get("MAE", 0)
    rmse_val = model_metrics.get("RMSE", 0)
    r2_val = model_metrics.get("R2", 0)

    hdr_c1, hdr_c2 = st.columns([2.2, 1], vertical_alignment="center")
    with hdr_c1:
        st.caption(
            f"Menampilkan metrik performa model utama **{best_model_name}** pada data uji holdout independen (20% data = 1.261 unit)."
        )
    with hdr_c2:
        st.markdown(
            f'<div style="text-align:right;"><span style="display:inline-flex;align-items:center;gap:0.4rem;background:#019F90;color:#FFFFFF;border-radius:999px;padding:0.35rem 0.95rem;font-size:0.8rem;font-weight:700;">Model Terbaik: {best_model_name}</span></div>',
            unsafe_allow_html=True,
        )

    kpi_cols = st.columns(3, gap="medium")
    with kpi_cols[0]:
        kpi_card(
            label="MAE (Mean Absolute Error)",
            value=format_rupiah_compact(mae_val),
            icon="gauge",
            subtext=f"Rata-rata deviasi absolut: {format_rupiah(mae_val)}",
            help_text=f"Rata-rata besar kesalahan absolut prediksi: {format_rupiah(mae_val)}.",
        )
    with kpi_cols[1]:
        kpi_card(
            label="RMSE (Root Mean Squared Error)",
            value=format_rupiah_compact(rmse_val),
            icon="bar-chart-2",
            subtext="Ketahanan terhadap outlier mobil mewah",
            help_text=f"Akar rata-rata kuadrat kesalahan: {format_rupiah(rmse_val)}.",
        )
    with kpi_cols[2]:
        kpi_card(
            label="R\u00b2 Score (Koefisien Determinasi)",
            value=f"{r2_val:.4f}" if pd.notna(r2_val) else "-",
            icon="target",
            subtext=f"Menjelaskan {r2_val*100:.1f}% variasi harga pasar",
            help_text=f"Menjelaskan {r2_val*100:.1f}% variasi harga pasar pada data uji.",
        )

    st.markdown("<div style='height: 16px;'></div>", unsafe_allow_html=True)

    holdout_list = metadata.get("holdout_predictions", [])
    holdout_df = pd.DataFrame(holdout_list) if isinstance(holdout_list, list) and holdout_list else pd.DataFrame()

    eval_scope = st.radio(
        "Skala Tampilan Grafik Evaluasi:",
        ["Semua Data Uji (Termasuk Supercar)", "Pasar Umum (<= Rp 1 Miliar)"],
        horizontal=True,
        key="eval_holdout_scope",
    )
    plot_holdout = (
        holdout_df[holdout_df["actual"].le(1_000_000_000)].copy()
        if ("<= Rp 1 Miliar" in eval_scope and not holdout_df.empty and "actual" in holdout_df)
        else holdout_df
    )

    col_scatter, col_residual = st.columns(2, gap="medium")

    with col_scatter:
        with section_card("Actual vs Predicted (Data Uji 20%)"):
            if not plot_holdout.empty and "actual" in plot_holdout and "predicted" in plot_holdout:
                act_m = plot_holdout["actual"] / 1_000_000_000
                pred_m = plot_holdout["predicted"] / 1_000_000_000
                max_val = max(float(act_m.quantile(0.99)), float(pred_m.quantile(0.99))) * 1.05

                fig_avp = go.Figure()
                fig_avp.add_trace(
                    go.Scatter(
                        x=act_m,
                        y=pred_m,
                        mode="markers",
                        marker=dict(color="#019F90", size=5, opacity=0.55),
                        name="Data Uji",
                        hovertemplate="Aktual: Rp %{x:.2f} M<br>Prediksi: Rp %{y:.2f} M<extra></extra>",
                    )
                )
                fig_avp.add_trace(
                    go.Scatter(
                        x=[0, max_val],
                        y=[0, max_val],
                        mode="lines",
                        line=dict(color="#0D1E38", dash="dash", width=2),
                        name="Ideal (y = x)",
                    )
                )
                apply_chart_theme(fig_avp)
                fig_avp.update_layout(
                    height=280,
                    margin=dict(l=10, r=10, t=10, b=10),
                    showlegend=True,
                    legend=dict(orientation="h", y=1.1, x=1, xanchor="right", font=dict(size=10)),
                    xaxis=dict(title="Harga Aktual (Miliar Rp)", range=[0, max_val], showgrid=True, gridcolor="#F1F5F9"),
                    yaxis=dict(title="Harga Prediksi (Miliar Rp)", range=[0, max_val], showgrid=True, gridcolor="#F1F5F9"),
                )
                st.plotly_chart(fig_avp, width="stretch", config={"displayModeBar": False}, key="chart_eval_avp")
            else:
                st.caption("Data pengujian tidak tersedia.")

    with col_residual:
        with section_card("Residual Plot (Sebaran Galat Prediksi)"):
            if not plot_holdout.empty and "actual" in plot_holdout and "predicted" in plot_holdout:
                residuals = plot_holdout["actual"] - plot_holdout["predicted"]
                res_jt = residuals / 1_000_000
                pred_jt = plot_holdout["predicted"] / 1_000_000

                fig_res = go.Figure()
                fig_res.add_trace(
                    go.Scatter(
                        x=pred_jt,
                        y=res_jt,
                        mode="markers",
                        marker=dict(color="#00B8A9", size=5, opacity=0.5),
                        name="Residual",
                        hovertemplate="Prediksi: Rp %{x:.0f} Jt<br>Galat: Rp %{y:.0f} Jt<extra></extra>",
                    )
                )
                fig_res.add_hline(y=0, line_color="#B91C1C", line_width=1.5, line_dash="solid")
                apply_chart_theme(fig_res)
                fig_res.update_layout(
                    height=280,
                    margin=dict(l=10, r=10, t=10, b=10),
                    xaxis=dict(title="Harga Prediksi (Juta Rp)", showgrid=True, gridcolor="#F1F5F9"),
                    yaxis=dict(title="Residual (Aktual - Prediksi)", showgrid=True, gridcolor="#F1F5F9"),
                )
                st.plotly_chart(fig_res, width="stretch", config={"displayModeBar": False}, key="chart_eval_res")
            else:
                st.caption("Data residual tidak tersedia.")

    st.markdown("<div style='height: 16px;'></div>", unsafe_allow_html=True)

    col_imp, col_tbl = st.columns([1.05, 1.35], gap="medium")

    with col_imp:
        with section_card("Feature Importance (Faktor Penentu Harga)"):
            imp_df = get_feature_importance().head(8)
            if not imp_df.empty:
                plot_imp = imp_df.iloc[::-1]
                max_imp = float(plot_imp["importance"].max()) if not plot_imp.empty else 0.5

                fig_imp = go.Figure(
                    go.Bar(
                        x=plot_imp["importance"],
                        y=plot_imp["feature"],
                        orientation="h",
                        marker=dict(color="#019F90", cornerradius=4),
                        text=[f"{v:.3f}" for v in plot_imp["importance"]],
                        textposition="outside",
                        cliponaxis=False,
                        hovertemplate="Fitur: <b>%{y}</b><br>Importance: <b>%{x:.4f}</b><extra></extra>",
                    )
                )
                apply_chart_theme(fig_imp)
                fig_imp.update_layout(
                    height=280,
                    margin=dict(l=10, r=50, t=10, b=10),
                    xaxis=dict(title=None, showgrid=True, gridcolor="#F1F5F9", range=[0, max_imp * 1.3]),
                    yaxis=dict(title=None, showgrid=False, tickfont=dict(size=10), automargin=True),
                )
                st.plotly_chart(fig_imp, width="stretch", config={"displayModeBar": False}, key="chart_eval_imp")
            else:
                st.caption("Feature importance tidak tersedia.")

    with col_tbl:
        with section_card("Perbandingan 6 Kandidat Model Regresi"):
            rows_comp = []
            for name, m in models_dict.items():
                rows_comp.append(
                    {
                        "Model": name,
                        "MAE": format_rupiah(m.get("MAE", 0)),
                        "RMSE": format_rupiah(m.get("RMSE", 0)),
                        "R²": f"{m.get('R2', 0):.4f}",
                        "Transformasi Target": m.get("target_transform", "asli"),
                    }
                )

            comp_df = pd.DataFrame(rows_comp)
            st.dataframe(comp_df, hide_index=True, width="stretch")
            st.caption(
                f"**{best_model_name}** unggul dibanding Linear Regression karena menangkap interaksi non-linear CC, usia, dan merek. "
                "Imputasi & One-Hot Encoding berjalan di dalam scikit-learn `Pipeline` setelah split 80/20 (bebas data leakage); "
                "selisih RMSE vs MAE dipicu outlier supercar bernilai miliaran."
            )

    with st.expander("Opsi Pemeliharaan: Latih & Evaluasi Ulang Model", expanded=False):
        training_data = load_training_archive()
        eligible, eligibility_message, model_data = training_eligibility(training_data)
        st.write(f"Basis data latih: **{len(model_data):,} listing unik tervalidasi**. {eligibility_message}")
        retrain_help = None if RETRAIN_ENABLED else "Dinonaktifkan lewat AUTOMATCH_DISABLE_RETRAIN=1 (mode deployment publik)."
        if st.button("Jalankan Evaluasi Ulang Model", disabled=not eligible or not RETRAIN_ENABLED, type="primary", help=retrain_help):
            with st.spinner("Melatih dan membandingkan 6 kandidat model regresi..."):
                res = evaluate_regression_models(training_data)
                if res.get("status") == "ready":
                    st.success(f"Pelatihan ulang berhasil! Model terbaik: {res.get('best_model')}")
                    st.rerun()
                else:
                    st.error(res.get("message", "Pelatihan ulang gagal."))
else:
    st.warning("Metadata model regresi belum tersedia.", icon=":material/warning:")
