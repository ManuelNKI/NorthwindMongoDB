from pathlib import Path
import json
import pandas as pd
from pymongo import MongoClient
import matplotlib.pyplot as plt
import seaborn as sns


BASE_DIR = Path(__file__).resolve().parent
JSON_LOGISTICA = BASE_DIR / 'logistica_mongodb.json'
PNG_BOX = BASE_DIR / '1_Boxplot_Logistica.png'
PNG_FLETE_RETRASO = BASE_DIR / '2_Flete_vs_Retraso.png'
PNG_FLETE_PAIS = BASE_DIR / '3_Flete_Promedio_Por_Pais.png'
PNG_EFICIENCIA = BASE_DIR / '4_Eficiencia_Preparacion_Mensual.png'

# =====================================================================
# 1. CONEXIÓN A MONGODB Y EXTRACCIÓN
# =====================================================================
print("1. Conectando a MongoDB y cargando datos...")
cliente_mongo = MongoClient('mongodb://localhost:27017/') 
db = cliente_mongo['Northwind_Analytics']

# Usamos un nombre limpio para la colección y purgamos datos viejos
coleccion_logistica = db['Logistica']
print("Limpiando la colección 'Logistica' para purgar estructuras antiguas...")
coleccion_logistica.drop() 

# Auto-Carga
if coleccion_logistica.count_documents({}) == 0:
    print("Cargando datos desde logistica_mongodb.json...")
    with JSON_LOGISTICA.open('r', encoding='utf-8') as archivo:
        datos_json = json.load(archivo)
        if datos_json:
            coleccion_logistica.insert_many(datos_json)
    print(f"¡Carga exitosa! Se insertaron {len(datos_json)} documentos.")

consulta = coleccion_logistica.find({}, {"_id": 0})
df_logistica = pd.json_normalize(list(consulta))
print(f"Datos extraídos: {len(df_logistica)} registros listos para análisis.\n")

# =====================================================================
# 2. ANÁLISIS ESTADÍSTICO (MEDIDAS DE DISPERSIÓN Y TENDENCIA)
# =====================================================================
print("2. Calculando Medidas Estadísticas de Logística...\n")

columnas_logistica = ['Metricas_Envio.Costo_Flete', 'Metricas_Envio.Dias_Preparacion', 'Metricas_Envio.Dias_Retraso']

stats_df = df_logistica[columnas_logistica].agg(
    ['mean', 'median', lambda x: x.mode().iloc[0] if not x.mode().empty else None, 'std', 'min', 'max']
).T

stats_df.columns = ['Media', 'Mediana', 'Moda', 'Desv. Estándar', 'Mínimo', 'Máximo']
pd.options.display.float_format = '{:,.2f}'.format
print(stats_df)
print("\n" + "="*60 + "\n")

# =====================================================================
# 3. GENERACIÓN DE GRÁFICOS ANALÍTICOS DE ALTO VALOR
# =====================================================================
print("3. Generando gráficos analíticos...")
sns.set_theme(style="whitegrid")

# --- GRÁFICO 1: Boxplot de Retrasos por Compañía ---
plt.figure(figsize=(10, 6))
# Solucionado el warning con hue y legend=False
sns.boxplot(
    x='Compania_Envio.Nombre_Compania', 
    y='Metricas_Envio.Dias_Retraso', 
    data=df_logistica, 
    hue='Compania_Envio.Nombre_Compania', 
    palette='Set2',
    legend=False
)
plt.title('Variabilidad de Días de Retraso por Compañía de Envío', fontsize=14, pad=15)
plt.xlabel('Compañía Logística', fontsize=12)
plt.ylabel('Días de Retraso (+ Tarde / - Temprano)', fontsize=12)
plt.axhline(0, color='red', linestyle='--', linewidth=1.5, label='Día Prometido (0)')
# Restauramos la leyenda manual solo para la línea roja
plt.legend()
plt.tight_layout()
plt.savefig(PNG_BOX)
plt.close()

# --- GRÁFICO 2: Impacto del Flete en el Retraso ---
plt.figure(figsize=(10, 6))
sns.regplot(
    x='Metricas_Envio.Costo_Flete', 
    y='Metricas_Envio.Dias_Retraso', 
    data=df_logistica, 
    scatter_kws={'alpha':0.5, 'color':'teal'}, 
    line_kws={'color':'darkorange', 'linewidth': 2}
)
plt.title('Impacto del Costo de Flete en la Puntualidad', fontsize=14, pad=15)
plt.xlabel('Costo del Flete ($)', fontsize=12)
plt.ylabel('Días de Retraso', fontsize=12)
plt.axhline(0, color='red', linestyle='--', linewidth=1.5, label='Día Prometido (0)')
plt.legend()
plt.tight_layout()
plt.savefig(PNG_FLETE_RETRASO)
plt.close()

# --- GRÁFICO 3: Top Países con el Flete más Caro (Geografía Embebida) ---
flete_por_pais = df_logistica.groupby('Cliente.Geografia_Cliente.Pais')['Metricas_Envio.Costo_Flete'].mean().sort_values(ascending=False).head(10)

plt.figure(figsize=(12, 6))
sns.barplot(
    x=flete_por_pais.values, 
    y=flete_por_pais.index, 
    hue=flete_por_pais.index, 
    palette='magma', 
    legend=False
)
plt.title('Top 10 Países con Mayor Costo Promedio de Flete', fontsize=14)
plt.xlabel('Costo Promedio de Flete ($)', fontsize=12)
plt.ylabel('País de Destino', fontsize=12)
plt.tight_layout()
plt.savefig(PNG_FLETE_PAIS)
plt.close()

# --- GRÁFICO 4: Eficiencia del Almacén (Días de Preparación) a lo largo del tiempo ---
plt.figure(figsize=(12, 5))
# Agrupamos por Año y Mes de la ORDEN
eficiencia_mes = df_logistica.groupby(['Tiempos.Fecha_Orden.Anio', 'Tiempos.Fecha_Orden.Mes', 'Tiempos.Fecha_Orden.Nombre_Mes'])['Metricas_Envio.Dias_Preparacion'].mean().reset_index()
eficiencia_mes['Periodo'] = eficiencia_mes['Tiempos.Fecha_Orden.Anio'].astype(str) + " - " + eficiencia_mes['Tiempos.Fecha_Orden.Nombre_Mes'].str[:3]

sns.lineplot(x='Periodo', y='Metricas_Envio.Dias_Preparacion', data=eficiencia_mes, marker='s', color='purple', linewidth=2)
plt.title('Tendencia de Días Promedio de Preparación en Almacén', fontsize=14)
plt.xlabel('Mes de la Orden', fontsize=12)
plt.ylabel('Días Promedio (Desde Orden hasta Envío)', fontsize=12)
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig(PNG_EFICIENCIA)
plt.close()

print("¡Análisis de Logística finalizado! Las estadísticas están en consola y 4 gráficos PNG han sido generados.")