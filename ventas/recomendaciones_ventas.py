from pathlib import Path
import json
import os

# Configuracion de backend grafico para matplotlib
import matplotlib
matplotlib.use('Agg')

# Dependencias de analisis y ML
import matplotlib.pyplot as plt
import pandas as pd
from pymongo import MongoClient
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import StandardScaler

# Funciones heredadas del módulo base
from segmentacion_kmeans import save_collection

# Rutas y variables de entorno
BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / 'ventas_mongodb.json'
MONGODB_URI = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
DB_NAME = os.getenv('NORTHWIND_DB', 'Northwind_Analytics')


def load_data_and_clusters(db):

    coleccion_ventas = db['Ventas']
    coleccion_segmentos = db['Segmentacion_Clientes']

    # Validación estricta de dependencias
    if coleccion_ventas.count_documents({}) == 0:
        raise ValueError('La colección Ventas está vacía. Verifica la carga inicial.')
    if coleccion_segmentos.count_documents({}) == 0:
        raise ValueError('No se encontraron clústeres. ¡Debes ejecutar segmentacion_kmeans.py primero!')

    # Extracción y aplanamiento (Flattening)
    ventas = pd.json_normalize(list(coleccion_ventas.find({}, {'_id': 0})))
    clientes = pd.json_normalize(list(coleccion_segmentos.find({}, {'_id': 0})))

    # Estandarización de nombres de columnas y tipos de datos para las matrices
    ventas['Cliente_ID'] = ventas['Cliente.Cliente_ID'].astype(str)
    ventas['Compania'] = ventas['Cliente.Compania'].astype(str)
    ventas['Producto_ID'] = pd.to_numeric(ventas['Producto.Producto_ID'], errors='coerce').fillna(0).astype(int)
    ventas['Producto_Nombre'] = ventas['Producto.Producto_Nombre'].astype(str)
    ventas['Categoria'] = ventas['Producto.Categoria.Categoria_Nombre'].astype(str)
    ventas['Pais_Proveedor'] = ventas['Producto.Proveedor.Geografia_Proveedor.Pais'].astype(str)
    ventas['Precio_Actual'] = pd.to_numeric(ventas['Producto.Precio_Actual'], errors='coerce').fillna(0)
    ventas['Cantidad'] = pd.to_numeric(ventas['Finanzas.Cantidad'], errors='coerce').fillna(0)
    ventas['Ingreso_Neto'] = pd.to_numeric(ventas['Finanzas.Ingreso_Neto'], errors='coerce').fillna(0)
    ventas['Monto_Descontado'] = pd.to_numeric(ventas['Finanzas.Monto_Descontado'], errors='coerce').fillna(0)

    return ventas, clientes


def collaborative_recommendations(ventas, clientes, top_n=5):
    # Matriz cliente-producto y similitud entre clientes (User-to-User)
    matrix = ventas.pivot_table(index='Cliente_ID', columns='Producto_ID', values='Cantidad', aggfunc='sum', fill_value=0)
    similarity = pd.DataFrame(cosine_similarity(matrix), index=matrix.index, columns=matrix.index)
    
    product_names = ventas[['Producto_ID', 'Producto_Nombre']].drop_duplicates().set_index('Producto_ID')['Producto_Nombre'].to_dict()
    client_profiles = clientes.set_index('Cliente_ID')[['Perfil_Cliente']].to_dict()['Perfil_Cliente']

    rows = []
    # Recorrido por cliente y busqueda de "gemelos"
    for cliente_id in matrix.index:
        seen = set(matrix.columns[matrix.loc[cliente_id] > 0])
        neighbor_scores = similarity[cliente_id].drop(index=cliente_id).sort_values(ascending=False).head(5)
        scores = {}
        for neighbor_id, weight in neighbor_scores.items():
            neighbor_products = matrix.columns[matrix.loc[neighbor_id] > 0]
            for product_id in neighbor_products:
                if product_id in seen:
                    continue
                scores[product_id] = scores.get(product_id, 0) + float(weight)

        # Seleccion de recomendaciones finales ordenadas por score
        suggestions = sorted(scores.items(), key=lambda item: item[1], reverse=True)[:top_n]
        rows.append({
            'Cliente_ID': cliente_id,
            'Perfil_Cliente': client_profiles.get(cliente_id, 'Desconocido'),
            'Sistema': 'Colaborativo',
            'Recomendaciones': [
                {'Producto_ID': int(product_id), 'Producto_Nombre': product_names.get(product_id, 'Desconocido'), 'Score': float(score)}
                for product_id, score in suggestions
            ]
        })
    return pd.DataFrame(rows)


