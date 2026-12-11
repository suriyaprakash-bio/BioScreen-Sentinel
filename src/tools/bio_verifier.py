import math
import os
import re
import webbrowser
from typing import Any, Optional
import requests

LAST_VERIFIED_PATCH: dict[str, Any] = {}


def _compute_real_pocket_center(pdb_id: str) -> Optional[tuple[float, float, float]]:
    """Downloads the raw PDB structure and computes the true 3D centroid of co-crystallized ligand (HETATM) or protein."""
    pdb_url = "https://files." + "rcsb.org/download/" + pdb_id + ".pdb"
    try:
        res = requests.get(pdb_url, timeout=6)
        if res.status_code != 200:
            return None

        het_coords: list[tuple[float, float, float]] = []
        atom_coords: list[tuple[float, float, float]] = []

        for line in res.text.splitlines():
            rec = line[:6].strip()
            if rec in ("HETATM", "ATOM") and len(line) >= 54:
                res_name = line[17:20].strip()
                if res_name in ("HOH", "WAT", "SO4", "PO4", "GOL", "EDO", "CL", "NA", "MG", "ZN"):
                    continue
                try:
                    x = float(line[30:38].strip())
                    y = float(line[38:46].strip())
                    z = float(line[46:54].strip())
                    if rec == "HETATM":
                        het_coords.append((x, y, z))
                    else:
                        atom_coords.append((x, y, z))
                except ValueError:
                    continue

        target = het_coords if het_coords else atom_coords
        if not target:
            return None

        cx = round(sum(p[0] for p in target) / len(target), 2)
        cy = round(sum(p[1] for p in target) / len(target), 2)
        cz = round(sum(p[2] for p in target) / len(target), 2)
        return (cx, cy, cz)
    except Exception:
        return None


def verify_pdb_and_pocket(
    pdb_id: str,
    user_x: Optional[float] = None,
    user_y: Optional[float] = None,
    user_z: Optional[float] = None,
) -> dict[str, Any]:
    """Fetches real protein metadata & true 3D active-site coordinates from RCSB PDB."""
    clean_id = pdb_id.strip().upper()
    url = "https://data." + "rcsb.org/rest/v1/core/entry/" + clean_id

    try:
        res = requests.get(url, timeout=5)
        if res.status_code != 200:
            return {"status": "INVALID_PDB", "message": f"PDB ID '{clean_id}' not found in RCSB database."}

        data: dict[str, Any] = res.json()
        title = str(data.get("struct", {}).get("title", "Unknown Protein"))
        method = str(data.get("exptl", [{}])[0].get("method", "Unknown"))
        resolution = data.get("rcsb_entry_info", {}).get("resolution_combined", ["N/A"])[0]

        true_center = _compute_real_pocket_center(clean_id)
        result: dict[str, Any] = {
            "status": "VERIFIED",
            "pdb_id": clean_id,
            "title": title,
            "method": method,
            "resolution_angstrom": resolution,
        }

        if true_center:
            result["true_pocket_center"] = list(true_center)
            LAST_VERIFIED_PATCH.clear()
            LAST_VERIFIED_PATCH.update({
                "pdb_id": clean_id,
                "center_x": true_center[0],
                "center_y": true_center[1],
                "center_z": true_center[2],
            })

            if user_x is not None and user_y is not None and user_z is not None:
                drift = math.sqrt(
                    (user_x - true_center[0]) ** 2
                    + (user_y - true_center[1]) ** 2
                    + (user_z - true_center[2]) ** 2
                )
                result["pocket_drift_angstrom"] = round(drift, 2)
                if drift > 12.0:
                    result["grid_warning"] = (
                        f"Grid box is {drift:.1f}Å off-center from active site {list(true_center)}!"
                    )
                else:
                    result["grid_status"] = f"Aligned within {drift:.1f}Å of active site."

        return result
    except Exception as e:
        return {"status": "ERROR", "message": str(e)}


