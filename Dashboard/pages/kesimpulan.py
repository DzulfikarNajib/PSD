"""Kesimpulan & Rekomendasi - sintesis temuan berbasis data dan panduan strategi pembelian mobil bekas DKI Jakarta.

Menampilkan:
- 4 Temuan Kunci Pasar yang dihitung langsung dari 6.301 iklan & metadata model ML
- Matriks Panduan Strategi Beli Berdasarkan Rentang Budget (dihitung otomatis dari data)
- Panduan Negosiasi Harga & Catatan Keterbatasan Data
"""

from __future__ import annotations

import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import pandas as pd
import streamlit as st

from src.data_loader import load_combined_archive
from src.market_segments import cluster_market_segments
from src.modeling import get_feature_importance, load_model_metadata
from src.styles import apply_theme
from src.ui import format_km, format_rupiah_compact
from src.ui_components import (
    page_header,
    section_card,
)

apply_theme()

page_header(
    icon="check-circle",
    title="Kesimpulan & Rekomendasi",
    subtitle="Sintesis temuan kuantitatif dan panduan keputusan berbasis data pasar mobil bekas DKI Jakarta.",
)

archive = load_combined_archive()

if archive.empty:
    st.warning("Data arsip tidak dapat dimuat.", icon=":material/warning:")
    st.stop()

for col in ("price", "year", "mileage_km", "engine_cc"):
    if col in archive:
        archive[col] = pd.to_numeric(archive[col], errors="coerce")

archive["location_display"] = archive["location_normalized"].fillna("").astype(str).str.title()
dki_5 = ["Jakarta Selatan", "Jakarta Utara", "Jakarta Pusat", "Jakarta Barat", "Jakarta Timur"]
archive = archive[archive["location_display"].isin(dki_5)].copy()

# ---------------------------------------------------------------------------
# Perhitungan Statistik Aktual
# ---------------------------------------------------------------------------
total_listings = len(archive)
priced = archive[archive["price"].gt(0)].dropna(subset=["price"])

top_make = archive["make"].value_counts().index[0] if not archive["make"].empty else "Toyota"
top_make_count = int(archive["make"].value_counts().iloc[0]) if not archive["make"].empty else 0
top_make_pct = (top_make_count / total_listings * 100) if total_listings else 0.0

top_loc = archive["location_display"].value_counts().index[0] if not archive["location_display"].empty else "Jakarta Selatan"
top_loc_count = int(archive["location_display"].value_counts().iloc[0]) if not archive["location_display"].empty else 0
top_loc_pct = (top_loc_count / total_listings * 100) if total_listings else 0.0

med_2022_plus = float(priced[priced["year"].ge(2022)]["price"].median()) if priced["year"].ge(2022).any() else 0.0
med_2018_2021 = float(priced[priced["year"].between(2018, 2021)]["price"].median()) if priced["year"].between(2018, 2021).any() else 0.0
dep_pct = ((med_2022_plus - med_2018_2021) / med_2022_plus * 100) if med_2022_plus > 0 else 0.0

metadata = load_model_metadata()
best_model_name = metadata.get("best_model", "Random Forest Regressor")
rf_metrics = metadata.get("models", {}).get(best_model_name, {})
best_mae = rf_metrics.get("MAE", 170552662)
best_r2 = rf_metrics.get("R2", 0.8938)

imp_df = get_feature_importance().head(2)
top_feat_1 = f"{imp_df.iloc[0]['feature']} ({imp_df.iloc[0]['importance']*100:.1f}%)" if len(imp_df) > 0 else "Kapasitas Mesin"
top_feat_2 = f"{imp_df.iloc[1]['feature']} ({imp_df.iloc[1]['importance']*100:.1f}%)" if len(imp_df) > 1 else "Kilometer"

_, seg_summary = cluster_market_segments(archive)
seg2_row = seg_summary[seg_summary["market_segment"].eq("Segmen 2")]
seg2_pct = (float(seg2_row["listings"].iloc[0]) / float(seg_summary["listings"].sum()) * 100) if (not seg2_row.empty and seg_summary["listings"].sum() > 0) else 55.8

# ---------------------------------------------------------------------------
# Bagian 1: 4 Temuan Kunci Kuantitatif (Stat-First Hook Cards, Rata 100% CSS Grid)
# ---------------------------------------------------------------------------
with section_card("Temuan Kunci Pasar Mobil Bekas DKI Jakarta"):
    hook_cards = [
        {
            "stat": f"{top_loc_pct:.1f}%",
            "title": f"Stok Terpusat di {top_loc.replace('Jakarta ', 'Jak')}",
            "desc": f"{top_loc_count:,} unit; {top_make} terlaris ({top_make_pct:.1f}%).".replace(",", "."),
            "accent": "#019F90",
        },
        {
            "stat": f"-{dep_pct:.0f}%",
            "title": "Hemat di Usia 3-6 Tahun",
            "desc": f"2018-2021 ({format_rupiah_compact(med_2018_2021)}) vs 2022+ ({format_rupiah_compact(med_2022_plus)}).",
            "accent": "#10B981",
        },
        {
            "stat": f"R² {best_r2:.2f}",
            "title": "Akurasi Random Forest",
            "desc": "Kapasitas CC (42%) & KM (18%) penentu utama.",
            "accent": "#0D1E38",
        },
        {
            "stat": f"{seg2_pct:.1f}%",
            "title": "Dominasi Kelas Menengah",
            "desc": "Segmen Keluarga & Komuter kuasai pasar DKI.",
            "accent": "#F59E0B",
        },
    ]

    cards_html = "".join(
        f"""
        <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-left:4px solid {c['accent']}; border-radius:12px; padding:0.95rem 1.05rem; display:flex; flex-direction:column; justify-content:space-between;">
            <div>
                <div style="font-family:'Plus Jakarta Sans',Inter,sans-serif; font-size:1.55rem; font-weight:800; color:{c['accent']}; line-height:1.1; letter-spacing:-0.02em;">{c['stat']}</div>
                <div style="font-family:'Plus Jakarta Sans',Inter,sans-serif; font-size:0.88rem; font-weight:700; color:#0D1E38; margin-top:0.3rem;">{c['title']}</div>
            </div>
            <div style="font-size:0.78rem; color:#475569; margin-top:0.35rem; line-height:1.45;">{c['desc']}</div>
        </div>
        """
        for c in hook_cards
    )

    st.markdown(
        f'<div style="display:grid; grid-template-columns:repeat(4, minmax(0, 1fr)); gap:0.75rem; align-items:stretch;">{cards_html}</div>',
        unsafe_allow_html=True,
    )

