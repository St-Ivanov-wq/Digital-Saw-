"""
Tkinter UI logic for the sheet cutting app.
"""
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from config import DEFAULT_SHEET_SIZES
from export.google_sheets import GoogleSheetsExporter
from models.part import Part
from packing.engine import PackingEngine
from visualization.visualizer import CuttingPlanVisualizer

# Label, attribute of Part, type
FIELDS = [
    ("Означение", "ref", str),
    ("Име", "name", str),
    ("Материал", "material", str),
    ("Дебелина (мм)", "thickness", float),
    ("Ширина (мм)", "width", float),
    ("Височина (мм)", "height", float),
    ("Количество", "qty", int),
]


class SheetCuttingApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Дигитален Трион")
        self.root.geometry("1000x800")

        self.parts = []
        self.sheets = []
        self.sheet_sizes = list(DEFAULT_SHEET_SIZES)
        self.next_part_id = 1
        self.editing_part = None
        # Worker threads never touch Tk; they send results through this queue
        self.messages = queue.Queue()

        self.setup_ui()
        self.poll_messages()

    def setup_ui(self):
        input_frame = ttk.LabelFrame(self.root, text="Детайли на част")
        input_frame.pack(padx=10, pady=10, fill=tk.X)
        self.entries = {}
        for row, (label, attr, _) in enumerate(FIELDS):
            ttk.Label(input_frame, text=f"{label}:").grid(row=row, column=0, padx=5, pady=2, sticky=tk.W)
            entry = ttk.Entry(input_frame, width=25)
            entry.grid(row=row, column=1, padx=5, pady=2)
            self.entries[attr] = entry
        buttons = ttk.Frame(input_frame)
        buttons.grid(row=len(FIELDS), column=0, columnspan=2, pady=5, sticky=tk.W)
        self.save_button = ttk.Button(buttons, text="Добави част", command=self.save_part)
        self.save_button.pack(side=tk.LEFT, padx=5)
        ttk.Button(buttons, text="Отказ", command=self.cancel_edit).pack(side=tk.LEFT, padx=5)

        sizes_frame = ttk.LabelFrame(input_frame, text="Размери на листове (мм)")
        sizes_frame.grid(row=0, column=2, rowspan=len(FIELDS), padx=30, sticky=tk.N)
        self.size_vars = []
        for size in self.sheet_sizes:
            var = tk.BooleanVar(value=True)
            ttk.Checkbutton(sizes_frame, text=f"{size[0]} x {size[1]}", variable=var).pack(
                anchor=tk.W, padx=10, pady=2)
            self.size_vars.append(var)

        table_frame = ttk.LabelFrame(self.root, text="Списък на части")
        table_frame.pack(padx=10, pady=5, fill=tk.BOTH, expand=True)
        columns = [attr for _, attr, _ in FIELDS]
        self.parts_tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        for label, attr, _ in FIELDS:
            self.parts_tree.heading(attr, text=label)
            self.parts_tree.column(attr, width=110)
        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.parts_tree.yview)
        self.parts_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.parts_tree.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        button_frame = ttk.Frame(self.root)
        button_frame.pack(padx=10, pady=10, fill=tk.X)
        ttk.Button(button_frame, text="Редактирай", command=self.edit_part).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Изтрий", command=self.delete_part).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Изчисти всичко", command=self.clear_all).pack(side=tk.LEFT, padx=5)
        self.calc_button = ttk.Button(button_frame, text="Изчисли план", command=self.calculate)
        self.calc_button.pack(side=tk.LEFT, padx=5)
        self.show_button = ttk.Button(button_frame, text="Покажи план", command=self.show_plan, state=tk.DISABLED)
        self.show_button.pack(side=tk.LEFT, padx=5)
        self.export_button = ttk.Button(
            button_frame, text="Експорт в Google Sheets", command=self.export_plan, state=tk.DISABLED)
        self.export_button.pack(side=tk.LEFT, padx=5)

        self.progress = ttk.Progressbar(self.root, maximum=100)
        self.progress.pack(padx=10, fill=tk.X)
        self.status_bar = ttk.Label(self.root, text="Добавете части, за да започнете.", relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    # Parts

    def read_entries(self):
        values = {}
        for label, attr, kind in FIELDS:
            text = self.entries[attr].get().strip()
            if not text:
                raise ValueError(f"Попълнете полето „{label}“.")
            try:
                value = kind(text.replace(",", ".")) if kind is float else kind(text)
            except ValueError:
                raise ValueError(f"Невалидна стойност за „{label}“.") from None
            if kind is not str and not 0 < value < float("inf"):
                raise ValueError(f"„{label}“ трябва да е положително число.")
            values[attr] = value
        return values

    def save_part(self):
        """Add a new part, or save the one being edited."""
        try:
            values = self.read_entries()
        except ValueError as e:
            messagebox.showerror("Грешка", str(e))
            return
        if self.editing_part:
            for attr, value in values.items():
                setattr(self.editing_part, attr, value)
        else:
            self.parts.append(Part(part_id=self.next_part_id, **values))
            self.next_part_id += 1
        self.cancel_edit()
        self.parts_changed()

    def selected_part(self):
        selection = self.parts_tree.selection()
        return self.parts[self.parts_tree.index(selection[0])] if selection else None

    def edit_part(self):
        part = self.selected_part()
        if part:
            self.cancel_edit()
            self.editing_part = part
            for attr, entry in self.entries.items():
                entry.insert(0, str(getattr(part, attr)))
            self.save_button.config(text="Запази")

    def cancel_edit(self):
        self.editing_part = None
        self.save_button.config(text="Добави част")
        for entry in self.entries.values():
            entry.delete(0, tk.END)

    def delete_part(self):
        part = self.selected_part()
        if part:
            self.parts.remove(part)
            self.cancel_edit()
            self.parts_changed()

    def clear_all(self):
        self.parts = []
        self.cancel_edit()
        self.parts_changed()

    def parts_changed(self):
        """Refresh the table and drop the plan, which no longer matches the parts."""
        self.parts_tree.delete(*self.parts_tree.get_children())
        for part in self.parts:
            self.parts_tree.insert("", tk.END, values=[getattr(part, attr) for _, attr, _ in FIELDS])
        self.set_plan([])
        self.set_status(f"Брой части: {sum(p.qty for p in self.parts)}", 0)

    # Calculation, plan and export

    def calculate(self):
        sizes = [size for size, var in zip(self.sheet_sizes, self.size_vars) if var.get()]
        if not self.parts or not sizes:
            messagebox.showwarning("Предупреждение", "Добавете части и изберете поне един размер на лист.")
            return
        self.set_plan([])
        self.calc_button.config(state=tk.DISABLED)
        # Copies, so that edits during the calculation do not affect it
        parts = [Part(p.id, p.ref, p.name, p.material, p.thickness, p.width, p.height, p.qty) for p in self.parts]
        source = [p.to_dict() for p in self.parts]

        def work():
            sheets = PackingEngine(sizes).calculate_plan(
                parts, lambda message: self.messages.put(("progress", message)))
            self.messages.put(("plan", (sheets, source)))

        threading.Thread(target=work, daemon=True).start()

    def show_plan(self):
        CuttingPlanVisualizer(self.root, self.sheets)

    def export_plan(self):
        key_file = filedialog.askopenfilename(
            title="Ключ на Google service account", filetypes=[("JSON", "*.json")])
        if not key_file:
            return
        sheets = self.sheets
        self.set_status("Експортиране...", 0)
        self.export_button.config(state=tk.DISABLED)

        def work():
            self.messages.put(("exported", GoogleSheetsExporter(key_file).export_cutting_plan(sheets)))

        threading.Thread(target=work, daemon=True).start()

    def poll_messages(self):
        while True:
            try:
                kind, data = self.messages.get_nowait()
            except queue.Empty:
                break
            if kind == "progress":
                self.set_status(*data)
            elif kind == "plan":
                self.finish_calculation(*data)
            elif kind == "exported":
                self.finish_export(data)
        self.root.after(100, self.poll_messages)

    def finish_calculation(self, sheets, source):
        self.calc_button.config(state=tk.NORMAL)
        if not sheets:
            messagebox.showerror("Грешка", self.status_bar.cget("text"))
        elif source != [p.to_dict() for p in self.parts]:
            self.set_status("Частите са променени. Изчислете плана отново.", 0)
        else:
            self.set_plan(sheets)
            self.set_status(f"Готово. Брой листове: {len(sheets)}", 100)
            self.show_plan()

    def finish_export(self, spreadsheet_id):
        self.set_plan(self.sheets)
        if spreadsheet_id:
            url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}"
            self.set_status(f"Експортирано: {url}", 100)
            messagebox.showinfo("Успех", f"Планът е експортиран:\n{url}")
        else:
            self.set_status("Експортирането е неуспешно.", 0)
            messagebox.showerror("Грешка", "Експортирането е неуспешно. Подробности има в конзолата.")

    def set_plan(self, sheets):
        self.sheets = sheets
        state = tk.NORMAL if sheets else tk.DISABLED
        self.show_button.config(state=state)
        self.export_button.config(state=state)

    def set_status(self, text, progress):
        self.status_bar.config(text=text)
        self.progress.config(value=progress)