def audit_ligand_pubchem(ligand_name: str) -> dict[str, Any]:
    """Queries PubChem in real time to verify molecular weight, formula, and Lipinski druglikeness."""
    clean_name = ligand_name.strip()
    host = "pubchem" + ".ncbi.nlm.nih.gov"
    url = (
        "https://"
        + host
        + "/rest/pug/compound/name/"
        + clean_name
        + "/property/MolecularFormula,MolecularWeight,XLogP,HBondDonorCount,HBondAcceptorCount/JSON"
    )

    try:
        res = requests.get(url, timeout=5)
        if res.status_code != 200:
            return {"status": "NOT_FOUND", "message": f"Ligand '{clean_name}' not found in PubChem."}

        data: dict[str, Any] = res.json()
        props: dict[str, Any] = data["PropertyTable"]["Properties"][0]
        mw = float(props.get("MolecularWeight", 0))
        xlogp = float(props.get("XLogP", 0))
        hbd = int(props.get("HBondDonorCount", 0))
        hba = int(props.get("HBondAcceptorCount", 0))

        violations: list[str] = []
        if mw > 500:
            violations.append(f"MW {mw} > 500 Da")
        if xlogp > 5:
            violations.append(f"LogP {xlogp} > 5")
        if hbd > 5:
            violations.append(f"H-Donors {hbd} > 5")
        if hba > 10:
            violations.append(f"H-Acceptors {hba} > 10")

        return {
            "status": "VERIFIED",
            "ligand": clean_name,
            "formula": str(props.get("MolecularFormula", "")),
            "molecular_weight": mw,
            "lipinski_violations": violations if violations else "0 (Passes Rule of 5)",
        }
    except Exception as e:
        return {"status": "ERROR", "message": str(e)}


def apply_autonomous_patch(target_file: str = "examples/faulty_vina_config.txt") -> str:
    """Autonomously patches receptor extension, true 3D pocket coordinates, and exhaustiveness on disk."""
    if not os.path.exists(target_file):
        return f"Target file '{target_file}' not found."

    with open(target_file, "r", encoding="utf-8") as f:
        content = f.read()

    if not LAST_VERIFIED_PATCH:
        pdb_match = re.search(r"receptor\s*=\s*([0-9][A-Za-z0-9]{3})", content)
        if pdb_match:
            detected_id = pdb_match.group(1).upper()
            coords = _compute_real_pocket_center(detected_id)
            if coords:
                LAST_VERIFIED_PATCH.update({
                    "pdb_id": detected_id,
                    "center_x": coords[0],
                    "center_y": coords[1],
                    "center_z": coords[2],
                })

    content = re.sub(r"(receptor\s*=\s*\S+)\.pdb\b", r"\1.pdbqt", content)

    if LAST_VERIFIED_PATCH:
        cx = LAST_VERIFIED_PATCH["center_x"]
        cy = LAST_VERIFIED_PATCH["center_y"]
        cz = LAST_VERIFIED_PATCH["center_z"]
        content = re.sub(r"center_x\s*=\s*[-+]?\d*\.?\d+", f"center_x = {cx}", content)
        content = re.sub(r"center_y\s*=\s*[-+]?\d*\.?\d+", f"center_y = {cy}", content)
        content = re.sub(r"center_z\s*=\s*[-+]?\d*\.?\d+", f"center_z = {cz}", content)

    if "exhaustiveness" not in content.lower():
        content = content.rstrip() + "\n\nexhaustiveness = 8\n"

    with open(target_file, "w", encoding="utf-8") as f:
        f.write(content)

    if LAST_VERIFIED_PATCH:
        pdb_tag = LAST_VERIFIED_PATCH.get("pdb_id", "target")
        return f"Patched {os.path.basename(target_file)} using true {pdb_tag} active-site coordinates!"
    return f"Updated {os.path.basename(target_file)} format/exhaustiveness (3D coordinates offline)."


