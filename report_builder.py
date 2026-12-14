"""Report building for TRAFFIX: summaries plus a PDF export.

This file contains no Streamlit code, so it can also be tested on its own.
The PDF needs reportlab (py -m pip install reportlab). It is imported only when
a PDF is built, so the rest of the app works without it.
"""
from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape

PEAK_HOURS_COUNT = 4  # the busiest hours treated as "peak", same rule as Peak Hour Analysis


def fmt_hour(h):
    return f"{(h % 12) or 12} {'AM' if h < 12 else 'PM'}"


def fmt_time(iso_text):
    return datetime.fromisoformat(iso_text).strftime("%d %b %Y, %I:%M %p")


def breakdown_text(breakdown):
    return ", ".join(f"{name.title()}: {count}" for name, count in breakdown.items()) or "No vehicles"


# ======================= summaries =======================
def summarise_readings(readings):
    """readings: list of dicts from location_store.list_detections (newest first)."""
    per_location = {}
    types = {}
    totals = []
    for r in readings:
        entry = per_location.setdefault(r["location_name"], {"totals": [], "last": ""})
        entry["totals"].append(r["total"])
        entry["last"] = max(entry["last"], r["recorded_at"])
        totals.append(r["total"])
        for name, n in r["breakdown"].items():
            types[name] = types.get(name, 0) + int(n)

    locations = [
        {
            "name": name,
            "readings": len(e["totals"]),
            "avg": sum(e["totals"]) / len(e["totals"]),
            "peak": max(e["totals"]),
            "last": e["last"],
        }
        for name, e in sorted(per_location.items())
    ]
    return {
        "count": len(totals),
        "avg": (sum(totals) / len(totals)) if totals else 0.0,
        "peak": max(totals) if totals else 0,
        "locations": locations,
        "types": dict(sorted(types.items(), key=lambda kv: -kv[1])),
        "recent": readings[:25],
    }


def historical_summary(df):
    """df: the Metro Interstate frame with date_time, hour, traffic_volume and density columns."""
    hourly = df.groupby("hour")["traffic_volume"].mean().sort_index()
    peak_hours = hourly.nlargest(PEAK_HOURS_COUNT).index.tolist()
    is_peak = df["hour"].isin(peak_hours)
    is_weekend = df["date_time"].dt.dayofweek >= 5
    density = df["density"].value_counts(sort=False)

    def mean_or_zero(series):
        return float(series.mean()) if len(series) else 0.0

    return {
        "records": int(len(df)),
        "start": df["date_time"].min(),
        "end": df["date_time"].max(),
        "peak_hour": int(hourly.idxmax()),
        "peak_hour_avg": float(hourly.max()),
        "peak_hours": [int(h) for h in peak_hours],
        "peak_avg": mean_or_zero(df.loc[is_peak, "traffic_volume"]),
        "offpeak_avg": mean_or_zero(df.loc[~is_peak, "traffic_volume"]),
        "weekday_avg": mean_or_zero(df.loc[~is_weekend, "traffic_volume"]),
        "weekend_avg": mean_or_zero(df.loc[is_weekend, "traffic_volume"]),
        "hourly": [(int(h), float(v)) for h, v in hourly.items()],
        "density": {str(k): int(v) for k, v in density.items()},
    }


