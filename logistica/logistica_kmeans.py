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
JSON_PATH = BASE_DIR / "logistica_mongodb.json"
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/")
DB_NAME = os.getenv("NORTHWIND_DB", "Northwind_Analytics")


def load_logistics_dataframe(db):
    collection = db["Logistica"]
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


def build_clusters(df_logistica):
    log = df_logistica.copy()
    log["Pais_Destino"] = log["Cliente.Geografia_Cliente.Pais"].astype(str)
    log["Compania_Envio"] = log["Compania_Envio.Nombre_Compania"].astype(str)
    log["Costo_Flete"] = pd.to_numeric(log["Metricas_Envio.Costo_Flete"], errors="coerce").fillna(0)
    log["Dias_Preparacion"] = pd.to_numeric(log["Metricas_Envio.Dias_Preparacion"], errors="coerce").fillna(0)
    log["Dias_Retraso"] = pd.to_numeric(log["Metricas_Envio.Dias_Retraso"], errors="coerce").fillna(0)

    countries = log.groupby("Pais_Destino").agg(
        Costo_Promedio=("Costo_Flete", "mean"),
        Retraso_Promedio=("Dias_Retraso", "mean"),
        Preparacion_Promedio=("Dias_Preparacion", "mean"),
    ).reset_index()

    scaled = StandardScaler().fit_transform(countries[["Costo_Promedio", "Retraso_Promedio", "Preparacion_Promedio"]])
    countries["Cluster_ID"] = KMeans(n_clusters=min(3, len(countries)), random_state=42, n_init=10).fit_predict(scaled)

    cluster_means = countries.groupby("Cluster_ID")["Retraso_Promedio"].mean().sort_values()
    cluster_names = {
        cluster_means.index[0]: "1. Puntual",
        cluster_means.index[min(1, len(cluster_means) - 1)]: "2. Intermedio",
        cluster_means.index[min(2, len(cluster_means) - 1)]: "3. Critico",
    }
    countries["Perfil_Logistica"] = countries["Cluster_ID"].map(cluster_names)
    return countries


def print_dataframe(title, df, max_rows=10):
    print(f"\n{title}")
    if df.empty:
        print("(vacio)")
        return
    print(df.head(max_rows).to_string(index=False))


def main():
    client = MongoClient(MONGODB_URI)
    db = client[DB_NAME]
    countries = build_clusters(load_logistics_dataframe(db))

    print_dataframe("Clusters Logistica (muestra)", countries)

    save_collection(db, "Logistica_Clusters", countries)
    countries.to_json(BASE_DIR / "logistica_clusters.json", orient="records", force_ascii=False, indent=4)

    plt.figure(figsize=(10, 6))
    plt.scatter(countries["Costo_Promedio"], countries["Retraso_Promedio"], c=countries["Cluster_ID"], cmap="cividis", s=90)
    plt.title("Clusters de logistica")
    plt.xlabel("Costo promedio")
    plt.ylabel("Retraso promedio")
    plt.tight_layout()
    plt.savefig(BASE_DIR / "logistica_clusters.png")
    plt.close()

    print("Logistica lista: clusters generados.")


if __name__ == "__main__":
    main()