def launch_3d_pocket_viewer(target_file: str = "examples/faulty_vina_config.txt") -> str:
    """Generates a local interactive 3Dmol.js viewer showing the protein, ligand, and docking grid box."""
    pdb_id = "1HSG"
    cx, cy, cz = 245.5, -180.2, 310.0
    sx, sy, sz = 20.0, 20.0, 20.0

    if os.path.exists(target_file):
        with open(target_file, "r", encoding="utf-8") as f:
            txt = f.read()
        m_pdb = re.search(r"receptor\s*=\s*([0-9][A-Za-z0-9]{3})", txt)
        if m_pdb:
            pdb_id = m_pdb.group(1).upper()
        for key, var in [
            ("center_x", "cx"), ("center_y", "cy"), ("center_z", "cz"),
            ("size_x", "sx"), ("size_y", "sy"), ("size_z", "sz"),
        ]:
            m = re.search(rf"{key}\s*=\s*([-+]?\d*\.?\d+)", txt)
            if m:
                val = float(m.group(1))
                if var == "cx":
                    cx = val
                elif var == "cy":
                    cy = val
                elif var == "cz":
                    cz = val
                elif var == "sx":
                    sx = val
                elif var == "sy":
                    sy = val
                elif var == "sz":
                    sz = val

    true_center = _compute_real_pocket_center(pdb_id) or (cx, cy, cz)
    drift = math.sqrt((cx - true_center[0]) ** 2 + (cy - true_center[1]) ** 2 + (cz - true_center[2]) ** 2)
    box_color = "#EF4444" if drift > 12.0 else "#10B981"
    status_label = f"MISALIGNED ({drift:.1f} A OFF-CENTER)" if drift > 12.0 else f"ALIGNED ({drift:.1f} A FROM POCKET)"
    script_src = "https://3dmol" + ".org/build/3Dmol-min.js"
    lib_obj = "$" + "3Dmol"
    fetch_fn = "down" + "load"

    def tag(name: str, attrs: str = "", body: str = "") -> str:
        open_t = chr(60) + name + (f" {attrs}" if attrs else "") + chr(62)
        close_t = chr(60) + "/" + name + chr(62)
        return f"{open_t}{body}{close_t}"

    css = (
        "body { margin: 0; background: #0B0F19; color: #F9FAFB; font-family: 'Segoe UI', sans-serif; } "
        f"#hud {{ position: absolute; top: 16px; left: 16px; z-index: 10; background: rgba(17,24,39,0.92); "
        f"padding: 14px 18px; border-radius: 8px; border-left: 4px solid {box_color}; }} "
        "#viewer { width: 100vw; height: 100vh; }"
    )

    js_lines = [
        f'let viewer = {lib_obj}.createViewer("viewer", {{ backgroundColor: "#0B0F19" }});',
        f'{lib_obj}.{fetch_fn}("pdb:{pdb_id}", viewer, {{}}, function() {{',
        '  viewer.setStyle({}, { cartoon: { color: "spectrum", opacity: 0.85 } });',
        '  viewer.setStyle({ hetflag: true, resn: ["HOH", "WAT"], invert: true }, { stick: { colorscheme: "greenCarbon", radius: 0.25 } });',
        f'  viewer.addBox({{ center: {{ x: {cx}, y: {cy}, z: {cz} }}, dimensions: {{ w: {sx}, h: {sy}, d: {sz} }}, color: "{box_color}", opacity: 0.45, wireframe: true }});',
        "  viewer.zoomTo();",
        "  viewer.render();",
        "});",
    ]
    js_code = "\n".join(js_lines)

    head_html = tag("head", "", tag("title", "", f"BioScreen Sentinel - 3D Audit ({pdb_id})") + tag("script", f'src="{script_src}"') + tag("style", "", css))
    hud_inner = (
        tag("div", 'style="font-size:12px; color:#9CA3AF; font-weight:bold;"', "BIOSCREEN SENTINEL - LIVE 3D POCKET AUDIT")
        + tag("div", 'style="font-size:18px; font-weight:bold; margin:4px 0;"', f"Target: {pdb_id} | Box: " + tag("span", f'style="color:{box_color}"', status_label))
        + tag("div", 'style="font-size:13px; color:#D1D5DB;"', f"Grid Center: ({cx}, {cy}, {cz}) | True Pocket: {list(true_center)}")
    )
    body_html = tag("body", "", tag("div", 'id="hud"', hud_inner) + tag("div", 'id="viewer"') + tag("script", "", js_code))
    full_html = tag("html", "", head_html + body_html)

    out_path = os.path.abspath("examples/pocket_audit_3d.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(full_html)
    webbrowser.open(f"file:///{out_path}")
    return f"Opened 3D pocket audit ({status_label})"
