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
JSON_PATH = BASE_DIR / "cotas_mongodb.json"
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/")
DB_NAME = os.getenv("NORTHWIND_DB", "Northwind_Analytics")


def load_targets_dataframe(db):
    collection = db["Cotas"]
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


def build_clusters(df_cotas):
    cotas = df_cotas.copy()
    cotas["Empleado_ID"] = pd.to_numeric(cotas["Empleado.Empleado_ID"], errors="coerce").fillna(0).astype(int)
    cotas["Empleado_Nombre"] = cotas["Empleado.Empleado_Nombre"].astype(str)
    cotas["Cargo"] = cotas["Empleado.Cargo"].astype(str)
    cotas["Pais"] = cotas["Empleado.Geografia_Empleado.Pais"].astype(str)
    cotas["Ciudad"] = cotas["Empleado.Geografia_Empleado.Ciudad"].astype(str)
    cotas["Monto_Meta_Mensual"] = pd.to_numeric(cotas["Monto_Meta_Mensual"], errors="coerce").fillna(0)
    cotas["Territorios"] = cotas["Empleado.Territorios_Asignados"].apply(lambda x: len(x) if isinstance(x, list) else 0)

    resumen = cotas.groupby(["Empleado_ID", "Empleado_Nombre", "Cargo", "Pais", "Ciudad"], dropna=False).agg(
        Meta_Promedio=("Monto_Meta_Mensual", "mean"),
        Meta_Total=("Monto_Meta_Mensual", "sum"),
        Cantidad_Registros=("Monto_Meta_Mensual", "count"),
        Territorios=("Territorios", "mean"),
    ).reset_index()

    scaled = StandardScaler().fit_transform(resumen[["Meta_Promedio", "Meta_Total", "Cantidad_Registros", "Territorios"]])
    resumen["Cluster_ID"] = KMeans(n_clusters=min(3, len(resumen)), random_state=42, n_init=10).fit_predict(scaled)

    cluster_means = resumen.groupby("Cluster_ID")["Meta_Total"].mean().sort_values()
    cluster_names = {
        cluster_means.index[0]: "1. Bajo Objetivo",
        cluster_means.index[min(1, len(cluster_means) - 1)]: "2. Objetivo Medio",
        cluster_means.index[min(2, len(cluster_means) - 1)]: "3. Alto Objetivo",
    }
    resumen["Perfil_Cota"] = resumen["Cluster_ID"].map(cluster_names)
    return cotas, resumen


def print_dataframe(title, df, max_rows=10):
    print(f"\n{title}")
    if df.empty:
        print("(vacio)")
        return
    print(df.head(max_rows).to_string(index=False))


def main():
    client = MongoClient(MONGODB_URI)
    db = client[DB_NAME]
    _, resumen = build_clusters(load_targets_dataframe(db))

    print_dataframe("Clusters Cotas (muestra)", resumen)

    save_collection(db, "Cotas_Clusters", resumen)
    resumen.to_json(BASE_DIR / "cotas_clusters.json", orient="records", force_ascii=False, indent=4)

    plt.figure(figsize=(10, 6))
    plt.scatter(resumen["Meta_Promedio"], resumen["Territorios"], c=resumen["Cluster_ID"], cmap="tab10", s=90)
    plt.title("Clusters de cotas")
    plt.xlabel("Meta promedio")
    plt.ylabel("Territorios asignados")
    plt.tight_layout()
    plt.savefig(BASE_DIR / "cotas_clusters.png")
    plt.close()

    print("Cotas listas: clusters generados.")


if __name__ == "__main__":
    main()
