"""Cek Mobil dan Harga - pencarian mobil bekas sesuai budget sekaligus evaluasi kewajaran harga AI.

Fitur:
- Filter terintegrasi dari Peta Wilayah & Top Merek (prefill otomatis)
- Pencarian mobil sesuai rentang budget, wilayah DKI, merek, tipe bodi, dan kata kunci
- Kartu Detail Iklan Lengkap: Foto mobil dari OLX (dengan fallback aman), Spesifikasi Utama & Detail,
  serta Tombol Tautan Langsung ke Iklan OLX
- Estimasi Machine Learning (Random Forest Regressor), Median Pasar Sejenis (P25-P75),
  dan Barometer Deviasi Posisi Harga
"""

from __future__ import annotations

import html
import math
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import pandas as pd
import streamlit as st

from src.data_loader import load_combined_archive
from src.market_segments import cluster_market_segments
from src.modeling import (
    load_model_metadata,
    model_is_validated,
    predict_asking_price,
)
from src.styles import apply_theme
from src.ui import format_km, format_rupiah, format_rupiah_compact
from src.ui_components import (
    get_lucide_icon,
    page_header,
    section_card,
)

apply_theme()

page_header(
    icon="search",
    title="Cek Mobil dan Harga",
    subtitle="Cari mobil bekas sesuai budget dan wilayah Anda, lihat foto serta spesifikasi iklan lengkap dengan tautan langsung ke OLX, sekaligus uji kewajaran harganya.",
)

archive = load_combined_archive()

if archive.empty:
    st.warning("Data arsip tidak dapat dimuat.", icon=":material/warning:")
    st.stop()

# Konversi tipe kolom
for col in ("price", "year", "mileage_km", "engine_cc"):
    if col in archive:
        archive[col] = pd.to_numeric(archive[col], errors="coerce")

archive["location_display"] = archive["location_normalized"].fillna("").astype(str).str.title()
dki_5 = ["Jakarta Selatan", "Jakarta Utara", "Jakarta Pusat", "Jakarta Barat", "Jakarta Timur"]
archive = archive[archive["location_display"].isin(dki_5)].copy()


@st.cache_data(show_spinner=False)
def _attach_market_segments(df: pd.DataFrame) -> pd.DataFrame:
    segmented_df, _ = cluster_market_segments(df)
    return segmented_df


archive = _attach_market_segments(archive)

SEGMENT_LABELS = {
    "Semua Segmen": "Semua Segmen",
    "Segmen 1": "Segmen 1 - Ekonomis & Komuter (< Rp 150 Jt)",
    "Segmen 2": "Segmen 2 - Keluarga & Komuter (Rp 200-500 Jt)",
    "Segmen 3": "Segmen 3 - Eksekutif & SUV Premium (Rp 1-2,5 M)",
    "Segmen 4": "Segmen 4 - Flagship, Supercar & Koleksi (> Rp 3 M)",
}
SEGMENT_LABEL_TO_KEY = {v: k for k, v in SEGMENT_LABELS.items()}
SEGMENT_PRICE_HINTS = {
    "Segmen 1": "umumnya di bawah Rp 150 Juta",
    "Segmen 2": "umumnya di kisaran Rp 150 - 600 Juta",
    "Segmen 3": "umumnya di kisaran Rp 700 Juta - 2,5 Miliar",
    "Segmen 4": "umumnya di atas Rp 2,5 - 3 Miliar",
}

metadata = load_model_metadata()
has_valid_model = model_is_validated(metadata)


# ---------------------------------------------------------------------------
# Fungsi Pencocokan Listing Sejenis (Comparables Finder)
# ---------------------------------------------------------------------------
def find_comparables(data: pd.DataFrame, features: dict) -> pd.DataFrame:
    if data.empty:
        return data.copy()
    rows = data.copy()

    make_match = str(features.get("make", "")).strip().casefold()
    model_match = str(features.get("model", "")).strip().casefold()

    peers = rows[
        rows["make"].fillna("").astype(str).str.casefold().eq(make_match)
        & rows["model"].fillna("").astype(str).str.casefold().eq(model_match)
    ].copy()

    target_year = features.get("year", 2020)
    if target_year:
        peers = peers[peers["year"].between(target_year - 2, target_year + 2)]

    target_km = features.get("mileage_km", 0)
    if target_km and target_km > 0 and "mileage_km" in peers:
        km_win = max(20_000, target_km * 0.4)
        peers = peers[
            peers["mileage_km"].between(max(0, target_km - km_win), target_km + km_win)
            | peers["mileage_km"].isna()
        ]

    target_cc = features.get("engine_cc", 0)
    if target_cc and target_cc > 0 and "engine_cc" in peers:
        peers = peers[
            peers["engine_cc"].between(target_cc * 0.7, target_cc * 1.3)
            | peers["engine_cc"].isna()
        ]

    for cat_col in ("transmission", "fuel_type"):
        cat_val = features.get(cat_col, "Semua")
        if cat_val and cat_val != "Semua" and cat_col in peers:
            peers = peers[peers[cat_col].fillna("").astype(str).eq(cat_val)]

    return peers.dropna(subset=["price"]).reset_index(drop=True)


