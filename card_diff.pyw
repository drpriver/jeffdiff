#!/usr/bin/env python3
"""
Card Diff — compare card images between two folders based on a change list.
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
from PIL import Image


IMAGE_EXTS: set[str] = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


def find_card_file(folder: Path, card_name: str) -> Path | None:
    for ext in IMAGE_EXTS:
        path: Path = folder / (card_name + ext)
        if path.exists():
            return path
    return None


def make_side_by_side(img_a_path: Path, img_b_path: Path, output_path: Path) -> None:
    img_a: Image.Image = Image.open(img_a_path)
    img_b: Image.Image = Image.open(img_b_path)

    target_h: int = max(img_a.height, img_b.height)
    if img_a.height != target_h:
        scale: float = target_h / img_a.height
        img_a = img_a.resize((int(img_a.width * scale), target_h), Image.LANCZOS)
    if img_b.height != target_h:
        scale = target_h / img_b.height
        img_b = img_b.resize((int(img_b.width * scale), target_h), Image.LANCZOS)

    gap: int = 10
    combined: Image.Image = Image.new("RGB", (img_a.width + gap + img_b.width, target_h), (128, 128, 128))
    combined.paste(img_a, (0, 0))
    combined.paste(img_b, (img_a.width + gap, 0))
    combined.save(output_path)


def get_card_names_in_folder(folder: Path) -> dict[str, str]:
    names: dict[str, str] = {}
    for f in folder.iterdir():
        if f.is_file() and f.suffix.lower() in IMAGE_EXTS:
            names[f.stem] = f.name
    return names


def run_diff(card_list_path: Path, folder_a: Path, folder_b: Path, output_dir: Path) -> tuple[int, int, int, int]:
    card_names: list[str] = [line.strip() for line in card_list_path.read_text().splitlines() if line.strip()]
    card_names_set: set[str] = set(card_names)

    comparisons_dir: Path = output_dir / "comparisons"
    comparisons_dir.mkdir(parents=True, exist_ok=True)

    list_only_one: list[tuple[str, str | None, str]] = []
    in_both_count: int = 0

    for name in card_names:
        file_a: Path | None = find_card_file(folder_a, name)
        file_b: Path | None = find_card_file(folder_b, name)

        if file_a and file_b:
            out_path: Path = comparisons_dir / f"{name}.png"
            make_side_by_side(file_a, file_b, out_path)
            in_both_count += 1
        elif file_a:
            list_only_one.append((name, file_a.name, folder_a.name))
        elif file_b:
            list_only_one.append((name, file_b.name, folder_b.name))
        else:
            list_only_one.append((name, None, "neither folder"))

    names_a: dict[str, str] = get_card_names_in_folder(folder_a)
    names_b: dict[str, str] = get_card_names_in_folder(folder_b)

    only_in_a: set[str] = set(names_a) - set(names_b) - card_names_set
    only_in_b: set[str] = set(names_b) - set(names_a) - card_names_set

    not_on_list: list[tuple[str, str]] = []
    for name in sorted(only_in_a):
        not_on_list.append((names_a[name], folder_a.name))
    for name in sorted(only_in_b):
        not_on_list.append((names_b[name], folder_b.name))

    list_only_path: Path = output_dir / "on_list_missing_from_folder.txt"
    with open(list_only_path, "w") as f:
        if list_only_one:
            for card_name, filename, folder_name in list_only_one:
                if filename:
                    f.write(f"{filename} -- only in: {folder_name}\n")
                else:
                    f.write(f"{card_name} -- not found in either folder\n")
        else:
            f.write("All cards on the list exist in both folders.\n")

    unlisted_path: Path = output_dir / "not_on_list_only_one_folder.txt"
    with open(unlisted_path, "w") as f:
        if not_on_list:
            for filename, folder_name in not_on_list:
                f.write(f"{filename} -- only in: {folder_name}\n")
        else:
            f.write("No unlisted files found in only one folder.\n")

    return in_both_count, len(list_only_one), len(not_on_list), len(card_names)


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root: tk.Tk = root
        root.title("Card Diff")
        root.resizable(False, False)

        self.card_list_var: tk.StringVar = tk.StringVar()
        self.folder_a_var: tk.StringVar = tk.StringVar()
        self.folder_b_var: tk.StringVar = tk.StringVar()
        self.output_var: tk.StringVar = tk.StringVar(value="output")

        row: int = 0
        tk.Label(root, text="Card List (.txt):").grid(row=row, column=0, sticky="e", padx=5, pady=4)
        tk.Entry(root, textvariable=self.card_list_var, width=50).grid(row=row, column=1, padx=5, pady=4)
        tk.Button(root, text="Browse...", command=self.browse_card_list).grid(row=row, column=2, padx=5, pady=4)

        row += 1
        tk.Label(root, text="Folder A:").grid(row=row, column=0, sticky="e", padx=5, pady=4)
        tk.Entry(root, textvariable=self.folder_a_var, width=50).grid(row=row, column=1, padx=5, pady=4)
        tk.Button(root, text="Browse...", command=self.browse_folder_a).grid(row=row, column=2, padx=5, pady=4)

        row += 1
        tk.Label(root, text="Folder B:").grid(row=row, column=0, sticky="e", padx=5, pady=4)
        tk.Entry(root, textvariable=self.folder_b_var, width=50).grid(row=row, column=1, padx=5, pady=4)
        tk.Button(root, text="Browse...", command=self.browse_folder_b).grid(row=row, column=2, padx=5, pady=4)

        row += 1
        tk.Label(root, text="Output Folder:").grid(row=row, column=0, sticky="e", padx=5, pady=4)
        tk.Entry(root, textvariable=self.output_var, width=50).grid(row=row, column=1, padx=5, pady=4)
        tk.Button(root, text="Browse...", command=self.browse_output).grid(row=row, column=2, padx=5, pady=4)

        row += 1
        tk.Button(root, text="Run", command=self.run, width=20).grid(
            row=row, column=0, columnspan=3, pady=12
        )

    def browse_card_list(self) -> None:
        path: str = filedialog.askopenfilename(filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if path:
            self.card_list_var.set(path)

    def browse_folder_a(self) -> None:
        path: str = filedialog.askdirectory()
        if path:
            self.folder_a_var.set(path)

    def browse_folder_b(self) -> None:
        path: str = filedialog.askdirectory()
        if path:
            self.folder_b_var.set(path)

    def browse_output(self) -> None:
        path: str = filedialog.askdirectory()
        if path:
            self.output_var.set(path)

    def run(self) -> None:
        card_list: str = self.card_list_var.get().strip()
        folder_a: str = self.folder_a_var.get().strip()
        folder_b: str = self.folder_b_var.get().strip()
        output: str = self.output_var.get().strip()

        if not card_list or not folder_a or not folder_b or not output:
            messagebox.showerror("Error", "All fields are required.")
            return

        card_list_path: Path = Path(card_list)
        folder_a_path: Path = Path(folder_a)
        folder_b_path: Path = Path(folder_b)
        output_path: Path = Path(output)

        if not card_list_path.exists():
            messagebox.showerror("Error", f"Card list not found:\n{card_list_path}")
            return
        if not folder_a_path.is_dir():
            messagebox.showerror("Error", f"Folder A not found:\n{folder_a_path}")
            return
        if not folder_b_path.is_dir():
            messagebox.showerror("Error", f"Folder B not found:\n{folder_b_path}")
            return

        try:
            both, listed_missing, unlisted, total = run_diff(
                card_list_path, folder_a_path, folder_b_path, output_path
            )
        except Exception as e:
            messagebox.showerror("Error", str(e))
            return

        messagebox.showinfo(
            "Done",
            f"Cards on list: {total}\n"
            f"Side-by-side comparisons: {both}\n"
            f"On list, missing from a folder: {listed_missing}\n"
            f"Not on list, only in one folder: {unlisted}\n\n"
            f"Results saved to: {output_path.resolve()}"
        )


if __name__ == "__main__":
    root: tk.Tk = tk.Tk()
    App(root)
    root.mainloop()
