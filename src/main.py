import os
import time
import queue
import threading
import tkinter as tk
from io import BytesIO
from typing import Any
from PIL import Image
from dotenv import load_dotenv
from google import genai
from google.genai import types

from edge_observer import EdgeObserver
from tools.bio_verifier import (
    verify_pdb_and_pocket,
    audit_ligand_pubchem,
    apply_autonomous_patch,
    launch_3d_pocket_viewer,
)

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

SYSTEM_PROMPT: str = """
You are BioScreen Sentinel, an autonomous background bioinformatics & molecular docking co-pilot.
Analyze the user's live screen continuously.
1. Look for any 4-character PDB ID (e.g., 1HSG, 4HJO, 6LU7, 1M17), protein target names, ligand/drug names, or AutoDock Vina grid parameters (center_x, center_y, center_z, size_x, size_y, size_z) or terminal flags.
2. If biological/docking entities are visible, IMMEDIATELY call `verify_pdb_and_pocket` and/or `audit_ligand_pubchem` in parallel to verify them against live databases and calculate exact 3D pocket drift.
3. Also flag silent docking mistakes visible on screen (e.g., missing --exhaustiveness, using .pdb instead of .pdbqt for Vina, or off-center grid box coordinates).
4. Respond ONLY with a crisp, plain-text status summary (max 3 short lines, NO markdown asterisks) for a floating corner HUD. If no bioinformatics work is on screen, output: IDLE
"""

