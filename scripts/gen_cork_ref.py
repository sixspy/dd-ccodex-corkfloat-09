from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
out = ROOT / "backend" / "cork_ref.py"
lines: list[str] = [
    '"""软木塞行业参考表、浮选窗与孔径公差（手册 API 调用）。"""',
    "from __future__ import annotations",
    "from typing import Any",
    "",
    "DENSITY_BANDS: list[dict[str, Any]] = [",
]
for i, g in enumerate(["轻档", "中档", "重档", "特重", "超微轻", "封印专档"]):
    lo = 140 + i * 35
    hi = lo + 70
    lines.append(f'  {{"grade": "{g}", "lo": {lo}.0, "hi": {hi}.0, "brine_pct": {5 + i}}},')
lines.append("]")
lines.append("")
lines.append("NOMINAL_APERTURE_TABLE: list[dict[str, Any]] = [")
for n in range(15, 49):
    for tier, off in (("A", 0), ("B", 5), ("C", 5)):
        tol = 0.15 + (n % 7) * 0.02
        use = "名庄" if tier == "A" else ("餐饮" if tier == "B" else "起泡")
        lines.append(
            f'  {{"nominal_mm": {n + (0 if tier == "A" else 0.5)}, "tier": "{tier}", '
            f'"tol_mm": {tol:.2f}, "use": "{use}"}},'
        )
lines.append("]")
lines.append("")
lines.append("FOREST_LOTS: list[dict[str, Any]] = [")
forests = ["阿尔真植区", "阿连特茹北坡", "院系教学林", "回收补偿林", "混交实验段"]
for fi, f in enumerate(forests):
    for y in range(2016, 2026):
        lines.append(f'  {{"lot": "{f}-{y}", "region": "{f}", "year": {y}, "cert": "FSC-{fi}{y % 10}"}},')
lines.append("]")
lines.append("")
lines.append("CUSTOMER_PROFILES: list[dict[str, Any]] = [")
for i in range(40):
    seg = "精品酒窖" if i % 3 == 0 else ("香槟厂" if i % 3 == 1 else "出口桶装")
    mg = "特级" if i % 4 == 0 else "一级"
    lines.append(
        f'  {{"code": "C{i:03d}", "segment": "{seg}", "min_grade": "{mg}", "lead_days": {7 + i % 14}}},'
    )
lines.append("]")
lines.append("")
lines.append("DEFECT_ATLAS: list[dict[str, Any]] = [")
defects = [
    ("裂纹辐射", "报废"),
    ("虫眼簇", "待返工"),
    ("边皮夹杂", "合格降档"),
    ("盐斑", "返洗"),
    ("椭圆超限", "待返工"),
    ("双色层", "一级降档"),
]
for j, (n, a) in enumerate(defects):
    for k in range(12):
        lines.append(f'  {{"code": "X{j:02d}-{k}", "name": "{n}", "action": "{a}", "severity": {1 + (j + k) % 5}}},')
lines.append("]")
lines.append("")
lines.extend(
    [
        "def match_density_grade(rd: float) -> str:",
        "    for row in DENSITY_BANDS:",
        '        if row["lo"] <= rd <= row["hi"]:',
        '            return str(row["grade"])',
        '    return "未定档"',
        "",
        "def suggest_nominal_tol(nominal_mm: float) -> float:",
        "    best = 0.35",
        "    best_gap = 1e9",
        "    for row in NOMINAL_APERTURE_TABLE:",
        '        gap = abs(float(row["nominal_mm"]) - nominal_mm)',
        "        if gap < best_gap:",
        "            best_gap = gap",
        '            best = float(row["tol_mm"])',
        "    return best",
        "",
        "def handbook_sections() -> list[dict[str, str]]:",
        "    return [",
    ]
)
for i in range(30):
    e = ["轻", "中", "重"][i % 3]
    lines.append(
        f'        {{"id": "H{i:02d}", "title": "浮选工艺节{i}", '
        f'"body": "软木冲坯在进入{e}档浮选槽前须完成登记与粒数核对，封存后不得改口密度。"}},'
    )
lines.extend(
    [
        "    ]",
        "",
        "def brine_recipe_for_grade(grade: str) -> dict[str, float]:",
        "    for row in DENSITY_BANDS:",
        '        if row["grade"] == grade:',
        '            return {"brine_pct": float(row["brine_pct"]), "lo": row["lo"], "hi": row["hi"]}',
        '    return {"brine_pct": 8.0, "lo": 200.0, "hi": 280.0}',
        "",
    ]
)
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("wrote", out, "lines", len(lines))

if __name__ == "__main__":
    pass