"""Analisis Pasar - pemetaan wilayah interaktif 5 kota DKI Jakarta dan dinamika harga kendaraan."""

from __future__ import annotations

import html
import json
import math
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.data_loader import load_combined_archive
from src.styles import apply_theme
from src.ui import format_km, format_rupiah_compact
from src.ui_components import (
    apply_chart_theme,
    get_lucide_icon,
)

apply_theme()

# ---------------------------------------------------------------------------
# Scoped CSS (Phoenix + Beranda visual harmony; zero leakage ke halaman lain)
# ---------------------------------------------------------------------------
eda_css = (
    "<style>"
    "div[class*='st-key-eda_hero_box']{background:linear-gradient(135deg,#E6F7F5 0%,#F4FCFA 55%,#FFFFFF 100%) !important;border:1px solid #BCE5DF !important;border-radius:14px !important;padding:0.95rem 1.15rem !important;margin-bottom:0.75rem !important;height:auto !important;flex:0 0 auto !important;}"
    "[data-testid='stLayoutWrapper']:has(div[class*='st-key-eda_hero_box']){height:auto !important;flex:0 0 auto !important;}"
    ".am-eda-title-row{display:flex;align-items:center;gap:0.65rem;}"
    ".am-eda-icon-box{width:34px;height:34px;border-radius:9px;background:#FFFFFF;border:1px solid #BCE5DF;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;}"
    ".am-eda-title{font-family:'Plus Jakarta Sans',Inter,sans-serif;font-size:1.4rem;font-weight:800;color:#0D1E38;letter-spacing:-0.02em;line-height:1.15;}"
    ".am-eda-sub{font-size:0.81rem;color:#475569;margin-top:0.15rem;}"
    ".am-eda-strip{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0.65rem;margin-top:0.6rem;}"
    ".am-eda-strip-item{display:flex;align-items:center;gap:0.55rem;background:#FFFFFF;border:1px solid #E2E8F0;border-radius:10px;padding:0.55rem 0.75rem;}"
    ".am-eda-strip-ico{width:30px;height:30px;border-radius:8px;background:#E6F7F5;display:flex;align-items:center;justify-content:center;flex-shrink:0;}"
    ".am-eda-strip-val{font-family:'Plus Jakarta Sans',Inter,sans-serif;font-size:0.94rem;font-weight:800;color:#0D1E38;line-height:1.15;white-space:nowrap;}"
    ".am-eda-strip-lbl{font-size:0.7rem;color:#64748B;line-height:1.2;}"
    ".am-eda-mini{background:#FFFFFF;border:1px solid #E2E8F0;border-radius:14px;padding:0.95rem 1.05rem;height:100%;display:flex;flex-direction:column;justify-content:space-between;gap:0.45rem;box-sizing:border-box;}"
    ".am-eda-grid2x2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));grid-auto-rows:1fr;gap:0.8rem;height:100%;}"
    "[data-testid='stColumn']:has(.am-eda-grid2x2) [data-testid='stElementContainer']:has(.am-eda-grid2x2),"
    "[data-testid='stColumn']:has(.am-eda-grid2x2) [data-testid='stMarkdownContainer']:has(.am-eda-grid2x2){height:100% !important;flex:1 1 auto !important;}"
    ".am-eda-mini-top{display:flex;justify-content:space-between;align-items:flex-start;gap:0.4rem;margin-bottom:0.25rem;}"
    ".am-eda-mini-title{font-family:'Plus Jakarta Sans',Inter,sans-serif;font-size:0.88rem;font-weight:700;color:#0D1E38;line-height:1.25;}"
    ".am-eda-mini-sub{font-size:0.72rem;color:#64748B;line-height:1.25;}"
    ".am-eda-mini-big{font-family:'Plus Jakarta Sans',Inter,sans-serif;font-size:1.4rem;font-weight:800;color:#0D1E38;letter-spacing:-0.02em;line-height:1.15;}"
    ".am-eda-mini-foot{border-top:1px solid #F1F5F9;padding-top:0.4rem;display:flex;flex-direction:column;gap:0.18rem;}"
    ".am-eda-pill{display:inline-block;padding:0.12rem 0.48rem;border-radius:999px;background:#E6F7F5;color:#008276;font-size:0.7rem;font-weight:700;white-space:nowrap;}"
    ".am-eda-prog-row{margin-bottom:0.42rem;}"
    ".am-eda-prog-row:last-child{margin-bottom:0;}"
    ".am-eda-prog-hdr{display:flex;justify-content:space-between;font-size:0.74rem;margin-bottom:0.15rem;}"
    ".am-eda-prog-track{width:100%;height:6px;background:#F1F5F9;border-radius:999px;overflow:hidden;}"
    ".am-eda-prog-fill{height:100%;border-radius:999px;}"
    ".am-eda-leg-row{display:flex;align-items:center;justify-content:space-between;font-size:0.75rem;padding:0.16rem 0;}"
    ".am-eda-leg-l{display:flex;align-items:center;gap:0.4rem;color:#334155;font-weight:500;}"
    ".am-eda-dot{width:8px;height:8px;border-radius:999px;flex-shrink:0;}"
    ".am-eda-filter-lbl{font-size:0.875rem;font-weight:400;color:#0D1E38;line-height:1.45;margin-bottom:0.25rem;}"
    ".am-eda-filter-status{height:2.45rem;display:flex;align-items:center;justify-content:center;gap:0.4rem;background:#E6F7F5;border:1px solid #019F90;border-radius:10px;padding:0 0.75rem;text-align:center;box-sizing:border-box;white-space:nowrap;}"
    ".am-eda-card-hdr{margin-bottom:0.45rem;}"
    ".am-eda-card-title{font-family:'Plus Jakarta Sans',Inter,sans-serif;font-size:1.02rem;font-weight:700;color:#0D1E38;letter-spacing:-0.015em;line-height:1.25;}"
    ".am-eda-card-takeaway{font-size:0.77rem;color:#475569;margin-top:0.14rem;line-height:1.4;}"
    ".am-eda-tbl{width:100%;border-collapse:collapse;margin-top:0.35rem;}"
    ".am-eda-tbl th{text-align:left;font-size:0.72rem;font-weight:600;color:#64748B;padding:0.48rem 0.55rem;border-bottom:1px solid #E2E8F0;background:#F8FAFC;}"
    ".am-eda-tbl td{padding:0.55rem 0.55rem;border-bottom:1px solid #F1F5F9;font-size:0.79rem;color:#0D1E38;vertical-align:middle;}"
    ".am-eda-tbl tr.am-eda-row-active td{background:#E6F7F5;font-weight:600;}"
    ".am-eda-tbl tr:last-child td{border-bottom:none;}"
    ".am-eda-sum-wrap{background:linear-gradient(135deg,#E6F7F5 0%,#F8FAFC 55%,#FFFFFF 100%);border:1px solid #BCE5DF;border-radius:14px;padding:1.1rem 1.3rem;margin-top:0.25rem;}"
    ".am-eda-sum-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0.85rem;margin-top:0.7rem;}"
    ".am-eda-sum-box{background:#FFFFFF;border:1px solid #E2E8F0;border-radius:10px;padding:0.75rem 0.9rem;}"
    ".am-eda-sum-k{font-size:0.72rem;font-weight:700;color:#019F90;text-transform:uppercase;letter-spacing:0.02em;margin-bottom:0.25rem;}"
    ".am-eda-sum-v{font-size:0.81rem;color:#1E293B;line-height:1.48;}"
    "@media (max-width:768px){.am-eda-strip,.am-eda-sum-grid{grid-template-columns:1fr;}}"
    "</style>"
)
st.markdown(eda_css, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Muat & Siapkan Data DKI Jakarta 5 Kota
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


# Helper D3 clockwise polygon winding untuk choropleth SVG
def _signed_ring_area(ring: list) -> float:
    area = 0.0
    for i in range(len(ring) - 1):
        area += (ring[i + 1][0] - ring[i][0]) * (ring[i + 1][1] + ring[i][1])
    return area


def _orient_polygon_for_d3(coords: list) -> list:
    oriented = []
    for idx, ring in enumerate(coords):
        area = _signed_ring_area(ring)
        if idx == 0:
            oriented.append(ring[::-1] if area < 0 else ring)
        else:
            oriented.append(ring[::-1] if area > 0 else ring)
    return oriented


def _ensure_d3_winding(geojson_obj: dict) -> dict:
    fixed_features = []
    for feat in geojson_obj.get("features", []):
        feat_copy = dict(feat)
        geom = dict(feat.get("geometry", {}))
        gtype = geom.get("type")
        if gtype == "Polygon":
            geom["coordinates"] = _orient_polygon_for_d3(geom.get("coordinates", []))
        elif gtype == "MultiPolygon":
            geom["coordinates"] = [_orient_polygon_for_d3(poly) for poly in geom.get("coordinates", [])]
        feat_copy["geometry"] = geom
        fixed_features.append(feat_copy)
    return {"type": "FeatureCollection", "features": fixed_features}


def _svg_city_bars(reg_df_all: pd.DataFrame, selected_city: str) -> str:
    """Mini bar chart SVG perbandingan 5 kota DKI dengan highlight kota aktif."""
    if reg_df_all.empty:
        return ""
    ordered = reg_df_all.sort_values("listing_count", ascending=False)
    max_v = float(ordered["listing_count"].max()) or 1.0
    w, h = 210, 72
    n = len(ordered)
    gap = 9.0
    bw = (w - gap * (n - 1) - 6.0) / n
    bars = []
    short_map = {
        "Jakarta Selatan": "Jaksel",
        "Jakarta Utara": "Jakut",
        "Jakarta Pusat": "Jakpus",
        "Jakarta Barat": "Jakbar",
        "Jakarta Timur": "Jaktim",
    }
    for i, r in enumerate(ordered.itertuples(index=False)):
        bh = max(8.0, (float(r.listing_count) / max_v) * (h - 24.0))
        x = 3.0 + i * (bw + gap)
        y = h - 16.0 - bh
        is_hi = (selected_city == "Semua Wilayah DKI" and i == 0) or (r.region == selected_city)
        fill = "#019F90" if is_hi else "#CBD5E1"
        lbl = short_map.get(r.region, r.region[:5])
        txt_fill = "#0D1E38" if is_hi else "#475569"
        bars.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="4" fill="{fill}"/>')
        bars.append(
            f'<text x="{x + bw / 2:.1f}" y="{h - 2:.1f}" text-anchor="middle" '
            f'font-size="10.5" font-family="Inter,sans-serif" fill="{txt_fill}" font-weight="700">{lbl}</text>'
        )
    return f'<svg width="100%" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">' + "".join(bars) + "</svg>"


def _svg_mini_donut(items: list[tuple[str, float, str]], center_pct: str, center_lbl: str) -> str:
    """Crisp inline SVG donut chart untuk kartu Komposisi BBM di grid 2x2."""
    size = 104
    cx = cy = size / 2
    r = 40
    circ = 2 * math.pi * r
    segs = []
    offset = 0.0
    for _, pct, color in items:
        dash = max(0.0, (pct / 100.0) * circ)
        segs.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="13" '
            f'stroke-dasharray="{dash:.2f} {circ:.2f}" stroke-dashoffset="{-offset:.2f}" '
            f'transform="rotate(-90 {cx} {cy})"/>'
        )
        offset += dash
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}" xmlns="http://www.w3.org/2000/svg" style="flex-shrink:0;">'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#F1F5F9" stroke-width="13"/>'
        + "".join(segs)
        + f'<text x="{cx}" y="{cy - 1}" text-anchor="middle" font-size="15.5" font-weight="800" fill="#0D1E38" font-family="Plus Jakarta Sans,sans-serif">{center_pct}</text>'
        f'<text x="{cx}" y="{cy + 13}" text-anchor="middle" font-size="9.5" font-weight="600" fill="#64748B" font-family="Inter,sans-serif">{html.escape(center_lbl)}</text>'
        '</svg>'
    )