class SentinelHUD:
    def __init__(self) -> None:
        self.root: tk.Tk = tk.Tk()
        self.root.title("BioScreen Sentinel")
        self.root.attributes("-topmost", True)  # type: ignore
        self.root.overrideredirect(True)

        screen_w: int = self.root.winfo_screenwidth()
        self.root.geometry(f"430x195+{screen_w - 450}+20")
        self.root.configure(bg="#111827")

        self._drag_x: int = 0
        self._drag_y: int = 0

        # Top Header Bar (Click & drag to move HUD anywhere)
        self.header: tk.Label = tk.Label(
            self.root,
            text="🧬 BIOSCREEN SENTINEL • ACTIVE",
            font=("Consolas", 9, "bold"),
            fg="#38BDF8",
            bg="#1F2937",
            anchor="w",
            padx=10,
            pady=5,
            cursor="fleur",
        )
        self.header.pack(fill="x")
        self.header.bind("<ButtonPress-1>", self._start_move)
        self.header.bind("<B1-Motion>", self._on_move)

        close_btn: tk.Button = tk.Button(
            self.header,
            text="✕",
            font=("Consolas", 9, "bold"),
            fg="#9CA3AF",
            bg="#1F2937",
            bd=0,
            command=self.stop_app,
            cursor="hand2",
        )
        close_btn.pack(side="right")

        # Live Verification Status Output
        self.status_label: tk.Label = tk.Label(
            self.root,
            text="Scanning workspace...",
            font=("Segoe UI", 9),
            fg="#E5E7EB",
            bg="#111827",
            justify="left",
            wraplength=410,
            anchor="nw",
            padx=10,
            pady=8,
        )
        self.status_label.pack(fill="both", expand=True)

        # Dual Action Bar (1-Click Auto-Patch + 3D Pocket Visualizer)
        self.action_frame: tk.Frame = tk.Frame(self.root, bg="#111827", padx=10, pady=6)
        self.patch_btn: tk.Button = tk.Button(
            self.action_frame,
            text="⚡ AUTO-PATCH CONFIG",
            font=("Consolas", 8, "bold"),
            fg="#111827",
            bg="#FBBF24",
            activebackground="#F59E0B",
            bd=0,
            padx=8,
            pady=4,
            cursor="hand2",
            command=self.trigger_auto_patch,
        )
        self.view3d_btn: tk.Button = tk.Button(
            self.action_frame,
            text="🧊 3D POCKET VIEW",
            font=("Consolas", 8, "bold"),
            fg="#F9FAFB",
            bg="#2563EB",
            activebackground="#1D4ED8",
            bd=0,
            padx=8,
            pady=4,
            cursor="hand2",
            command=self.trigger_3d_view,
        )

        self.ui_queue: queue.Queue[tuple[str, bool, bool]] = queue.Queue()
        self.observer: EdgeObserver = EdgeObserver(hash_threshold=1)
        self.running: bool = True

        self.poll_ui_queue()
        threading.Thread(target=self.watch_loop, daemon=True).start()

    def _start_move(self, event: Any) -> None:
        self._drag_x = int(event.x)
        self._drag_y = int(event.y)

    def _on_move(self, event: Any) -> None:
        x: int = self.root.winfo_x() + (int(event.x) - self._drag_x)
        y: int = self.root.winfo_y() + (int(event.y) - self._drag_y)
        self.root.geometry(f"+{x}+{y}")

    def stop_app(self) -> None:
        self.running = False
        self.root.destroy()

    def trigger_auto_patch(self) -> None:
        msg = apply_autonomous_patch("examples/faulty_vina_config.txt")
        self.patch_btn.pack_forget()
        self.header.config(text="🧬 BIOSCREEN SENTINEL • AUTO-PATCHED", fg="#34D399")
        self.status_label.config(text=f"✓ {msg}\nClick 3D POCKET VIEW to verify aligned green box!")

    def trigger_3d_view(self) -> None:
        status = launch_3d_pocket_viewer("examples/faulty_vina_config.txt")
        self.status_label.config(text=f"🧊 {status}")

    def poll_ui_queue(self) -> None:
        try:
            while True:
                text, alert, is_active_bio = self.ui_queue.get_nowait()
                self.update_hud(text, alert, is_active_bio)
        except queue.Empty:
            pass
        if self.running:
            self.root.after(200, self.poll_ui_queue)

    def update_hud(self, text: str, alert: bool = False, is_active_bio: bool = False) -> None:
        if "IDLE" in text:
            self.header.config(text="🧬 BIOSCREEN SENTINEL • STANDBY", fg="#9CA3AF")
            self.status_label.config(text="No active docking or sequence parameters detected on screen.")
            self.patch_btn.pack_forget()
            self.view3d_btn.pack_forget()
            self.action_frame.pack_forget()
            return

        color: str = "#FBBF24" if alert else "#34D399"
        badge: str = "⚠️ SILENT ERROR CAUGHT" if alert else "✓ VERIFIED"
        self.header.config(text=f"🧬 BIOSCREEN SENTINEL • {badge}", fg=color)
        self.status_label.config(text=text)

        if is_active_bio:
            self.action_frame.pack(fill="x", side="bottom")
            self.patch_btn.pack_forget()
            self.view3d_btn.pack_forget()
            if alert:
                self.patch_btn.pack(side="left", expand=True, fill="x", padx=(0, 4))
                self.view3d_btn.pack(side="right", expand=True, fill="x", padx=(4, 0))
            else:
                self.view3d_btn.pack(fill="x")
        else:
            self.patch_btn.pack_forget()
            self.view3d_btn.pack_forget()
            self.action_frame.pack_forget()

    def watch_loop(self) -> None:
        while self.running:
            try:
                frame = self.observer.capture_if_changed()
                if frame is not None:
                    print("[Sentinel] Screen change detected -> running parallel 3D & DB audit...")
                    self.analyze_screen(frame)
            except Exception as e:
                print(f"[Sentinel Error] {e}")
                self.ui_queue.put((f"Sensor notice: {str(e)[:80]}", True, False))
            time.sleep(3.5)

    def analyze_screen(self, img: Image.Image) -> None:
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=75)
        img_bytes: bytes = buf.getvalue()

        models_to_try: list[str] = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]

        for model_name in models_to_try:
            try:
                response: Any = client.models.generate_content(  # type: ignore
                    model=model_name,
                    contents=[
                        types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"),
                        "Inspect current workspace state and run parallel verification tools if targets/ligands/configs are visible.",
                    ],
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        tools=[verify_pdb_and_pocket, audit_ligand_pubchem],
                        temperature=0.1,
                    ),
                )
                result_text: str = str(response.text or "IDLE").replace("**", "").strip()
                print(f"[Sentinel Result] {result_text}")
                warning_words: list[str] = ["warn", "invalid", "violation", "suspicious", "error", "missing", "off-center", ".pdbqt", "misplaced", "drift"]
                has_warning: bool = any(w in result_text.lower() for w in warning_words)
                is_bio: bool = "IDLE" not in result_text
                self.ui_queue.put((result_text, has_warning, is_bio))
                return
            except Exception as e:
                print(f"[Sentinel API Notice ({model_name})] {e}")
                if model_name != models_to_try[-1]:
                    continue
                self.ui_queue.put((f"API Notice: {str(e)[:110]}", True, False))

    def run(self) -> None:
        self.root.mainloop()

if __name__ == "__main__":
    app = SentinelHUD()
    app.run()
