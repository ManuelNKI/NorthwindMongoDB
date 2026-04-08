from pathlib import Path
import json
import pandas as pd
from pymongo import MongoClient
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.linear_model import LinearRegression


BASE_DIR = Path(__file__).resolve().parent
JSON_VENTAS = BASE_DIR / 'ventas_mongodb.json'
PNG_TENDENCIA = BASE_DIR / '1_Tendencia_Mensual.png'
PNG_PAISES = BASE_DIR / '2_Ingresos_Por_Pais.png'
PNG_CATEGORIAS = BASE_DIR / '3_Cajas_Categorias.png'
PNG_REGRESION = BASE_DIR / '4_Regresion_Descuentos.png'

print("1. Conectando a MongoDB...")
cliente_mongo = MongoClient('mongodb://localhost:27017/') 
db = cliente_mongo['Northwind_Analytics']

coleccion_ventas = db['Ventas']

print("Limpiando la colección 'Ventas' para purgar estructuras antiguas...")
coleccion_ventas.drop() 

# Auto-Carga: Como la colección está vacía tras el drop, cargará el nuevo JSON estructurado
if coleccion_ventas.count_documents({}) == 0:
    print("La colección está vacía. Cargando datos desde ventas_mongodb.json...")
    with JSON_VENTAS.open('r', encoding='utf-8') as f:
        datos_json = json.load(f)
        coleccion_ventas.insert_many(datos_json)
    print(f"¡Carga exitosa! Se insertaron {len(datos_json)} documentos.")

print("\nExtrayendo datos y aplanando jerarquías (json_normalize)...")
consulta = coleccion_ventas.find({}, {"_id": 0})
df_final = pd.json_normalize(list(consulta))
print(f"Datos listos: {len(df_final)} registros cargados en el DataFrame.\n")

# =====================================================================
# 2. ANÁLISIS ESTADÍSTICO (MEDIDAS DE TENDENCIA CENTRAL)
# =====================================================================
print("2. Calculando Medidas Estadísticas de las Finanzas...\n")

columnas_financieras = ['Finanzas.Ingreso_Bruto', 'Finanzas.Monto_Descontado', 'Finanzas.Ingreso_Neto', 'Finanzas.Cantidad']

# Calculamos estadísticas detalladas
stats_df = df_final[columnas_financieras].agg(
    ['mean', 'median', lambda x: x.mode().iloc[0] if not x.mode().empty else None, 'std', 'min', 'max']
).T

stats_df.columns = ['Media', 'Mediana', 'Moda', 'Desv. Estándar', 'Mínimo', 'Máximo']
# Formateamos para que se vea limpio en consola
pd.options.display.float_format = '{:,.2f}'.format
print(stats_df)
print("\n" + "="*60 + "\n")

# =====================================================================
# 3. GENERACIÓN DE GRÁFICOS ANALÍTICOS 
# =====================================================================
print("3. Generando gráficos analíticos...")
sns.set_theme(style="whitegrid")

# --- GRÁFICO 1: Tendencia Temporal ---
plt.figure(figsize=(12, 5))
ventas_mensuales = df_final.groupby(['Fecha.Anio', 'Fecha.Mes', 'Fecha.Nombre_Mes'])['Finanzas.Ingreso_Neto'].sum().reset_index()
ventas_mensuales['Periodo'] = ventas_mensuales['Fecha.Anio'].astype(str) + " - " + ventas_mensuales['Fecha.Nombre_Mes'].str[:3]

sns.lineplot(x='Periodo', y='Finanzas.Ingreso_Neto', data=ventas_mensuales, marker='o', color='forestgreen', linewidth=2)
plt.title('Tendencia de Ingresos Netos a lo largo del tiempo', fontsize=14)
plt.xlabel('Periodo (Año - Mes)', fontsize=12)
plt.ylabel('Ingreso Neto Total ($)', fontsize=12)
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig(PNG_TENDENCIA)
plt.close()

# --- GRÁFICO 2: Top 10 Países (CORREGIDO EL WARNING DE SEABORN) ---
ingresos_por_pais = df_final.groupby('Cliente.Geografia_Cliente.Pais')['Finanzas.Ingreso_Neto'].sum().sort_values(ascending=False).head(10)

plt.figure(figsize=(10, 6))
sns.barplot(
    x=ingresos_por_pais.values, 
    y=ingresos_por_pais.index, 
    hue=ingresos_por_pais.index, 
    palette='viridis', 
    legend=False
)
plt.title('Top 10 Países con mayor Generación de Ingresos', fontsize=14)
plt.xlabel('Ingreso Neto Acumulado ($)', fontsize=12)
plt.ylabel('País del Cliente', fontsize=12)
plt.tight_layout()
plt.savefig(PNG_PAISES)
plt.close()

# --- GRÁFICO 3: Distribución del Ingreso por Categoría (CORREGIDO EL WARNING) ---
plt.figure(figsize=(12, 6))
# Se añade hue='Producto.Categoria.Categoria_Nombre' y legend=False
sns.boxplot(
    x='Producto.Categoria.Categoria_Nombre', 
    y='Finanzas.Ingreso_Neto', 
    data=df_final, 
    hue='Producto.Categoria.Categoria_Nombre', 
    palette='Set2', 
    legend=False
)
plt.title('Distribución de Ingresos por Categoría de Producto', fontsize=14)
plt.xlabel('Categoría', fontsize=12)
plt.ylabel('Ingreso Neto por Transacción ($)', fontsize=12)
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig(PNG_CATEGORIAS)
plt.close()

# --- GRÁFICO 4: Regresión Lineal ---
X = df_final[['Finanzas.Monto_Descontado']] 
y = df_final['Finanzas.Cantidad']

modelo = LinearRegression()
modelo.fit(X, y)
prediccion_tendencia = modelo.predict(X)

plt.figure(figsize=(10, 6))
sns.scatterplot(x='Finanzas.Monto_Descontado', y='Finanzas.Cantidad', data=df_final, color='royalblue', alpha=0.4, label='Transacciones')
plt.plot(df_final['Finanzas.Monto_Descontado'], prediccion_tendencia, color='crimson', linewidth=2, label='Línea de Tendencia (Regresión)')

plt.title('Análisis Predictivo: Impacto del Descuento sobre el Volumen de Compra', fontsize=14)
plt.xlabel('Monto Descontado Otorgado ($)', fontsize=12)
plt.ylabel('Cantidad de Unidades Vendidas', fontsize=12)
plt.legend()
plt.tight_layout()
plt.savefig(PNG_REGRESION)
plt.show()

print("\n--- Resultados del Modelo de Regresión ---")
print(f"Por cada $1 de descuento extra, la cantidad vendida aumenta en: {modelo.coef_[0]:.4f} unidades.")
print(f"Si no hay descuento ($0), la cantidad base esperada es: {modelo.intercept_:.4f} unidades.")
print(f"Nivel de confianza del modelo (R^2): {modelo.score(X, y):.4f}")
print("\n¡Proceso finalizado! Revisa las imágenes PNG en tu carpeta.")