geojson_path = APP_DIR / "assets" / "dki_kota.geojson"
if geojson_path.exists():
    raw_geojson = json.loads(geojson_path.read_text(encoding="utf-8"))
    dki_geojson = _ensure_d3_winding(
        {
            "type": "FeatureCollection",
            "features": [
                f for f in raw_geojson.get("features", [])
                if str(f.get("properties", {}).get("kdpkab", "")) != "3101"
            ],
        }
    )
else:
    dki_geojson = {"type": "FeatureCollection", "features": []}

if "eda_selected_region" not in st.session_state:
    st.session_state["eda_selected_region"] = "Semua Wilayah DKI"

active_region = st.session_state["eda_selected_region"]

# Agregasi statistik per wilayah untuk peta & panel profil
reg_agg = (
    archive.groupby("location_display")
    .agg(
        listing_count=("listing_id", "count"),
        make_count=("make", "nunique"),
        model_count=("model", "nunique"),
        median_price=("price", "median"),
        top_fuel=("fuel_type", lambda s: s.dropna().mode().iloc[0] if not s.dropna().empty else "-"),
        top_model=("model", lambda s: s.dropna().mode().iloc[0] if not s.dropna().empty else "-"),
    )
    .reindex(dki_5)
    .reset_index()
)
reg_agg.columns = ["region", "listing_count", "make_count", "model_count", "median_price", "top_fuel", "top_model"]
reg_agg["region_upper"] = reg_agg["region"].str.upper()
reg_agg["listing_count"] = reg_agg["listing_count"].fillna(0).astype(int)
reg_agg["median_price_str"] = reg_agg["median_price"].fillna(0).map(format_rupiah_compact)

centers = {
    "Jakarta Utara": (-6.128, 106.890),
    "Jakarta Barat": (-6.168, 106.752),
    "Jakarta Pusat": (-6.182, 106.835),
    "Jakarta Timur": (-6.250, 106.905),
    "Jakarta Selatan": (-6.275, 106.810),
}
reg_agg["lat"] = reg_agg["region"].map(lambda r: centers.get(r, (-6.2, 106.84))[0])
reg_agg["lon"] = reg_agg["region"].map(lambda r: centers.get(r, (-6.2, 106.84))[1])