def _row_to_feature_dict(row: pd.Series) -> dict:
    yr_val = int(row.get("year", 2020)) if pd.notna(row.get("year")) else 2020
    mk_str = str(row.get("make", "Toyota")).strip()
    md_str = str(row.get("model", "Avanza")).strip()
    var_str = str(row.get("variant", "")).strip() if pd.notna(row.get("variant")) else ""
    title_parts = [p for p in (mk_str, md_str, var_str) if p]
    full_title = " ".join(title_parts) + f" ({yr_val})"
    return {
        "listing_id": str(row.get("listing_id", "-")),
        "make": mk_str,
        "model": md_str,
        "variant": var_str if var_str else "-",
        "year": yr_val,
        "mileage_km": float(row.get("mileage_km", 40000)) if pd.notna(row.get("mileage_km")) else 40000.0,
        "mileage_range": str(row.get("mileage_range", "")).strip() or "-",
        "engine_cc": float(row.get("engine_cc", 1500)) if pd.notna(row.get("engine_cc")) else 1500.0,
        "transmission": str(row.get("transmission", "Automatic")) if pd.notna(row.get("transmission")) else "Automatic",
        "fuel_type": str(row.get("fuel_type", "Bensin")) if pd.notna(row.get("fuel_type")) else "Bensin",
        "body_type": str(row.get("body_type", "MPV")) if pd.notna(row.get("body_type")) and str(row.get("body_type")).strip() else "MPV",
        "color": str(row.get("color", "-")) if pd.notna(row.get("color")) and str(row.get("color")).strip() else "-",
        "location": str(row.get("location_display", "-")) if pd.notna(row.get("location_display")) else "-",
        "market_segment": str(row.get("market_segment", "-")) if pd.notna(row.get("market_segment")) and str(row.get("market_segment")).strip() else "-",
        "seller_type": str(row.get("seller_type", "Diler / Individu")) if pd.notna(row.get("seller_type")) and str(row.get("seller_type")).strip() else "Penjual Terverifikasi",
        "posted_at": str(row.get("posted_at", "-"))[:10] if pd.notna(row.get("posted_at")) else "-",
        "image_url": str(row.get("image_url", "")).strip() if pd.notna(row.get("image_url")) else "",
        "url": str(row.get("url", "")).strip() if pd.notna(row.get("url")) else "",
        "asking_price": float(row.get("price", 180000000)),
        "listing_title": full_title,
        "is_archive_listing": True,
    }


def _svg_price_barometer(asking_price: float, median_price: float) -> str:
    """Render a large, crisp semicircle SVG barometer with centered status & deviation."""
    if not median_price or median_price <= 0:
        pct_diff = 0.0
    else:
        pct_diff = ((asking_price - median_price) / median_price) * 100.0
    clamped = max(-30.0, min(30.0, pct_diff))
    gauge_val = ((clamped + 30.0) / 60.0) * 100.0

    if abs(pct_diff) <= 8.0:
        bar_color = "#019F90"
        status_text = "Harga Wajar"
    elif pct_diff < -8.0:
        bar_color = "#10B981"
        status_text = "Di Bawah Pasar"
    else:
        bar_color = "#F59E0B"
        status_text = "Di Atas Pasar"

    sign_prefix = "+" if pct_diff > 0 else ""
    cx, cy, r = 160.0, 156.0, 136.0

    def _pt(val: float, rad: float = r) -> tuple[float, float]:
        theta = math.pi * (1.0 - max(0.0, min(100.0, val)) / 100.0)
        return cx + rad * math.cos(theta), cy - rad * math.sin(theta)

    def _arc(v1: float, v2: float) -> str:
        x1, y1 = _pt(v1)
        x2, y2 = _pt(v2)
        return f"M {x1:.2f} {y1:.2f} A {r:.1f} {r:.1f} 0 0 1 {x2:.2f} {y2:.2f}"

    nx1, ny1 = _pt(gauge_val, r - 16.0)
    nx2, ny2 = _pt(gauge_val, r + 16.0)
    active_arc = (
        f'<path d="{_arc(0.0, gauge_val)}" fill="none" stroke="{bar_color}" stroke-width="12" stroke-linecap="round"/>'
        if gauge_val > 1.5
        else ""
    )

    svg = (
        '<svg viewBox="0 0 320 188" width="100%" xmlns="http://www.w3.org/2000/svg" style="max-width:410px;display:block;margin:0 auto;">'
        f'<path d="{_arc(0.0, 35.0)}" fill="none" stroke="#DCFCE7" stroke-width="26"/>'
        f'<path d="{_arc(35.0, 65.0)}" fill="none" stroke="#CCFBF1" stroke-width="26"/>'
        f'<path d="{_arc(65.0, 100.0)}" fill="none" stroke="#FEF3C7" stroke-width="26"/>'
        f'{active_arc}'
        f'<line x1="{nx1:.2f}" y1="{ny1:.2f}" x2="{nx2:.2f}" y2="{ny2:.2f}" stroke="#0D1E38" stroke-width="4.2" stroke-linecap="round"/>'
        f'<text x="160" y="92" text-anchor="middle" font-family="Plus Jakarta Sans,Inter,sans-serif" font-size="15.5" font-weight="700" fill="#0D1E38">{html.escape(status_text)}</text>'
        f'<text x="160" y="128" text-anchor="middle" font-family="Plus Jakarta Sans,Inter,sans-serif" font-size="33" font-weight="800" fill="{bar_color}">{sign_prefix}{pct_diff:.1f}%</text>'
        '<text x="160" y="150" text-anchor="middle" font-family="Inter,sans-serif" font-size="12" font-weight="500" fill="#64748B">vs median pasar</text>'
        '<text x="12" y="179" text-anchor="start" font-family="Inter,sans-serif" font-size="10.5" font-weight="600" fill="#64748B">Murah (-30%)</text>'
        '<text x="160" y="179" text-anchor="middle" font-family="Inter,sans-serif" font-size="10.5" font-weight="600" fill="#64748B">Median (0%)</text>'
        '<text x="308" y="179" text-anchor="end" font-family="Inter,sans-serif" font-size="10.5" font-weight="600" fill="#64748B">Mahal (+30%)</text>'
        '</svg>'
    )
    return (
        '<div style="background:#FFFFFF;border:1px solid #E2E8F0;border-radius:10px;'
        'padding:0.6rem 0.75rem;height:100%;display:flex;align-items:center;justify-content:center;box-sizing:border-box;">'
        f'{svg}</div>'
    )


