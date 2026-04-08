from pathlib import Path
import json
import os

import matplotlib
matplotlib.use('Agg')

import matplotlib.pyplot as plt
import pandas as pd
from pymongo import MongoClient
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler


BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / "inventario_mongodb.json"
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/")
DB_NAME = os.getenv("NORTHWIND_DB", "Northwind_Analytics")


def load_inventory_dataframe(db):
    collection = db["Inventario"]
    if collection.count_documents({}) == 0:
        with JSON_PATH.open("r", encoding="utf-8") as archivo:
            datos = json.load(archivo)
        if datos:
            collection.insert_many(datos)
    return pd.json_normalize(list(collection.find({}, {"_id": 0})))


def save_collection(db, name, df):
    collection = db[name]
    collection.delete_many({})
    if not df.empty:
        collection.insert_many(json.loads(df.to_json(orient="records", force_ascii=False)))


def build_clusters(df_inventario):
    inv = df_inventario.copy()
    inv["Producto_ID"] = pd.to_numeric(inv["Producto.Producto_ID"], errors="coerce").fillna(0).astype(int)
    inv["Producto_Nombre"] = inv["Producto.Producto_Nombre"].astype(str)
    inv["Categoria"] = inv["Producto.Categoria.Categoria_Nombre"].astype(str)
    inv["Pais_Proveedor"] = inv["Producto.Proveedor.Geografia_Proveedor.Pais"].astype(str)
    inv["Precio_Actual"] = pd.to_numeric(inv["Producto.Precio_Actual"], errors="coerce").fillna(0)
    inv["Stock_Actual"] = pd.to_numeric(inv["Metricas_Stock.Stock_Actual"], errors="coerce").fillna(0)
    inv["Capital_Inmovilizado"] = pd.to_numeric(inv["Metricas_Stock.Capital_Inmovilizado"], errors="coerce").fillna(0)
    inv["Dias_Inactividad"] = pd.to_numeric(inv["Metricas_Stock.Dias_Inactividad"], errors="coerce").fillna(0)
    inv["Nivel_Reorden"] = pd.to_numeric(inv["Metricas_Stock.Nivel_Reorden"], errors="coerce").fillna(0)
    inv["Unidades_En_Transito"] = pd.to_numeric(inv["Metricas_Stock.Unidades_En_Transito"], errors="coerce").fillna(0)

    features = inv[[
        "Stock_Actual",
        "Capital_Inmovilizado",
        "Dias_Inactividad",
        "Nivel_Reorden",
        "Unidades_En_Transito",
    ]]
    scaled = StandardScaler().fit_transform(features)
    inv["Cluster_ID"] = KMeans(n_clusters=min(3, len(inv)), random_state=42, n_init=10).fit_predict(scaled)

    cluster_means = inv.groupby("Cluster_ID")["Capital_Inmovilizado"].mean().sort_values()
    cluster_names = {
        cluster_means.index[0]: "1. Bajo Riesgo",
        cluster_means.index[min(1, len(cluster_means) - 1)]: "2. Riesgo Medio",
        cluster_means.index[min(2, len(cluster_means) - 1)]: "3. Alto Riesgo",
    }
    inv["Perfil_Stock"] = inv["Cluster_ID"].map(cluster_names)
    return inv


def print_dataframe(title, df, max_rows=10):
    print(f"\n{title}")
    if df.empty:
        print("(vacio)")
        return
    print(df.head(max_rows).to_string(index=False))


def main():
    client = MongoClient(MONGODB_URI)
    db = client[DB_NAME]
    inv = build_clusters(load_inventory_dataframe(db))

    print_dataframe("Clusters Inventario (muestra)", inv)

    save_collection(db, "Inventario_Clusters", inv)
    inv.to_json(BASE_DIR / "inventario_clusters.json", orient="records", force_ascii=False, indent=4)

    plt.figure(figsize=(10, 6))
    plt.scatter(inv["Stock_Actual"], inv["Capital_Inmovilizado"], c=inv["Cluster_ID"], cmap="plasma", s=80)
    plt.title("Clusters de inventario")
    plt.xlabel("Stock actual")
    plt.ylabel("Capital inmovilizado")
    plt.tight_layout()
    plt.savefig(BASE_DIR / "inventario_clusters.png")
    plt.close()

    print("Inventario listo: clusters generados.")


if __name__ == "__main__":
    main()