# Hitung data wilayah terpilih
if active_region == "Semua Wilayah DKI":
    reg_df = archive.copy()
    reg_title = "Seluruh DKI (5 Kota)"
    reg_strip_lbl = "DKI (5 Kota)"
else:
    reg_df = archive[archive["location_display"].eq(active_region)].copy()
    reg_title = active_region
    reg_strip_lbl = active_region

reg_total = len(reg_df)
reg_share = (reg_total / len(archive) * 100.0) if len(archive) else 0.0
reg_makes = int(reg_df["make"].dropna().nunique())
reg_models = int(reg_df["model"].dropna().nunique())
valid_reg_p = reg_df[reg_df["price"].gt(0)]["price"].dropna()
reg_med_price = float(valid_reg_p.median()) if not valid_reg_p.empty else 0.0
reg_p25 = float(valid_reg_p.quantile(0.25)) if not valid_reg_p.empty else 0.0
reg_p75 = float(valid_reg_p.quantile(0.75)) if not valid_reg_p.empty else 0.0

# ---------------------------------------------------------------------------
# BAGIAN ATAS (Gaya Phoenix): Kiri (Header + 3 KPI Strip + Peta) | Kanan (Grid 2x2 Visual + CTA)
# ---------------------------------------------------------------------------
top_l, top_r = st.columns([1.05, 1.15], gap="medium")

with top_l:
    with st.container(border=True, key="eda_left_map_panel"):
        with st.container(border=True, key="eda_hero_box"):
            hl_col, hr_col = st.columns([2.15, 1.05], vertical_alignment="center")
            with hl_col:
                ico_hdr = get_lucide_icon("trending-up", size=18, color="#019F90")
                title_html = (
                    '<div class="am-eda-title-row">'
                    f'<span class="am-eda-icon-box">{ico_hdr}</span>'
                    '<div>'
                    '<div class="am-eda-title">Analisis Pasar</div>'
                    '<div class="am-eda-sub">Klik wilayah pada peta untuk zoom otomatis &amp; filter profil kota DKI</div>'
                    '</div></div>'
                )
                st.markdown(title_html, unsafe_allow_html=True)
            with hr_col:
                if active_region != "Semua Wilayah DKI":
                    if st.button("Reset ke Semua DKI", use_container_width=True, key="btn_reset_map_zoom"):
                        st.session_state["eda_selected_region"] = "Semua Wilayah DKI"
                        st.rerun()
                else:
                    st.markdown(
                        '<div style="text-align:right;font-size:0.74rem;color:#008276;font-weight:600;">Klik poligon kota<br>untuk melihat detail</div>',
                        unsafe_allow_html=True,
                    )

            pin_ico = get_lucide_icon("map-pin", size=15, color="#019F90")
            car_ico = get_lucide_icon("car", size=15, color="#019F90")
            bn_ico = get_lucide_icon("banknote", size=15, color="#019F90")
            strip_html = (
                '<div class="am-eda-strip">'
                f'<div class="am-eda-strip-item"><div class="am-eda-strip-ico">{pin_ico}</div>'
                f'<div><div class="am-eda-strip-val">{html.escape(reg_strip_lbl)}</div><div class="am-eda-strip-lbl">Wilayah Aktif</div></div></div>'
                f'<div class="am-eda-strip-item"><div class="am-eda-strip-ico">{car_ico}</div>'
                f'<div><div class="am-eda-strip-val">{reg_total:,} Unit</div><div class="am-eda-strip-lbl">{reg_share:.1f}% pangsa DKI</div></div></div>'.replace(",", ".")
                + f'<div class="am-eda-strip-item"><div class="am-eda-strip-ico">{bn_ico}</div>'
                f'<div><div class="am-eda-strip-val">{format_rupiah_compact(reg_med_price)}</div><div class="am-eda-strip-lbl">Median Harga</div></div></div>'
                '</div>'
            )
            st.markdown(strip_html, unsafe_allow_html=True)

        # Choropleth Map DKI Jakarta
        if active_region != "Semua Wilayah DKI":
            active_geojson = {
                "type": "FeatureCollection",
                "features": [
                    f for f in dki_geojson.get("features", [])
                    if str(f.get("properties", {}).get("wadmkk", "")).upper() == active_region.upper()
                ],
            }
            plot_reg_df = reg_agg[reg_agg["region"].eq(active_region)].copy()
        else:
            active_geojson = dki_geojson
            plot_reg_df = reg_agg.copy()

        fig_map = go.Figure()
        fig_map.add_trace(
            go.Choropleth(
                geojson=active_geojson,
                locations=plot_reg_df["region_upper"],
                z=plot_reg_df["listing_count"],
                featureidkey="properties.wadmkk",
                colorscale=[
                    [0.0, "#D9F2EE"],
                    [0.35, "#72C8BC"],
                    [0.7, "#019F90"],
                    [1.0, "#006B61"],
                ],
                zmin=0,
                zmax=int(reg_agg["listing_count"].max()),
                marker_line_color="#FFFFFF",
                marker_line_width=2.0,
                showscale=True,
                colorbar=dict(
                    title=dict(text="Jumlah Iklan", font=dict(size=10, color="#475569")),
                    orientation="h",
                    thickness=10,
                    len=0.55,
                    x=0.5,
                    xanchor="center",
                    y=-0.03,
                    yanchor="top",
                    tickfont=dict(size=10, color="#475569"),
                ),
                customdata=np.stack(
                    [
                        plot_reg_df["region"],
                        plot_reg_df["make_count"],
                        plot_reg_df["model_count"],
                        plot_reg_df["top_model"],
                        plot_reg_df["top_fuel"],
                        plot_reg_df["median_price_str"],
                    ],
                    axis=-1,
                ),
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>"
                    "Jumlah Iklan: <b>%{z:,} unit</b><br>"
                    "Variasi: <b>%{customdata[1]} Merek · %{customdata[2]} Model</b><br>"
                    "Model Terbanyak: <b>%{customdata[3]}</b><br>"
                    "BBM Dominan: <b>%{customdata[4]}</b><br>"
                    "Median Harga: <b>%{customdata[5]}</b><extra></extra>"
                ),
            )
        )

        dark_mask = plot_reg_df["listing_count"] >= (reg_agg["listing_count"].max() * 0.55)
        for subset_df, txt_color in [
            (plot_reg_df[~dark_mask], "#0D1E38"),
            (plot_reg_df[dark_mask], "#FFFFFF"),
        ]:
            if not subset_df.empty:
                fig_map.add_trace(
                    go.Scattergeo(
                        lat=subset_df["lat"],
                        lon=subset_df["lon"],
                        text=[
                            f"<b>{r}</b><br>{c:,} iklan".replace(",", ".")
                            for r, c in zip(subset_df["region"], subset_df["listing_count"])
                        ],
                        mode="text",
                        textposition="middle center",
                        textfont=dict(family="Plus Jakarta Sans, Inter, sans-serif", size=11, color=txt_color),
                        hoverinfo="skip",
                        showlegend=False,
                    )
                )

        fig_map.update_geos(fitbounds="locations", visible=False, projection_type="mercator", bgcolor="#FFFFFF")
        fig_map.update_layout(
            height=360,
            margin=dict(l=0, r=0, t=4, b=24),
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            dragmode="pan",
        )

        map_event = st.plotly_chart(
            fig_map,
            width="stretch",
            key="chart_dki_choropleth_map",
            on_select="rerun",
            selection_mode="points",
            config={"scrollZoom": True, "displayModeBar": True, "displaylogo": False},
        )
        if map_event and hasattr(map_event, "selection") and map_event.selection:
            pts = map_event.selection.get("points", [])
            if pts:
                clicked_loc = str(pts[0].get("location", "")).title()
                if clicked_loc in dki_5 and clicked_loc != st.session_state["eda_selected_region"]:
                    st.session_state["eda_selected_region"] = clicked_loc
                    st.rerun()

