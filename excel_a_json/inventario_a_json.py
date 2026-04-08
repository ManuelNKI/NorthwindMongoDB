import pandas as pd
import json

print("1. Leyendo archivos Excel...")

df_inventario = pd.read_excel('Reporte_Final.xlsx', sheet_name='Fact_Inventario')

df_geo = pd.read_excel('Limpieza_Geografia.xlsx', keep_default_na=False)
df_proveedor = pd.read_excel('Limpieza_Proveedor.xlsx', keep_default_na=False)

df_productos = pd.read_excel('Reporte_Final.xlsx', sheet_name='Dim_Producto', keep_default_na=False)
df_categorias = pd.read_excel('Reporte_Final.xlsx', sheet_name='Dim_Categoria', keep_default_na=False)
df_fechas = pd.read_excel('Reporte_Final.xlsx', sheet_name='Dim_Fecha', keep_default_na=False)


print("2. Resolviendo jerarquías del Producto y Proveedor...")
df_proveedor_geo = pd.merge(df_proveedor, df_geo, on='Geografia_ID', how='left')
df_proveedor_geo = df_proveedor_geo.rename(columns={'Pais': 'Pais_Prov', 'Ciudad': 'Ciudad_Prov', 'Estado': 'Estado_Prov'})

df_prod_completo = pd.merge(df_productos, df_categorias, on='Categoria_ID', how='left')
df_prod_completo = pd.merge(df_prod_completo, df_proveedor_geo, on='Proveedor_ID', how='left')


print("3. Construyendo el DataFrame Maestro de Inventario...")
df_master = pd.merge(df_inventario, df_prod_completo, on='Producto_ID', how='left')
df_master = pd.merge(df_master, df_fechas, on='Fecha_ID', how='left')

df_master = df_master.fillna('N/A')


print("4. Estructurando Documentos Embebidos para MongoDB...")
documentos_mongodb = []

for index, row in df_master.iterrows():
    
    documento = {
        "Inventario_ID": int(row['Inventario_ID']) if row['Inventario_ID'] != 'N/A' else None,
        
        "Metricas_Stock": {
            "Stock_Actual": int(row['Stock']) if row['Stock'] != 'N/A' else 0,
            "Capital_Inmovilizado": float(row['Capital_Inmovilizado']) if row['Capital_Inmovilizado'] != 'N/A' else 0.0,
            "Dias_Inactividad": int(row['Dias_Inactividad']) if row['Dias_Inactividad'] != 'N/A' else 0,
            "Nivel_Reorden": int(row['Nivel_Reorden']) if row['Nivel_Reorden'] != 'N/A' else 0,
            "Unidades_En_Transito": int(row['Unidades_En_Transito']) if row['Unidades_En_Transito'] != 'N/A' else 0
        },

        "Fecha": {
            "Fecha_ID": int(row['Fecha_ID']) if row['Fecha_ID'] != 'N/A' else 0,
            "Dia": int(row['Dia']) if row['Dia'] != 'N/A' else 0,
            "Mes": int(row['Mes']) if row['Mes'] != 'N/A' else 0,
            "Nombre_Mes": str(row['Nombre_Mes']) if 'Nombre_Mes' in row and row['Nombre_Mes'] != 'N/A' else "Sin Mes",
            "Trimestre": int(row['Trimestre']) if row['Trimestre'] != 'N/A' else 0,
            "Nombre_Trimestre": str(row['Nombre_Trimestre']) if 'Nombre_Trimestre' in row and row['Nombre_Trimestre'] != 'N/A' else "Sin Trimestre",
            "Anio": int(row['Año']) if row['Año'] != 'N/A' else 0 
        },
        
        "Producto": {
            "Producto_ID": int(row['Producto_ID']) if row['Producto_ID'] != 'N/A' else 0,
            "Producto_Nombre": str(row['Producto']),
            "Precio_Actual": float(row['Precio_Actual']) if row['Precio_Actual'] != 'N/A' else 0.0,
            
            "Categoria": {
                "Categoria_ID": int(row['Categoria_ID']) if row['Categoria_ID'] != 'N/A' else 0,
                "Categoria_Nombre": str(row['Categoria']) if row['Categoria'] != 'N/A' else "N/A"
            },
            
            "Proveedor": {
                "Proveedor_ID": int(row['Proveedor_ID']) if row['Proveedor_ID'] != 'N/A' else 0,
                "Proveedor_Nombre": str(row['Proveedor']) if row['Proveedor'] != 'N/A' else "N/A",
                "Geografia_Proveedor": {
                    "Geografia_ID": int(row['Geografia_ID']) if row['Geografia_ID'] != 'N/A' else 0,
                    "Pais": str(row['Pais_Prov']) if row['Pais_Prov'] != 'N/A' else "Desconocido",
                    "Ciudad": str(row['Ciudad_Prov']) if row['Ciudad_Prov'] != 'N/A' else "Desconocida",
                    "Estado": str(row['Estado_Prov']) if row['Estado_Prov'] != 'N/A' else "N/A"
                }
            }
        }
    }
    documentos_mongodb.append(documento)

print("5. Exportando a JSON...")
with open('inventario_mongodb.json', 'w', encoding='utf-8') as f:
    json.dump(documentos_mongodb, f, ensure_ascii=False, indent=4)

print(f"¡JSON de Inventario Generado! {len(documentos_mongodb)} documentos listos.")