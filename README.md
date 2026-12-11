# 🧬 BioScreen Sentinel

**Python 3.10+ • Gemini 3.8 Flash • RCSB PDB • NCBI PubChem • 3Dmol.js**

**An autonomous, real-time visual co-pilot for computational biology and molecular docking.**

BioScreen Sentinel eliminates *"silent simulation errors"* in structural bioinformatics workflows. Instead of relying on turn-based prompt-and-response chatbots, it operates continuously in the background—observing your live workspace, auditing biological targets and ligands in parallel, and providing **1-click autonomous configuration patching** alongside **interactive 3D binding-pocket visualization**.

---

## 🎯 The Problem: "Silent Drift" in Molecular Docking
In computational drug discovery (AutoDock Vina, PyMOL, Mol*, ChimeraX), simulations rarely crash with obvious syntax errors. Instead, they fail silently due to subtle setup mistakes:
* **Off-Center Search Boxes:** Docking grid coordinates (`center_x, y, z`) drifting dozens of Angstroms away from the true catalytic binding pocket.
* **Format Mismatches:** Passing raw `.pdb` structures instead of prepared `.pdbqt` receptor files.
* **Unvalidated Ligands & Flags:** Running blind docking without `--exhaustiveness` or screening compounds with severe Lipinski Rule-of-5 violations.

**BioScreen Sentinel** acts as an always-on lab partner that catches and repairs these errors *before* hours of compute time are wasted.

---

## ⚡ Core Capabilities

| Capability | Technical Implementation | Impact |
| :--- | :--- | :--- |
| **Zero-Prompt Reactive Loop** | Perceptual image hashing (`imagehash`) + high-speed screen capture (`mss`) | Monitors workspace changes automatically with zero manual prompts or chatboxes. |
| **Parallel Scientific Audit** | **Gemini 3.8 Flash** concurrent tool calling (`RCSB PDB` + `PubChem` + `3D Math`) | Validates protein structures, computes true `HETATM` ligand centroids, and checks Lipinski druglikeness in real time. |
| **1-Click Autonomous Patcher** | Regex file injection + live RCSB PDB coordinate extraction | Rewrites `.pdb` → `.pdbqt`, snaps `center_x, y, z` to the true binding pocket, and appends `exhaustiveness = 8` on disk. |
| **Live 3D Pocket Visualizer** | Dynamic **3Dmol.js** WebGL generator | Renders the protein ribbon, co-crystallized ligand, and docking cube in 3D (color-coded red when misaligned, green when locked on target). |

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[Active Workspace: VS Code / Mol* / PyMOL / Terminal] -->|Continuous Frame Capture| B(Perceptual Hash Edge Filter)
    B -->|Visual Change Detected| C{Gemini 3.8 Flash Multimodal Core}
    C -->|Parallel Tool 1| D[RCSB PDB REST API & Atomic Centroid Math]
    C -->|Parallel Tool 2| E[PubChem Cheminformatics & Lipinski Audit]
    C -->|Silent Error Check| F[Vina Flag & Receptor Format Validator]
    D & E & F -->|Aggregated Audit| G[Always-On-Top Floating HUD]
    G -->|Click: Auto-Patch| H[Rewrites Config with True 3D Pocket Coordinates]
    G -->|Click: 3D Pocket View| I[Launches Interactive 3Dmol.js Grid-Box Audit]
```

---

## 📸 Workflow Walkthrough

1. **Silent Error Detection:** Open any AutoDock Vina configuration file or molecular viewer. BioScreen Sentinel detects the target PDB ID (`1HSG`), calculates 3D drift from the active site, and flags `.pdb` format or missing flags in the floating corner HUD.<img width="1919" height="1037" alt="s1" src="https://github.com/user-attachments/assets/688766a5-536d-4206-9a56-67f905eadbf0" />

2. **1-Click Autonomous Patching:** Click **`⚡ AUTO-PATCH CONFIG`** on the HUD to automatically repair file extensions, inject the true active-site coordinates (`13.07, 22.47, 5.56`), and set `exhaustiveness = 8`.<img width="1919" height="1032" alt="s2" src="https://github.com/user-attachments/assets/7a455a6a-8312-478e-8520-cd1153bb47a4" />

3. **3D Grid-Box Verification:** Click **`🧊 3D POCKET VIEW`** to inspect the 3D protein structure and verify that your docking search cube is locked directly onto the binding pocket.<img width="1919" height="1029" alt="s3" src="https://github.com/user-attachments/assets/44c798c0-8cf0-461b-b7e6-cf86796aadbc" />


---

## 📂 Repository Structure

```text
BioScreen-Sentinel/
├── src/
│   ├── main.py                # Reactive background loop, Gemini client & floating Tkinter HUD
│   ├── edge_observer.py       # Perceptual hashing screen-diff observer
│   └── tools/
│       └── bio_verifier.py    # RCSB PDB 3D centroid math, PubChem audit, Auto-Patcher & 3Dmol generator
├── examples/
│   └── faulty_vina_config.txt # Sample misconfigured AutoDock Vina file for instant testing
├── requirements.txt           # Project dependencies
├── .env.example               # Environment variable template
└── README.md                  # Project documentation
```

---

## 🛠️ Quick Start

### 1. Clone the Repository
```bash
git clone https://github.com/suriyaprakash-bio/BioScreen-Sentinel.git
cd BioScreen-Sentinel
```

### 2. Set Up Virtual Environment & Install Dependencies
```bash
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure Your API Key
Copy `.env.example` to `.env` and insert your Gemini API key:
```env
GEMINI_API_KEY=your_gemini_api_key_here
```

### 4. Launch BioScreen Sentinel
```bash
python src/main.py
```
Open `examples/faulty_vina_config.txt` in your editor to watch the floating HUD audit the file and offer 1-click patching and 3D visualization.

---

## 🔬 Built With
* **Multimodal AI & Tool Use:** Google GenAI SDK (`gemini-3.8-flash`)
* **Structural Biology & Cheminformatics:** RCSB Protein Data Bank API, NCBI PubChem PUG REST API, 3Dmol.js
* **Computer Vision & Desktop UI:** Python, `mss`, `Pillow`, `imagehash`, `Tkinter`