# Tangkap prefill dari halaman Eksplorasi Data atau Kesimpulan
if "prefill_cek_region" in st.session_state:
    st.session_state["cek_region_sel"] = st.session_state.pop("prefill_cek_region")
    st.session_state["cek_input_mode"] = "Cari Mobil Sesuai Budget"

if "prefill_cek_make" in st.session_state:
    st.session_state["cek_make_sel"] = st.session_state.pop("prefill_cek_make")
    st.session_state["cek_budget_slider"] = (30, 5000)
    st.session_state["cek_input_mode"] = "Cari Mobil Sesuai Budget"

if "prefill_cek_budget" in st.session_state:
    st.session_state["cek_budget_slider"] = st.session_state.pop("prefill_cek_budget")
    st.session_state["cek_input_mode"] = "Cari Mobil Sesuai Budget"

# Inisialisasi default dari baris nyata pertama di archive
if "check_selected_features" not in st.session_state:
    first_valid = archive.dropna(subset=["price", "image_url", "url"])
    if not first_valid.empty:
        st.session_state["check_selected_features"] = _row_to_feature_dict(first_valid.iloc[0])
    else:
        st.session_state["check_selected_features"] = _row_to_feature_dict(archive.iloc[0])


# ===========================================================================
# TOOLBAR FILTER HORIZONTAL DI ATAS (Alur: Budget -> Wilayah -> Merek -> Segmen)
# ===========================================================================
with st.container(border=True, key="cek_top_toolbar"):
    tb_top_l, tb_top_r = st.columns([1.25, 1], vertical_alignment="center")
    with tb_top_l:
        input_mode = st.segmented_control(
            "Metode Input",
            options=["Cari Mobil Sesuai Budget", "Input Spesifikasi Manual"],
            default=st.session_state.get("cek_input_mode", "Cari Mobil Sesuai Budget"),
            label_visibility="collapsed",
            key="cek_input_mode",
        )
        if not input_mode:
            input_mode = "Cari Mobil Sesuai Budget"

    pool = archive.dropna(subset=["price"]).copy()
    if input_mode == "Cari Mobil Sesuai Budget":
        f1, f2, f3, f4, f5 = st.columns([1.25, 0.9, 0.9, 1.0, 1.05], gap="medium", vertical_alignment="bottom")
        with f1:
            budget_sel = st.slider(
                "1. Rentang Budget (Juta Rp)",
                min_value=30,
                max_value=5000,
                value=st.session_state.get("cek_budget_slider", (30, 5000)),
                step=10,
                key="cek_budget_slider",
                help="Geser batas kanan ke 5000 untuk mencakup seluruh unit di atas Rp 5 Miliar.",
            )
            b_min = budget_sel[0] * 1_000_000
            b_max = 100_000_000_000 if budget_sel[1] >= 5000 else budget_sel[1] * 1_000_000
        with f2:
            reg_list = ["Semua Wilayah"] + dki_5
            cur_reg = st.session_state.get("cek_region_sel", "Semua Wilayah")
            reg_idx = reg_list.index(cur_reg) if cur_reg in reg_list else 0
            saved_reg_choice = st.selectbox("2. Wilayah DKI", reg_list, index=reg_idx, key="cek_region_sel")
        with f3:
            saved_make_list = ["Semua Merek"] + sorted(archive["make"].dropna().unique().tolist())
            cur_mk = st.session_state.get("cek_make_sel", "Semua Merek")
            mk_idx = saved_make_list.index(cur_mk) if cur_mk in saved_make_list else 0
            saved_make_choice = st.selectbox("3. Merek", saved_make_list, index=mk_idx, key="cek_make_sel")
        with f4:
            seg_options_disp = list(SEGMENT_LABELS.values())
            chosen_seg_disp = st.selectbox(
                "4. Segmen Pasar (Opsional)",
                seg_options_disp,
                index=0,
                key="cek_segment_sel",
            )
            chosen_seg_key = SEGMENT_LABEL_TO_KEY.get(chosen_seg_disp, "Semua Segmen")
        with f5:
            search_kw = st.text_input(
                "5. Cari Model / Varian",
                value="",
                placeholder="cth: BMW, X5, Brio",
                key="cek_search_kw",
            ).strip()

        pool = pool[pool["price"].between(b_min, b_max)]
        if saved_reg_choice != "Semua Wilayah":
            pool = pool[pool["location_display"].eq(saved_reg_choice)]
        if saved_make_choice != "Semua Merek":
            pool = pool[pool["make"].eq(saved_make_choice)]
        if chosen_seg_key != "Semua Segmen" and "market_segment" in pool.columns:
            pool = pool[pool["market_segment"].eq(chosen_seg_key)]
        if search_kw:
            kw_cf = search_kw.casefold()
            search_blob = (
                pool["make"].fillna("").astype(str)
                + " "
                + pool["model"].fillna("").astype(str)
                + " "
                + pool["variant"].fillna("").astype(str)
            ).str.casefold()
            pool = pool[search_blob.str.contains(kw_cf, regex=False, na=False)]

        with tb_top_r:
            upper_lbl = "5.000+ Jt (Semua)" if budget_sel[1] >= 5000 else f"{budget_sel[1]} Jt"
            badge_summary = (
                f'<div style="display:flex;align-items:center;justify-content:center;gap:0.45rem;min-height:2.4rem;'
                f'background:#E6F7F5;border:1px solid #019F90;border-radius:999px;padding:0.2rem 0.9rem;">'
                f'<span style="font-size:0.82rem;font-weight:800;color:#019F90;">{len(pool):,} mobil cocok</span>'.replace(",", ".")
                + f'<span style="font-size:0.76rem;font-weight:600;color:#0D1E38;">· Rp {budget_sel[0]} Jt - {upper_lbl}</span>'
                f'</div>'
            )
            st.markdown(badge_summary, unsafe_allow_html=True)
    else:
        chosen_seg_key = "Semua Segmen"
        budget_sel = st.session_state.get("cek_budget_slider", (80, 450))
        with tb_top_r:
            st.markdown(
                '<div style="display:flex;align-items:center;justify-content:center;min-height:2.4rem;'
                'background:#F8FAFC;border:1px solid #CBD5E1;border-radius:999px;padding:0.2rem 0.9rem;'
                'font-size:0.8rem;font-weight:600;color:#334155;">'
                'Mode Simulasi Spesifikasi Kustom'
                '</div>',
                unsafe_allow_html=True,
            )

