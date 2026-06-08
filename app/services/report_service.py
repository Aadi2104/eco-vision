"""
app/services/report_service.py
────────────────────────────────
Generates analysis reports:
  1. Plain-text / JSON summary
  2. PDF report using fpdf2

fpdf2 is a lightweight pure-Python PDF library (no LaTeX, no Wkhtmltopdf).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from app.core.config import get_settings
from app.core.constants import REPORT_DATE_FORMAT
from app.core.exceptions import ReportGenerationError
from app.core.logger import get_logger
from app.db.models import Analysis, SpeciesDetection
from app.schemas.report import EnvironmentMetrics, ReportData, SpeciesSummary
from app.utils.file_utils import ensure_dir

logger = get_logger(__name__)
_settings = get_settings()


class ReportService:
    """Builds textual and PDF reports from a completed Analysis record."""

    def __init__(self) -> None:
        self._reports_dir = ensure_dir(_settings.reports_path)

    # ──────────────────────────────────────────────────────────────────────────

    def generate_summary(
        self,
        analysis: Analysis,
        species: list[SpeciesDetection],
    ) -> ReportData:
        """Assemble a ReportData object from the analysis DB record."""
        if analysis.vegetation_percentage is None:
            raise ReportGenerationError(
                f"Analysis {analysis.id} has no vegetation data – cannot generate summary."
            )

        metrics = EnvironmentMetrics(
            vegetation_percentage=analysis.vegetation_percentage or 0.0,
            estimated_tree_regions=analysis.estimated_tree_regions or 0,
            oxygen_estimate_g_per_hour=analysis.oxygen_estimate_g_per_hour or 0.0,
            co2_estimate_kg_per_year=analysis.co2_estimate_kg_per_year or 0.0,
            environment_score=analysis.environment_score or 0.0,
        )

        top_species = [
            SpeciesSummary(
                species_name=s.species_name,
                common_name=s.common_name,
                confidence_score=s.confidence_score,
                family=s.family,
            )
            for s in sorted(species, key=lambda x: x.confidence_score, reverse=True)[:5]
        ]

        observations = self._build_observations(metrics, top_species)

        return ReportData(
            analysis_id=analysis.id,
            video_name=analysis.video_name,
            generated_at=datetime.now(tz=timezone.utc),
            frames_processed=analysis.frames_processed or 0,
            metrics=metrics,
            top_species=top_species,
            observations=observations,
        )

    def generate_pdf_report(self, report_data: ReportData) -> Path:
        """Render *report_data* to a PDF and return its path.

        Uses fpdf2.  Falls back gracefully if fpdf2 is unavailable.
        """
        pdf_path = self._reports_dir / f"report_{report_data.analysis_id}.pdf"

        try:
            from fpdf import FPDF  # type: ignore[import-untyped]
        except ImportError:
            logger.warning("fpdf2 not installed — writing text report instead of PDF.")
            return self._write_text_report(report_data)

        try:
            pdf = FPDF()
            pdf.set_auto_page_break(auto=True, margin=15)
            pdf.add_page()

            # ── Header ──────────────────────────────────────────────────────
            pdf.set_font("Helvetica", "B", 20)
            pdf.set_fill_color(34, 139, 34)     # forest green
            pdf.set_text_color(255, 255, 255)
            pdf.cell(0, 14, "Oxy-Carbon Mapper — Analysis Report", align="C", fill=True, ln=True)
            pdf.ln(4)

            # ── Meta ─────────────────────────────────────────────────────────
            pdf.set_text_color(0, 0, 0)
            pdf.set_font("Helvetica", size=11)
            meta_lines = [
                f"Analysis ID : {report_data.analysis_id}",
                f"Video       : {report_data.video_name}",
                f"Generated   : {report_data.generated_at.strftime(REPORT_DATE_FORMAT)} UTC",
                f"Frames      : {report_data.frames_processed}",
            ]
            for line in meta_lines:
                pdf.cell(0, 8, line, ln=True)
            pdf.ln(4)

            # ── Metrics ──────────────────────────────────────────────────────
            pdf.set_font("Helvetica", "B", 14)
            pdf.cell(0, 10, "Environmental Metrics", ln=True)
            pdf.set_font("Helvetica", size=11)
            m = report_data.metrics
            rows = [
                ("Vegetation Coverage", f"{m.vegetation_percentage:.1f} %"),
                ("Est. Tree Regions", str(m.estimated_tree_regions)),
                ("O₂ Production", f"{m.oxygen_estimate_g_per_hour:.1f} g / hour"),
                ("CO₂ Absorption", f"{m.co2_estimate_kg_per_year:.1f} kg / year"),
                ("Environment Score", f"{m.environment_score:.1f} / 100"),
            ]
            col_w = [100, 80]
            pdf.set_fill_color(240, 255, 240)
            for i, (label, value) in enumerate(rows):
                fill = i % 2 == 0
                pdf.cell(col_w[0], 8, label, border=1, fill=fill)
                pdf.cell(col_w[1], 8, value, border=1, fill=fill, ln=True)
            pdf.ln(4)

            # ── Species ──────────────────────────────────────────────────────
            if report_data.top_species:
                pdf.set_font("Helvetica", "B", 14)
                pdf.cell(0, 10, "Top Identified Species", ln=True)
                pdf.set_font("Helvetica", "B", 10)
                pdf.cell(80, 8, "Scientific Name", border=1)
                pdf.cell(50, 8, "Common Name", border=1)
                pdf.cell(30, 8, "Confidence", border=1, ln=True)
                pdf.set_font("Helvetica", size=10)
                for i, sp in enumerate(report_data.top_species):
                    fill = i % 2 == 0
                    pdf.set_fill_color(240, 255, 240)
                    pdf.cell(80, 8, sp.species_name[:40], border=1, fill=fill)
                    pdf.cell(50, 8, (sp.common_name or "—")[:25], border=1, fill=fill)
                    pdf.cell(30, 8, f"{sp.confidence_score:.1%}", border=1, fill=fill, ln=True)
                pdf.ln(4)

            # ── Observations ─────────────────────────────────────────────────
            pdf.set_font("Helvetica", "B", 14)
            pdf.cell(0, 10, "Observations", ln=True)
            pdf.set_font("Helvetica", size=11)
            for obs in report_data.observations:
                pdf.multi_cell(0, 7, f"• {obs}")
            pdf.ln(4)

            # ── Footer ───────────────────────────────────────────────────────
            pdf.set_y(-20)
            pdf.set_font("Helvetica", "I", 9)
            pdf.set_text_color(120, 120, 120)
            pdf.cell(0, 10, "Generated by Oxy-Carbon Mapper — environmental data for demonstration purposes only.", align="C")

            pdf.output(str(pdf_path))
            logger.info("PDF report written: %s", pdf_path)
            return pdf_path

        except Exception as exc:
            raise ReportGenerationError(f"PDF generation failed: {exc}") from exc

    # ──────────────────────────────────────────────────────────────────────────
    # Helpers
    # ──────────────────────────────────────────────────────────────────────────

    def _build_observations(
        self, metrics: EnvironmentMetrics, species: list[SpeciesSummary]
    ) -> list[str]:
        obs: list[str] = []

        cov = metrics.vegetation_percentage
        if cov >= 60:
            obs.append(f"Excellent vegetation coverage ({cov:.1f}%). The area demonstrates a healthy green ecosystem.")
        elif cov >= 30:
            obs.append(f"Moderate vegetation coverage ({cov:.1f}%). Ecosystem is functional but has room for improvement.")
        else:
            obs.append(f"Low vegetation coverage ({cov:.1f}%). Consider reforestation or conservation efforts.")

        trees = metrics.estimated_tree_regions
        obs.append(
            f"Approximately {trees} distinct tree canopy region(s) were detected across sampled frames."
        )
        obs.append(
            f"Estimated oxygen production: {metrics.oxygen_estimate_g_per_hour:.1f} g/hour, "
            f"supporting the immediate local atmosphere."
        )
        obs.append(
            f"Estimated annual CO₂ absorption: {metrics.co2_estimate_kg_per_year:.1f} kg/year, "
            f"contributing to regional carbon sequestration."
        )

        score = metrics.environment_score
        if score >= 70:
            obs.append(f"Environment health score: {score:.1f}/100 — Excellent.")
        elif score >= 40:
            obs.append(f"Environment health score: {score:.1f}/100 — Moderate.")
        else:
            obs.append(f"Environment health score: {score:.1f}/100 — Needs attention.")

        if species:
            sp_names = ", ".join(s.species_name for s in species[:3])
            obs.append(f"Dominant species detected: {sp_names}.")

        return obs

    def _write_text_report(self, report_data: ReportData) -> Path:
        """Fallback: write a plain-text report when fpdf2 is unavailable."""
        txt_path = self._reports_dir / f"report_{report_data.analysis_id}.txt"
        lines = [
            "=" * 60,
            "OXY-CARBON MAPPER — ANALYSIS REPORT",
            "=" * 60,
            f"Analysis ID : {report_data.analysis_id}",
            f"Video       : {report_data.video_name}",
            f"Generated   : {report_data.generated_at.strftime(REPORT_DATE_FORMAT)} UTC",
            f"Frames      : {report_data.frames_processed}",
            "",
            "ENVIRONMENTAL METRICS",
            "-" * 40,
            f"Vegetation Coverage : {report_data.metrics.vegetation_percentage:.1f} %",
            f"Tree Regions        : {report_data.metrics.estimated_tree_regions}",
            f"O₂ Production       : {report_data.metrics.oxygen_estimate_g_per_hour:.1f} g/hr",
            f"CO₂ Absorption      : {report_data.metrics.co2_estimate_kg_per_year:.1f} kg/yr",
            f"Environment Score   : {report_data.metrics.environment_score:.1f}/100",
            "",
            "OBSERVATIONS",
            "-" * 40,
        ]
        lines += [f"• {obs}" for obs in report_data.observations]
        txt_path.write_text("\n".join(lines), encoding="utf-8")
        return txt_path
