from pathlib import Path
import json
import pandas as pd
from pymongo import MongoClient
import matplotlib.pyplot as plt
import seaborn as sns


BASE_DIR = Path(__file__).resolve().parent
JSON_INVENTARIO = BASE_DIR / 'inventario_mongodb.json'
PNG_CAPITAL = BASE_DIR / '1_Capital_Por_Categoria.png'
PNG_RIESGO = BASE_DIR / '2_Matriz_Riesgo_Stock.png'
PNG_INACTIVIDAD = BASE_DIR / '3_Obsolescencia_Inactividad.png'
PNG_GEO = BASE_DIR / '4_Riesgo_Geopolitico.png'

# =====================================================================
# 1. CONEXIÓN A MONGODB Y EXTRACCIÓN
# =====================================================================
print("1. Conectando a MongoDB y cargando datos de Inventario...")
cliente_mongo = MongoClient('mongodb://localhost:27017/') 
db = cliente_mongo['Northwind_Analytics']

# Purgamos y preparamos la colección
coleccion_inventario = db['Inventario']
print("Limpiando la colección 'Inventario' para purgar estructuras antiguas...")
coleccion_inventario.drop() 

# Auto-Carga
if coleccion_inventario.count_documents({}) == 0:
    print("Cargando datos desde inventario_mongodb.json...")
    with JSON_INVENTARIO.open('r', encoding='utf-8') as archivo:
        datos_json = json.load(archivo)
        if datos_json:
            coleccion_inventario.insert_many(datos_json)
    print(f"¡Carga exitosa! Se insertaron {len(datos_json)} documentos.")

consulta = coleccion_inventario.find({}, {"_id": 0})
df_inventario = pd.json_normalize(list(consulta))
print(f"Datos extraídos: {len(df_inventario)} productos listos para análisis.\n")

# =====================================================================
# 2. ANÁLISIS ESTADÍSTICO FINANCIERO Y OPERATIVO
# =====================================================================
print("2. Calculando Estadísticas de Stock y Capital...\n")

columnas_inventario = [
    'Metricas_Stock.Stock_Actual', 
    'Metricas_Stock.Capital_Inmovilizado', 
    'Metricas_Stock.Dias_Inactividad', 
    'Metricas_Stock.Nivel_Reorden'
]

stats_df = df_inventario[columnas_inventario].agg(
    ['mean', 'median', lambda x: x.mode().iloc[0] if not x.mode().empty else None, 'std', 'min', 'max']
).T

stats_df.columns = ['Media', 'Mediana', 'Moda', 'Desv. Estándar', 'Mínimo', 'Máximo']
pd.options.display.float_format = '{:,.2f}'.format
print(stats_df)
print("\n" + "="*60 + "\n")

# =====================================================================
# 3. GENERACIÓN DE GRÁFICOS ANALÍTICOS DE ALTO VALOR
# =====================================================================
print("3. Generando gráficos gerenciales de inventario...")
sns.set_theme(style="whitegrid")

# --- GRÁFICO 1: Capital Inmovilizado por Categoría (¿Dónde está nuestro dinero?) ---
capital_categoria = df_inventario.groupby('Producto.Categoria.Categoria_Nombre')['Metricas_Stock.Capital_Inmovilizado'].sum().sort_values(ascending=False)

plt.figure(figsize=(12, 6))
sns.barplot(
    x=capital_categoria.values, 
    y=capital_categoria.index, 
    hue=capital_categoria.index, 
    palette='rocket', 
    legend=False
)
plt.title('Distribución del Capital Inmovilizado por Categoría', fontsize=14)
plt.xlabel('Capital Atrapado en Bodega ($)', fontsize=12)
plt.ylabel('Categoría de Producto', fontsize=12)
plt.tight_layout()
plt.savefig(PNG_CAPITAL)
plt.close()

# --- GRÁFICO 2: Análisis de Riesgo de Desabastecimiento (Salud del Stock) ---
# Creamos una columna lógica para pintar de rojo lo que es urgente comprar
df_inventario['Estado_Stock'] = df_inventario.apply(
    lambda row: 'Crítico (Requiere Compra)' if row['Metricas_Stock.Stock_Actual'] <= row['Metricas_Stock.Nivel_Reorden'] else 'Saludable', 
    axis=1
)

plt.figure(figsize=(10, 6))
sns.scatterplot(
    x='Metricas_Stock.Nivel_Reorden', 
    y='Metricas_Stock.Stock_Actual', 
    hue='Estado_Stock', 
    data=df_inventario, 
    palette={'Crítico (Requiere Compra)': 'crimson', 'Saludable': 'mediumseagreen'},
    s=100, alpha=0.8
)
# Línea de equilibrio (Stock = Reorden)
max_val = max(df_inventario['Metricas_Stock.Nivel_Reorden'].max(), df_inventario['Metricas_Stock.Stock_Actual'].max())
plt.plot([0, max_val], [0, max_val], color='black', linestyle='--', linewidth=1, label='Línea de Reorden Exacto')

plt.title('Matriz de Salud del Inventario: Stock Actual vs Nivel de Reorden', fontsize=14)
plt.xlabel('Nivel de Reorden (Punto de Alerta)', fontsize=12)
plt.ylabel('Stock Actual en Bodega', fontsize=12)
plt.legend()
plt.tight_layout()
plt.savefig(PNG_RIESGO)
plt.close()

# --- GRÁFICO 3: Histograma de Inactividad (Riesgo de Obsolescencia) ---
plt.figure(figsize=(10, 6))
sns.histplot(df_inventario['Metricas_Stock.Dias_Inactividad'], bins=20, kde=True, color='darkmagenta')
plt.title('Distribución de Días de Inactividad (Riesgo de Obsolescencia)', fontsize=14)
plt.xlabel('Días sin Venderse (0 = Venta Reciente)', fontsize=12)
plt.ylabel('Cantidad de Productos', fontsize=12)
plt.tight_layout()
plt.savefig(PNG_INACTIVIDAD)
plt.close()

# --- GRÁFICO 4: Capital Atrapado por País del Proveedor (Riesgo Geopolítico) ---
capital_proveedor = df_inventario.groupby('Producto.Proveedor.Geografia_Proveedor.Pais')['Metricas_Stock.Capital_Inmovilizado'].sum().sort_values(ascending=False).head(10)

plt.figure(figsize=(10, 6))
sns.barplot(
    x=capital_proveedor.values, 
    y=capital_proveedor.index, 
    hue=capital_proveedor.index, 
    palette='mako', 
    legend=False
)
plt.title('Riesgo Geopolítico: Capital Inmovilizado dependiente por País de Origen', fontsize=14)
plt.xlabel('Capital Invertido en Stock ($)', fontsize=12)
plt.ylabel('País del Proveedor', fontsize=12)
plt.tight_layout()
plt.savefig(PNG_GEO)
plt.close()

print("¡Análisis de Inventario finalizado! Estadísticas en consola y 4 gráficos guardados.")