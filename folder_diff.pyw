#!/usr/bin/env python3
"""
Folder Diff — compare all images between two folders side by side.
Double-click to run. No install needed (pip.wtf handles Pillow).
"""
from __future__ import annotations

# https://pip.wtf (modified to use subprocess for paths with spaces)
def pip_wtf(*packages: str) -> None:
    import os, os.path, subprocess, sys
    t: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".pip_wtf." + os.path.basename(__file__))
    sys.path = [p for p in sys.path if "-packages" not in p] + [t]
    os.environ["PATH"] = os.path.join(t, "bin") + os.pathsep + os.environ["PATH"]
    os.environ["PYTHONPATH"] = os.pathsep.join(sys.path)
    if os.path.exists(t): return
    subprocess.run([sys.executable, "-m", "pip", "install", "-t", t, *packages], check=True)

pip_wtf("Pillow")

import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


IMAGE_EXTS: set[str] = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


def get_images_in_folder(folder: Path) -> dict[str, Path]:
    result: dict[str, Path] = {}
    for f in folder.iterdir():
        if f.is_file() and f.suffix.lower() in IMAGE_EXTS:
            result[f.stem] = f
    return result


def images_are_identical(path_a: Path, path_b: Path) -> bool:
    return path_a.read_bytes() == path_b.read_bytes()


def make_label_image(width: int, height: int, label: str) -> Image.Image:
    img: Image.Image = Image.new("RGB", (width, height), (0, 0, 0))
    draw: ImageDraw.ImageDraw = ImageDraw.Draw(img)
    try:
        font: ImageFont.FreeTypeFont | ImageFont.ImageFont = ImageFont.truetype("arial.ttf", min(height // 6, 72))
    except OSError:
        font = ImageFont.load_default()
    bbox: tuple[int, int, int, int] = draw.textbbox((0, 0), label, font=font)
    tw: int = bbox[2] - bbox[0]
    th: int = bbox[3] - bbox[1]
    draw.text(((width - tw) // 2, (height - th) // 2), label, fill=(255, 255, 255), font=font)
    return img


def make_side_by_side(left: Image.Image, right: Image.Image, output_path: Path) -> None:
    target_h: int = max(left.height, right.height)
    if left.height != target_h:
        scale: float = target_h / left.height
        left = left.resize((int(left.width * scale), target_h), Image.LANCZOS)
    if right.height != target_h:
        scale = target_h / right.height
        right = right.resize((int(right.width * scale), target_h), Image.LANCZOS)

    gap: int = 10
    combined: Image.Image = Image.new("RGB", (left.width + gap + right.width, target_h), (128, 128, 128))
    combined.paste(left, (0, 0))
    combined.paste(right, (left.width + gap, 0))
    combined.save(output_path)


def run_diff(folder_left: Path, folder_right: Path, output_dir: Path) -> tuple[int, int, int, int]:
    output_dir.mkdir(parents=True, exist_ok=True)

    images_left: dict[str, Path] = get_images_in_folder(folder_left)
    images_right: dict[str, Path] = get_images_in_folder(folder_right)

    all_names: set[str] = set(images_left) | set(images_right)

    skipped: int = 0
    changed: int = 0
    added: int = 0
    deleted: int = 0

    for name in sorted(all_names):
        left_path: Path | None = images_left.get(name)
        right_path: Path | None = images_right.get(name)

        if left_path and right_path:
            if images_are_identical(left_path, right_path):
                skipped += 1
                continue
            left_img: Image.Image = Image.open(left_path)
            right_img: Image.Image = Image.open(right_path)
            make_side_by_side(left_img, right_img, output_dir / f"{name}.png")
            changed += 1
        elif right_path:
            # exists in right but not left — added
            right_img = Image.open(right_path)
            left_img = make_label_image(right_img.width, right_img.height, "ADDED")
            make_side_by_side(left_img, right_img, output_dir / f"{name}.png")
            added += 1
        else:
            # exists in left but not right — deleted
            assert left_path is not None
            left_img = Image.open(left_path)
            right_img = make_label_image(left_img.width, left_img.height, "DELETED")
            make_side_by_side(left_img, right_img, output_dir / f"{name}.png")
            deleted += 1

    return skipped, changed, added, deleted


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root: tk.Tk = root
        root.title("Folder Diff")
        root.resizable(False, False)

        self.folder_left_var: tk.StringVar = tk.StringVar()
        self.folder_right_var: tk.StringVar = tk.StringVar()
        self.output_var: tk.StringVar = tk.StringVar(value="output")

        row: int = 0
        tk.Label(root, text="Left Folder:").grid(row=row, column=0, sticky="e", padx=5, pady=4)
        tk.Entry(root, textvariable=self.folder_left_var, width=50).grid(row=row, column=1, padx=5, pady=4)
        tk.Button(root, text="Browse...", command=self.browse_left).grid(row=row, column=2, padx=5, pady=4)

        row += 1
        tk.Label(root, text="Right Folder:").grid(row=row, column=0, sticky="e", padx=5, pady=4)
        tk.Entry(root, textvariable=self.folder_right_var, width=50).grid(row=row, column=1, padx=5, pady=4)
        tk.Button(root, text="Browse...", command=self.browse_right).grid(row=row, column=2, padx=5, pady=4)

        row += 1
        tk.Label(root, text="Output Folder:").grid(row=row, column=0, sticky="e", padx=5, pady=4)
        tk.Entry(root, textvariable=self.output_var, width=50).grid(row=row, column=1, padx=5, pady=4)
        tk.Button(root, text="Browse...", command=self.browse_output).grid(row=row, column=2, padx=5, pady=4)

        row += 1
        tk.Button(root, text="Run", command=self.run, width=20).grid(
            row=row, column=0, columnspan=3, pady=12
        )

    def browse_left(self) -> None:
        path: str = filedialog.askdirectory()
        if path:
            self.folder_left_var.set(path)

    def browse_right(self) -> None:
        path: str = filedialog.askdirectory()
        if path:
            self.folder_right_var.set(path)

    def browse_output(self) -> None:
        path: str = filedialog.askdirectory()
        if path:
            self.output_var.set(path)

    def run(self) -> None:
        left: str = self.folder_left_var.get().strip()
        right: str = self.folder_right_var.get().strip()
        output: str = self.output_var.get().strip()

        if not left or not right or not output:
            messagebox.showerror("Error", "All fields are required.")
            return

        left_path: Path = Path(left)
        right_path: Path = Path(right)
        output_path: Path = Path(output)

        if not left_path.is_dir():
            messagebox.showerror("Error", f"Left folder not found:\n{left_path}")
            return
        if not right_path.is_dir():
            messagebox.showerror("Error", f"Right folder not found:\n{right_path}")
            return

        try:
            skipped, changed, added, deleted = run_diff(left_path, right_path, output_path)
        except Exception as e:
            messagebox.showerror("Error", str(e))
            return

        messagebox.showinfo(
            "Done",
            f"Identical (skipped): {skipped}\n"
            f"Changed: {changed}\n"
            f"Added (new in right): {added}\n"
            f"Deleted (missing from right): {deleted}\n\n"
            f"Results saved to: {output_path.resolve()}"
        )


if __name__ == "__main__":
    root: tk.Tk = tk.Tk()
    App(root)
    root.mainloop()