st.markdown("<div style='height: 6px;'></div>", unsafe_allow_html=True)

# ===========================================================================
# LAYOUT 2-KOLOM SEIMBANG (Kiri: Pilih Mobil & Pembanding | Kanan: Analisis Harga)
# ===========================================================================
col_input, col_result = st.columns([0.95, 1.55], gap="medium")

if input_mode == "Cari Mobil Sesuai Budget":
    with col_input:
        with section_card("Daftar Mobil & Pembanding Pasar"):
            if not pool.empty:
                sort_opt = st.selectbox(
                    "Urutkan Daftar:",
                    ["Urutan Default", "Harga Termurah", "KM Terendah", "Tahun Terbaru", "Paling Good Deal"],
                    index=0,
                    key="cek_sort_by",
                )
                if sort_opt == "Harga Termurah":
                    pool = pool.sort_values("price", ascending=True)
                elif sort_opt == "KM Terendah":
                    pool = pool.sort_values("mileage_km", ascending=True, na_position="last")
                elif sort_opt == "Tahun Terbaru":
                    pool = pool.sort_values("year", ascending=False, na_position="last")
                elif sort_opt == "Paling Good Deal":
                    med_map = archive.groupby(["make", "model"])["price"].median()
                    pool["_ref_med"] = [
                        med_map.get((mk, md), pr)
                        for mk, md, pr in zip(pool["make"], pool["model"], pool["price"])
                    ]
                    pool["_deal_pct"] = (pool["price"] - pool["_ref_med"]) / pool["_ref_med"].replace(0, 1)
                    pool = pool.sort_values("_deal_pct", ascending=True)

                pool_disp = pool.copy().reset_index(drop=True)
                pool_disp["option_label"] = (
                    pool_disp["make"].astype(str)
                    + " "
                    + pool_disp["model"].astype(str)
                    + " ("
                    + pool_disp["year"].fillna(0).astype(int).astype(str)
                    + ") - "
                    + pool_disp["price"].map(format_rupiah_compact)
                    + " · "
                    + pool_disp["location_display"].astype(str)
                )

                selected_option = st.selectbox(
                    f"Pilih mobil dari {len(pool_disp):,} unit cocok (ketik nama model):".replace(",", "."),
                    pool_disp["option_label"].tolist(),
                    index=0,
                    key="cek_saved_choice",
                )

                chosen_row = pool_disp[pool_disp["option_label"].eq(selected_option)].iloc[0]
                chosen_feat = _row_to_feature_dict(chosen_row)
                if st.session_state["check_selected_features"].get("listing_id") != chosen_feat["listing_id"]:
                    st.session_state["check_selected_features"] = chosen_feat
            else:
                if chosen_seg_key in SEGMENT_PRICE_HINTS:
                    st.info(
                        f"Tidak ada mobil **{chosen_seg_key}** pada budget Rp {budget_sel[0]} - {budget_sel[1]} Jt. "
                        f"Harga {chosen_seg_key} {SEGMENT_PRICE_HINTS[chosen_seg_key]} - silakan geser slider budget di atas."
                    )
                else:
                    st.info("Tidak ada listing yang cocok dengan filter di atas. Perluas rentang budget atau pilih 'Semua Wilayah'.")

            # Placeholder di dalam section_card yang sama untuk Pembanding Pasar Sejenis
            comp_slot = st.container()