with top_r:
    # Grid 2x2 Profil Wilayah Terpilih dalam 1 CSS Grid agar keempat kartu sama tinggi & bebas ruang bolong
    city_svg = _svg_city_bars(reg_agg, active_region)
    card1_html = (
        '<div class="am-eda-mini">'
        '<div>'
        '<div class="am-eda-mini-top">'
        '<div><div class="am-eda-mini-title">Stok &amp; Pangsa Wilayah</div>'
        f'<div class="am-eda-mini-sub">{html.escape(reg_title)}</div></div>'
        f'<span class="am-eda-pill">{reg_share:.1f}% DKI</span>'
        '</div>'
        f'<div class="am-eda-mini-big">{reg_total:,} Unit</div>'.replace(",", ".")
        + '</div>'
        f'<div style="margin:0.15rem 0;">{city_svg}</div>'
        '<div class="am-eda-mini-foot">'
        f'<div class="am-eda-leg-row"><span class="am-eda-leg-l"><span class="am-eda-dot" style="background:#019F90;"></span>Merek Tersedia</span><b>{reg_makes} Merek</b></div>'
        f'<div class="am-eda-leg-row"><span class="am-eda-leg-l"><span class="am-eda-dot" style="background:#0D1E38;"></span>Variasi Model</span><b>{reg_models} Model</b></div>'
        '</div>'
        '</div>'
    )

    top_models_s = (
        reg_df.assign(full_model=reg_df["make"].fillna("") + " " + reg_df["model"].fillna(""))
        ["full_model"]
        .str.strip()
        .value_counts()
        .head(5)
    )
    max_m_cnt = float(top_models_s.iloc[0]) if not top_models_s.empty else 1.0
    prog_rows = []
    bar_cols = ["#019F90", "#0D1E38", "#00B8A9", "#38D9A9", "#64748B"]
    for idx_m, (m_name, m_cnt) in enumerate(top_models_s.items()):
        w_pct = max(8.0, float(m_cnt) / max_m_cnt * 100.0)
        m_esc = html.escape(str(m_name))
        cnt_s = f"{int(m_cnt):,}".replace(",", ".")
        c_hex = bar_cols[idx_m % len(bar_cols)]
        prog_rows.append(
            '<div class="am-eda-prog-row">'
            f'<div class="am-eda-prog-hdr"><span style="font-weight:600;color:#0D1E38;">{idx_m + 1}. {m_esc}</span>'
            f'<span style="font-weight:700;color:#019F90;">{cnt_s} unit</span></div>'
            f'<div class="am-eda-prog-track"><div class="am-eda-prog-fill" style="width:{w_pct:.0f}%;background:{c_hex};"></div></div>'
            '</div>'
        )

    card2_html = (
        '<div class="am-eda-mini" style="justify-content:flex-start;gap:0.65rem;">'
        '<div class="am-eda-mini-top" style="margin-bottom:0;">'
        '<div><div class="am-eda-mini-title">Model Terbanyak</div>'
        f'<div class="am-eda-mini-sub">Top 5 di {html.escape(reg_title)}</div></div>'
        '<span class="am-eda-pill">Populer</span>'
        '</div>'
        '<div style="display:flex;flex-direction:column;justify-content:space-between;flex:1;">'
        + "".join(prog_rows)
        + '</div>'
        '</div>'
    )

    f_cnts = reg_df["fuel_type"].dropna().value_counts()
    f_tot = int(f_cnts.sum()) if not f_cnts.empty else 1
    f_palette = {"Bensin": "#019F90", "Diesel": "#0D1E38", "Hybrid": "#00B8A9", "Listrik": "#38D9A9"}
    donut_items = []
    leg_rows_f = []
    for f_name, f_val in f_cnts.head(4).items():
        fpct = float(f_val) / f_tot * 100.0
        fcol = f_palette.get(str(f_name), "#94A3B8")
        donut_items.append((str(f_name), fpct, fcol))
        leg_rows_f.append(
            f'<div class="am-eda-leg-row">'
            f'<span class="am-eda-leg-l"><span class="am-eda-dot" style="background:{fcol};"></span>{html.escape(str(f_name))}</span>'
            f'<b>{fpct:.1f}%</b></div>'
        )
    top_f_name = str(f_cnts.index[0]) if not f_cnts.empty else "-"
    top_f_pct = (float(f_cnts.iloc[0]) / f_tot * 100.0) if not f_cnts.empty else 0.0
    donut_svg = _svg_mini_donut(donut_items, f"{top_f_pct:.0f}%", top_f_name)

    card3_html = (
        '<div class="am-eda-mini">'
        '<div class="am-eda-mini-top">'
        '<div><div class="am-eda-mini-title">Komposisi Bahan Bakar</div>'
        f'<div class="am-eda-mini-sub">{html.escape(reg_title)}</div></div>'
        '</div>'
        '<div style="display:flex;align-items:center;gap:0.85rem;flex:1;">'
        f'{donut_svg}'
        '<div style="flex:1;min-width:0;">' + "".join(leg_rows_f) + '</div>'
        '</div>'
        '</div>'
    )

    tr_cnts = reg_df["transmission"].dropna().value_counts() if "transmission" in reg_df.columns else pd.Series(dtype=int)
    tr_tot = int(tr_cnts.sum()) if not tr_cnts.empty else 1
    auto_pct = (float(tr_cnts.get("Automatic", 0)) / tr_tot * 100.0) if tr_tot else 0.0
    man_pct = max(0.0, 100.0 - auto_pct)
    reg_med_yr = int(reg_df["year"].dropna().median()) if not reg_df["year"].dropna().empty else 2021
    reg_med_km = float(reg_df["mileage_km"].dropna().median()) if not reg_df["mileage_km"].dropna().empty else 0.0

    card4_html = (
        '<div class="am-eda-mini">'
        '<div>'
        '<div class="am-eda-mini-top">'
        '<div><div class="am-eda-mini-title">Harga &amp; Transmisi</div>'
        f'<div class="am-eda-mini-sub">P25-P75: {format_rupiah_compact(reg_p25)} - {format_rupiah_compact(reg_p75)}</div></div>'
        '</div>'
        f'<div class="am-eda-mini-big" style="color:#019F90;">{format_rupiah_compact(reg_med_price)}</div>'
        '<div class="am-eda-mini-sub">Median harga penawaran</div>'
        '</div>'
        '<div>'
        '<div style="display:flex;width:100%;height:8px;border-radius:999px;overflow:hidden;background:#E2E8F0;margin-bottom:0.32rem;">'
        f'<div style="width:{auto_pct:.1f}%;background:#019F90;"></div>'
        f'<div style="width:{man_pct:.1f}%;background:#0D1E38;"></div>'
        '</div>'
        f'<div class="am-eda-leg-row"><span class="am-eda-leg-l"><span class="am-eda-dot" style="background:#019F90;"></span>Automatic</span><b>{auto_pct:.1f}%</b></div>'
        f'<div class="am-eda-leg-row"><span class="am-eda-leg-l"><span class="am-eda-dot" style="background:#0D1E38;"></span>Manual</span><b>{man_pct:.1f}%</b></div>'
        '</div>'
        '<div class="am-eda-mini-foot">'
        f'<div class="am-eda-leg-row"><span class="am-eda-mini-sub">Tahun Median</span><b>{reg_med_yr}</b></div>'
        f'<div class="am-eda-leg-row"><span class="am-eda-mini-sub">Odometer Median</span><b>{format_km(reg_med_km)}</b></div>'
        '</div>'
        '</div>'
    )

    st.markdown(
        '<div class="am-eda-grid2x2">' + card1_html + card2_html + card3_html + card4_html + '</div>',
        unsafe_allow_html=True,
    )

    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
    btn_label_reg = (
        f"Lihat & Cek Harga Mobil di {active_region}"
        if active_region != "Semua Wilayah DKI"
        else "Lihat & Cek Harga Mobil Seluruh DKI Jakarta"
    )
    if st.button(btn_label_reg, type="primary", use_container_width=True, key="btn_map_to_cek"):
        st.session_state["prefill_cek_region"] = (
            active_region if active_region != "Semua Wilayah DKI" else "Semua Wilayah"
        )
        st.switch_page("pages/cek_harga_iklan.py")

