from pathlib import Path
import json
import os

import matplotlib
matplotlib.use('Agg')

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from pymongo import MongoClient
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler


BASE_DIR = Path(__file__).resolve().parent
JSON_VENTAS = BASE_DIR / 'ventas_mongodb.json'
MONGODB_URI = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
DB_NAME = os.getenv('NORTHWIND_DB', 'Northwind_Analytics')
COLECCION_VENTAS = 'Ventas'
COLECCION_SEGMENTOS = 'Segmentacion_Clientes'
COLECCION_RECOMENDACIONES = 'Recomendaciones_Clientes'
COLECCION_RECOMENDACIONES_CLUSTER = 'Recomendaciones_Cluster'

def cargar_ventas_desde_json(coleccion):
    
    if coleccion.count_documents({}) > 0:
        print('La colección Ventas ya contiene datos; se reutiliza la información existente.')
        return

    if not JSON_VENTAS.exists():
        raise FileNotFoundError(f'No se encontró el archivo JSON esperado: {JSON_VENTAS}')

    print('Cargando datos desde ventas_mongodb.json...')
    with JSON_VENTAS.open('r', encoding='utf-8') as archivo:
        datos_json = json.load(archivo)

    if not datos_json:
        raise ValueError('El archivo ventas_mongodb.json está vacío.')

    coleccion.insert_many(datos_json)
    print(f'Carga exitosa. Se insertaron {len(datos_json)} documentos.')


def load_sales_dataframe(db):
    collection = db['Ventas']
    if collection.count_documents({}) == 0:
        with JSON_VENTAS.open('r', encoding='utf-8') as archivo:
            datos = json.load(archivo)
        if datos:
            collection.insert_many(datos)
    return pd.json_normalize(list(collection.find({}, {'_id': 0})))


def save_collection(db, name, df):
    collection = db[name]
    collection.delete_many({})
    if not df.empty:
        collection.insert_many(json.loads(df.to_json(orient='records', force_ascii=False)))


def guardar_df_en_coleccion(df, coleccion, limpiar=True):
    if limpiar:
        coleccion.delete_many({})
    if df.empty:
        return
    registros = json.loads(df.to_json(orient='records', force_ascii=False))
    coleccion.insert_many(registros)


def asignar_nombres_de_cluster(df_clientes):
    resumen_clusters = df_clientes.groupby('Cluster_ID').agg(
        Ingreso_Total_Promedio=('Ingreso_Total', 'mean'),
        Frecuencia_Promedio=('Frecuencia_Compras', 'mean')
    ).sort_values(['Ingreso_Total_Promedio', 'Frecuencia_Promedio'])

    nombres_base = [
        '1. Bajo Valor',
        '2. Valor Medio',
        '3. Alto Valor',
        '4. VIP'
    ]

    nombres_clusters = {}
    for posicion, cluster_id in enumerate(resumen_clusters.index.tolist()):
        etiqueta = nombres_base[posicion] if posicion < len(nombres_base) else f'{posicion + 1}. Segmento'
        nombres_clusters[cluster_id] = etiqueta

    return nombres_clusters


