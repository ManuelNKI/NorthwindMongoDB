from pathlib import Path
import json
import os
import pandas as pd
from pymongo import MongoClient

# Función heredada del módulo base
from inventario_kmeans import save_collection

# Rutas y variables de entorno
BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / 'inventario_mongodb.json'
MONGODB_URI = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
DB_NAME = os.getenv('NORTHWIND_DB', 'Northwind_Analytics')

def load_inventory_clusters(db):
    """
    Extrae directamente los clústeres de inventario pre-calculados.
    Como el K-Means de inventario ya trae todas las variables financieras,
    solo necesitamos esta colección.
    """
    coleccion_segmentos = db['Inventario_Clusters']

    # Validación estricta
    if coleccion_segmentos.count_documents({}) == 0:
        raise ValueError('No se encontraron clústeres. ¡Ejecuta inventario_kmeans.py primero!')

    # Extracción
    inv_clusters = pd.json_normalize(list(coleccion_segmentos.find({}, {'_id': 0})))
    return inv_clusters


def knowledge_recommendations(inv_clusters):
    rows = []
    # Iteramos sobre los productos ya segmentados
    for _, row in inv_clusters.iterrows():
        # Variables limpiadas previamente en el archivo de kmeans
        stock = float(row.get('Stock_Actual', 0))
        reorder = float(row.get('Nivel_Reorden', 0))
        inactivity = float(row.get('Dias_Inactividad', 0))
        capital = float(row.get('Capital_Inmovilizado', 0))
        perfil = row.get('Perfil_Stock', 'Desconocido')
        
        # Reglas de Inferencia del Gerente de Bodega
        if stock <= reorder:
            action = 'Reponer urgente'
            priority = 1
        elif inactivity >= inv_clusters['Dias_Inactividad'].median():
            action = 'Revisar rotacion'
            priority = 2
        else:
            action = 'Monitorear'
            priority = 3
            
        # Condición agregada de riesgo financiero
        if capital >= inv_clusters['Capital_Inmovilizado'].quantile(0.75):
            action += ' y optimizar capital'
            
        rows.append({
            'Producto_ID': int(row.get('Producto_ID', 0)),
            'Producto_Nombre': row.get('Producto_Nombre', 'Desconocido'),
            'Perfil_Stock': perfil,
            'Sistema': 'Conocimiento',
            'Prioridad': priority,
            'Accion_Recomendada': action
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
    print("1. Cargando clústeres de riesgo de inventario desde MongoDB...")
    inv_clusters = load_inventory_clusters(db)

    # 2. Generación de Alertas
    print("2. Procesando reglas de negocio para alertas de stock...")
    know = knowledge_recommendations(inv_clusters)

    # 3. Muestras de resultados
    print_dataframe("Recomendaciones Inventario - Alertas (muestra)", know)

    # 4. Persistencia
    print("3. Persistiendo recomendaciones de bodega en MongoDB y JSON...")
    save_collection(db, 'Recomendaciones_Inventario_Conocimiento', know)
    know.to_json(BASE_DIR / 'recomendaciones_inventario_conocimiento.json', orient='records', force_ascii=False, indent=4)

    print('\n¡Pipeline de recomendación de Inventario finalizado con éxito!')


if __name__ == '__main__':
    main()