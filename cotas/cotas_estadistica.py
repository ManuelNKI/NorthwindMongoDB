from pathlib import Path
import json
import pandas as pd
from pymongo import MongoClient
import matplotlib.pyplot as plt
import seaborn as sns


BASE_DIR = Path(__file__).resolve().parent
JSON_COTAS = BASE_DIR / 'cotas_mongodb.json'
JSON_VENTAS = BASE_DIR.parent / 'ventas' / 'ventas_mongodb.json'
PNG_CARGA_METAS = BASE_DIR / '1_Carga_Metas_Empleado.png'
PNG_COMPARATIVA = BASE_DIR / '2_Comparativa_Ventas_vs_Metas.png'

print("1. Conectando a MongoDB y extrayendo datos...")
cliente_mongo = MongoClient('mongodb://localhost:27017/') 
db = cliente_mongo['Northwind_Analytics']

coleccion_cotas = db['Cotas']
if coleccion_cotas.count_documents({}) == 0:
    with JSON_COTAS.open('r', encoding='utf-8') as archivo:
        datos_json = json.load(archivo)
        if datos_json:
            coleccion_cotas.insert_many(datos_json)
df_cotas = pd.json_normalize(list(coleccion_cotas.find({}, {"_id": 0})))

coleccion_ventas = db['Ventas']
if coleccion_ventas.count_documents({}) == 0 and JSON_VENTAS.exists():
    with JSON_VENTAS.open('r', encoding='utf-8') as archivo:
        datos_json = json.load(archivo)
        if datos_json:
            coleccion_ventas.insert_many(datos_json)
df_ventas = pd.json_normalize(list(coleccion_ventas.find({}, {"_id": 0})))

print(f"Datos extraídos: {len(df_cotas)} metas y {len(df_ventas)} ventas reales.\n")

print("2. Generando gráficos gerenciales...")
sns.set_theme(style="whitegrid")

metas_empleado = df_cotas.groupby(['Empleado.Empleado_Nombre', 'Empleado.Cargo'])['Monto_Meta_Mensual'].sum().reset_index()
metas_empleado = metas_empleado.sort_values(by='Monto_Meta_Mensual', ascending=False)

plt.figure(figsize=(12, 6))
sns.barplot(
    x='Monto_Meta_Mensual', 
    y='Empleado.Empleado_Nombre', 
    hue='Empleado.Cargo', 
    data=metas_empleado, 
    dodge=False,
    palette='viridis'
)
plt.title('Distribución de la Responsabilidad Financiera por Empleado', fontsize=14)
plt.xlabel('Monto Total Exigido en Metas ($)', fontsize=12)
plt.ylabel('Representante de Ventas', fontsize=12)
plt.legend(title='Cargo del Empleado', loc='lower right')
plt.tight_layout()
plt.savefig(PNG_CARGA_METAS)
plt.close()

metas_temporales = df_cotas.groupby(['Fecha.Anio', 'Fecha.Mes', 'Fecha.Nombre_Mes'])['Monto_Meta_Mensual'].sum().reset_index()

columnas_ventas = {'Fecha.Anio', 'Fecha.Mes', 'Fecha.Nombre_Mes', 'Finanzas.Ingreso_Neto'}
if not columnas_ventas.issubset(set(df_ventas.columns)):
    print('Advertencia: faltan columnas de fecha/finanzas en Ventas. Se omite el grafico comparativo.')
    ventas_temporales = pd.DataFrame(columns=['Fecha.Anio', 'Fecha.Mes', 'Fecha.Nombre_Mes', 'Finanzas.Ingreso_Neto'])
else:
    ventas_temporales = df_ventas.groupby(['Fecha.Anio', 'Fecha.Mes', 'Fecha.Nombre_Mes'])['Finanzas.Ingreso_Neto'].sum().reset_index()

if not ventas_temporales.empty:
    df_comparativo = pd.merge(metas_temporales, ventas_temporales, on=['Fecha.Anio', 'Fecha.Mes', 'Fecha.Nombre_Mes'], how='outer')
    df_comparativo = df_comparativo.fillna(0)

    df_comparativo = df_comparativo.sort_values(['Fecha.Anio', 'Fecha.Mes'])
    df_comparativo['Periodo'] = df_comparativo['Fecha.Anio'].astype(int).astype(str) + " - " + df_comparativo['Fecha.Nombre_Mes'].str[:3]

    plt.figure(figsize=(14, 6))

    sns.lineplot(
        x='Periodo', y='Monto_Meta_Mensual', data=df_comparativo, 
        marker='D', color='darkorange', linewidth=2.5, label='Meta Comercial'
    )

    sns.lineplot(
        x='Periodo', y='Finanzas.Ingreso_Neto', data=df_comparativo, 
        marker='o', color='forestgreen', linewidth=2.5, label='Venta Real (Ingreso Neto)'
    )

    plt.fill_between(
        df_comparativo['Periodo'], 
        df_comparativo['Monto_Meta_Mensual'], 
        df_comparativo['Finanzas.Ingreso_Neto'], 
        color='gray', alpha=0.15, label='Brecha (Gap)'
    )

    plt.title('Comparativa de Rendimiento: Ventas Reales vs. Metas Establecidas', fontsize=15, pad=15)
    plt.xlabel('Periodo Mensual', fontsize=12)
    plt.ylabel('Monto Total ($)', fontsize=12)
    plt.xticks(rotation=45)
    plt.legend(loc='upper left', fontsize=11)
    plt.tight_layout()
    plt.savefig(PNG_COMPARATIVA)
    plt.show()

print("¡Análisis finalizado con éxito! El gráfico comparativo ha sido generado.")