def construir_recomendaciones(df_ventas, df_clientes, top_n=5):
    df_enriquecido = df_ventas.merge(
        df_clientes[['Cliente_ID', 'Cluster_ID', 'Perfil_Cliente']],
        on='Cliente_ID',
        how='left'
    )

    productos_cluster = df_enriquecido.groupby([
        'Cluster_ID',
        'Perfil_Cliente',
        'Producto.Producto_ID',
        'Producto.Producto_Nombre'
    ]).agg(
        Frecuencia_Ordenes=('Numero_Orden', 'nunique'),
        Unidades=('Finanzas.Cantidad', 'sum'),
        Ingreso_Neto=('Finanzas.Ingreso_Neto', 'sum')
    ).reset_index().sort_values(['Cluster_ID', 'Ingreso_Neto', 'Unidades'], ascending=[True, False, False])

    top_global = df_ventas.groupby(['Producto.Producto_ID', 'Producto.Producto_Nombre']).agg(
        Frecuencia_Ordenes=('Numero_Orden', 'nunique'),
        Unidades=('Finanzas.Cantidad', 'sum'),
        Ingreso_Neto=('Finanzas.Ingreso_Neto', 'sum')
    ).reset_index().sort_values(['Ingreso_Neto', 'Unidades'], ascending=False)

    compras_por_cliente = df_ventas.groupby('Cliente_ID')['Producto.Producto_ID'].apply(set).to_dict()

    recomendaciones_cliente = []
    recomendaciones_cluster = []

    for cluster_id, grupo_cluster in productos_cluster.groupby('Cluster_ID'):
        if pd.isna(cluster_id):
            continue

        for ranking, (_, fila) in enumerate(grupo_cluster.head(top_n).iterrows(), start=1):
            recomendaciones_cluster.append({
                'Cluster_ID': int(cluster_id),
                'Perfil_Cliente': fila['Perfil_Cliente'],
                'Producto_ID': int(fila['Producto.Producto_ID']),
                'Producto_Nombre': fila['Producto.Producto_Nombre'],
                'Score_Ingreso_Neto': float(fila['Ingreso_Neto']),
                'Score_Unidades': float(fila['Unidades']),
                'Ranking': ranking
            })

    for _, fila_cliente in df_clientes.iterrows():
        cliente_id = fila_cliente['Cliente_ID']
        cluster_id = fila_cliente['Cluster_ID']
        perfil = fila_cliente['Perfil_Cliente']
        productos_comprados = compras_por_cliente.get(cliente_id, set())

        candidatos_cluster = productos_cluster[productos_cluster['Cluster_ID'] == cluster_id]
        productos_sugeridos = []

        for _, producto in candidatos_cluster.iterrows():
            producto_id = producto['Producto.Producto_ID']
            if producto_id in productos_comprados:
                continue

            productos_sugeridos.append({
                'Producto_ID': int(producto_id),
                'Producto_Nombre': producto['Producto.Producto_Nombre'],
                'Motivo': f'Popular en el segmento {perfil}',
                'Score_Ingreso_Neto': float(producto['Ingreso_Neto'])
            })
            if len(productos_sugeridos) >= top_n:
                break

        if len(productos_sugeridos) < top_n:
            for _, producto in top_global.iterrows():
                producto_id = producto['Producto.Producto_ID']
                if producto_id in productos_comprados:
                    continue
                if any(sugerencia['Producto_ID'] == int(producto_id) for sugerencia in productos_sugeridos):
                    continue

                productos_sugeridos.append({
                    'Producto_ID': int(producto_id),
                    'Producto_Nombre': producto['Producto.Producto_Nombre'],
                    'Motivo': 'Alto desempeño global en ventas',
                    'Score_Ingreso_Neto': float(producto['Ingreso_Neto'])
                })
                if len(productos_sugeridos) >= top_n:
                    break
        recomendaciones_cliente.append({
            'Cliente_ID': cliente_id,
            'Compania': fila_cliente['Compania'],
            'Cluster_ID': int(cluster_id),
            'Perfil_Cliente': perfil,
            'Frecuencia_Compras': int(fila_cliente['Frecuencia_Compras']),
            'Volumen_Productos': float(fila_cliente['Volumen_Productos']),
            'Ingreso_Total': float(fila_cliente['Ingreso_Total']),
            'Diversidad_Productos': int(fila_cliente['Diversidad_Productos']),
            'Recomendaciones': productos_sugeridos
        })

    return pd.DataFrame(recomendaciones_cluster), pd.DataFrame(recomendaciones_cliente)


def build_clusters(df_ventas):
    ventas = df_ventas.copy()
    ventas['Cliente_ID'] = ventas['Cliente.Cliente_ID']
    ventas['Compania'] = ventas['Cliente.Compania']
    ventas['Producto_ID'] = ventas['Producto.Producto_ID']
    ventas['Producto_Nombre'] = ventas['Producto.Producto_Nombre']

    clientes = ventas.groupby(['Cliente.Cliente_ID', 'Cliente.Compania'], dropna=False).agg(
        Frecuencia_Compras=('Numero_Orden', 'nunique'),
        Volumen_Productos=('Finanzas.Cantidad', 'sum'),
        Ingreso_Total=('Finanzas.Ingreso_Neto', 'sum'),
        Descuento_Promedio=('Finanzas.Monto_Descontado', 'mean'),
        Diversidad_Productos=('Producto.Producto_ID', 'nunique')
    ).reset_index().rename(columns={
        'Cliente.Cliente_ID': 'Cliente_ID',
        'Cliente.Compania': 'Compania'
    })

    if len(clientes) < 2:
        clientes['Cluster_ID'] = 0
    else:
        columnas_modelo = [
            'Frecuencia_Compras',
            'Volumen_Productos',
            'Ingreso_Total',
            'Descuento_Promedio',
            'Diversidad_Productos'
        ]
        X = clientes[columnas_modelo]
        escalador = StandardScaler()
        X_escalado = escalador.fit_transform(X)

        n_clusters = min(3, len(clientes))
        modelo_kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        clientes['Cluster_ID'] = modelo_kmeans.fit_predict(X_escalado)

    nombres_clusters = asignar_nombres_de_cluster(clientes)
    clientes['Perfil_Cliente'] = clientes['Cluster_ID'].map(nombres_clusters)
    
    return ventas, clientes




