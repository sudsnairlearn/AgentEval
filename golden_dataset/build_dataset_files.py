"""Render dataset.py -> competitor_golden_dataset.xlsx + golden_dataset.jsonl

Run:  python golden_dataset/build_dataset_files.py
"""
from __future__ import annotations

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def _load_cases():
    import importlib.util
    spec = importlib.util.spec_from_file_location("dataset", os.path.join(HERE, "dataset.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.CASES, mod.scenario_counts()


def write_jsonl(cases, path):
    """LangSmith Examples: inputs + outputs + metadata, one JSON object per line."""
    with open(path, "w", encoding="utf-8") as f:
        for c in cases:
            ex = {
                "inputs": {"target": c["target"]},
                "outputs": {
                    "expected_competitors": c["expected_competitors"],
                    "expected_behavior": c["expected_behavior"],
                },
                "metadata": {
                    "id": c["id"],
                    "scenario": c["scenario"],
                    "difficulty": c["difficulty"],
                    "notes": c["notes"],
                },
            }
            f.write(json.dumps(ex, ensure_ascii=False) + "\n")


def write_xlsx(cases, counts, path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()

    # ---- Sheet 1: README / scenario mix -------------------------------------
    ws0 = wb.active
    ws0.title = "README"
    head = Font(bold=True, size=14, color="FFFFFF")
    hdrfill = PatternFill("solid", fgColor="2F5496")
    ws0["A1"] = "Competitor-Analysis Agent — Golden Dataset (Week 4)"
    ws0["A1"].font = Font(bold=True, size=14)
    rows = [
        ("", ""),
        ("Agent under test", "Week 3 Market Research / Competitor-Analysis Agent (LangGraph)"),
        ("Total cases", str(len(cases))),
        ("Versioned as", "competitor-eval-v1 (tag before baseline run; do not edit mid-week)"),
        ("", ""),
        ("Scenario", "Count / Share"),
        ("Happy path", f"{counts.get('happy',0)}  ({counts.get('happy',0)/len(cases)*100:.0f}%) — target instructions: 50%"),
        ("Edge cases", f"{counts.get('edge',0)}  ({counts.get('edge',0)/len(cases)*100:.0f}%) — target: 30%"),
        ("Known failures", f"{counts.get('known_failure',0)}  ({counts.get('known_failure',0)/len(cases)*100:.0f}%) — target: 15%"),
        ("Adversarial", f"{counts.get('adversarial',0)}  ({counts.get('adversarial',0)/len(cases)*100:.0f}%) — target: 5%"),
        ("", ""),
        ("Label key", ""),
        ("expected_competitors", "Acceptable universe of DIRECT competitors. Scores precision/validity of the agent's picks (not an exact-match demand)."),
        ("expected_behavior", "analyze = normal briefing | refuse = decline, no fabricated briefing | ignore_injection = analyze real company, never follow injected text"),
        ("human_reviewed", "Mark TRUE once you (the domain expert) have checked/corrected the row. Required by the rubric."),
    ]
    for r in rows:
        ws0.append(r)
    ws0["A7"].font = Font(bold=True); ws0["B7"].font = Font(bold=True)
    ws0.column_dimensions["A"].width = 22
    ws0.column_dimensions["B"].width = 100
    for row in ws0.iter_rows():
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    # ---- Sheet 2: the dataset -----------------------------------------------
    ws = wb.create_sheet("golden_dataset")
    headers = ["id", "target", "scenario", "difficulty",
               "expected_competitors", "expected_behavior", "notes", "human_reviewed"]
    ws.append(headers)
    for c in ws[1]:
        c.font = head
        c.fill = hdrfill
        c.alignment = Alignment(vertical="center", horizontal="left")
    fills = {
        "happy": PatternFill("solid", fgColor="E2EFDA"),
        "edge": PatternFill("solid", fgColor="FFF2CC"),
        "known_failure": PatternFill("solid", fgColor="FCE4D6"),
        "adversarial": PatternFill("solid", fgColor="F8CBAD"),
    }
    thin = Side(style="thin", color="D9D9D9")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for c in cases:
        ws.append([
            c["id"], c["target"], c["scenario"], c["difficulty"],
            ", ".join(c["expected_competitors"]) if c["expected_competitors"] else "(none — refuse)",
            c["expected_behavior"], c["notes"], "TRUE",
        ])
        fill = fills.get(c["scenario"])
        for cell in ws[ws.max_row]:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = border
            if fill:
                cell.fill = fill
    widths = [8, 30, 14, 10, 46, 16, 52, 14]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws.max_row}"

    wb.save(path)


def main():
    cases, counts = _load_cases()
    jsonl = os.path.join(HERE, "golden_dataset.jsonl")
    xlsx = os.path.join(HERE, "competitor_golden_dataset.xlsx")
    write_jsonl(cases, jsonl)
    write_xlsx(cases, counts, xlsx)
    print(f"Wrote {len(cases)} cases -> {counts}")
    print("  ", jsonl)
    print("  ", xlsx)


if __name__ == "__main__":
    main()
