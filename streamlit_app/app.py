"""
streamlit_app/app.py
─────────────────────
Oxy-Carbon Mapper — Streamlit Dashboard

Pages:
  🏠 Home          – platform overview
  📤 Upload        – upload a video and trigger analysis
  📊 Dashboard     – live status polling + results visualisation
  📋 History       – paginated list of all past analyses
  📄 Reports       – download generated PDF reports
"""

from __future__ import annotations

import io
import os
import time
from typing import Any

import requests
import streamlit as st

# ── Config ────────────────────────────────────────────────────────────────────
API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")
POLL_INTERVAL = 3   # seconds between status polls
MAX_POLLS = 120     # give up after ~6 minutes

st.set_page_config(
    page_title="Oxy-Carbon Mapper",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    :root {
        --green-dark: #1b5e20;
        --green-mid:  #388e3c;
        --green-light:#81c784;
        --bg-card:    #f1f8e9;
    }
    .stApp { background: #fafffe; }
    .metric-card {
        background: var(--bg-card);
        border-left: 5px solid var(--green-mid);
        border-radius: 8px;
        padding: 14px 18px;
        margin-bottom: 8px;
    }
    .metric-card h4 { color: var(--green-dark); margin: 0 0 4px; font-size: 0.85rem; text-transform: uppercase; letter-spacing: .05em; }
    .metric-card p  { font-size: 1.5rem; font-weight: 700; margin: 0; color: #212121; }
    .status-badge {
        display: inline-block;
        padding: 3px 12px;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 600;
        text-transform: uppercase;
    }
    .status-pending    { background: #fff9c4; color: #f57f17; }
    .status-processing { background: #e3f2fd; color: #1565c0; }
    .status-completed  { background: #e8f5e9; color: #2e7d32; }
    .status-failed     { background: #ffebee; color: #c62828; }
    section[data-testid="stSidebar"] { background: #1b5e20; }
    section[data-testid="stSidebar"] * { color: #e8f5e9 !important; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ── API helpers ───────────────────────────────────────────────────────────────

def api_get(path: str, params: dict | None = None) -> tuple[int, Any]:
    try:
        r = requests.get(f"{API_BASE}{path}", params=params, timeout=10)
        return r.status_code, r.json() if r.content else {}
    except requests.exceptions.ConnectionError:
        return 503, {"detail": "Cannot reach the API server. Is it running?"}
    except Exception as exc:
        return 500, {"detail": str(exc)}


def api_post(path: str, files: dict | None = None, json: dict | None = None) -> tuple[int, Any]:
    try:
        r = requests.post(f"{API_BASE}{path}", files=files, json=json, timeout=60)
        return r.status_code, r.json() if r.content else {}
    except requests.exceptions.ConnectionError:
        return 503, {"detail": "Cannot reach the API server. Is it running?"}
    except Exception as exc:
        return 500, {"detail": str(exc)}


def api_delete(path: str) -> int:
    try:
        r = requests.delete(f"{API_BASE}{path}", timeout=10)
        return r.status_code
    except Exception:
        return 500


def status_badge(status: str) -> str:
    return f'<span class="status-badge status-{status}">{status}</span>'


def metric_card(label: str, value: str) -> str:
    return f'<div class="metric-card"><h4>{label}</h4><p>{value}</p></div>'


# ── Sidebar navigation ────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🌿 Oxy-Carbon Mapper")
    st.markdown("---")
    page = st.radio(
        "Navigate",
        ["🏠 Home", "📤 Upload & Analyse", "📊 Results Dashboard", "📋 History", "ℹ️ About"],
        label_visibility="collapsed",
    )
    st.markdown("---")
    st.caption("Connected to:")
    st.code(API_BASE, language=None)

    # Quick health indicator
    code, _ = api_get("/health")
    dot = "🟢" if code == 200 else "🔴"
    st.caption(f"{dot} API {'online' if code == 200 else 'offline'}")


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: Home
# ═══════════════════════════════════════════════════════════════════════════════
if page == "🏠 Home":
    st.title("🌿 Oxy-Carbon Mapper")
    st.subheader("Environmental Analysis Platform")
    st.markdown(
        """
        Oxy-Carbon Mapper is an AI-powered platform that analyses video footage to
        **quantify vegetation coverage**, **identify plant species**, and **estimate
        environmental metrics** like oxygen production and CO₂ absorption.

        ---
        ### How it works
        """
    )
    cols = st.columns(4)
    steps = [
        ("📹", "Upload Video", "MP4, MOV, or AVI footage of any green area."),
        ("🎞️", "Frame Extraction", "OpenCV samples frames at configurable FPS."),
        ("🌱", "Vegetation Detection", "Excess Green Index (ExG) identifies plant pixels."),
        ("🔬", "Species ID", "PlantNet API recognises plant species from frames."),
    ]
    for col, (icon, title, desc) in zip(cols, steps):
        with col:
            st.markdown(f"### {icon} {title}")
            st.markdown(desc)

    cols2 = st.columns(4)
    steps2 = [
        ("📐", "Region Segmentation", "Contour detection isolates tree canopy regions."),
        ("💨", "O₂ Estimation", "Vegetated area × empirical O₂ yield rate."),
        ("🌍", "CO₂ Estimation", "Tree count × annual carbon absorption model."),
        ("📄", "PDF Report", "Full analysis report generated and downloadable."),
    ]
    for col, (icon, title, desc) in zip(cols2, steps2):
        with col:
            st.markdown(f"### {icon} {title}")
            st.markdown(desc)

    st.markdown("---")
    st.info("👈 Use the sidebar to upload a video or view past analyses.")


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: Upload & Analyse
# ═══════════════════════════════════════════════════════════════════════════════
elif page == "📤 Upload & Analyse":
    st.title("📤 Upload & Analyse")
    st.markdown("Upload a video file, then trigger the analysis pipeline.")
    st.markdown("---")

    uploaded_file = st.file_uploader(
        "Choose a video file",
        type=["mp4", "mov", "avi"],
        help="Max 500 MB. Supported formats: MP4, MOV, AVI",
    )

    if uploaded_file:
        st.success(f"✅ File selected: **{uploaded_file.name}** ({uploaded_file.size / 1e6:.1f} MB)")

        col1, col2 = st.columns([1, 3])
        with col1:
            upload_btn = st.button("🚀 Upload & Start Analysis", type="primary", use_container_width=True)

        if upload_btn:
            with st.spinner("Uploading video …"):
                code, body = api_post(
                    "/analysis/upload",
                    files={"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type or "video/mp4")},
                )

            if code == 201:
                analysis_id = body["analysis_id"]
                st.success(f"✅ Upload successful! **Analysis ID:** `{analysis_id}`")

                # Immediately trigger run
                with st.spinner("Queuing analysis pipeline …"):
                    run_code, run_body = api_post(f"/analysis/{analysis_id}/run")

                if run_code == 202:
                    st.info("⚙️ Analysis is running in the background …")

                    # Live polling progress bar
                    progress_bar = st.progress(0)
                    status_text = st.empty()
                    polls = 0

                    while polls < MAX_POLLS:
                        time.sleep(POLL_INTERVAL)
                        polls += 1
                        get_code, data = api_get(f"/analysis/{analysis_id}")

                        if get_code != 200:
                            status_text.error("Failed to fetch analysis status.")
                            break

                        current_status = data.get("status", "pending")
                        progress = min(int((polls / MAX_POLLS) * 100), 95)
                        progress_bar.progress(progress)
                        status_text.markdown(
                            f"Status: {status_badge(current_status)} — polling …",
                            unsafe_allow_html=True,
                        )

                        if current_status == "completed":
                            progress_bar.progress(100)
                            status_text.success("✅ Analysis complete!")
                            st.session_state["last_analysis_id"] = analysis_id
                            st.session_state["last_analysis_data"] = data
                            st.balloons()
                            st.markdown("---")
                            st.markdown("### 🎉 Results Preview")
                            _show_result_summary(data)
                            break
                        elif current_status == "failed":
                            progress_bar.empty()
                            status_text.error(f"❌ Analysis failed: {data.get('error_message', 'Unknown error')}")
                            break
                    else:
                        status_text.warning("⏱️ Timed out waiting for analysis. Check the History tab.")
                else:
                    st.error(f"Failed to start analysis: {run_body.get('detail', 'Unknown error')}")
            else:
                st.error(f"Upload failed ({code}): {body.get('detail', 'Unknown error')}")


def _show_result_summary(data: dict) -> None:
    """Display a compact result card."""
    cols = st.columns(5)
    metrics = [
        ("🌿 Vegetation", f"{data.get('vegetation_percentage', 0):.1f}%"),
        ("🌲 Tree Regions", str(data.get("estimated_tree_regions", 0))),
        ("💨 O₂ (g/hr)", f"{data.get('oxygen_estimate_g_per_hour', 0):.1f}"),
        ("🌍 CO₂ (kg/yr)", f"{data.get('co2_estimate_kg_per_year', 0):.1f}"),
        ("⭐ Eco Score", f"{data.get('environment_score', 0):.1f}/100"),
    ]
    for col, (label, val) in zip(cols, metrics):
        col.metric(label, val)

    species = data.get("species_detections", [])
    if species:
        st.markdown("**Top Species Detected:**")
        for sp in species[:5]:
            st.markdown(
                f"- *{sp['species_name']}* "
                f"({sp.get('common_name', '—')}) — confidence: **{sp['confidence_score']:.1%}**"
            )


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: Results Dashboard
# ═══════════════════════════════════════════════════════════════════════════════
elif page == "📊 Results Dashboard":
    st.title("📊 Results Dashboard")

    # Let user pick an analysis or use the last one
    analysis_id_input = st.text_input(
        "Enter Analysis ID",
        value=st.session_state.get("last_analysis_id", ""),
        placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
    )

    if st.button("🔍 Load Results") and analysis_id_input:
        st.session_state["dashboard_id"] = analysis_id_input.strip()

    aid = st.session_state.get("dashboard_id")
    if not aid:
        st.info("Enter an Analysis ID above, or run an analysis from the Upload tab.")
        st.stop()

    code, data = api_get(f"/analysis/{aid}")
    if code != 200:
        st.error(f"Not found: {data.get('detail', 'Unknown error')}")
        st.stop()

    # ── Header ────────────────────────────────────────────────────────────────
    status_val = data.get("status", "pending")
    col_h1, col_h2 = st.columns([3, 1])
    with col_h1:
        st.subheader(f"📁 {data['video_name']}")
        st.caption(f"ID: `{data['id']}` | Uploaded: {data.get('upload_timestamp', '')[:19]}")
    with col_h2:
        st.markdown(status_badge(status_val), unsafe_allow_html=True)

    if status_val != "completed":
        st.warning(f"Analysis status is **{status_val}**. Results will appear here once complete.")
        if status_val in ("pending", "processing"):
            if st.button("🔄 Refresh"):
                st.rerun()
        st.stop()

    st.markdown("---")

    # ── Key metrics ───────────────────────────────────────────────────────────
    st.markdown("### 🌍 Environmental Metrics")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("🌿 Vegetation", f"{data.get('vegetation_percentage', 0):.1f}%")
    c2.metric("🌲 Tree Regions", data.get("estimated_tree_regions", 0))
    c3.metric("💨 O₂ Production", f"{data.get('oxygen_estimate_g_per_hour', 0):.1f} g/hr")
    c4.metric("🌍 CO₂ Absorption", f"{data.get('co2_estimate_kg_per_year', 0):.1f} kg/yr")
    c5.metric("⭐ Eco Score", f"{data.get('environment_score', 0):.1f}/100")

    st.markdown("---")

    # ── Charts ────────────────────────────────────────────────────────────────
    import pandas as pd

    col_chart1, col_chart2 = st.columns(2)

    with col_chart1:
        st.markdown("#### Vegetation vs Non-Vegetation Coverage")
        veg = data.get("vegetation_percentage", 0)
        pie_df = pd.DataFrame(
            {"Category": ["Vegetation", "Non-Vegetation"], "Percentage": [veg, 100 - veg]}
        )
        st.bar_chart(pie_df.set_index("Category"))

    with col_chart2:
        st.markdown("#### Environmental Health Breakdown")
        score = data.get("environment_score", 0)
        health_df = pd.DataFrame(
            {
                "Component": ["Vegetation Cover", "Tree Density", "O₂ Potential"],
                "Score": [min(veg * 0.5, 50), min(score * 0.3, 30), min(score * 0.2, 20)],
            }
        )
        st.bar_chart(health_df.set_index("Component"))

    # ── Species table ─────────────────────────────────────────────────────────
    species = data.get("species_detections", [])
    if species:
        st.markdown("---")
        st.markdown("### 🔬 Species Identified")
        df_sp = pd.DataFrame(
            [
                {
                    "Scientific Name": s["species_name"],
                    "Common Name": s.get("common_name") or "—",
                    "Family": s.get("family") or "—",
                    "Confidence": f"{s['confidence_score']:.1%}",
                }
                for s in sorted(species, key=lambda x: x["confidence_score"], reverse=True)
            ]
        )
        st.dataframe(df_sp, use_container_width=True, hide_index=True)
    else:
        st.info("No species identified (PlantNet API key may not be configured).")

    # ── Report download ───────────────────────────────────────────────────────
    st.markdown("---")
    if data.get("report_path"):
        st.markdown("### 📄 Download Report")
        report_url = f"{API_BASE}/analysis/{aid}/report"
        st.markdown(
            f'<a href="{report_url}" target="_blank">'
            f'<button style="background:#388e3c;color:#fff;border:none;padding:8px 20px;'
            f'border-radius:6px;cursor:pointer;font-size:1rem;">📥 Download PDF Report</button></a>',
            unsafe_allow_html=True,
        )
    else:
        st.info("Report is not yet available.")


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: History
# ═══════════════════════════════════════════════════════════════════════════════
elif page == "📋 History":
    st.title("📋 Analysis History")
    st.markdown("All past analysis runs, newest first.")
    st.markdown("---")

    page_num = st.number_input("Page", min_value=1, value=1, step=1)
    code, data = api_get("/analysis", params={"page": page_num, "page_size": 10})

    if code != 200:
        st.error(f"Could not load history: {data.get('detail', 'API error')}")
        st.stop()

    total = data.get("total", 0)
    items = data.get("items", [])

    st.caption(f"Showing page {page_num} — {total} total analyses")

    if not items:
        st.info("No analyses found. Upload a video to get started.")
        st.stop()

    for item in items:
        with st.expander(
            f"{'✅' if item['status'] == 'completed' else '❌' if item['status'] == 'failed' else '⏳'} "
            f"**{item['video_name']}** — {item.get('upload_timestamp', '')[:19]}",
            expanded=False,
        ):
            col1, col2, col3, col4 = st.columns(4)
            col1.markdown(f"**Status:** {item['status'].upper()}")
            col2.markdown(f"**Vegetation:** {item.get('vegetation_percentage') or '—'}")
            col3.markdown(f"**Eco Score:** {item.get('environment_score') or '—'}")
            col4.markdown(f"**ID:** `{item['id'][:8]}…`")

            btn_col1, btn_col2 = st.columns([1, 5])
            with btn_col1:
                if st.button("📊 View", key=f"view_{item['id']}"):
                    st.session_state["dashboard_id"] = item["id"]
                    st.info("Switch to the 📊 Results Dashboard tab to view.")

            with btn_col2:
                if item["status"] not in ("processing",):
                    if st.button("🗑️ Delete", key=f"del_{item['id']}"):
                        sc = api_delete(f"/analysis/{item['id']}")
                        if sc == 204:
                            st.success("Deleted.")
                            st.rerun()
                        else:
                            st.error(f"Delete failed (HTTP {sc})")


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: About
# ═══════════════════════════════════════════════════════════════════════════════
elif page == "ℹ️ About":
    st.title("ℹ️ About Oxy-Carbon Mapper")
    st.markdown(
        """
        ## Project Overview

        **Oxy-Carbon Mapper** is a production-ready environmental analysis platform
        built with **FastAPI**, **SQLModel**, **OpenCV**, and **Streamlit**.

        ### Tech Stack
        | Layer | Technology |
        |-------|-----------|
        | API Backend | FastAPI + Pydantic v2 |
        | Database | SQLite via SQLModel |
        | Video Processing | OpenCV (cv2) |
        | Vegetation Detection | Excess Green Index (ExG) |
        | Species Identification | PlantNet REST API |
        | PDF Reports | fpdf2 |
        | Dashboard | Streamlit |
        | Containerisation | Docker + Docker Compose |

        ### Environmental Models

        | Metric | Model |
        |--------|-------|
        | O₂ Production | Vegetated area (m²) × 5 g O₂ / m² / hour |
        | CO₂ Absorption | Tree regions × 25 m² / region × 21 kg CO₂ / tree / year |
        | Eco Score | Weighted composite of vegetation %, tree density, O₂ yield |

        > ⚠️ Environmental estimates use simplified empirical constants and are
        > intended for demonstration and educational purposes.

        ### API Endpoints
        | Method | Endpoint | Description |
        |--------|----------|-------------|
        | POST | `/api/v1/analysis/upload` | Upload video |
        | POST | `/api/v1/analysis/{id}/run` | Run pipeline |
        | GET | `/api/v1/analysis/{id}` | Get result |
        | GET | `/api/v1/analysis` | List all |
        | GET | `/api/v1/analysis/{id}/report` | Download report |
        | DELETE | `/api/v1/analysis/{id}` | Delete record |
        | GET | `/api/v1/health` | Liveness probe |
        | GET | `/api/v1/health/ready` | Readiness probe |
        """
    )