def content_recommendations(ventas, clientes, top_n=5):

    productos = ventas[['Producto_ID', 'Producto_Nombre', 'Categoria', 'Pais_Proveedor', 'Precio_Actual']].drop_duplicates().copy()
    encoded = pd.get_dummies(productos[['Categoria', 'Pais_Proveedor']], prefix=['Categoria', 'Pais'])
    encoded['Precio_Actual'] = StandardScaler().fit_transform(productos[['Precio_Actual']])
    encoded.index = productos['Producto_ID']
    
    client_profiles = clientes.set_index('Cliente_ID')[['Perfil_Cliente']].to_dict()['Perfil_Cliente']

    rows = []
    for cliente_id, compras in ventas.groupby('Cliente_ID'):
        purchased = compras['Producto_ID'].tolist()
        weights = compras.groupby('Producto_ID')['Cantidad'].sum()
        available = encoded.loc[encoded.index.intersection(purchased)]
        if available.empty:
            profile = encoded.mean(axis=0).to_frame().T
        else:
            profile = available.mul(weights.reindex(available.index).fillna(1), axis=0).mean(axis=0).to_frame().T
        
        scores = pd.Series(cosine_similarity(profile, encoded).ravel(), index=encoded.index).sort_values(ascending=False)
        scores = scores[~scores.index.isin(purchased)].head(top_n)

        rows.append({
            'Cliente_ID': cliente_id,
            'Perfil_Cliente': client_profiles.get(cliente_id, 'Desconocido'),
            'Sistema': 'Contenido',
            'Recomendaciones': [
                {'Producto_ID': int(product_id), 'Producto_Nombre': productos.loc[productos['Producto_ID'] == product_id, 'Producto_Nombre'].iloc[0], 'Score': float(score)}
                for product_id, score in scores.items()
            ]
        })
    return pd.DataFrame(rows)


def knowledge_recommendations(ventas, clientes, top_n=5):
    product_catalog = ventas.groupby(['Producto_ID', 'Producto_Nombre', 'Categoria']).agg(
        Frecuencia=('Numero_Orden', 'nunique'),
        Ingreso_Neto=('Ingreso_Neto', 'sum'),
        Precio_Actual=('Precio_Actual', 'mean')
    ).reset_index()
    
    product_catalog['Score_Base'] = product_catalog['Frecuencia'].rank(pct=True) * 0.5 + product_catalog['Ingreso_Neto'].rank(pct=True) * 0.5
    median_income = clientes['Ingreso_Total'].median()

    rows = []
    for _, client in clientes.iterrows():
        purchased = set(ventas.loc[ventas['Cliente_ID'] == client['Cliente_ID'], 'Producto_ID'])
        favorite_categories = ventas.loc[ventas['Cliente_ID'] == client['Cliente_ID'], 'Categoria'].value_counts().head(3).index.tolist()
        
        if client['Ingreso_Total'] >= median_income:
            candidates = product_catalog[product_catalog['Categoria'].isin(favorite_categories)]
            if candidates.empty:
                candidates = product_catalog
            candidates = candidates.sort_values(['Score_Base', 'Ingreso_Neto'], ascending=False)
        else:
            candidates = product_catalog.sort_values(['Score_Base', 'Precio_Actual'], ascending=[False, True])
        
        candidates = candidates[~candidates['Producto_ID'].isin(purchased)].head(top_n)

        rows.append({
            'Cliente_ID': client['Cliente_ID'],
            'Perfil_Cliente': client.get('Perfil_Cliente', 'Desconocido'),
            'Sistema': 'Conocimiento',
            'Recomendaciones': [
                {'Producto_ID': int(row['Producto_ID']), 'Producto_Nombre': row['Producto_Nombre'], 'Motivo': 'Regla de negocio por valor y afinidad', 'Score': float(row['Score_Base'])}
                for _, row in candidates.iterrows()
            ]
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
    
    print("1. Cargando transacciones de ventas y segmentos (K-Means) desde MongoDB...")
    ventas, clientes = load_data_and_clusters(db)

    print("2. Generando algoritmos de recomendacion en memoria...")
    colab = collaborative_recommendations(ventas, clientes)
    content = content_recommendations(ventas, clientes)
    know = knowledge_recommendations(ventas, clientes)

    print_dataframe("Recomendaciones Ventas - Colaborativo (muestra)", colab)
    print_dataframe("Recomendaciones Ventas - Contenido (muestra)", content)
    print_dataframe("Recomendaciones Ventas - Conocimiento (muestra)", know)

    print("3. Persistiendo motores de IA en colecciones NoSQL y archivos fisicos JSON...")
    save_collection(db, 'Recomendaciones_Ventas_Colaborativo', colab)
    save_collection(db, 'Recomendaciones_Ventas_Contenido', content)
    save_collection(db, 'Recomendaciones_Ventas_Conocimiento', know)

    colab.to_json(BASE_DIR / 'recomendaciones_ventas_colaborativo.json', orient='records', force_ascii=False, indent=4)
    content.to_json(BASE_DIR / 'recomendaciones_ventas_contenido.json', orient='records', force_ascii=False, indent=4)
    know.to_json(BASE_DIR / 'recomendaciones_ventas_conocimiento.json', orient='records', force_ascii=False, indent=4)

    print('\n¡Pipeline de recomendacion de Ventas finalizado con exito!')


if __name__ == '__main__':
    main()