st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# TOOLBAR FILTER SIMETRIS (Transmisi, BBM, & Pill Status Sejajar Lurus)
# ---------------------------------------------------------------------------
filtered = (
    archive[archive["location_display"].eq(active_region)].copy()
    if active_region != "Semua Wilayah DKI"
    else archive.copy()
)
scope_label = active_region if active_region != "Semua Wilayah DKI" else "DKI Jakarta"

with st.container(border=True, key="eda_filter_bar"):
    qf_c1, qf_c2, qf_c3 = st.columns([1.05, 1.05, 1.35], vertical_alignment="top", gap="medium")
    with qf_c1:
        trans_choice = st.selectbox(
            "Filter Transmisi (Grafik di Bawah)",
            ["Semua Transmisi", "Automatic", "Manual"],
            index=0,
            key="eda_quick_trans",
        )
    with qf_c2:
        fuel_choice = st.selectbox(
            "Filter Bahan Bakar (Grafik di Bawah)",
            ["Semua BBM", "Bensin", "Diesel", "Hybrid & Listrik"],
            index=0,
            key="eda_quick_fuel",
        )
    if trans_choice != "Semua Transmisi" and "transmission" in filtered.columns:
        filtered = filtered[filtered["transmission"].fillna("").eq(trans_choice)]
    if fuel_choice == "Hybrid & Listrik" and "fuel_type" in filtered.columns:
        filtered = filtered[filtered["fuel_type"].isin(["Hybrid", "Listrik"])]
    elif fuel_choice != "Semua BBM" and "fuel_type" in filtered.columns:
        filtered = filtered[filtered["fuel_type"].fillna("").eq(fuel_choice)]

    with qf_c3:
        extra_bits = []
        if trans_choice != "Semua Transmisi":
            extra_bits.append(trans_choice)
        if fuel_choice != "Semua BBM":
            extra_bits.append(fuel_choice)
        filter_suffix = f" ({' · '.join(extra_bits)})" if extra_bits else ""
        status_pill_html = (
            '<div class="am-eda-filter-lbl">Cakupan Data Aktif</div>'
            '<div class="am-eda-filter-status">'
            f'<span style="font-size:0.82rem;font-weight:800;color:#019F90;">{len(filtered):,} unit aktif</span>'.replace(",", ".")
            + f'<span style="font-size:0.78rem;font-weight:600;color:#0D1E38;">· {html.escape(scope_label)}{html.escape(filter_suffix)}</span>'
            '</div>'
        )
        st.markdown(status_pill_html, unsafe_allow_html=True)

if filtered.empty:
    st.info("Tidak ada unit yang cocok dengan kombinasi filter wilayah, transmisi, dan bahan bakar ini.")
    st.stop()