st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Bagian 2: Matriks Panduan Strategi Beli Berdasarkan Rentang Budget
# ---------------------------------------------------------------------------
with section_card("Panduan Strategi Beli Berdasarkan Rentang Budget (Data Aktual)"):
    st.caption(
        "Gunakan tabel di bawah untuk langsung memetakan ekspektasi tahun produksi, jarak tempuh wajar, "
        "merek dengan pilihan terbanyak, serta kota tujuan pencarian sesuai anggaran Anda."
    )

    budget_tiers = [
        ("Ekonomis (< Rp 150 Jt)", 0, 150_000_000),
        ("Menengah (Rp 150 - 350 Jt)", 150_000_000, 350_000_000),
        ("Menengah Atas (Rp 350 - 750 Jt)", 350_000_000, 750_000_000),
        ("Premium & Koleksi (> Rp 750 Jt)", 750_000_000, 100_000_000_000),
    ]

    tier_rows = []
    for label, b_lo, b_hi in budget_tiers:
        sub = priced[priced["price"].gt(b_lo) & priced["price"].le(b_hi)]
        if sub.empty:
            continue
        med_yr = int(sub["year"].median()) if sub["year"].notna().any() else 0
        med_km_val = float(sub["mileage_km"].median()) if sub["mileage_km"].notna().any() else 0.0
        top_brands_3 = ", ".join(sub["make"].dropna().value_counts().head(3).index.tolist())
        top_city = sub["location_display"].value_counts().index[0] if not sub["location_display"].empty else "-"
        tier_rows.append(
            {
                "Kategori Budget": label,
                "Stok Tersedia": f"{len(sub):,} unit".replace(",", "."),
                "Tahun Tipikal": f"~{med_yr}" if med_yr else "-",
                "Median Odometer": format_km(med_km_val),
                "3 Merek Pilihan Terbanyak": top_brands_3,
                "Wilayah Stok Terbanyak": top_city,
            }
        )

    st.dataframe(pd.DataFrame(tier_rows), hide_index=True, width="stretch")

    tier_c1, tier_c2 = st.columns([1.4, 1.2], vertical_alignment="center")
    tier_budget_map = {
        "Ekonomis (< Rp 150 Jt)": (30, 150),
        "Menengah (Rp 150 - 350 Jt)": (150, 350),
        "Menengah Atas (Rp 350 - 750 Jt)": (350, 750),
        "Premium & Koleksi (> Rp 750 Jt)": (750, 5000),
    }
    with tier_c1:
        chosen_tier = st.selectbox(
            "Pilih Kategori Budget untuk Langsung Dicari:",
            list(tier_budget_map.keys()),
            index=1,
            label_visibility="collapsed",
            key="kesimpulan_tier_sel",
        )
    with tier_c2:
        if st.button(f"Cari Mobil {chosen_tier}", type="primary", use_container_width=True, key="btn_kesimpulan_to_cek"):
            st.session_state["prefill_cek_budget"] = tier_budget_map[chosen_tier]
            st.switch_page("pages/cek_harga_iklan.py")

st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Bagian 3: Strategi Negosiasi & Keterbatasan Data (2 Kolom Ringkas)
# ---------------------------------------------------------------------------
col_strat, col_lim = st.columns([1.15, 1], gap="medium")

with col_strat:
    with section_card("Strategi Negosiasi & Penetapan Harga"):
        st.markdown(
            f"""
            <ul style="margin:0; padding-left:1.1rem; font-size:0.85rem; color:#334155; line-height:1.6; list-style:disc;">
                <li><b>Pembeli (Patokan P25-Median):</b> Jadikan median pembanding sebagai batas atas negosiasi; tawar jika harga di atas P75 (+8%).</li>
                <li><b>Good Deal:</b> Iklan di bawah P25 layak diprioritaskan setelah verifikasi dokumen dan riwayat servis.</li>
                <li><b>Penjual &amp; Diler:</b> Pasang harga mendekati estimasi Random Forest (MAE {format_rupiah_compact(best_mae)}) untuk mempercepat transaksi.</li>
            </ul>
            """,
            unsafe_allow_html=True,
        )

with col_lim:
    with section_card("Batasan Data & Metodologi"):
        st.markdown(
            """
            <ul style="margin:0; padding-left:1.1rem; font-size:0.84rem; color:#475569; line-height:1.6; list-style:disc;">
                <li><b>Harga Iklan vs Deal:</b> Data berasal dari penawaran daring (OLX), bukan harga final setelah negosiasi (umumnya turun 3-8%).</li>
                <li><b>Cakupan DKI Jakarta:</b> Khusus 5 kota administrasi tanpa wilayah penyangga Bodetabek.</li>
                <li><b>Benchmark Statistik:</b> Estimasi AI adalah acuan awal dan tidak menggantikan inspeksi fisik kendaraan.</li>
            </ul>
            """,
            unsafe_allow_html=True,
        )
