import datetime
import os
import zipfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

_NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

DEFAULT_XLSX_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chess_analytics.xlsx")

SHEET_HEADERS = {
    "Match_Scores": [
        "Game_ID", "Timestamp", "Mode", "White_Player", "Black_Player",
        "White_Score", "Black_Score", "Result", "End_Reason",
        "Total_Plies", "Opening", "White_Avg_Drop_CP", "Black_Avg_Drop_CP",
        "White_Captures", "Black_Captures",
    ],
    "Player_Stats": [
        "Player_Name", "Games_Played", "Wins", "Draws", "Losses",
        "Total_Score", "Accuracy_Pct", "Best_Moves", "Blunders",
        "Detected_Style", "Total_Captures",
    ],
    "Move_Training_Data": [
        "Game_ID", "Ply", "Side", "Move_UCI", "Notation",
        "Pos_Hash", "Eval_Before_CP", "Eval_After_CP", "Eval_Drop_CP",
        "Quality", "AI_Predicted", "Player_Style",
    ],
}


def _col_letter(idx):
    res = ""
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        res = chr(65 + rem) + res
    return res


def _col_index(ref):
    letters = "".join(ch for ch in ref if ch.isalpha())
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch.upper()) - 64)
    return idx - 1


def _parse_xlsx_sheets(path):
    """Reads all sheets from an existing .xlsx file into {sheet_name: [[cell, ...], ...]}."""
    if not os.path.exists(path):
        return {}

    sheets = {}
    with zipfile.ZipFile(path, "r") as zf:
        shared_strings = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall(f"{{{_NS_MAIN}}}si"):
                parts = [t.text or "" for t in si.iter(f"{{{_NS_MAIN}}}t")]
                shared_strings.append("".join(parts))

        wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
        rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rel_map = {}
        for rel in rels_root:
            rid = rel.attrib.get("Id")
            target = rel.attrib.get("Target", "").lstrip("/")
            if not target.startswith("xl/"):
                target = "xl/" + target
            rel_map[rid] = target

        for sh in wb_root.findall(f".//{{{_NS_MAIN}}}sheet"):
            name = sh.attrib["name"]
            rid = sh.attrib.get(f"{{{_NS_REL}}}id")
            target = rel_map.get(rid)
            if not target or target not in zf.namelist():
                continue
            ws_root = ET.fromstring(zf.read(target))
            rows = []
            for row_el in ws_root.findall(f".//{{{_NS_MAIN}}}row"):
                row_vals = []
                for cell in row_el.findall(f"{{{_NS_MAIN}}}c"):
                    ref = cell.attrib.get("r", "")
                    cidx = _col_index(ref) if ref else len(row_vals)
                    while len(row_vals) < cidx:
                        row_vals.append("")
                    ctype = cell.attrib.get("t", "")
                    val_el = cell.find(f"{{{_NS_MAIN}}}v")
                    is_el = cell.find(f"{{{_NS_MAIN}}}is")
                    if ctype == "s" and val_el is not None:
                        s_idx = int(val_el.text)
                        row_vals.append(shared_strings[s_idx] if 0 <= s_idx < len(shared_strings) else "")
                    elif ctype == "inlineStr" and is_el is not None:
                        parts = [t.text or "" for t in is_el.iter(f"{{{_NS_MAIN}}}t")]
                        row_vals.append("".join(parts))
                    elif val_el is not None and val_el.text is not None:
                        txt = val_el.text
                        try:
                            row_vals.append(int(txt) if "." not in txt else float(txt))
                        except ValueError:
                            row_vals.append(txt)
                    else:
                        row_vals.append("")
                rows.append(row_vals)
            sheets[name] = rows
    return sheets


def _build_worksheet_xml(rows):
    lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        f'<worksheet xmlns="{_NS_MAIN}">',
        "<cols>",
    ]
    # Auto column widths
    max_cols = max((len(r) for r in rows), default=1)
    for c in range(max_cols):
        width = 12
        for r in rows[:200]:
            if c < len(r):
                width = max(width, min(36, len(str(r[c])) + 3))
        lines.append(f'<col min="{c + 1}" max="{c + 1}" width="{width}" customWidth="1"/>')
    lines.append("</cols>")
    lines.append("<sheetData>")

    for r_idx, row in enumerate(rows, start=1):
        style_attr = ' s="1"' if r_idx == 1 else ""
        lines.append(f'<row r="{r_idx}">')
        for c_idx, val in enumerate(row):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            if isinstance(val, bool):
                v_num = 1 if val else 0
                lines.append(f'<c r="{ref}"{style_attr}><v>{v_num}</v></c>')
            elif isinstance(val, (int, float)):
                lines.append(f'<c r="{ref}"{style_attr}><v>{val}</v></c>')
            else:
                s = escape(str(val))
                lines.append(
                    f'<c r="{ref}" t="inlineStr"{style_attr}><is><t xml:space="preserve">{s}</t></is></c>'
                )
        lines.append("</row>")

    lines.append("</sheetData>")
    lines.append("</worksheet>")
    return "\n".join(lines).encode("utf-8")


