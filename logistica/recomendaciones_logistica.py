from pathlib import Path
import json
import os
import pandas as pd
from pymongo import MongoClient

# Funciones heredadas del módulo de kmeans
from logistica_kmeans import save_collection

# Rutas y variables de entorno
BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / 'logistica_mongodb.json'
MONGODB_URI = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
DB_NAME = os.getenv('NORTHWIND_DB', 'Northwind_Analytics')

def load_data_and_clusters(db):
    """
    Extrae las transacciones logísticas y los clústeres geopolíticos pre-calculados.
    """
    coleccion_logistica = db['Logistica']
    coleccion_segmentos = db['Logistica_Clusters']

    # Validación estricta de dependencias
    if coleccion_logistica.count_documents({}) == 0:
        raise ValueError('La colección Logística está vacía. Verifica la carga inicial.')
    if coleccion_segmentos.count_documents({}) == 0:
        raise ValueError('No se encontraron clústeres. ¡Ejecuta logistica_kmeans.py primero!')

    # Extracción y aplanamiento
    log = pd.json_normalize(list(coleccion_logistica.find({}, {'_id': 0})))
    clusters = pd.json_normalize(list(coleccion_segmentos.find({}, {'_id': 0})))

    # Aseguramos el formato de las columnas necesarias para calcular promedios de paquetera
    log['Costo_Flete'] = pd.to_numeric(log['Metricas_Envio.Costo_Flete'], errors='coerce').fillna(0)
    log['Dias_Preparacion'] = pd.to_numeric(log['Metricas_Envio.Dias_Preparacion'], errors='coerce').fillna(0)
    log['Dias_Retraso'] = pd.to_numeric(log['Metricas_Envio.Dias_Retraso'], errors='coerce').fillna(0)
    log['Compania_Envio'] = log['Compania_Envio.Nombre_Compania'].astype(str)

    return log, clusters

def knowledge_recommendations(log, clusters):
    # 1. Calculamos el perfil promedio histórico de cada paquetera (Compania_Envio)
    companies = log.groupby('Compania_Envio').agg(
        Costo_Promedio=('Costo_Flete', 'mean'),
        Retraso_Promedio=('Dias_Retraso', 'mean'),
        Preparacion_Promedio=('Dias_Preparacion', 'mean')
    ).reset_index()

    rows = []
    # 2. Iteramos directamente sobre los clústeres (Países) en lugar de recalcularlos
    for _, cluster_row in clusters.iterrows():
        country = cluster_row['Pais_Destino']
        perfil = cluster_row['Perfil_Logistica']
        
        # 3. Motor de Inferencia (Reglas de Negocio cruzadas con el Clúster)
        if perfil == '3. Critico':
            # Escenario Urgente: El país sufre retrasos severos. Recomendar la paquetera más puntual sin importar costo.
            recommended = companies.sort_values(['Retraso_Promedio', 'Costo_Promedio']).iloc[0]
            scenario = 'Urgente (Priorizar Puntualidad)'
        elif perfil == '1. Puntual':
            # Escenario Económico: El país no tiene problemas de retraso. Ahorrar dinero eligiendo la paquetera más barata.
            recommended = companies.sort_values(['Costo_Promedio', 'Retraso_Promedio']).iloc[0]
            scenario = 'Económico (Priorizar Ahorro)'
        else:
            # Escenario Balanceado: Perfil intermedio.
            companies['Score_Balanceado'] = companies['Retraso_Promedio'].rank() + companies['Costo_Promedio'].rank()
            recommended = companies.sort_values('Score_Balanceado').iloc[0]
            scenario = 'Balanceado (Costo/Tiempo)'

        rows.append({
            'Pais_Destino': country,
            'Perfil_Logistica': perfil,
            'Sistema': 'Conocimiento',
            'Escenario': scenario,
            'Compania_Recomendada': recommended['Compania_Envio'],
            'Costo_Promedio': float(recommended['Costo_Promedio']),
            'Retraso_Promedio': float(recommended['Retraso_Promedio']),
            'Preparacion_Promedio': float(recommended['Preparacion_Promedio'])
        })
    return pd.DataFrame(rows)

def print_dataframe(title, df, max_rows=10):
    print(f"\n{title}")
    if df.empty:
        print("(vacio)")
        return
    print(df.head(max_rows).to_string(index=False))

def main():
    client = MongoClient(MONGODB_URI)
    db = client[DB_NAME]
    
    # 1. Extracción Orquestada
    print("1. Cargando historial logístico y clústeres geopolíticos desde MongoDB...")
    log, clusters = load_data_and_clusters(db)

    # 2. Generación del Motor de Enrutamiento
    print("2. Procesando reglas de negocio para enrutamiento inteligente...")
    know = knowledge_recommendations(log, clusters)

    # 3. Muestras de resultados
    print_dataframe("Recomendaciones Logística - Enrutamiento Automático (muestra)", know)

    # 4. Persistencia
    print("3. Persistiendo recomendaciones en MongoDB y JSON...")
    save_collection(db, 'Recomendaciones_Logistica_Conocimiento', know)
    know.to_json(BASE_DIR / 'recomendaciones_logistica_conocimiento.json', orient='records', force_ascii=False, indent=4)

    print('\n¡Pipeline de recomendación de Logística finalizado con éxito!')

if __name__ == '__main__':
    main()