else:
    with col_input:
        with section_card("Input Spesifikasi Kendaraan"):
            with st.form("manual_check_form"):
                m_c1, m_c2 = st.columns(2)
                with m_c1:
                    all_m_makes = sorted(archive["make"].dropna().unique().tolist())
                    def_make = st.session_state["check_selected_features"].get("make", "Toyota")
                    make_idx = all_m_makes.index(def_make) if def_make in all_m_makes else 0
                    m_make = st.selectbox("Merek", all_m_makes, index=make_idx)

                    sub_models = sorted(archive[archive["make"].eq(m_make)]["model"].dropna().unique().tolist())
                    def_model = st.session_state["check_selected_features"].get("model", "Avanza")
                    model_idx = sub_models.index(def_model) if def_model in sub_models else 0
                    m_model = st.selectbox("Model", sub_models if sub_models else ["Lainnya"], index=model_idx)

                    m_year = st.number_input(
                        "Tahun",
                        min_value=1990,
                        max_value=2026,
                        value=int(st.session_state["check_selected_features"].get("year", 2020)),
                    )
                    m_km = st.number_input(
                        "Kilometer",
                        min_value=0,
                        max_value=500000,
                        value=int(st.session_state["check_selected_features"].get("mileage_km", 45000)),
                        step=5000,
                    )

                with m_c2:
                    m_cc = st.number_input(
                        "Mesin (CC)",
                        min_value=600,
                        max_value=7000,
                        value=int(st.session_state["check_selected_features"].get("engine_cc", 1300)),
                        step=100,
                    )
                    trans_opts = ["Automatic", "Manual"]
                    def_trans = st.session_state["check_selected_features"].get("transmission", "Manual")
                    t_idx = trans_opts.index(def_trans) if def_trans in trans_opts else 0
                    m_trans = st.selectbox("Transmisi", trans_opts, index=t_idx)

                    fuel_opts = ["Bensin", "Diesel", "Hybrid", "Listrik"]
                    def_fuel = st.session_state["check_selected_features"].get("fuel_type", "Bensin")
                    f_idx = fuel_opts.index(def_fuel) if def_fuel in fuel_opts else 0
                    m_fuel = st.selectbox("Bahan Bakar", fuel_opts, index=f_idx)

                    body_opts = ["MPV", "SUV", "Sedan", "Hatchback", "Van", "Wagon"]
                    def_body = st.session_state["check_selected_features"].get("body_type", "MPV")
                    b_idx = body_opts.index(def_body) if def_body in body_opts else 0
                    m_body = st.selectbox("Tipe Bodi", body_opts, index=b_idx)

                m_price = st.number_input(
                    "Harga Iklan Penawaran (Rp)",
                    min_value=30000000,
                    max_value=30000000000,
                    value=int(st.session_state["check_selected_features"].get("asking_price", 180000000)),
                    step=5000000,
                )

                submit_manual = st.form_submit_button("Analisis Harga Penawaran", type="primary", use_container_width=True)
                if submit_manual:
                    st.session_state["check_selected_features"] = {
                        "listing_id": "Simulasi Manual",
                        "make": m_make,
                        "model": m_model,
                        "variant": "-",
                        "year": m_year,
                        "mileage_km": m_km,
                        "mileage_range": format_km(m_km),
                        "engine_cc": m_cc,
                        "transmission": m_trans,
                        "fuel_type": m_fuel,
                        "body_type": m_body,
                        "color": "-",
                        "location": "DKI Jakarta",
                        "seller_type": "Simulasi Pengguna",
                        "posted_at": "-",
                        "image_url": "",
                        "url": "",
                        "asking_price": m_price,
                        "listing_title": f"{m_make} {m_model} {m_trans} ({m_year})",
                        "is_archive_listing": False,
                    }
                    st.rerun()


# ---------------------------------------------------------------------------
# KOLOM KANAN: Foto Iklan, Spesifikasi Detail, Link OLX & Barometer Harga AI
# ---------------------------------------------------------------------------
cur_feat = st.session_state["check_selected_features"]
asking_price = float(cur_feat["asking_price"])

ml_estimate = None
if has_valid_model:
    try:
        ml_estimate = predict_asking_price(cur_feat)
    except Exception:
        ml_estimate = None

comparables = find_comparables(archive, cur_feat)
n_comps = len(comparables)

if not comparables.empty:
    comp_median = float(comparables["price"].median())
    comp_p25 = float(comparables["price"].quantile(0.25))
    comp_p75 = float(comparables["price"].quantile(0.75))