if __name__ == '__main__':
    print('1. Conectando a MongoDB...')
    cliente_mongo = MongoClient(MONGODB_URI)
    db = cliente_mongo[DB_NAME]
    coleccion_ventas = db[COLECCION_VENTAS]

    cargar_ventas_desde_json(coleccion_ventas)

    print('Extrayendo datos de la colección Ventas...')
    df_ventas = load_sales_dataframe(db)

    if df_ventas.empty:
        raise ValueError('No se encontraron ventas para analizar.')

    print('2. Construyendo clusters...')
    df_ventas, df_clientes = build_clusters(df_ventas)

    print('3. Construyendo recomendaciones por segmento...')
    df_recomendaciones_cluster, df_recomendaciones_cliente = construir_recomendaciones(df_ventas, df_clientes)

    print('4. Persistiendo resultados en MongoDB...')
    coleccion_segmentos = db[COLECCION_SEGMENTOS]
    coleccion_recomendaciones = db[COLECCION_RECOMENDACIONES]
    coleccion_recomendaciones_cluster = db[COLECCION_RECOMENDACIONES_CLUSTER]

    guardar_df_en_coleccion(df_clientes, coleccion_segmentos)
    guardar_df_en_coleccion(df_recomendaciones_cliente, coleccion_recomendaciones)
    guardar_df_en_coleccion(df_recomendaciones_cluster, coleccion_recomendaciones_cluster)

    with (BASE_DIR / 'segmentacion_clientes.json').open('w', encoding='utf-8') as archivo_segmentos:
        json.dump(json.loads(df_clientes.to_json(orient='records', force_ascii=False)), archivo_segmentos, ensure_ascii=False, indent=4)

    with (BASE_DIR / 'recomendaciones_clientes.json').open('w', encoding='utf-8') as archivo_recomendaciones:
        json.dump(json.loads(df_recomendaciones_cliente.to_json(orient='records', force_ascii=False)), archivo_recomendaciones, ensure_ascii=False, indent=4)

    print('5. Generando visualización de los clústeres...')
    sns.set_theme(style='whitegrid')
    plt.figure(figsize=(10, 6))

    sns.scatterplot(
        data=df_clientes,
        x='Frecuencia_Compras',
        y='Ingreso_Total',
        hue='Perfil_Cliente',
        s=100,
        alpha=0.85
    )

    plt.title('Segmentación de Clientes con K-Means', fontsize=15)
    plt.xlabel('Frecuencia de compras', fontsize=12)
    plt.ylabel('Ingreso total neto ($)', fontsize=12)
    plt.legend(title='Segmento')
    plt.tight_layout()
    plt.savefig(BASE_DIR / '5_Cluster_KMeans_Clientes.png')
    plt.close()

    print('\n' + '=' * 60)
    print('PERFILADO DE LOS CLÚSTERES (PROMEDIOS POR GRUPO)')
    print('=' * 60)
    resumen = df_clientes.groupby('Perfil_Cliente').agg(
        Cantidad_Clientes=('Cliente_ID', 'count'),
        Promedio_Frecuencia=('Frecuencia_Compras', 'mean'),
        Promedio_Volumen=('Volumen_Productos', 'mean'),
        Promedio_Ingreso=('Ingreso_Total', 'mean'),
        Promedio_Descuento=('Descuento_Promedio', 'mean')
    ).round(2)

    pd.options.display.float_format = '{:,.2f}'.format
    print(resumen)

    print('\nTop 5 productos por segmento:')
    for perfil, grupo in df_recomendaciones_cluster.groupby('Perfil_Cliente'):
        print(f'\n{perfil}')
        for _, fila in grupo.sort_values('Ranking').head(5).iterrows():
            print(f"- {fila['Producto_Nombre']} (score: {fila['Score_Ingreso_Neto']:.2f})")

    print('\nMuestras de recomendaciones por cliente:')
    for _, fila in df_recomendaciones_cliente.head(3).iterrows():
        sugerencias = ', '.join([item['Producto_Nombre'] for item in fila['Recomendaciones']])
        print(f"- {fila['Compania']}: {sugerencias}")

    print('\n¡Análisis de segmentación y recomendación finalizado!')