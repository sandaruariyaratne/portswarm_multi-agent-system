"""Build an editorial, concise 11-slide PortSwarm_Presentation.pptx with real UI screenshots."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Iterable

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls
from pptx.util import Inches, Pt

# --- Palette (from PortSwarm_Presentation_Brief.md) ---
NAVY = RGBColor(0x0F, 0x17, 0x2A)       # Dark slide bg & primary headings
NAVY_SOFT = RGBColor(0x1E, 0x29, 0x3B)  # Subtle dark panel
BLUE = RGBColor(0x02, 0x84, 0xC7)       # MAS / primary accent
BLUE_TINT = RGBColor(0xE0, 0xF2, 0xFE)  # Light MAS table tint
SLATE = RGBColor(0x64, 0x74, 0x8B)      # FCFS baseline
SLATE_TINT = RGBColor(0xF1, 0xF5, 0xF9) # Light FCFS tint
TEAL = RGBColor(0x0D, 0x94, 0x88)       # Berths
YELLOW = RGBColor(0xEA, 0xB3, 0x08)     # Cranes
PURPLE = RGBColor(0x93, 0x33, 0xEA)     # Port Authority / INFORM
AMBER = RGBColor(0xF5, 0x9E, 0x0B)      # Warnings
RED = RGBColor(0xDC, 0x26, 0x26)        # Failures / drops
GREEN = RGBColor(0x16, 0xA3, 0x4A)      # Accept / OK
BG_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)   # Light slide background
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BODY_INK = RGBColor(0x33, 0x41, 0x55)
MUTED_INK = RGBColor(0x64, 0x74, 0x8B)
HAIRLINE = RGBColor(0xCB, 0xD5, 0xE1)
LIGHT_TEXT = RGBColor(0xCB, 0xD5, 0xE1)

FONT = "Helvetica Neue"
SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)


def set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def set_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


def add_line(slide, x1: float, y1: float, x2: float, y2: float, color: RGBColor = HAIRLINE, pt: float = 0.75):
    conn = slide.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    conn.line.color.rgb = color
    conn.line.width = Pt(pt)
    return conn


def add_rect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill: RGBColor | None = WHITE,
    line: RGBColor | None = None,
    pt: float = 0.75,
    rounded: bool = False,
):
    shp_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shp_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded and hasattr(shp, "adjustments") and len(shp.adjustments) > 0:
        shp.adjustments[0] = 0.06
    if fill is not None:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    else:
        shp.fill.background()
    if line is not None:
        shp.line.color.rgb = line
        shp.line.width = Pt(pt)
    else:
        shp.line.fill.background()
    return shp


def add_text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    size: int = 16,
    bold: bool = False,
    color: RGBColor = NAVY,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    return tb


def add_points(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    items: Iterable[tuple[str, str]],
    size: int = 16,
    color: RGBColor = BODY_INK,
    lead_color: RGBColor = NAVY,
    dot_color: RGBColor = BLUE,
    space_after: int = 10,
) -> None:
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    for idx, (lead, rest) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        d = p.add_run()
        d.text = "—  "
        d.font.name = FONT
        d.font.size = Pt(size)
        d.font.bold = True
        d.font.color.rgb = dot_color
        if lead:
            rl = p.add_run()
            rl.text = lead + " "
            rl.font.name = FONT
            rl.font.size = Pt(size)
            rl.font.bold = True
            rl.font.color.rgb = lead_color
        rr = p.add_run()
        rr.text = rest
        rr.font.name = FONT
        rr.font.size = Pt(size)
        rr.font.color.rgb = color


def add_pill(slide, x: float, y: float, text: str, color: RGBColor, size: int = 13) -> float:
    w = max(1.25, 0.115 * len(text) + 0.38)
    pill = add_rect(slide, x, y, w, 0.34, fill=color, line=None, rounded=True)
    pill.adjustments[0] = 0.5
    tf = pill.text_frame
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = WHITE
    return w


def add_header(
    slide,
    title: str,
    tag: tuple[str, RGBColor] | None,
    subtitle: str | None = None,
    num: str = "",
) -> None:
    set_bg(slide, BG_LIGHT)
    add_text(slide, 0.7, 0.34, 9.6, 0.55, title, size=30, bold=True, color=NAVY)
    if subtitle:
        add_text(slide, 0.7, 0.88, 10.6, 0.34, subtitle, size=15, color=MUTED_INK)
    if tag:
        lbl, col = tag
        w = max(1.3, 0.12 * len(lbl) + 0.4)
        add_pill(slide, 12.63 - w, 0.42, lbl, col, size=14)
    add_line(slide, 0.7, 1.28, 12.63, 1.28, color=HAIRLINE, pt=0.75)
    if num:
        add_text(
            slide,
            0.7,
            7.08,
            4.0,
            0.28,
            "PortSwarm",
            size=14,
            color=MUTED_INK,
        )
        add_text(
            slide,
            11.4,
            7.08,
            1.23,
            0.28,
            f"{num} / 12",
            size=14,
            color=MUTED_INK,
            align=PP_ALIGN.RIGHT,
        )


# Crop boxes (pixels in the 3840x2160 screenshots) so each image shows only the relevant panel
CROPS: dict[str, tuple[str, tuple[int, int, int, int]]] = {
    "crop_port_map.png": ("shot_port_map.png", (511, 671, 2377, 1475)),
    "crop_message_log.png": ("shot_message_flights.png", (2414, 671, 3326, 1440)),
    "crop_interaction_graph.png": ("shot_interaction_graph.png", (1237, 730, 2622, 2153)),
    "crop_agent_inspector.png": ("shot_agent_inspector.png", (2399, 589, 3311, 1490)),
    "crop_split_replay_e2.png": ("shot_split_replay_e2.png", (522, 700, 3285, 1180)),
    "crop_storm.png": ("shot_storm.png", (511, 671, 2377, 1475)),
}


def make_crops() -> None:
    out_dir = Path("screenshots/crops")
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, (src, box) in CROPS.items():
        src_path = Path("screenshots") / src
        if src_path.exists():
            with Image.open(src_path) as im:
                im.crop(box).save(out_dir / name)


def find_asset(filename: str) -> Path | None:
    for folder in (Path("screenshots/crops"), Path("screenshots"), Path("analysis/figures"), Path(".")):
        p = folder / filename
        if p.exists():
            return p
    return None


def add_picture_fit(
    slide,
    filename: str,
    x: float,
    y: float,
    w: float,
    h: float,
    caption: str = "",
    dark: bool = False,
) -> None:
    p = find_asset(filename)
    if p is None:
        box = add_rect(
            slide,
            x,
            y,
            w,
            h,
            fill=NAVY_SOFT if dark else SLATE_TINT,
            line=BLUE if dark else HAIRLINE,
            pt=1.0,
        )
        box.line.dash_style = 4
        add_text(
            slide,
            x + 0.2,
            y + h * 0.4,
            w - 0.4,
            0.4,
            f"[Missing screenshot: {filename}]",
            size=15,
            bold=True,
            color=WHITE if dark else BLUE,
            align=PP_ALIGN.CENTER,
        )
        return

    # Subtle clean frame around visual
    add_rect(slide, x, y, w, h, fill=NAVY_SOFT if dark else WHITE, line=HAIRLINE if not dark else BLUE, pt=0.75)
    pad = 0.06
    avail_w = w - 2 * pad
    avail_h = h - 2 * pad - (0.30 if caption else 0.0)
    with Image.open(p) as im:
        iw, ih = im.size
    ratio = min(avail_w / iw, avail_h / ih)
    pw = iw * ratio
    ph = ih * ratio
    px = x + pad + (avail_w - pw) / 2
    py = y + pad + (avail_h - ph) / 2
    slide.shapes.add_picture(str(p), Inches(px), Inches(py), width=Inches(pw), height=Inches(ph))
    if caption:
        add_text(
            slide,
            x + 0.1,
            y + h - 0.30,
            w - 0.2,
            0.26,
            caption,
            size=14,
            color=LIGHT_TEXT if dark else MUTED_INK,
            align=PP_ALIGN.CENTER,
        )


def set_clean_cell_borders(cell, bottom_hex: str = "E2E8F0") -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        for old in tcPr.findall(f"{{http://schemas.openxmlformats.org/drawingml/2006/main}}{tag[2:]}"):
            tcPr.remove(old)
    tcPr.append(parse_xml(f'<a:lnL {nsdecls("a")} w="0"><a:noFill/></a:lnL>'))
    tcPr.append(parse_xml(f'<a:lnR {nsdecls("a")} w="0"><a:noFill/></a:lnR>'))
    tcPr.append(parse_xml(f'<a:lnT {nsdecls("a")} w="0"><a:noFill/></a:lnT>'))
    tcPr.append(
        parse_xml(
            f'<a:lnB {nsdecls("a")} w="9525"><a:solidFill><a:srgbClr val="{bottom_hex}"/></a:solidFill></a:lnB>'
        )
    )


def style_clean_cell(
    cell,
    text: str,
    size: int = 14,
    bold: bool = False,
    color: RGBColor = NAVY,
    fill: RGBColor = WHITE,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    bottom_hex: str = "E2E8F0",
) -> None:
    cell.fill.solid()
    cell.fill.fore_color.rgb = fill
    set_clean_cell_borders(cell, bottom_hex=bottom_hex)
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(0.08)
    cell.margin_right = Inches(0.08)
    cell.margin_top = Inches(0.03)
    cell.margin_bottom = Inches(0.03)
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color


def _fix_keynote_notes_master(pptx_path: Path) -> None:
    tmp_path = pptx_path.with_suffix(".tmp.pptx")
    with zipfile.ZipFile(pptx_path, "r") as zin, zipfile.ZipFile(
        tmp_path, "w", zipfile.ZIP_DEFLATED
    ) as zout:
        rels = zin.read("ppt/_rels/presentation.xml.rels").decode("utf-8")
        match = re.search(r'Id="(rId\d+)"[^>]*notesMaster', rels)
        rid = match.group(1) if match else ""
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "ppt/presentation.xml" and rid:
                txt = data.decode("utf-8")
                if "<p:notesMasterIdLst" not in txt:
                    txt = txt.replace(
                        "</p:sldMasterIdLst>",
                        f'</p:sldMasterIdLst><p:notesMasterIdLst><p:notesMasterId r:id="{rid}"/></p:notesMasterIdLst>',
                    )
                    data = txt.encode("utf-8")
            zout.writestr(item, data)
    tmp_path.replace(pptx_path)


def build_deck(output_path: str = "PortSwarm_Presentation.pptx") -> Path:
    make_crops()
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1 — Title (Dark Editorial Split)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, NAVY)
    add_text(s1, 0.75, 0.75, 5.2, 0.35, "CM 3630 · MULTI-AGENT SYSTEMS", size=14, bold=True, color=BLUE)
    add_text(s1, 0.75, 1.25, 5.4, 0.95, "PortSwarm", size=50, bold=True, color=WHITE)
    add_text(
        s1,
        0.75,
        2.25,
        5.3,
        0.75,
        "Container Port Operations Simulation\nPort of Colombo Model",
        size=20,
        color=LIGHT_TEXT,
    )
    add_line(s1, 0.75, 3.25, 2.2, 3.25, color=BLUE, pt=2.5)
    add_text(
        s1,
        0.75,
        3.55,
        5.3,
        1.45,
        "Local decisions and ACL messages match a central FCFS scheduler on wait and throughput — and recover faster after crane failures and storms.",
        size=17,
        color=WHITE,
    )
    add_text(
        s1,
        0.75,
        6.15,
        5.4,
        0.7,
        "Y S D Ariyarathna  ·  Index: 235507G",
        size=16,
        bold=True,
        color=LIGHT_TEXT,
    )

    add_picture_fit(
        s1,
        "crop_port_map.png",
        6.35,
        1.85,
        6.3,
        3.35,
        caption="PortSwarm simulation — 6 berths, 16 quay cranes, ships & trucks",
        dark=True,
    )
    set_notes(
        s1,
        "PortSwarm simulates a week of container operations at a port like Colombo. "
        "Ships, berths, cranes and trucks are agents that decide locally and coordinate only by messages.",
    )

    # =========================================================================
    # SLIDE 2 — Complex Problem & Why MAS
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header(
        s2,
        "Why a port needs a multi-agent system",
        ("Complex System", BLUE),
        "One central schedule breaks easily under stochastic arrivals and disruptions.",
        "2",
    )

    # Left open column: Complex system traits
    add_text(s2, 0.7, 1.55, 5.5, 0.38, "A Port as a Complex System", size=20, bold=True, color=NAVY)
    add_points(
        s2,
        0.7,
        2.10,
        5.5,
        3.6,
        [
            ("Interconnected:", "Ship delays ripple to berths, cranes, and trucks."),
            ("Distributed:", "6 berths, 16 cranes, up to 40 trucks, ~57 ships/week."),
            ("Dynamic:", "Poisson arrivals with shifting berth availability."),
            ("Uncertain:", "Crane breakdowns, storms, unexpected arrivals."),
        ],
        size=16,
        space_after=14,
    )

    add_line(s2, 6.55, 1.55, 6.55, 5.7, color=HAIRLINE, pt=0.75)

    # Right open column: FCFS vs MAS
    add_text(s2, 6.95, 1.55, 5.6, 0.38, "Centralised FCFS vs. PortSwarm", size=20, bold=True, color=NAVY)
    add_points(
        s2,
        6.95,
        2.10,
        5.6,
        1.75,
        [
            ("FCFS Baseline:", "Global arrival queue; fixed cranes never rebalance."),
        ],
        size=16,
        dot_color=SLATE,
        lead_color=SLATE,
        space_after=10,
    )
    add_points(
        s2,
        6.95,
        2.82,
        5.6,
        2.3,
        [
            ("PortSwarm MAS:", "Local beliefs, Contract-Net bids, self-organising cranes."),
            ("No global optimiser:", "All coordination strictly through messages."),
        ],
        size=16,
        dot_color=BLUE,
        lead_color=BLUE,
        space_after=12,
    )

    # Minimal bottom strip
    add_line(s2, 0.7, 6.05, 12.63, 6.05, color=BLUE, pt=1.0)
    add_text(
        s2,
        0.7,
        6.18,
        11.93,
        0.4,
        "Fair Comparison: Identical ships, seed, and disruptions across MAS and FCFS — only coordination differs.",
        size=16,
        bold=True,
        color=NAVY,
    )
    set_notes(
        s2,
        "Explain port terms once: berth (quay slot), quay crane (gantry crane on rail), anchorage (waiting area), "
        "mainline (large ship), feeder (smaller regional ship).",
    )

    # =========================================================================
    # SLIDE 3 — Agents & Architecture
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header(
        s3,
        "Agents in PortSwarm",
        ("MAS Architecture", BLUE),
        "Request, resource, and coordinator roles — each acting strictly on local beliefs.",
        "3",
    )

    tbl3 = s3.shapes.add_table(6, 4, Inches(0.7), Inches(1.60), Inches(11.93), Inches(4.25)).table
    for ci, cw in enumerate([2.1, 2.2, 2.5, 5.13]):
        tbl3.columns[ci].width = Inches(cw)

    for ci, h_txt in enumerate(["Agent", "Role", "Type", "Local Goal"]):
        style_clean_cell(tbl3.cell(0, ci), h_txt, size=15, bold=True, color=MUTED_INK, fill=BG_LIGHT, bottom_hex="0F172A")

    agent_rows = [
        ("Ship", "Request", "Utility-based", "Berth early & finish before deadline", BLUE),
        ("Berth", "Resource", "Goal-based", "Maximise utilisation without double-booking", TEAL),
        ("Quay Crane", "Resource", "Goal-based / reactive", "Maximise moves/h; rebalance on failure", YELLOW),
        ("Truck", "Resource", "Model-based reflex", "Minimise empty trips & turnaround", AMBER),
        ("Port Authority", "Coordinator", "Coordinator", "Directory, weather, monitoring, tie-breaks (never schedules)", PURPLE),
    ]
    for ri, (ag, rl, tp, gl, col) in enumerate(agent_rows, start=1):
        style_clean_cell(tbl3.cell(ri, 0), ag, size=16, bold=True, color=col if col != YELLOW else NAVY)
        style_clean_cell(tbl3.cell(ri, 1), rl, size=15, color=BODY_INK)
        style_clean_cell(tbl3.cell(ri, 2), tp, size=15, color=BODY_INK)
        style_clean_cell(tbl3.cell(ri, 3), gl, size=15, bold=(ag == "Port Authority"), color=NAVY if ag == "Port Authority" else BODY_INK)

    add_line(s3, 0.7, 6.15, 12.63, 6.15, color=BLUE, pt=1.0)
    add_text(
        s3,
        0.7,
        6.28,
        11.93,
        0.38,
        "Shared port ontology (port-ontology-v1) + private agent beliefs — zero central scheduling.",
        size=16,
        bold=True,
        color=NAVY,
    )
    set_notes(
        s3,
        "Port Authority is strictly a directory facilitator, weather broadcaster, deadline monitor, and tie-breaker. "
        "It never schedules berths, cranes, or trucks.",
    )

    # =========================================================================
    # SLIDE 4 — Essential & Resulting MAS Features
    # =========================================================================
    s4_feat = prs.slides.add_slide(blank)
    add_header(
        s4_feat,
        "Essential & resulting MAS features",
        ("MAS Theory", BLUE),
        "Three essential mechanisms give rise to four resulting system properties in PortSwarm.",
        "4",
    )

    tbl_ess = s4_feat.shapes.add_table(4, 2, Inches(0.7), Inches(1.45), Inches(11.93), Inches(2.05)).table
    tbl_ess.columns[0].width = Inches(3.2)
    tbl_ess.columns[1].width = Inches(8.73)
    for ci, (ht, hc) in enumerate([("Essential feature", BLUE), ("How PortSwarm shows it", MUTED_INK)]):
        style_clean_cell(tbl_ess.cell(0, ci), ht, size=15, bold=True, color=hc, fill=BG_LIGHT, bottom_hex="0284C7")

    essential_rows = [
        ("Communication", "FIPA-ACL (CFP, PROPOSE, INFORM), broadcasts & shared truck Blackboard"),
        ("Coordination", "Contract-Net berth & crane allocation; Port Authority tie-breaks & directory"),
        ("Negotiation", "Ships relax deadlines & cranes over 3 rounds and re-bid free berths"),
    ]
    for ri, (feat, ex) in enumerate(essential_rows, start=1):
        style_clean_cell(tbl_ess.cell(ri, 0), feat, size=16, bold=True, color=BLUE)
        style_clean_cell(tbl_ess.cell(ri, 1), ex, size=15, color=NAVY, fill=BLUE_TINT)

    add_text(
        s4_feat,
        0.7,
        3.66,
        11.93,
        0.34,
        "Through these three essential features, the following four resulting features arise:",
        size=16,
        bold=True,
        color=NAVY,
    )

    tbl_res = s4_feat.shapes.add_table(5, 2, Inches(0.7), Inches(4.08), Inches(11.93), Inches(2.70)).table
    tbl_res.columns[0].width = Inches(3.2)
    tbl_res.columns[1].width = Inches(8.73)
    for ci, (ht, hc) in enumerate([("Resulting feature", TEAL), ("How PortSwarm shows it", MUTED_INK)]):
        style_clean_cell(tbl_res.cell(0, ci), ht, size=15, bold=True, color=hc, fill=BG_LIGHT, bottom_hex="0D9488")

    resulting_rows = [
        ("Butterfly effect", "6-h storm shifts departures of 28 ships not in port during it (E3)"),
        ("Emergent properties", "Unscripted crane sharing (~10 rebalances) & berth switches (~1/run) (E4)"),
        ("Self-organisation", "Neighbouring cranes cover failed berths with zero central control (E2)"),
        ("Adaptation", "Cranes halt in storms; ships re-bid early slots; trucks slow in congestion (E5)"),
    ]
    for ri, (feat, ex) in enumerate(resulting_rows, start=1):
        style_clean_cell(tbl_res.cell(ri, 0), feat, size=16, bold=True, color=TEAL)
        style_clean_cell(tbl_res.cell(ri, 1), ex, size=15, color=NAVY, fill=SLATE_TINT)

    set_notes(
        s4_feat,
        "Connect directly to CM 3630 theory: Communication, Coordination, and Negotiation are the three essential features of an MAS; "
        "from their interaction arise the four resulting properties (butterfly effect, emergence, self-organisation, and adaptation), each measured in PortSwarm.",
    )

    # =========================================================================
    # SLIDE 4 — Communication: Three Styles
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header(
        s4,
        "Three styles of communication",
        ("FIPA-ACL", PURPLE),
        "Direct peer-to-peer flights, broadcasts, and indirect blackboard coordination.",
        "5",
    )

    styles4 = [
        ("1. Peer-to-peer", "Contract-Net: CFP → PROPOSE", BLUE),
        ("2. Broadcast", "Storm alerts & crane-help requests", PURPLE),
        ("3. Blackboard", "Cranes post jobs; trucks claim indirectly", AMBER),
    ]
    for idx, (sh, sd, col) in enumerate(styles4):
        sx = 0.7 + idx * 4.08
        add_text(s4, sx, 1.44, 3.8, 0.34, sh, size=17, bold=True, color=col)
        add_text(s4, sx, 1.78, 3.8, 0.42, sd, size=14, color=BODY_INK)

    add_picture_fit(
        s4,
        "crop_message_log.png",
        0.7,
        2.32,
        6.0,
        4.15,
        caption="Message log: every interaction is a performative",
    )
    add_picture_fit(
        s4,
        "crop_interaction_graph.png",
        6.9,
        2.32,
        5.73,
        4.15,
        caption="Interaction graph: dashed = via blackboard",
    )

    # Minimal legend line
    legend = [("cfp", SLATE), ("propose", BLUE), ("accept", GREEN), ("reject", MUTED_INK), ("request", AMBER), ("failure", RED), ("inform", PURPLE)]
    lx = 1.3
    for lbl, col in legend:
        dot = s4.shapes.add_shape(MSO_SHAPE.OVAL, Inches(lx), Inches(6.66), Inches(0.14), Inches(0.14))
        dot.fill.solid()
        dot.fill.fore_color.rgb = col
        dot.line.fill.background()
        add_text(s4, lx + 0.18, 6.58, 1.2, 0.3, lbl, size=14, color=BODY_INK)
        lx += 1.56
    set_notes(
        s4,
        "Cranes and trucks never send direct messages to each other — all truck coordination happens via the shared Blackboard.",
    )

    # =========================================================================
    # SLIDE 5 — Negotiation & Keeping It a Real MAS
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header(
        s5,
        "Contract-Net negotiation & isolation rules",
        ("Contract-Net", BLUE),
        "Local utility scoring, constraint relaxation, and verified agent autonomy.",
        "6",
    )

    add_text(s5, 0.7, 1.48, 5.4, 0.34, "Negotiation Flow", size=18, bold=True, color=NAVY)
    add_points(
        s5,
        0.7,
        1.90,
        5.45,
        2.3,
        [
            ("1. CFP:", "Ship queries all berths 6 h before ETA."),
            ("2. Propose & Score:", "utility = −w1·wait − w2·late + w3·cranes − w4·unused berth length"),
            ("3. Relax:", "If deadlines fail, relax up to 3 CFP rounds."),
            ("4. Re-bid:", "Berths inform ships if slots free up early."),
        ],
        size=15,
        space_after=8,
    )

    add_line(s5, 0.7, 4.35, 6.0, 4.35, color=HAIRLINE, pt=0.75)
    add_text(s5, 0.7, 4.52, 5.4, 0.34, "Enforcing a True MAS", size=18, bold=True, color=NAVY)
    add_points(
        s5,
        0.7,
        4.94,
        5.45,
        1.9,
        [
            ("Message-only:", "Zero direct reads between agents."),
            ("Code-scan test:", "Automated tests pass (no cross-agent access)."),
            ("Reproducible:", "Single seeded RNG across MAS and FCFS."),
        ],
        size=15,
        dot_color=GREEN,
        space_after=8,
    )

    add_picture_fit(
        s5,
        "crop_agent_inspector.png",
        6.35,
        1.48,
        6.28,
        5.35,
        caption="Agent Inspector — local beliefs & utility-scored decision history",
    )
    set_notes(
        s5,
        "Show the Agent Inspector: every ship records the options it considered, the utility score of each, and why it picked the winning berth.",
    )

    # =========================================================================
    # SLIDE 6 — Live Demo (Dark Editorial Slide)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    set_bg(s6, NAVY)
    add_text(s6, 0.75, 0.75, 4.0, 0.34, "LIVE DEMO  ·  REPLAY MODE", size=14, bold=True, color=BLUE)
    add_text(s6, 0.75, 1.25, 11.5, 0.7, "Contract-Net → Crane Failure → Storm", size=38, bold=True, color=WHITE)
    add_text(s6, 0.75, 2.02, 11.5, 0.4, "Scenario: demo_story_mas_101  ·  3–4 minutes  ·  http://localhost:5173/", size=17, color=LIGHT_TEXT)
    add_line(s6, 0.75, 2.65, 12.55, 2.65, color=NAVY_SOFT, pt=1.0)

    demo_items = [
        ("01", "Negotiation", "Watch message dots & captions as ships run Contract-Net; click a ship to inspect utility scores."),
        ("02", "Self-organisation", "Crane failure triggers neighbour cranes to slide along the rail without central control."),
        ("03", "Butterfly effect", "Monsoon storm halts cranes and ripples delays to ships arriving later."),
        ("04", "MAS vs FCFS", "Switch to split comparison view on e2 seed 42."),
    ]
    for idx, (num_d, hd_d, bd_d) in enumerate(demo_items):
        dy = 3.0 + idx * 0.92
        add_text(s6, 0.75, dy, 0.65, 0.45, num_d, size=22, bold=True, color=BLUE)
        add_text(s6, 1.55, dy + 0.03, 2.6, 0.42, hd_d, size=18, bold=True, color=WHITE)
        add_text(s6, 4.25, dy + 0.03, 8.2, 0.65, bd_d, size=16, color=LIGHT_TEXT)

    set_notes(
        s6,
        "Use Replay mode (demo_story_mas_101) so the demo is deterministic. Backup: a 2-minute screen recording of these four steps, made before the viva.",
    )

    # =========================================================================
    # SLIDE 7 — Self-Organisation (Experiment E2)
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header(
        s7,
        "Self-organisation under crane failure (E2)",
        ("Self-organisation", TEAL),
        "Both of berth-3's cranes and two of berth-5's fail for 24 h; MAS cranes rebalance on their own.",
        "8",
    )

    add_points(
        s7,
        0.7,
        1.48,
        5.4,
        2.1,
        [
            ("MAS (seed 42):", "No ship stuck at berth-3; when ship-017 berths, crane-06 & crane-09 move in."),
            ("FCFS (seed 42):", "Cranes are fixed to berths: ship-013 sits 24 h with 0 container moves."),
        ],
        size=15,
        space_after=10,
    )

    tbl7 = s7.shapes.add_table(4, 4, Inches(0.7), Inches(3.22), Inches(5.4), Inches(2.25)).table
    for ci, cw in enumerate([2.4, 1.0, 1.0, 1.0]):
        tbl7.columns[ci].width = Inches(cw)
    for ci, (ht, hc) in enumerate([("30 Seeds", MUTED_INK), ("MAS", BLUE), ("FCFS", SLATE), ("p", MUTED_INK)]):
        style_clean_cell(tbl7.cell(0, ci), ht, size=14, bold=True, color=hc, fill=BG_LIGHT, align=PP_ALIGN.CENTER if ci > 0 else PP_ALIGN.LEFT, bottom_hex="0F172A")
    for ri, row in enumerate([
        ("Recovery mean (steps)", "372", "486", "0.26"),
        ("Worst recovery (steps)", "791", "1369", "—"),
        ("Deadline misses", "35.3%", "40.2%", "0.30"),
    ], start=1):
        style_clean_cell(tbl7.cell(ri, 0), row[0], size=14, color=NAVY)
        style_clean_cell(tbl7.cell(ri, 1), row[1], size=14, bold=True, color=BLUE, fill=BLUE_TINT, align=PP_ALIGN.CENTER)
        style_clean_cell(tbl7.cell(ri, 2), row[2], size=14, bold=True, color=SLATE, fill=SLATE_TINT, align=PP_ALIGN.CENTER)
        style_clean_cell(tbl7.cell(ri, 3), row[3], size=14, color=BODY_INK, align=PP_ALIGN.CENTER)

    add_picture_fit(s7, "e2_berth3_timeline.png", 6.35, 1.45, 6.28, 3.05)
    add_picture_fit(s7, "crop_split_replay_e2.png", 6.35, 4.62, 6.28, 2.23, caption="Split replay, step 660: MAS (left) vs FCFS (right)")
    set_notes(
        s7,
        "1 step = 5 minutes. The timeline shows seed 42: in FCFS, ship-013 is stuck at berth-3 for the whole 24 h "
        "because its two cranes are broken and cranes never move; in MAS, neighbouring cranes move in. Over 30 seeds "
        "MAS recovers faster and avoids FCFS worst-case stalls (791 vs 1369 steps), though the mean difference is "
        "not statistically significant.",
    )

    # =========================================================================
    # SLIDE 8 — Butterfly Effect (Experiment E3)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header(
        s8,
        "Butterfly effect after a 6-hour storm (E3)",
        ("Butterfly effect", PURPLE),
        "Paired simulations (storm vs. no-storm, identical seed) quantify ripple delays.",
        "9",
    )

    add_text(s8, 0.7, 1.55, 2.4, 0.75, "33", size=44, bold=True, color=BLUE)
    add_text(s8, 0.7, 2.30, 2.4, 0.55, "ships shifted departure time", size=15, color=BODY_INK)

    add_text(s8, 3.45, 1.55, 2.6, 0.75, "28", size=44, bold=True, color=PURPLE)
    add_text(s8, 3.45, 2.30, 2.7, 0.55, "indirectly affected (not in port/sea during storm)", size=15, color=BODY_INK)

    add_picture_fit(s8, "crop_storm.png", 0.7, 3.15, 5.45, 3.65, caption="Storm: cranes stop, ships wait at sea")
    add_picture_fit(s8, "e3_butterfly_divergence.png", 6.35, 1.50, 6.28, 5.30, caption="Cumulative wait-time divergence continues growing post-storm")
    set_notes(
        s8,
        "A short 6-hour storm propagates through berth timelines and crane assignments to ships that were never present during the storm.",
    )

    # =========================================================================
    # SLIDE 9 — More Agents != Better Performance (Experiment E5)
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_header(
        s9,
        "More agents ≠ better performance (E5)",
        ("Blackboard & Scaling", AMBER),
        "Truck fleet sweep (10 → 40 agents) sharing a congested quay road.",
        "10",
    )

    tbl9 = s9.shapes.add_table(4, 6, Inches(0.7), Inches(1.5), Inches(5.9), Inches(1.95)).table
    for ci, cw in enumerate([2.4, 0.7, 0.7, 0.7, 0.7, 0.7]):
        tbl9.columns[ci].width = Inches(cw)
    for ci, h in enumerate(["Trucks", "10", "15", "20", "30", "40"]):
        style_clean_cell(tbl9.cell(0, ci), h, size=14, bold=True, color=BLUE if ci == 4 else NAVY, fill=BLUE_TINT if ci == 4 else BG_LIGHT, align=PP_ALIGN.CENTER if ci > 0 else PP_ALIGN.LEFT, bottom_hex="0F172A")

    for ri, (lbl, vals) in enumerate([
        ("Throughput (mv/h)", ["86", "127", "166", "224", "144"]),
        ("Turnaround (min)", ["15.5", "15.6", "15.8", "16.9", "31.5"]),
        ("Road congestion", ["0.35", "0.51", "0.67", "0.99", "1.50"]),
    ], start=1):
        style_clean_cell(tbl9.cell(ri, 0), lbl, size=14, color=NAVY)
        for ci, v in enumerate(vals, start=1):
            style_clean_cell(
                tbl9.cell(ri, ci),
                v,
                size=14,
                bold=(ci in (4, 5)),
                color=BLUE if ci == 4 else (RED if ci == 5 else BODY_INK),
                fill=BLUE_TINT if ci == 4 else WHITE,
                align=PP_ALIGN.CENTER,
            )

    add_line(s9, 6.95, 1.55, 6.95, 3.45, color=AMBER, pt=1.5)
    add_points(
        s9,
        7.2,
        1.6,
        5.4,
        1.9,
        [
            ("Peak at 30 trucks:", "Throughput hits 224 moves/h (congestion 0.99)."),
            ("Collapse at 40:", "Throughput drops ~1/3 (144 mv/h); turnaround doubles to 31.5 min."),
        ],
        size=15,
        dot_color=AMBER,
        space_after=10,
    )

    add_picture_fit(s9, "e5_truck_scaling.png", 0.7, 3.7, 11.93, 3.2)
    set_notes(
        s9,
        "Travel time = free-flow × (1 + α·(active trucks / road capacity)^β). "
        "Beyond 30 trucks, congestion cancels the benefit of extra agents.",
    )

    # =========================================================================
    # SLIDE 10 — MAS vs FCFS (E1-E3) & Limitations
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_header(
        s10,
        "MAS vs. FCFS results & honest limitations",
        ("30 Seeds · E1–E3", BLUE),
        "Decentralised coordination matches central FCFS while remaining transparent about trade-offs.",
        "11",
    )

    tbl10 = s10.shapes.add_table(8, 5, Inches(0.7), Inches(1.48), Inches(6.25), Inches(3.25)).table
    for ci, cw in enumerate([1.65, 1.9, 0.9, 0.9, 0.9]):
        tbl10.columns[ci].width = Inches(cw)
    for ci, (ht, hc) in enumerate([("Experiment", MUTED_INK), ("Metric", MUTED_INK), ("MAS", BLUE), ("FCFS", SLATE), ("p", MUTED_INK)]):
        style_clean_cell(tbl10.cell(0, ci), ht, size=14, bold=True, color=hc, fill=BG_LIGHT, align=PP_ALIGN.CENTER if ci >= 2 else PP_ALIGN.LEFT, bottom_hex="0F172A")

    for ri, row in enumerate([
        ("E1 normal", "Avg wait (h)", "8.74", "8.75", "0.96"),
        ("E1 normal", "Deadline misses", "30.7%", "34.4%", "0.36"),
        ("E1 normal", "Throughput", "324", "328", "0.70"),
        ("E2 failure", "Deadline misses", "35.3%", "40.2%", "0.30"),
        ("E2 failure", "Recovery (steps)", "372", "486", "0.26"),
        ("E3 storm", "Deadline misses", "48.9%", "50.9%", "0.49"),
        ("E3 storm", "Recovery (steps)", "74", "81", "1.00"),
    ], start=1):
        style_clean_cell(tbl10.cell(ri, 0), row[0], size=14, color=BODY_INK)
        style_clean_cell(tbl10.cell(ri, 1), row[1], size=14, bold=True, color=NAVY)
        style_clean_cell(tbl10.cell(ri, 2), row[2], size=14, bold=True, color=BLUE, fill=BLUE_TINT, align=PP_ALIGN.CENTER)
        style_clean_cell(tbl10.cell(ri, 3), row[3], size=14, bold=True, color=SLATE, fill=SLATE_TINT, align=PP_ALIGN.CENTER)
        style_clean_cell(tbl10.cell(ri, 4), row[4], size=14, color=BODY_INK, align=PP_ALIGN.CENTER)

    add_picture_fit(s10, "e1_e3_comparison.png", 0.7, 4.86, 6.25, 2.02)

    add_line(s10, 7.18, 1.48, 7.18, 6.82, color=HAIRLINE, pt=0.75)
    add_text(s10, 7.42, 1.48, 5.2, 0.36, "Limitations & Costs", size=19, bold=True, color=NAVY)
    add_points(
        s10,
        7.42,
        1.98,
        5.2,
        4.8,
        [
            ("No p < 0.05 significance:", "Matches FCFS, beats it on misses & recovery, but p ≥ 0.26 at 30 seeds."),
            ("Longer worst-case wait:", "~49–52 h vs 39–44 h for FCFS."),
            ("Message overhead:", "~0.85 messages/move (FCFS uses 0)."),
            ("Emergence in E4:", "0 slot swaps; ~10 crane rebalances & ~1 switch/run."),
            ("Implementation notes:", "PA sets suspension flag directly; synthetic Colombo-inspired data."),
        ],
        size=15,
        dot_color=RED,
        space_after=12,
    )
    set_notes(
        s10,
        "State results honestly: MAS matches FCFS on wait and throughput and is steadier on misses/recovery, "
        "without claiming statistical significance at 30 seeds.",
    )

    # =========================================================================
    # SLIDE 11 — Conclusion & Questions (Dark Editorial)
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    set_bg(s11, NAVY)
    add_text(s11, 0.75, 0.85, 5.0, 0.35, "CONCLUSION", size=14, bold=True, color=BLUE)
    add_text(
        s11,
        0.75,
        1.45,
        11.8,
        1.35,
        "With only local decisions and message passing, PortSwarm matches a central FCFS scheduler on wait and throughput, and recovers faster after crane failures and storms.",
        size=25,
        bold=True,
        color=WHITE,
    )
    add_line(s11, 0.75, 3.05, 12.55, 3.05, color=BLUE, pt=1.5)

    add_points(
        s11,
        0.75,
        3.35,
        11.8,
        2.3,
        [
            ("MAS features shown:", "Autonomy, FIPA-ACL, Contract-Net, relaxation, self-organisation, emergence, butterfly effect, scaling."),
            ("Measured evidence:", "30 seeds per scenario across E1–E5; differences vs FCFS are not yet statistically significant."),
            ("Future work:", "Slot-swap incentives, optimal OR-Tools baseline, real port data, larger sample sizes."),
        ],
        size=17,
        color=LIGHT_TEXT,
        lead_color=WHITE,
        dot_color=BLUE,
        space_after=14,
    )

    add_text(s11, 0.75, 6.15, 7.0, 0.5, "Thank you — questions?", size=28, bold=True, color=BLUE)
    set_notes(s11, "Thank the examiners and open for Q&A.")

    out = Path(output_path)
    prs.save(str(out))
    _fix_keynote_notes_master(out)
    return out


if __name__ == "__main__":
    p = build_deck()
    print(f"Saved presentation to {p}")