else:
    comp_median = None
    comp_p25 = None
    comp_p75 = None

ref_price = comp_median if comp_median is not None else ml_estimate

if ref_price:
    delta_rp = asking_price - ref_price
    delta_pct = (delta_rp / ref_price) * 100
else:
    delta_rp = 0.0
    delta_pct = 0.0

if comp_p25 is not None and comp_p75 is not None:
    if asking_price < comp_p25 and (ml_estimate is None or asking_price < ml_estimate * 0.92):
        status_label = "Di Bawah Kisaran Pasar"
        badge_style = "badge-underpriced"
    elif asking_price > comp_p75 and (ml_estimate is None or asking_price > ml_estimate * 1.08):
        status_label = "Di Atas Kisaran Pasar"
        badge_style = "badge-overpriced"
    else:
        status_label = "Harga Wajar"
        badge_style = "badge-fair"
elif ml_estimate:
    if delta_pct < -8.0:
        status_label = "Di Bawah Kisaran Pasar"
        badge_style = "badge-underpriced"
    elif delta_pct > 8.0:
        status_label = "Di Atas Kisaran Pasar"
        badge_style = "badge-overpriced"
    else:
        status_label = "Harga Wajar"
        badge_style = "badge-fair"
else:
    status_label = "Data Tidak Mencukupi"
    badge_style = "badge-fair"

