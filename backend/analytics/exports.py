"""Safe CSV (formula-injection-protected) and ReportLab PDF analytics exports."""

from __future__ import annotations

import csv
import html
import io
from datetime import datetime, timezone
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_PRIMARY_HEX = colors.HexColor("#0F6A43")
_TEXT_HEX = colors.HexColor("#0A1F14")
_MUTED_HEX = colors.HexColor("#62766B")
_BORDER_HEX = colors.HexColor("#DCE5DF")
_RECESSED_HEX = colors.HexColor("#EEF3F0")


def sanitize_csv_cell(value: Any) -> str:
    """Escape formula-injection prefixes so spreadsheet apps never evaluate untrusted cells."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in _FORMULA_PREFIXES:
        return f"'{text}"
    return text


def build_analytics_csv(
    *,
    analytics: dict[str, Any],
    scope_label: str,
) -> bytes:
    """Render user or aggregate admin analytics into a safe UTF-8 CSV document."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    rng = analytics["range"]
    ov = analytics.get("overview") or analytics.get("predictions") or {}

    writer.writerow(["LEAFSIGHT Analytics Export", sanitize_csv_cell(scope_label)])
    writer.writerow(["Generated At (UTC)", generated_at])
    writer.writerow(["Period", sanitize_csv_cell(rng.get("label"))])
    writer.writerow(["Granularity", sanitize_csv_cell(rng.get("granularity"))])
    writer.writerow(["Disclaimer", sanitize_csv_cell(analytics.get("disclaimer"))])
    writer.writerow([])

    writer.writerow(["Summary Metric", "Value"])
    writer.writerow(["Total Predictions (Period)", ov.get("total_predictions", 0)])
    writer.writerow(["Total Predictions (All Time)", ov.get("total_all_time", 0)])
    writer.writerow(["Average Confidence", f"{ov.get('average_confidence', 0.0):.4f}"])
    writer.writerow(["Min Confidence", f"{ov.get('min_confidence', 0.0):.4f}"])
    writer.writerow(["Max Confidence", f"{ov.get('max_confidence', 0.0):.4f}"])
    writer.writerow(["Most Frequent Class", sanitize_csv_cell(ov.get("most_frequent_class") or "None")])
    writer.writerow(["Distinct Classes Detected", ov.get("distinct_classes_detected", 0)])
    writer.writerow(["Images Retained", ov.get("images_retained", 0)])
    writer.writerow(["Image Retention Rate (%)", f"{ov.get('image_retention_rate', 0.0):.1f}"])

    if "users" in analytics:
        u = analytics["users"]
        writer.writerow([])
        writer.writerow(["Platform User Metric", "Value"])
        writer.writerow(["Total Users", u.get("total_users", 0)])
        writer.writerow(["Active Users", u.get("active_users", 0)])
        writer.writerow(["Disabled Users", u.get("disabled_users", 0)])
        writer.writerow(["Verified Users", u.get("verified_users", 0)])
        writer.writerow(["New Registrations (Period)", u.get("new_in_period", 0)])

    writer.writerow([])
    writer.writerow(["Disease Class", "Count", "Percentage (%)", "Avg Confidence", "Min Confidence", "Max Confidence"])
    for item in analytics.get("disease_distribution") or []:
        writer.writerow(
            [
                sanitize_csv_cell(item["code"]),
                item["count"],
                f"{item['percentage']:.1f}",
                f"{item['average_confidence']:.4f}",
                f"{item['min_confidence']:.4f}",
                f"{item['max_confidence']:.4f}",
            ]
        )

    writer.writerow([])
    writer.writerow(["Confidence Band", "Count"])
    for band in analytics.get("confidence_bands") or []:
        writer.writerow([sanitize_csv_cell(band["label"]), band["count"]])

    series_key = "activity_series" if "activity_series" in analytics else "predictions_series"
    writer.writerow([])
    writer.writerow(["Time Bucket (UTC)", "Prediction Count"])
    for pt in analytics.get(series_key) or []:
        writer.writerow([sanitize_csv_cell(pt["bucket"]), pt["count"]])

    if "period_comparison" in analytics and analytics["period_comparison"].get("has_previous_window"):
        comp = analytics["period_comparison"]
        writer.writerow([])
        writer.writerow(["Period Comparison", "Value"])
        writer.writerow(["Previous Period Total", comp.get("previous_total", 0)])
        writer.writerow(["Count Delta", comp.get("count_delta")])
        writer.writerow(["Confidence Delta", comp.get("confidence_delta")])

    if analytics.get("insights"):
        writer.writerow([])
        writer.writerow(["Factual Insights"])
        for line in analytics["insights"]:
            writer.writerow([sanitize_csv_cell(line)])

    return buf.getvalue().encode("utf-8")


def _styled_table(rows: list[list[Any]], col_widths=None) -> Table:
    tbl = Table(rows, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), _RECESSED_HEX),
                ("TEXTCOLOR", (0, 0), (-1, 0), _TEXT_HEX),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, _BORDER_HEX),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TEXTCOLOR", (0, 1), (-1, -1), _TEXT_HEX),
            ]
        )
    )
    return tbl