st.markdown("<div style='height: 6px;'></div>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# BARIS ANALISIS 1: Sebaran Harga Iklan & Top Merek Terpopuler (Equal Height)
# ---------------------------------------------------------------------------
row2_c1, row2_c2 = st.columns(2, gap="medium")

with row2_c1:
    with st.container(border=True, key="eda_hist_card"):
        priced_f = filtered[filtered["price"].gt(0)].dropna(subset=["price"]).copy()
        h_hdr_l, h_hdr_r = st.columns([1.35, 1.15], gap="small")
        with h_hdr_r:
            mode_scope = st.segmented_control(
                "Cakupan Harga",
                options=["<= P95 (Pasar Umum)", "Semua Data"],
                default="<= P95 (Pasar Umum)",
                label_visibility="collapsed",
                key="eda_price_scope",
            )
        if not mode_scope:
            mode_scope = "<= P95 (Pasar Umum)"

        if not priced_f.empty:
            p95_val = float(priced_f["price"].quantile(0.95))
            med_val = float(priced_f["price"].median())
            under_300_pct = float((priced_f["price"].le(300_000_000)).mean() * 100)
            plot_prices = priced_f[priced_f["price"].le(p95_val)]["price"] if "P95" in mode_scope else priced_f["price"]
            plot_prices_jt = plot_prices / 1_000_000
            median_jt = float(plot_prices_jt.median())
            plot_med_val = float(plot_prices.median()) if not plot_prices.empty else med_val

            with h_hdr_l:
                st.markdown(
                    '<div class="am-eda-card-hdr">'
                    f'<div class="am-eda-card-title">Sebaran Harga Iklan ({html.escape(scope_label)})</div>'
                    f'<div class="am-eda-card-takeaway"><b>{under_300_pct:.1f}%</b> stok berada di bawah Rp 300 Jt (Median tampilan: <b>{format_rupiah_compact(plot_med_val)}</b>)</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

            fig_hist = go.Figure(
                go.Histogram(
                    x=plot_prices_jt,
                    nbinsx=28,
                    marker=dict(color="#019F90", line=dict(color="#007A6E", width=1)),
                    hovertemplate="Rentang: Rp %{x:.0f} Jt<br>Frekuensi: <b>%{y:,} iklan</b><extra></extra>",
                )
            )
            fig_hist.add_vline(
                x=median_jt,
                line_dash="dash",
                line_color="#F59E0B",
                line_width=2.2,
                annotation_text=f"  Median: Rp {median_jt:.0f} Jt",
                annotation_position="top right",
                annotation_font=dict(size=11, color="#D97706"),
            )
            apply_chart_theme(fig_hist)
            fig_hist.update_layout(
                height=305,
                margin=dict(l=8, r=14, t=14, b=8),
                xaxis=dict(title="Harga Penawaran (Juta Rp)", showgrid=True, gridcolor="#F1F5F9"),
                yaxis=dict(title="Jumlah Iklan", showgrid=True, gridcolor="#F1F5F9"),
            )
            st.plotly_chart(fig_hist, width="stretch", config={"displayModeBar": False}, key="chart_eda_hist")
        else:
            st.caption("Data harga tidak tersedia.")

with row2_c2:
    with st.container(border=True, key="eda_makes_card"):
        top_makes_df = (
            filtered.groupby("make")
            .agg(count=("listing_id", "count"), median_price=("price", "median"))
            .sort_values("count", ascending=False)
            .head(7)
            .reset_index()
        )
        if not top_makes_df.empty:
            lead_make = str(top_makes_df.iloc[0]["make"])
            lead_cnt = int(top_makes_df.iloc[0]["count"])
            lead_pct = (lead_cnt / len(filtered) * 100.0) if len(filtered) else 0.0
            lead_med = float(top_makes_df.iloc[0]["median_price"])
            sub_mk = f"<b>{html.escape(lead_make)}</b> memimpin {lead_pct:.1f}% stok ({lead_cnt:,} unit · median {format_rupiah_compact(lead_med)})".replace(",", ".")
        else:
            sub_mk = "Klik batang grafik untuk menyaring daftar mobil di Cek Harga"

        st.markdown(
            '<div class="am-eda-card-hdr">'
            f'<div class="am-eda-card-title">Top Merek Terpopuler ({html.escape(scope_label)})</div>'
            f'<div class="am-eda-card-takeaway">{sub_mk}</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        top_makes_plot = top_makes_df.sort_values("count", ascending=True).copy()
        max_cnt = float(top_makes_plot["count"].max()) if not top_makes_plot.empty else 100.0
        fig_f_makes = go.Figure(
            go.Bar(
                x=top_makes_plot["count"],
                y=top_makes_plot["make"],
                orientation="h",
                marker=dict(color="#019F90", cornerradius=5),
                text=[
                    f"{cnt:,} unit (Median {format_rupiah_compact(mp)})".replace(",", ".")
                    for cnt, mp in zip(top_makes_plot["count"], top_makes_plot["median_price"])
                ],
                textposition="outside",
                cliponaxis=False,
                hovertemplate="Merek: <b>%{y}</b><br>Jumlah Iklan: <b>%{x:,} unit</b><extra></extra>",
            )
        )
        apply_chart_theme(fig_f_makes)
        fig_f_makes.update_layout(
            height=252,
            margin=dict(l=8, r=95, t=6, b=6),
            xaxis=dict(title=None, showgrid=True, gridcolor="#F1F5F9", range=[0, max_cnt * 1.48]),
            yaxis=dict(title=None, showgrid=False, tickfont=dict(size=11, color="#0D1E38")),
        )
        brand_event = st.plotly_chart(
            fig_f_makes,
            width="stretch",
            config={"displayModeBar": False},
            key="chart_eda_makes",
            on_select="rerun",
            selection_mode="points",
        )
        if brand_event and hasattr(brand_event, "selection") and brand_event.selection:
            b_pts = brand_event.selection.get("points", [])
            if b_pts and b_pts[0].get("y"):
                st.session_state["prefill_cek_make"] = str(b_pts[0].get("y"))
                st.session_state["prefill_cek_region"] = active_region if active_region != "Semua Wilayah DKI" else "Semua Wilayah"
                st.switch_page("pages/cek_harga_iklan.py")

        mk_c1, mk_c2 = st.columns([1.15, 1.35], vertical_alignment="center")
        with mk_c1:
            quick_make = st.selectbox(
                "Pilih Merek",
                top_makes_df["make"].tolist(),
                index=0,
                label_visibility="collapsed",
                key="eda_quick_make_sel",
            )
        with mk_c2:
            if st.button(f"Cek Mobil {quick_make} & Harganya", type="primary", use_container_width=True, key="btn_make_to_cek"):
                st.session_state["prefill_cek_make"] = quick_make
                st.session_state["prefill_cek_region"] = active_region if active_region != "Semua Wilayah DKI" else "Semua Wilayah"
                st.switch_page("pages/cek_harga_iklan.py")

st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# BARIS ANALISIS 2: Tabel Perbandingan 5 Kota DKI (Phoenix Top Regions) & Kurva Depresiasi
# ---------------------------------------------------------------------------
row3_c1, row3_c2 = st.columns([1.08, 1.12], gap="medium")

with row3_c1:
    with st.container(border=True, key="eda_regions_table_card"):
        # Filter archive mengikuti transmisi & BBM agar perbandingan 5 kota tetap konsisten saat filter diubah
        cmp_base = archive.copy()
        if trans_choice != "Semua Transmisi" and "transmission" in cmp_base.columns:
            cmp_base = cmp_base[cmp_base["transmission"].fillna("").eq(trans_choice)]
        if fuel_choice == "Hybrid & Listrik" and "fuel_type" in cmp_base.columns:
            cmp_base = cmp_base[cmp_base["fuel_type"].isin(["Hybrid", "Listrik"])]
        elif fuel_choice != "Semua BBM" and "fuel_type" in cmp_base.columns:
            cmp_base = cmp_base[cmp_base["fuel_type"].fillna("").eq(fuel_choice)]

        tot_cmp = len(cmp_base) if not cmp_base.empty else 1
        dki_med_cmp = float(cmp_base[cmp_base["price"].gt(0)]["price"].median()) if not cmp_base.empty else 0.0

        st.markdown(
            '<div class="am-eda-card-hdr">'
            '<div class="am-eda-card-title">Perbandingan Pasar 5 Kota DKI Jakarta</div>'
            f'<div class="am-eda-card-takeaway">Ringkasan stok, median harga, merek terlaris, dan rasio Automatic ({trans_choice} · {fuel_choice})</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        # Hitung statistik per kota
        city_rows = []
        for city in dki_5:
            sub_c = cmp_base[cmp_base["location_display"].eq(city)]
            cnt_c = len(sub_c)
            pct_c = cnt_c / tot_cmp * 100.0
            med_c = float(sub_c[sub_c["price"].gt(0)]["price"].median()) if not sub_c[sub_c["price"].gt(0)].empty else 0.0
            top_mk_c = sub_c["make"].dropna().mode().iloc[0] if not sub_c["make"].dropna().empty else "-"
            auto_c = (sub_c["transmission"].eq("Automatic").mean() * 100.0) if (cnt_c and "transmission" in sub_c) else 0.0
            city_rows.append((city, cnt_c, pct_c, med_c, str(top_mk_c), auto_c))
        city_rows.sort(key=lambda x: x[1], reverse=True)

        summary_strip = (
            '<div style="display:flex;justify-content:space-between;padding:0.55rem 0.75rem;background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;margin:0.3rem 0 0.55rem;">'
            f'<div><div style="font-size:0.7rem;color:#64748B;">Total DKI Jakarta</div><div style="font-size:1.05rem;font-weight:800;color:#0D1E38;">{len(cmp_base):,} unit</div></div>'.replace(",", ".")
            + f'<div><div style="font-size:0.7rem;color:#64748B;">Median Harga DKI</div><div style="font-size:1.05rem;font-weight:800;color:#019F90;">{format_rupiah_compact(dki_med_cmp)}</div></div>'
            + f'<div><div style="font-size:0.7rem;color:#64748B;">Pangsa Matic DKI</div><div style="font-size:1.05rem;font-weight:800;color:#0D1E38;">{(cmp_base["transmission"].eq("Automatic").mean() * 100.0) if not cmp_base.empty else 0:.1f}%</div></div>'
            '</div>'
        )

        tr_html = []
        for idx_c, (cname, c_cnt, c_pct, c_med, c_mk, c_auto) in enumerate(city_rows, start=1):
            row_cls = ' class="am-eda-row-active"' if cname == active_region else ""
            c_cnt_s = f"{c_cnt:,}".replace(",", ".")
            tr_html.append(
                f'<tr{row_cls}>'
                f'<td>{idx_c}. <b>{html.escape(cname)}</b></td>'
                f'<td>{c_cnt_s} <span style="color:#64748B;">({c_pct:.1f}%)</span></td>'
                f'<td><b style="color:#019F90;">{format_rupiah_compact(c_med)}</b></td>'
                f'<td>{html.escape(c_mk)}</td>'
                f'<td>{c_auto:.0f}%</td>'
                '</tr>'
            )

        tbl_regions_html = (
            summary_strip
            + '<table class="am-eda-tbl">'
            '<thead><tr><th>Wilayah</th><th>Stok (% DKI)</th><th>Median Harga</th><th>Merek Utama</th><th>Matic</th></tr></thead>'
            '<tbody>' + "".join(tr_html) + '</tbody></table>'
        )
        st.markdown(tbl_regions_html, unsafe_allow_html=True)

with row3_c2:
    with st.container(border=True, key="eda_rel_card"):
        sc_c1, sc_c2 = st.columns([1.45, 0.9], vertical_alignment="center")
        with sc_c1:
            var_choice = st.segmented_control(
                "Variabel Pembanding",
                options=["Tahun Pembuatan", "Jarak Tempuh (KM)"],
                default="Tahun Pembuatan",
                label_visibility="collapsed",
                key="eda_scatter_var_toggle",
            )
            if not var_choice:
                var_choice = "Tahun Pembuatan"
        with sc_c2:
            color_by_fuel = st.checkbox("Warna per BBM", value=False, key="eda_color_by_fuel")

        fuel_color_map = {"Bensin": "#019F90", "Diesel": "#0D1E38", "Hybrid": "#00B8A9", "Listrik": "#F59E0B"}

        if "Tahun" in var_choice:
            pair_df = filtered.dropna(subset=["year", "price"]).copy()
            pair_df = pair_df[pair_df["price"].gt(0) & pair_df["year"].between(2000, 2026)]
            p95_y = float(pair_df["price"].quantile(0.95)) if not pair_df.empty else 1_000_000_000
            pair_df = pair_df[pair_df["price"].le(p95_y)]

            if not pair_df.empty:
                med_new = float(pair_df[pair_df["year"].ge(2022)]["price"].median()) if pair_df["year"].ge(2022).any() else 0.0
                med_mid = float(pair_df[pair_df["year"].between(2018, 2021)]["price"].median()) if pair_df["year"].between(2018, 2021).any() else 0.0
                save_pct = ((med_new - med_mid) / med_new * 100) if med_new > 0 else 0.0
                takeaway_rel = f"Keluaran 2018-2021 lebih hemat <b>{save_pct:.0f}%</b> ({format_rupiah_compact(med_mid)}) dibanding keluaran 2022+ ({format_rupiah_compact(med_new)})."
            else:
                takeaway_rel = "Sebaran harga berdasarkan tahun pembuatan kendaraan."

            st.markdown(
                '<div class="am-eda-card-hdr">'
                f'<div class="am-eda-card-title">Pengaruh Usia terhadap Harga ({html.escape(scope_label)})</div>'
                f'<div class="am-eda-card-takeaway">{takeaway_rel}</div>'
                '</div>',
                unsafe_allow_html=True,
            )

            if not pair_df.empty:
                pair_df["price_jt"] = pair_df["price"] / 1_000_000
                trend_df = pair_df.groupby("year")["price_jt"].median().reset_index().sort_values("year")
                sample_df = pair_df.sample(min(900, len(pair_df)), random_state=42)

                fig_rel = px.scatter(
                    sample_df,
                    x="year",
                    y="price_jt",
                    color="fuel_type" if color_by_fuel else None,
                    color_discrete_map=fuel_color_map if color_by_fuel else None,
                    color_discrete_sequence=["#019F90"] if not color_by_fuel else None,
                    render_mode="svg",
                    labels={"year": "Tahun Pembuatan", "price_jt": "Harga (Juta Rp)", "fuel_type": "BBM"},
                    hover_data={"make": True, "model": True, "year": True, "price_jt": ":.0f"},
                )
                fig_rel.update_traces(marker=dict(size=5, opacity=0.45))
                fig_rel.add_trace(
                    go.Scatter(
                        x=trend_df["year"],
                        y=trend_df["price_jt"],
                        mode="lines+markers",
                        name="Median Harga per Tahun",
                        line=dict(color="#0D1E38", width=2.5),
                        marker=dict(size=6, color="#F59E0B"),
                        hovertemplate="Tahun %{x}<br>Median: <b>Rp %{y:.0f} Jt</b><extra></extra>",
                    )
                )
                apply_chart_theme(fig_rel)
                fig_rel.update_layout(
                    height=268,
                    margin=dict(l=8, r=8, t=8, b=8),
                    legend=dict(orientation="h", y=1.12, x=1, xanchor="right", font=dict(size=10)),
                    xaxis=dict(title="Tahun Pembuatan", showgrid=True, gridcolor="#F1F5F9"),
                    yaxis=dict(title="Harga (Juta Rp)", showgrid=True, gridcolor="#F1F5F9"),
                )
                st.plotly_chart(fig_rel, width="stretch", config={"displayModeBar": False}, key="chart_eda_rel_year")
            else:
                st.caption("Data tahun dan harga tidak tersedia.")
        else:
            pair_km = filtered.dropna(subset=["mileage_km", "price"]).copy()
            pair_km = pair_km[pair_km["price"].gt(0) & pair_km["mileage_km"].between(0, 220_000)]
            p95_k = float(pair_km["price"].quantile(0.95)) if not pair_km.empty else 1_000_000_000
            pair_km = pair_km[pair_km["price"].le(p95_k)]

            if not pair_km.empty:
                med_km_all = float(pair_km["mileage_km"].median())
                low_km_med = float(pair_km[pair_km["mileage_km"].le(50_000)]["price"].median()) if pair_km["mileage_km"].le(50_000).any() else 0.0
                high_km_med = float(pair_km[pair_km["mileage_km"].gt(100_000)]["price"].median()) if pair_km["mileage_km"].gt(100_000).any() else 0.0
                takeaway_km = f"Median odometer <b>{format_km(med_km_all)}</b>: unit &lt;50 rb km di <b>{format_rupiah_compact(low_km_med)}</b> vs &gt;100 rb km di <b>{format_rupiah_compact(high_km_med)}</b>."
            else:
                takeaway_km = "Sebaran harga berdasarkan jarak tempuh odometer kendaraan."

            st.markdown(
                '<div class="am-eda-card-hdr">'
                f'<div class="am-eda-card-title">Pengaruh Jarak Tempuh terhadap Harga ({html.escape(scope_label)})</div>'
                f'<div class="am-eda-card-takeaway">{takeaway_km}</div>'
                '</div>',
                unsafe_allow_html=True,
            )

            if not pair_km.empty:
                pair_km["price_jt"] = pair_km["price"] / 1_000_000
                pair_km["km_rb"] = pair_km["mileage_km"] / 1_000
                pair_km["km_bin"] = (pair_km["km_rb"] // 20) * 20 + 10
                trend_km = pair_km.groupby("km_bin")["price_jt"].median().reset_index().sort_values("km_bin")
                sample_km = pair_km.sample(min(900, len(pair_km)), random_state=42)

                fig_km = px.scatter(
                    sample_km,
                    x="km_rb",
                    y="price_jt",
                    color="fuel_type" if color_by_fuel else None,
                    color_discrete_map=fuel_color_map if color_by_fuel else None,
                    color_discrete_sequence=["#00B8A9"] if not color_by_fuel else None,
                    render_mode="svg",
                    labels={"km_rb": "Jarak Tempuh (Ribu KM)", "price_jt": "Harga (Juta Rp)", "fuel_type": "BBM"},
                    hover_data={"make": True, "model": True, "km_rb": ":.0f", "price_jt": ":.0f"},
                )
                fig_km.update_traces(marker=dict(size=5, opacity=0.45))
                fig_km.add_trace(
                    go.Scatter(
                        x=trend_km["km_bin"],
                        y=trend_km["price_jt"],
                        mode="lines+markers",
                        name="Median Harga per 20rb KM",
                        line=dict(color="#0D1E38", width=2.5),
                        marker=dict(size=6, color="#F59E0B"),
                        hovertemplate="Odometer ~%{x:.0f} rb km<br>Median: <b>Rp %{y:.0f} Jt</b><extra></extra>",
                    )
                )
                apply_chart_theme(fig_km)
                fig_km.update_layout(
                    height=268,
                    margin=dict(l=8, r=8, t=8, b=8),
                    legend=dict(orientation="h", y=1.12, x=1, xanchor="right", font=dict(size=10)),
                    xaxis=dict(title="Jarak Tempuh (Ribu KM)", showgrid=True, gridcolor="#F1F5F9"),
                    yaxis=dict(title="Harga (Juta Rp)", showgrid=True, gridcolor="#F1F5F9"),
                )
                st.plotly_chart(fig_km, width="stretch", config={"displayModeBar": False}, key="chart_eda_rel_km")
            else:
                st.caption("Data jarak tempuh dan harga tidak tersedia.")

st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# KESIMPULAN DINAMIS PROFIL WILAYAH TERPILIH (Khusus per Daerah yang Diklik)
# ---------------------------------------------------------------------------
dki_overall_med = float(archive[archive["price"].gt(0)]["price"].median()) if not archive.empty else 1.0
sel_med = float(filtered[filtered["price"].gt(0)]["price"].median()) if not filtered[filtered["price"].gt(0)].empty else 0.0
diff_vs_dki = ((sel_med - dki_overall_med) / dki_overall_med * 100.0) if dki_overall_med else 0.0

if active_region == "Semua Wilayah DKI":
    pos_txt = (
        f"Pasar DKI Jakarta terpusat di <b>Jakarta Selatan (47.1%)</b> dengan median keseluruhan "
        f"<b>{format_rupiah_compact(sel_med)}</b> pada cakupan filter saat ini."
    )
else:
    if diff_vs_dki < -5:
        pos_txt = (
            f"<b>{html.escape(active_region)}</b> memiliki median <b>{format_rupiah_compact(sel_med)}</b> "
            f"(<b>{abs(diff_vs_dki):.0f}% lebih ekonomis</b> dibanding median seluruh DKI Jakarta)."
        )
    elif diff_vs_dki > 5:
        pos_txt = (
            f"<b>{html.escape(active_region)}</b> memiliki median <b>{format_rupiah_compact(sel_med)}</b> "
            f"(<b>{diff_vs_dki:.0f}% lebih tinggi</b> dibanding median DKI, didorong segmen menengah atas)."
        )
    else:
        pos_txt = (
            f"<b>{html.escape(active_region)}</b> memiliki median <b>{format_rupiah_compact(sel_med)}</b> "
            f"yang sejajar dengan rata-rata tengah pasar DKI Jakarta ({format_rupiah_compact(dki_overall_med)})."
        )

top2_models = (
    filtered.assign(fm=filtered["make"].fillna("") + " " + filtered["model"].fillna(""))["fm"]
    .str.strip()
    .value_counts()
    .head(2)
)
m_str = " & ".join([f"<b>{html.escape(k)}</b> ({v} unit)" for k, v in top2_models.items()]) if not top2_models.empty else "-"
top_mk_f = filtered["make"].dropna().mode().iloc[0] if not filtered["make"].dropna().empty else "-"
eco_share = (
    filtered["fuel_type"].isin(["Hybrid", "Listrik"]).mean() * 100.0
    if "fuel_type" in filtered.columns and not filtered.empty
    else 0.0
)
auto_share = (
    filtered["transmission"].eq("Automatic").mean() * 100.0
    if "transmission" in filtered.columns and not filtered.empty
    else 0.0
)
check_svg = get_lucide_icon("check-circle", size=16, color="#019F90")

conclusion_html = (
    '<div class="am-eda-sum-wrap">'
    f'<div style="display:flex;align-items:center;gap:0.45rem;font-family:\'Plus Jakarta Sans\',Inter,sans-serif;font-size:1.02rem;font-weight:800;color:#0D1E38;">'
    f'{check_svg}<span>Kesimpulan Profil Wilayah: {html.escape(scope_label)}</span></div>'
    '<div class="am-eda-sum-grid">'
    f'<div class="am-eda-sum-box"><div class="am-eda-sum-k">Posisi Harga Wilayah</div><div class="am-eda-sum-v">{pos_txt}</div></div>'
    f'<div class="am-eda-sum-box"><div class="am-eda-sum-k">Dominasi Merek &amp; Model</div><div class="am-eda-sum-v">Merek teratas adalah <b>{html.escape(str(top_mk_f))}</b> dengan model paling banyak dicari: {m_str}.</div></div>'
    f'<div class="am-eda-sum-box"><div class="am-eda-sum-k">Preferensi Transmisi &amp; BBM</div><div class="am-eda-sum-v">Transmisi <b>Automatic</b> mendominasi <b>{auto_share:.1f}%</b> stok aktif, sedangkan opsi <b>Hybrid &amp; Listrik</b> mencapai <b>{eco_share:.1f}%</b>.</div></div>'
    '</div></div>'
)
st.markdown(conclusion_html, unsafe_allow_html=True)