with col_result:
    with st.container(border=True, key="cek_result_card"):
        # 1. Header Sejajar: Judul Section + Badge Status di Atas, Nama Mobil + Harga di Kanan
        safe_car_title = html.escape(str(cur_feat.get("listing_title", "Spesifikasi Kendaraan")))
        header_html = (
            '<style>'
            'div[class*="st-key-cek_result_card"]{padding:1.15rem 1.25rem 1.25rem !important;}'
            '</style>'
            '<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.75rem;">'
            '<div>'
            '<div style="font-family:\'Plus Jakarta Sans\',Inter,sans-serif;font-size:1.05rem;font-weight:700;color:#0D1E38;line-height:1.25;">Detail Iklan Mobil &amp; Analisis Kewajaran Harga</div>'
            '<div style="font-size:0.71rem;font-weight:600;color:#64748B;letter-spacing:0.03em;text-transform:uppercase;margin-top:0.25rem;">KENDARAAN YANG DIANALISIS</div>'
            '</div>'
            f'<div style="flex-shrink:0;"><span class="{badge_style}" style="font-size:0.86rem;padding:0.34rem 0.92rem;white-space:nowrap;">● {status_label}</span></div>'
            '</div>'
            '<div style="display:flex;justify-content:space-between;align-items:baseline;gap:1rem;margin-top:0.35rem;">'
            f'<div style="font-family:\'Plus Jakarta Sans\',Inter,sans-serif;font-size:1.24rem;font-weight:800;color:#0D1E38;line-height:1.25;">{safe_car_title}</div>'
            f'<div style="font-family:\'Plus Jakarta Sans\',Inter,sans-serif;font-size:1.48rem;font-weight:800;color:#019F90;line-height:1.15;white-space:nowrap;flex-shrink:0;">{format_rupiah(asking_price)}</div>'
            '</div>'
        )
        st.markdown(header_html, unsafe_allow_html=True)

        st.markdown("<hr style='margin:0.55rem 0; border-color:#F1F5F9;'>", unsafe_allow_html=True)

        # 2. Foto Iklan Mobil + Spesifikasi Utama & Detail + Tombol Link OLX (rasio [1, 1.15] selaras dengan grid bawah)
        img_col, spec_col = st.columns([1, 1.15], gap="medium")

        with img_col:
            img_url = str(cur_feat.get("image_url", "")).strip()
            olx_url = str(cur_feat.get("url", "")).strip()
            safe_title = html.escape(str(cur_feat.get("listing_title", "Mobil Bekas")))

            if img_url and img_url.startswith("http"):
                st.markdown(
                    f"""
                    <div style="position:relative; width:100%; height:216px; border-radius:10px; overflow:hidden; border:1px solid #E2E8F0; background:#F1F5F9; display:flex; align-items:center; justify-content:center;">
                        <img src="{html.escape(img_url)}" alt="{safe_title}"
                             style="width:100%; height:100%; object-fit:cover; display:block;"
                             onerror="this.style.display='none'; this.parentElement.querySelector('.am-img-fallback').style.display='flex';" />
                        <div class="am-img-fallback" style="display:none; flex-direction:column; align-items:center; justify-content:center; padding:1rem; text-align:center; color:#64748B; font-size:0.78rem;">
                            {get_lucide_icon('car', size=36, color='#019F90')}
                            <span style="margin-top:0.4rem; font-weight:600; color:#0D1E38;">{safe_title}</span>
                            <span style="font-size:0.7rem; color:#64748B;">Foto iklan OLX sudah kedaluwarsa</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f"""
                    <div style="width:100%; height:216px; border-radius:10px; border:1px dashed #CBD5E1; background:#F8FAFC; display:flex; flex-direction:column; align-items:center; justify-content:center; padding:1rem; text-align:center;">
                        {get_lucide_icon('car', size=36, color='#019F90')}
                        <div style="margin-top:0.45rem; font-size:0.84rem; font-weight:700; color:#0D1E38;">{safe_title}</div>
                        <div style="font-size:0.74rem; color:#64748B;">Simulasi Spesifikasi Kustom</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            if olx_url and olx_url.startswith("http"):
                ext_svg = get_lucide_icon("arrow-up-right", size=16, color="#FFFFFF")
                st.markdown(
                    f"""
                    <a href="{html.escape(olx_url)}" target="_blank" rel="noopener noreferrer"
                       style="display:flex; align-items:center; justify-content:center; gap:0.45rem; width:100%; margin-top:0.65rem; padding:0.6rem 1rem; background:#019F90; color:#FFFFFF; font-family:'Plus Jakarta Sans',Inter,sans-serif; font-size:0.84rem; font-weight:700; border-radius:10px; text-decoration:none; border:1px solid #008276;">
                        <span>Buka Iklan Asli di OLX</span>
                        {ext_svg}
                    </a>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.caption("Tautan OLX tersedia saat Anda memilih mobil dari daftar arsip iklan.")

        with spec_col:
            cc_val = int(cur_feat.get("engine_cc", 0)) if cur_feat.get("engine_cc") else 0
            # OLX-sourced text fields are seller-controlled; escape them all before
            # they enter HTML rendered with unsafe_allow_html=True (stored-XSS surface).
            spec_make = html.escape(str(cur_feat.get("make", "-") or "-"))
            spec_model = html.escape(str(cur_feat.get("model", "-") or "-"))
            spec_variant = html.escape(str(cur_feat.get("variant", "-") or "-"))
            spec_year = html.escape(str(cur_feat.get("year", "-") or "-"))
            spec_transmission = html.escape(str(cur_feat.get("transmission", "-") or "-"))
            spec_fuel = html.escape(str(cur_feat.get("fuel_type", "-") or "-"))
            spec_body = html.escape(str(cur_feat.get("body_type", "-") or "-"))
            spec_color = html.escape(str(cur_feat.get("color", "-") or "-"))
            spec_segment = html.escape(str(cur_feat.get("market_segment", "-") or "-"))
            spec_location = html.escape(str(cur_feat.get("location", "-") or "-"))
            spec_seller = html.escape(str(cur_feat.get("seller_type", "-") or "-"))
            st.markdown(
                f"""
                <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:10px; padding:0.75rem 0.95rem; min-height:270px; display:flex; flex-direction:column; justify-content:space-between; box-sizing:border-box;">
                    <div style="font-size:0.73rem; font-weight:700; color:#019F90; text-transform:uppercase; letter-spacing:0.03em; margin-bottom:0.35rem;">
                        Spesifikasi Utama &amp; Detail Iklan
                    </div>
                    <div class="listing-spec"><span>Merek &amp; Model</span><b>{spec_make} {spec_model}</b></div>
                    <div class="listing-spec"><span>Varian</span><b>{spec_variant}</b></div>
                    <div class="listing-spec"><span>Tahun &amp; Transmisi</span><b>{spec_year} · {spec_transmission}</b></div>
                    <div class="listing-spec"><span>Jarak Tempuh (KM)</span><b>{format_km(cur_feat.get('mileage_km', 0))}</b></div>
                    <div class="listing-spec"><span>Kapasitas Mesin &amp; BBM</span><b>{cc_val:,} cc · {spec_fuel}</b></div>
                    <div class="listing-spec"><span>Tipe Bodi &amp; Warna</span><b>{spec_body} · {spec_color}</b></div>
                    <div class="listing-spec"><span>Segmen Pasar (K-Means)</span><b>{spec_segment}</b></div>
                    <div class="listing-spec" style="border-bottom:none;"><span>Lokasi &amp; Penjual</span><b>{spec_location} ({spec_seller})</b></div>
                </div>
                """.replace(",", "."),
                unsafe_allow_html=True,
            )

        st.markdown("<hr style='margin:0.55rem 0; border-color:#F1F5F9;'>", unsafe_allow_html=True)

        # 3. Grid Simetris (rasio 1fr : 1.15fr selaras lurus dengan Foto : Spesifikasi di atas)
        if status_label == "Harga Wajar":
            explanation_text = (
                f"Harga <b>{format_rupiah(asking_price)}</b> berada di rentang wajar pasar "
                f"({delta_pct:+.1f}%, sejalan dengan {n_comps} unit sejenis)."
            )
        elif status_label == "Di Bawah Kisaran Pasar":
            explanation_text = (
                f"Penawaran <b>{abs(delta_pct):.1f}% di bawah</b> acuan pasar (<i>good deal</i>); "
                f"tetap cek kelengkapan dokumen & kondisi fisik unit."
            )
        else:
            explanation_text = (
                f"Penawaran <b>+{abs(delta_pct):.1f}% di atas</b> median pasar; "
                f"target negosiasi ideal di kisaran <b>{format_rupiah_compact(ref_price or asking_price)}</b>."
            )

        cards_sub1 = []
        if ml_estimate:
            est_diff_rp = asking_price - ml_estimate
            est_diff_pct = (est_diff_rp / ml_estimate) * 100
            diff_sign = "+" if est_diff_rp > 0 else ""
            cards_sub1.append(
                '<div style="flex:1;display:flex;flex-direction:column;justify-content:center;background:#FFFFFF;border:1px solid #E2E8F0;border-radius:10px;padding:0.65rem 0.9rem;">'
                '<div style="font-size:0.71rem;color:#64748B;font-weight:600;text-transform:uppercase;letter-spacing:0.02em;">Estimasi Model Machine Learning</div>'
                f'<div style="font-size:1.18rem;font-weight:800;color:#019F90;margin:0.1rem 0;">{format_rupiah(ml_estimate)}</div>'
                f'<div style="font-size:0.75rem;color:#475569;">Selisih vs AI: <b>{diff_sign}{format_rupiah(est_diff_rp)} ({diff_sign}{est_diff_pct:.1f}%)</b></div>'
                '</div>'
            )

        if comp_median is not None:
            cards_sub1.append(
                '<div style="flex:1;display:flex;flex-direction:column;justify-content:center;background:#FFFFFF;border:1px solid #E2E8F0;border-radius:10px;padding:0.65rem 0.9rem;">'
                f'<div style="font-size:0.71rem;color:#64748B;font-weight:600;text-transform:uppercase;letter-spacing:0.02em;">Median Listing Serupa ({n_comps} unit)</div>'
                f'<div style="font-size:1.18rem;font-weight:800;color:#0D1E38;margin:0.1rem 0;">{format_rupiah(comp_median)}</div>'
                f'<div style="font-size:0.75rem;color:#475569;">Rentang P25-P75: <b>{format_rupiah_compact(comp_p25)} - {format_rupiah_compact(comp_p75)}</b></div>'
                '</div>'
            )

        ref_barometer_med = comp_median if comp_median else (ml_estimate or asking_price)
        gauge_box_html = _svg_price_barometer(asking_price, ref_barometer_med)

        bottom_grid_html = (
            '<div style="display:grid;grid-template-columns:1fr 1.15fr;gap:1rem;align-items:stretch;">'
            '<div style="display:flex;flex-direction:column;justify-content:space-between;gap:0.55rem;">'
            + "".join(cards_sub1)
            + '</div>'
            f'<div>{gauge_box_html}</div>'
            '</div>'
            '<div style="margin-top:0.6rem;background:#F8FAFC;border:1px solid #E2E8F0;border-left:3px solid #019F90;'
            'border-radius:10px;padding:0.65rem 0.9rem;">'
            '<div style="font-size:0.7rem;color:#019F90;font-weight:700;text-transform:uppercase;letter-spacing:0.02em;margin-bottom:0.15rem;">Rekomendasi &amp; Posisi Harga</div>'
            f'<div style="font-size:0.8rem;color:#0D1E38;line-height:1.45;">{explanation_text}</div>'
            '</div>'
        )
        st.markdown(bottom_grid_html, unsafe_allow_html=True)

# Isi slot Pembanding Pasar Sejenis di dalam kartu kiri yang sama (semua unit tanpa batas)
if input_mode == "Cari Mobil Sesuai Budget":
    with comp_slot:
        st.markdown("<hr style='margin:0.75rem 0; border-color:#E2E8F0;'>", unsafe_allow_html=True)
        st.markdown(
            f"<div style='font-family:\"Plus Jakarta Sans\",Inter,sans-serif;font-size:0.95rem;font-weight:700;color:#0D1E38;margin-bottom:0.4rem;'>"
            f"Pembanding Pasar Sejenis ({len(comparables):,} unit)</div>".replace(",", "."),
            unsafe_allow_html=True,
        )
        if not comparables.empty:
            disp_c = comparables.copy()
            disp_c["Harga"] = disp_c["price"].map(format_rupiah_compact)
            disp_c["KM"] = disp_c["mileage_km"].map(format_km)
            disp_c["Tahun"] = disp_c["year"].fillna(0).astype(int).astype(str)
            cols_to_show = [
                c for c in ["model", "Tahun", "KM", "location_display", "Harga"]
                if c in disp_c.columns
            ]
            st.dataframe(
                disp_c[cols_to_show].rename(columns={"model": "Model", "location_display": "Wilayah"}),
                hide_index=True,
                width="stretch",
                height=285,
            )
            comp_opts = [
                f"{r.get('make','')} {r.get('model','')} ({int(r['year']) if pd.notna(r.get('year')) else '-'}) - {format_rupiah_compact(r['price'])} · {r.get('location_display','')}"
                for _, r in comparables.iterrows()
            ]
            if comp_opts:
                pick_comp = st.selectbox(
                    f"Klik untuk bandingkan langsung ({len(comp_opts)} unit tersedia):",
                    comp_opts,
                    index=0,
                    key="cek_comp_pick",
                )
                if st.button("Analisis Unit Pembanding Ini", use_container_width=True, key="btn_pick_comp"):
                    chosen_comp_row = comparables.iloc[comp_opts.index(pick_comp)]
                    st.session_state["check_selected_features"] = _row_to_feature_dict(chosen_comp_row)
                    st.rerun()
        else:
            st.caption("Belum ada unit pembanding dengan tahun/KM berdekatan untuk model ini.")