def build_analytics_pdf(
    *,
    analytics: dict[str, Any],
    scope_label: str,
) -> bytes:
    """Render a clean Chlorophyll & Slate PDF summary report using ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"LEAFSIGHT Analytics Report - {scope_label}",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("Title", parent=styles["Heading1"], textColor=_TEXT_HEX, fontSize=18, spaceAfter=4)
    sub_style = ParagraphStyle("Sub", parent=styles["Normal"], textColor=_MUTED_HEX, fontSize=9, spaceAfter=10)
    h2_style = ParagraphStyle("H2", parent=styles["Heading2"], textColor=_PRIMARY_HEX, fontSize=12, spaceBefore=12, spaceAfter=6)
    body_style = ParagraphStyle("Body", parent=styles["Normal"], textColor=_TEXT_HEX, fontSize=9, leading=13)
    disc_style = ParagraphStyle("Disc", parent=styles["Normal"], textColor=_MUTED_HEX, fontSize=8, leading=11)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    rng = analytics["range"]
    ov = analytics.get("overview") or analytics.get("predictions") or {}

    story = [
        Paragraph(f"LEAFSIGHT — {scope_label}", title_style),
        Paragraph(
            f"Generated: {generated_at}  |  Period: {rng.get('label')}  |  Granularity: {rng.get('granularity')}",
            sub_style,
        ),
        Paragraph(
            "<i>Disclaimer: Model-prediction analytics derived from recorded ViT-B/16 → GRU outputs. "
            "Confidence scores are not diagnostic accuracy guarantees and counts do not represent confirmed field prevalence.</i>",
            disc_style,
        ),
        Spacer(1, 8),
        Paragraph("Summary Metrics", h2_style),
        _styled_table(
            [
                ["Metric", "Value"],
                ["Total Predictions (Period)", str(ov.get("total_predictions", 0))],
                ["Total Predictions (All Time)", str(ov.get("total_all_time", 0))],
                ["Average Confidence", f"{ov.get('average_confidence', 0.0) * 100:.2f}%"],
                ["Min / Max Confidence", f"{ov.get('min_confidence', 0.0) * 100:.1f}% / {ov.get('max_confidence', 0.0) * 100:.1f}%"],
                ["Most Frequent Class", str(ov.get("most_frequent_class") or "None")],
                ["Distinct Classes Detected", f"{ov.get('distinct_classes_detected', 0)} / 4"],
                ["Images Retained", f"{ov.get('images_retained', 0)} ({ov.get('image_retention_rate', 0.0):.1f}%)"],
            ],
            col_widths=[90 * mm, 85 * mm],
        ),
    ]

    if "users" in analytics:
        u = analytics["users"]
        story.append(Paragraph("Platform User Totals (Aggregate Only)", h2_style))
        story.append(
            _styled_table(
                [
                    ["Total Users", "Active", "Disabled", "Verified", "New in Period"],
                    [
                        str(u.get("total_users", 0)),
                        str(u.get("active_users", 0)),
                        str(u.get("disabled_users", 0)),
                        str(u.get("verified_users", 0)),
                        str(u.get("new_in_period", 0)),
                    ],
                ],
                col_widths=[35 * mm, 35 * mm, 35 * mm, 35 * mm, 35 * mm],
            )
        )

    story.append(Paragraph("4-Class Disease Distribution", h2_style))
    dist_rows = [["Class", "Count", "Share", "Avg Conf", "Min / Max"]]
    for item in analytics.get("disease_distribution") or []:
        dist_rows.append(
            [
                item["code"],
                str(item["count"]),
                f"{item['percentage']:.1f}%",
                f"{item['average_confidence'] * 100:.1f}%",
                f"{item['min_confidence'] * 100:.1f}% / {item['max_confidence'] * 100:.1f}%",
            ]
        )
    story.append(_styled_table(dist_rows, col_widths=[48 * mm, 24 * mm, 24 * mm, 34 * mm, 45 * mm]))

    story.append(Paragraph("Confidence Distribution Bands", h2_style))
    band_rows = [["Confidence Band", "Count"]]
    for b in analytics.get("confidence_bands") or []:
        band_rows.append([b["label"], str(b["count"])])
    story.append(_styled_table(band_rows, col_widths=[90 * mm, 85 * mm]))

    series_key = "activity_series" if "activity_series" in analytics else "predictions_series"
    series = analytics.get(series_key) or []
    story.append(Paragraph("Recorded Prediction Activity (UTC)", h2_style))
    if series:
        s_rows = [["Time Bucket", "Predictions"]] + [[pt["bucket"], str(pt["count"])] for pt in series[:40]]
        story.append(_styled_table(s_rows, col_widths=[90 * mm, 85 * mm]))
    else:
        story.append(Paragraph("No prediction records exist in the selected period.", body_style))

    if analytics.get("insights"):
        story.append(Paragraph("Factual Insights", h2_style))
        for line in analytics["insights"]:
            story.append(Paragraph(f"• {html.escape(str(line))}", body_style))

    doc.build(story)
    return buf.getvalue()