def _write_xlsx_sheets(path, ordered_sheets):
    """Writes {sheet_name: [[val, ...], ...]} into a valid styled .xlsx file."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    sheet_names = list(ordered_sheets.keys())

    content_types = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
    ]
    for i in range(1, len(sheet_names) + 1):
        content_types.append(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
    content_types.append("</Types>")

    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )

    wb_xml = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        f'<workbook xmlns="{_NS_MAIN}" xmlns:r="{_NS_REL}">',
        "<sheets>",
    ]
    wb_rels = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
    ]
    for i, sname in enumerate(sheet_names, start=1):
        wb_xml.append(f'<sheet name="{escape(sname)}" sheetId="{i}" r:id="rId{i}"/>')
        wb_rels.append(
            f'<Relationship Id="rId{i}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{i}.xml"/>'
        )
    wb_xml.extend(["</sheets>", "</workbook>"])
    wb_rels.append(
        f'<Relationship Id="rId{len(sheet_names) + 1}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
    )
    wb_rels.append("</Relationships>")

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<styleSheet xmlns="{_NS_MAIN}">'
        '<fonts count="2">'
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font>'
        '</fonts>'
        '<fills count="3">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF1E293B"/></patternFill></fill>'
        '</fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
        '</cellXfs>'
        "</styleSheet>"
    )

    tmp_path = path + ".tmp"
    with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "\n".join(content_types).encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels.encode("utf-8"))
        zf.writestr("xl/workbook.xml", "\n".join(wb_xml).encode("utf-8"))
        zf.writestr("xl/_rels/workbook.xml.rels", "\n".join(wb_rels).encode("utf-8"))
        zf.writestr("xl/styles.xml", styles_xml.encode("utf-8"))
        for i, sname in enumerate(sheet_names, start=1):
            zf.writestr(f"xl/worksheets/sheet{i}.xml", _build_worksheet_xml(ordered_sheets[sname]))
    os.replace(tmp_path, path)


def _count_captures_by_game(move_rows):
    """Counts White and Black captures per Game_ID from Move_Training_Data rows."""
    counts = {}
    for mrow in move_rows[1:]:
        if len(mrow) < 5:
            continue
        gid = str(mrow[0])
        side = str(mrow[2])
        notation = str(mrow[4])
        if "x" in notation:
            if gid not in counts:
                counts[gid] = [0, 0]
            if side == "White":
                counts[gid][0] += 1
            elif side == "Black":
                counts[gid][1] += 1
    return counts


def _migrate_existing_sheets(existing):
    """Upgrades existing workbook sheets to current SHEET_HEADERS without losing data."""
    match_rows = existing.get("Match_Scores", [])
    move_rows = existing.get("Move_Training_Data", [])
    if not match_rows:
        match_rows = [SHEET_HEADERS["Match_Scores"][:]]
    if not move_rows:
        move_rows = [SHEET_HEADERS["Move_Training_Data"][:]]

    cap_map = _count_captures_by_game(move_rows)
    migrated_matches = [SHEET_HEADERS["Match_Scores"][:]]
    for row in match_rows[1:]:
        padded = list(row)
        while len(padded) < 13:
            padded.append("")
        if len(padded) < 15:
            gid = str(padded[0])
            w_cap, b_cap = cap_map.get(gid, [0, 0])
            if len(padded) == 13:
                padded.extend([w_cap, b_cap])
            elif len(padded) == 14:
                padded.append(b_cap)
        migrated_matches.append(padded[:15])

    return {
        "Match_Scores": migrated_matches,
        "Player_Stats": _recompute_player_stats(migrated_matches, move_rows),
        "Move_Training_Data": move_rows,
    }


def ensure_analytics_workbook(path=DEFAULT_XLSX_PATH):
    """Creates chess_analytics.xlsx with all 3 sheets (or migrates headers) if needed."""
    if os.path.exists(path):
        try:
            existing = _parse_xlsx_sheets(path)
            if all(k in existing and existing[k] for k in SHEET_HEADERS):
                if all(existing[k][0] == SHEET_HEADERS[k] for k in SHEET_HEADERS):
                    return path
                migrated = _migrate_existing_sheets(existing)
                _write_xlsx_sheets(path, migrated)
                return path
        except Exception:
            pass
    sheets = {name: [headers[:]] for name, headers in SHEET_HEADERS.items()}
    _write_xlsx_sheets(path, sheets)
    return path


def _recompute_player_stats(match_rows, move_rows):
    """Rebuilds Player_Stats cleanly from Match_Scores and Move_Training_Data."""
    stats = {}

    def get_entry(name):
        if name not in stats:
            stats[name] = {
                "games": 0, "wins": 0, "draws": 0, "losses": 0,
                "score": 0.0, "drops": [], "best": 0, "blunders": 0,
                "style": "Balanced", "captures": 0,
            }
        return stats[name]

    for row in match_rows[1:]:
        if len(row) < 8:
            continue
        w_name, b_name = str(row[3]), str(row[4])
        w_sc = float(row[5]) if row[5] != "" else 0.0
        b_sc = float(row[6]) if row[6] != "" else 0.0
        w_cap = int(row[13]) if len(row) > 13 and row[13] != "" else 0
        b_cap = int(row[14]) if len(row) > 14 and row[14] != "" else 0

        for pname, sc, cap in ((w_name, w_sc, w_cap), (b_name, b_sc, b_cap)):
            st = get_entry(pname)
            st["games"] += 1
            st["score"] += sc
            st["captures"] += cap
            if sc == 1.0:
                st["wins"] += 1
            elif sc == 0.5:
                st["draws"] += 1
            else:
                st["losses"] += 1

    # Map game_id -> (white_name, black_name)
    game_players = {}
    for row in match_rows[1:]:
        if len(row) >= 5:
            game_players[str(row[0])] = (str(row[3]), str(row[4]))

    for mrow in move_rows[1:]:
        if len(mrow) < 12:
            continue
        gid = str(mrow[0])
        side = str(mrow[2])
        if gid not in game_players:
            continue
        pname = game_players[gid][0] if side == "White" else game_players[gid][1]
        st = get_entry(pname)
        try:
            drop = float(mrow[8])
        except Exception:
            drop = 0.0
        st["drops"].append(drop)
        qual = str(mrow[9])
        if qual.startswith("Best") or qual.startswith("Brilliant"):
            st["best"] += 1
        elif qual.startswith("Blunder"):
            st["blunders"] += 1
        if str(mrow[11]):
            st["style"] = str(mrow[11])

    out_rows = [SHEET_HEADERS["Player_Stats"][:]]
    for pname, st in sorted(stats.items(), key=lambda kv: kv[1]["score"], reverse=True):
        avg_drop = sum(st["drops"]) / max(1, len(st["drops"]))
        acc = max(5.0, min(99.9, 100.0 - avg_drop * 0.28))
        out_rows.append([
            pname, st["games"], st["wins"], st["draws"], st["losses"],
            round(st["score"], 1), round(acc, 1), st["best"], st["blunders"],
            st["style"], st["captures"],
        ])
    return out_rows


def record_match_to_xlsx(
    mode, white_name, black_name, result_pgn, end_reason, opening_name, move_records,
    white_captures=None, black_captures=None, path=DEFAULT_XLSX_PATH
):
    """Appends match scores, capture counts, per-move training records, and updates player leaderboard in .xlsx."""
    ensure_analytics_workbook(path)
    sheets = _parse_xlsx_sheets(path)
    for k, hdr in SHEET_HEADERS.items():
        if k not in sheets or not sheets[k]:
            sheets[k] = [hdr[:]]

    match_rows = sheets["Match_Scores"]
    move_rows = sheets["Move_Training_Data"]

    game_id = f"G{len(match_rows):04d}"
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if result_pgn == "1-0":
        w_score, b_score = 1.0, 0.0
    elif result_pgn == "0-1":
        w_score, b_score = 0.0, 1.0
    else:
        w_score, b_score = 0.5, 0.5

    w_drops = [m["eval_drop"] for m in move_records if m["side"] == "White"]
    b_drops = [m["eval_drop"] for m in move_records if m["side"] == "Black"]
    w_avg_drop = round(sum(w_drops) / max(1, len(w_drops)), 1) if w_drops else 0.0
    b_avg_drop = round(sum(b_drops) / max(1, len(b_drops)), 1) if b_drops else 0.0

    if white_captures is None:
        white_captures = sum(
            1 for m in move_records
            if m.get("side") == "White" and (m.get("is_capture") or "x" in str(m.get("notation", "")))
        )
    if black_captures is None:
        black_captures = sum(
            1 for m in move_records
            if m.get("side") == "Black" and (m.get("is_capture") or "x" in str(m.get("notation", "")))
        )

    match_rows.append([
        game_id, ts, mode, white_name, black_name,
        w_score, b_score, result_pgn, end_reason,
        len(move_records), opening_name, w_avg_drop, b_avg_drop,
        int(white_captures), int(black_captures),
    ])

    for m in move_records:
        move_rows.append([
            game_id, m["ply"], m["side"], m["uci"], m["notation"],
            str(m["pos_hash"]), m["eval_before"], m["eval_after"], m["eval_drop"],
            m["quality"], "Yes" if m.get("predicted") else "No", m.get("style", ""),
        ])

    sheets["Player_Stats"] = _recompute_player_stats(match_rows, move_rows)
    _write_xlsx_sheets(path, {
        "Match_Scores": match_rows,
        "Player_Stats": sheets["Player_Stats"],
        "Move_Training_Data": move_rows,
    })
    return path, game_id


def load_xlsx_training_rows(path=DEFAULT_XLSX_PATH):
    """Loads historical move training rows from chess_analytics.xlsx."""
    if not os.path.exists(path):
        return []
    try:
        sheets = _parse_xlsx_sheets(path)
        return sheets.get("Move_Training_Data", [])[1:]
    except Exception:
        return []