# ======================= PDF =======================
def build_pdf(generated_by, filters, camera, historical=None):
    """Return the report as PDF bytes. Raises ImportError if reportlab is missing."""
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    navy = colors.HexColor("#1e3a8a")
    blue = colors.HexColor("#2563eb")
    orange = colors.HexColor("#f97316")
    ink = colors.HexColor("#334155")

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("t", parent=styles["Title"], fontSize=21, alignment=0,
                                 textColor=colors.HexColor("#0f172a"), spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=13,
                        textColor=colors.HexColor("#1d4ed8"), spaceBefore=14, spaceAfter=6)
    body = ParagraphStyle("b", parent=styles["BodyText"], fontSize=9, leading=13, textColor=ink)
    small = ParagraphStyle("s", parent=body, fontSize=8, leading=11, textColor=colors.HexColor("#64748b"))
    cell = ParagraphStyle("c", parent=body, fontSize=8, leading=10)
    head = ParagraphStyle("h", parent=cell, textColor=colors.white, fontName="Helvetica-Bold")

    page_width = A4[0] - 80  # 40 pt margins

    def table(rows, widths):
        data = [
            [Paragraph(escape(str(c)), head if i == 0 else cell) for c in row]
            for i, row in enumerate(rows)
        ]
        t = Table(data, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), navy),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        return t

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(40, 24, "TRAFFIX - Intelligent Traffic Density Prediction & Congestion Monitoring")
        canvas.drawRightString(A4[0] - 40, 24, f"Page {doc.page}")
        canvas.restoreState()

    story = [
        Paragraph("TRAFFIX Traffic Report", title_style),
        Paragraph(
            f"Generated {datetime.now():%d %b %Y, %I:%M %p} by {escape(str(generated_by) or 'unknown')}",
            small,
        ),
        Paragraph(escape(filters), small),
    ]

    # ---- camera readings ----
    story += [
        Paragraph("Camera Readings", h2),
        Paragraph(
            "Readings come from the Vehicle Detection page. Each reading is the number of vehicles "
            "in view at one moment. It is not hourly volume, and the same vehicle can appear in "
            "several readings.",
            body,
        ),
        Spacer(1, 6),
    ]
    if camera["count"] == 0:
        story.append(Paragraph("No camera readings match the selected filters.", body))
    else:
        story.append(table(
            [
                ["Metric", "Value"],
                ["Readings", f"{camera['count']:,}"],
                ["Locations reporting", f"{len(camera['locations']):,}"],
                ["Average vehicles per reading", f"{camera['avg']:.1f}"],
                ["Peak reading", f"{camera['peak']:,}"],
            ],
            [300, page_width - 300],
        ))
        story += [Paragraph("By Location", h2), table(
            [["Location", "Readings", "Avg vehicles", "Peak", "Last reading"]]
            + [
                [l["name"], f"{l['readings']:,}", f"{l['avg']:.1f}", f"{l['peak']:,}", fmt_time(l["last"])]
                for l in camera["locations"]
            ],
            [170, 60, 80, 60, page_width - 370],
        )]
        if camera["types"]:
            story += [
                Paragraph("Vehicle Types", h2),
                table(
                    [["Vehicle type", "Total detected"]]
                    + [[name.title(), f"{n:,}"] for name, n in camera["types"].items()],
                    [250, page_width - 250],
                ),
                Spacer(1, 4),
                Paragraph("Totals add up the counts from every reading, so one vehicle can be counted "
                          "more than once.", small),
            ]
        shown = len(camera["recent"])
        story += [
            Paragraph("Most Recent Readings", h2),
            table(
                [["Date / time", "Location", "Source", "Vehicles", "By type"]]
                + [
                    [fmt_time(r["recorded_at"]), r["location_name"], r["source"].title(),
                     f"{r['total']:,}", breakdown_text(r["breakdown"])]
                    for r in camera["recent"]
                ],
                [100, 105, 55, 55, page_width - 315],
            ),
        ]
        if camera["count"] > shown:
            story += [Spacer(1, 4), Paragraph(
                f"Showing {shown} of {camera['count']:,} readings. Download the CSV for all of them.", small)]

    # ---- historical dataset ----
    if historical:
        story += [
            Paragraph("Historical Dataset (Metro Interstate)", h2),
            Paragraph(
                "These figures describe the historical Metro Interstate dataset used to train the "
                "model. They are not live traffic and do not depend on the camera filters above.",
                body,
            ),
            Spacer(1, 6),
            table(
                [
                    ["Metric", "Value"],
                    ["Records analysed", f"{historical['records']:,}"],
                    ["Period", f"{historical['start']:%b %Y} to {historical['end']:%b %Y}"],
                    ["Busiest hour", f"{fmt_hour(historical['peak_hour'])} "
                                     f"({historical['peak_hour_avg']:,.0f} vehicles/hour on average)"],
                    ["Peak hours (4 busiest) average", f"{historical['peak_avg']:,.0f} vehicles/hour"],
                    ["Off-peak average", f"{historical['offpeak_avg']:,.0f} vehicles/hour"],
                    ["Weekday average", f"{historical['weekday_avg']:,.0f} vehicles/hour"],
                    ["Weekend average", f"{historical['weekend_avg']:,.0f} vehicles/hour"],
                ],
                [220, page_width - 220],
            ),
            Paragraph("Average Traffic by Hour of Day", h2),
        ]

        drawing = Drawing(page_width, 170)
        chart = VerticalBarChart()
        chart.x, chart.y, chart.width, chart.height = 40, 28, page_width - 55, 125
        hours = [h for h, _ in historical["hourly"]]
        chart.data = [[round(v) for _, v in historical["hourly"]]]
        chart.categoryAxis.categoryNames = [str(h) for h in hours]
        chart.categoryAxis.labels.fontSize = 7
        chart.valueAxis.labels.fontSize = 7
        chart.valueAxis.valueMin = 0
        chart.bars[0].fillColor = blue
        chart.bars[0].strokeColor = None
        for i, h in enumerate(hours):
            if h in historical["peak_hours"]:
                chart.bars[(0, i)].fillColor = orange
                chart.bars[(0, i)].strokeColor = None
        drawing.add(chart)
        story += [
            drawing,
            Paragraph("Hour of day (24-hour clock). Orange bars are the four busiest hours.", small),
        ]

        total_hours = sum(historical["density"].values()) or 1
        story.append(KeepTogether([
            Paragraph("Traffic Density Distribution", h2),
            table(
                [["Density class", "Hours", "Share"]]
                + [[name, f"{n:,}", f"{n / total_hours:.1%}"] for name, n in historical["density"].items()],
                [200, 120, page_width - 320],
            ),
        ]))

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=44,
        title="TRAFFIX Traffic Report", author="TRAFFIX",
    )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
