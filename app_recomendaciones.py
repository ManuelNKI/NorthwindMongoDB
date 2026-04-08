from __future__ import annotations

from pathlib import Path
import json
import tkinter as tk
from tkinter import messagebox, ttk

BASE_DIR = Path(__file__).resolve().parent

VENTAS_DIR = BASE_DIR / "ventas"
INVENTARIO_DIR = BASE_DIR / "inventario"
LOGISTICA_DIR = BASE_DIR / "logistica"
COTAS_DIR = BASE_DIR / "cotas"

VENTAS_COLAB_JSON = VENTAS_DIR / "recomendaciones_ventas_colaborativo.json"
VENTAS_CONTENIDO_JSON = VENTAS_DIR / "recomendaciones_ventas_contenido.json"
VENTAS_CONOC_JSON = VENTAS_DIR / "recomendaciones_ventas_conocimiento.json"

INVENTARIO_JSON = INVENTARIO_DIR / "recomendaciones_inventario_conocimiento.json"
LOGISTICA_JSON = LOGISTICA_DIR / "recomendaciones_logistica_conocimiento.json"
COTAS_JSON = COTAS_DIR / "recomendaciones_cotas_conocimiento.json"


def load_json(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"No se encontro el archivo: {path}")
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError(f"Formato JSON no esperado: {path}")
    return data


class RecomendacionesApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Sistema de recomendaciones")
        self.root.geometry("1000x600")

        # Carga en memoria directa de TODOS los JSON pre-calculados
        self.data_ventas_colab = self._load_sales_recs(VENTAS_COLAB_JSON)
        self.data_ventas_conten = self._load_sales_recs(VENTAS_CONTENIDO_JSON)
        self.data_ventas_conoc = self._load_sales_recs(VENTAS_CONOC_JSON)
        self.data_inventario = self._load_inventario_recs(INVENTARIO_JSON)
        self.data_logistica = self._load_logistica_recs(LOGISTICA_JSON)
        self.data_cotas = self._load_cotas_recs(COTAS_JSON)

        self._build_ui()

    def _build_ui(self) -> None:
        container = ttk.Frame(self.root, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        form = ttk.Frame(container)
        form.pack(fill=tk.X)

        ttk.Label(form, text="Area").grid(row=0, column=0, sticky=tk.W, padx=4, pady=4)
        self.area_var = tk.StringVar(value="Ventas")
        self.area_combo = ttk.Combobox(form, textvariable=self.area_var, state="readonly")
        self.area_combo["values"] = ["Ventas", "Inventario", "Logistica", "Cotas"]
        self.area_combo.grid(row=0, column=1, sticky=tk.W, padx=4, pady=4)
        self.area_combo.bind("<<ComboboxSelected>>", self._on_area_change)

        ttk.Label(form, text="Tipo").grid(row=0, column=2, sticky=tk.W, padx=4, pady=4)
        self.tipo_var = tk.StringVar(value="Colaborativo")
        self.tipo_combo = ttk.Combobox(form, textvariable=self.tipo_var, state="readonly")
        self.tipo_combo["values"] = ["Colaborativo", "Contenido", "Conocimiento"]
        self.tipo_combo.grid(row=0, column=3, sticky=tk.W, padx=4, pady=4)

        self.id_label = ttk.Label(form, text="Cliente_ID")
        self.id_label.grid(row=1, column=0, sticky=tk.W, padx=4, pady=4)
        self.id_var = tk.StringVar()
        self.id_entry = ttk.Entry(form, textvariable=self.id_var, width=30)
        self.id_entry.grid(row=1, column=1, sticky=tk.W, padx=4, pady=4)

        self.search_button = ttk.Button(form, text="Buscar", command=self._handle_search)
        self.search_button.grid(row=1, column=2, sticky=tk.W, padx=4, pady=4)

        self.status_var = tk.StringVar(value="Listo")
        ttk.Label(container, textvariable=self.status_var).pack(anchor=tk.W, pady=(6, 0))

        table_frame = ttk.Frame(container)
        table_frame.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        self.table = ttk.Treeview(table_frame, columns=(), show="headings")
        self.table.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.table.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.table.configure(yscrollcommand=scrollbar.set)

        self._set_table_columns([], [])

    def _set_table_columns(self, columns: list[str], headings: list[str]) -> None:
        self.table.delete(*self.table.get_children())
        self.table["columns"] = columns
        for column in self.table["columns"]:
            self.table.heading(column, text=column)
            self.table.column(column, width=150, anchor=tk.W, stretch=True)
        for column, heading in zip(columns, headings):
            self.table.heading(column, text=heading)

    def _on_area_change(self, _event: object) -> None:
        area = self.area_var.get()
        if area == "Ventas":
            self.tipo_combo["values"] = ["Colaborativo", "Contenido", "Conocimiento"]
            self.tipo_var.set("Colaborativo")
            self.id_label.configure(text="Cliente_ID")
        elif area == "Inventario":
            self.tipo_combo["values"] = ["Conocimiento"]
            self.tipo_var.set("Conocimiento")
            self.id_label.configure(text="Producto_ID")
        elif area == "Logistica":
            self.tipo_combo["values"] = ["Conocimiento"]
            self.tipo_var.set("Conocimiento")
            self.id_label.configure(text="Pais_Destino")
        else:
            self.tipo_combo["values"] = ["Conocimiento"]
            self.tipo_var.set("Conocimiento")
            self.id_label.configure(text="Empleado_ID")

        self._set_table_columns([], [])
        self.status_var.set("Listo")

    def _handle_search(self) -> None:
        area = self.area_var.get()
        tipo = self.tipo_var.get()
        key = self.id_var.get().strip()

        if not key:
            messagebox.showwarning("Falta dato", "Ingresa el identificador solicitado.")
            return

        if area == "Ventas":
            self._show_sales_recs(tipo, key)
        elif area == "Inventario":
            self._show_inventory_recs(key)
        elif area == "Logistica":
            self._show_logistics_recs(key)
        else:
            self._show_cotas_recs(key)

    def _show_sales_recs(self, tipo: str, cliente_id: str) -> None:
        if tipo == "Colaborativo":
            data = self.data_ventas_colab.get(cliente_id)
        elif tipo == "Conocimiento":
            data = self.data_ventas_conoc.get(cliente_id)
        else:
            # Lectura instantánea desde memoria para el sistema de contenido
            data = self.data_ventas_conten.get(cliente_id)

        if not data:
            messagebox.showinfo("Sin resultados", "No se encontraron recomendaciones para ese Cliente_ID.")
            self._set_table_columns([], [])
            return

        columns = ["Producto_ID", "Producto_Nombre", "Score", "Motivo"]
        self._set_table_columns(columns, columns)
        for rec in data:
            self.table.insert("", tk.END, values=(
                rec.get("Producto_ID", ""),
                rec.get("Producto_Nombre", ""),
                rec.get("Score", ""),
                rec.get("Motivo", ""),
            ))
        self.status_var.set(f"{len(data)} recomendaciones encontradas.")

    def _show_inventory_recs(self, producto_id: str) -> None:
        data = self.data_inventario.get(str(producto_id))
        if not data:
            messagebox.showinfo("Sin resultados", "No se encontraron recomendaciones para ese Producto_ID.")
            self._set_table_columns([], [])
            return

        columns = [
            "Producto_ID",
            "Producto_Nombre",
            "Prioridad",
            "Accion_Recomendada",
        ]
        self._set_table_columns(columns, columns)
        self.table.insert("", tk.END, values=(
            data.get("Producto_ID", ""),
            data.get("Producto_Nombre", ""),
            data.get("Prioridad", ""),
            data.get("Accion_Recomendada", ""),
        ))
        self.status_var.set("1 recomendacion encontrada.")

    def _show_logistics_recs(self, pais: str) -> None:
        data = self.data_logistica.get(pais.lower())
        if not data:
            messagebox.showinfo("Sin resultados", "No se encontraron recomendaciones para ese Pais_Destino.")
            self._set_table_columns([], [])
            return

        columns = [
            "Pais_Destino",
            "Escenario",
            "Compania_Recomendada",
            "Costo_Promedio",
            "Retraso_Promedio",
            "Preparacion_Promedio",
        ]
        self._set_table_columns(columns, columns)
        self.table.insert("", tk.END, values=(
            data.get("Pais_Destino", ""),
            data.get("Escenario", ""),
            data.get("Compania_Recomendada", ""),
            data.get("Costo_Promedio", ""),
            data.get("Retraso_Promedio", ""),
            data.get("Preparacion_Promedio", ""),
        ))
        self.status_var.set("1 recomendacion encontrada.")

    def _show_cotas_recs(self, empleado_id: str) -> None:
        data = self.data_cotas.get(str(empleado_id))
        if not data:
            messagebox.showinfo("Sin resultados", "No se encontraron recomendaciones para ese Empleado_ID.")
            self._set_table_columns([], [])
            return

        columns = [
            "Empleado_ID",
            "Empleado_Nombre",
            "Prioridad",
            "Accion_Recomendada",
            "Meta_Promedio",
            "Venta_Promedio",
        ]
        self._set_table_columns(columns, columns)
        self.table.insert("", tk.END, values=(
            data.get("Empleado_ID", ""),
            data.get("Empleado_Nombre", ""),
            data.get("Prioridad", ""),
            data.get("Accion_Recomendada", ""),
            data.get("Meta_Promedio", ""),
            data.get("Venta_Promedio", ""),
        ))
        self.status_var.set("1 recomendacion encontrada.")

    @staticmethod
    def _load_sales_recs(path: Path) -> dict[str, list[dict]]:
        data = load_json(path)
        return {str(row.get("Cliente_ID")): row.get("Recomendaciones", []) for row in data}

    @staticmethod
    def _load_inventario_recs(path: Path) -> dict[str, dict]:
        data = load_json(path)
        return {str(row.get("Producto_ID")): row for row in data}

    @staticmethod
    def _load_logistica_recs(path: Path) -> dict[str, dict]:
        data = load_json(path)
        return {str(row.get("Pais_Destino", "")).lower(): row for row in data}

    @staticmethod
    def _load_cotas_recs(path: Path) -> dict[str, dict]:
        data = load_json(path)
        return {str(row.get("Empleado_ID")): row for row in data}


def main() -> None:
    root = tk.Tk()
    app = RecomendacionesApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()