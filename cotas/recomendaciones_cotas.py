from pathlib import Path
import json
import os
import pandas as pd
from pymongo import MongoClient

BASE_DIR = Path(__file__).resolve().parent
MONGODB_URI = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
DB_NAME = os.getenv('NORTHWIND_DB', 'Northwind_Analytics')

from cotas_kmeans import save_collection

def load_data_and_clusters(db):
    coleccion_cotas = db['Cotas']
    coleccion_segmentos = db['Cotas_Clusters']

    if coleccion_cotas.count_documents({}) == 0:
        raise ValueError('La colección Cotas está vacía.')
    if coleccion_segmentos.count_documents({}) == 0:
        raise ValueError('No se encontraron clústeres. ¡Ejecuta cotas_kmeans.py primero!')

    cotas = pd.json_normalize(list(coleccion_cotas.find({}, {'_id': 0})))
    resumen = pd.json_normalize(list(coleccion_segmentos.find({}, {'_id': 0})))
    
    return cotas, resumen


def knowledge_recommendations(cotas, resumen):
    monthly_sales = pd.DataFrame()
    
    if 'Ventas.Ingreso_Neto' in cotas.columns:
        monthly_sales = cotas.groupby('Empleado_ID')['Ventas.Ingreso_Neto'].mean().reset_index(name='Venta_Promedio')
    
    if not monthly_sales.empty:
        merged = resumen.merge(monthly_sales, on='Empleado_ID', how='left')
    else:
        merged = resumen.copy()
        
    if 'Venta_Promedio' not in merged.columns:
        merged['Venta_Promedio'] = merged['Meta_Promedio'] * 0.8

    rows = []
    for _, row in merged.iterrows():
        gap = float(row['Meta_Promedio']) - float(row['Venta_Promedio'])
        
        if gap > 0:
            action = 'Ajustar meta o reforzar soporte comercial'
            priority = 1
        elif row.get('Territorios', 0) >= merged['Territorios'].median():
            action = 'Mantener objetivo y revisar cobertura territorial'
            priority = 2
        else:
            action = 'Monitorear desempeño'
            priority = 3
            
        rows.append({
            'Empleado_ID': int(row['Empleado_ID']),
            'Empleado_Nombre': row['Empleado_Nombre'],
            'Perfil_Cota': row.get('Perfil_Cota', 'Desconocido'),
            'Sistema': 'Conocimiento (Gap Analysis)',
            'Prioridad': priority,
            'Accion_Recomendada': action,
            'Meta_Promedio': float(row['Meta_Promedio']),
            'Venta_Promedio': float(row['Venta_Promedio'])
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
    
    print("1. Cargando historial de cotas y clústeres de RRHH desde MongoDB...")
    cotas, resumen = load_data_and_clusters(db)

    print("2. Procesando análisis de brechas (Gap Analysis)...")
    know = knowledge_recommendations(cotas, resumen)

    print_dataframe("Recomendaciones Cotas - RRHH (muestra)", know)

    print("3. Persistiendo recomendaciones en MongoDB y JSON...")
    save_collection(db, 'Recomendaciones_Cotas_Conocimiento', know)
    know.to_json(BASE_DIR / 'recomendaciones_cotas_conocimiento.json', orient='records', force_ascii=False, indent=4)

    print('\n¡Pipeline de recomendación de Cotas (RRHH) finalizado con éxito!')


if __name__ == '__main__':
    main()