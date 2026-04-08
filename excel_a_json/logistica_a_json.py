import pandas as pd
import json

print("1. Leyendo archivos Excel...")

df_logistica = pd.read_excel('Reporte_Final.xlsx', sheet_name='Fact_Logistica')

df_clientes = pd.read_excel('Limpieza_Clientes.xlsx', keep_default_na=False)
df_geo = pd.read_excel('Limpieza_Geografia.xlsx', keep_default_na=False)

df_companias = pd.read_excel('Reporte_Final.xlsx', sheet_name='Dim_Compania_Envio', keep_default_na=False)
df_fechas = pd.read_excel('Reporte_Final.xlsx', sheet_name='Dim_Fecha', keep_default_na=False)

print("2. Cruzando datos y resolviendo jerarquías...")

df_clientes_geo = pd.merge(df_clientes, df_geo, on='Geografia_ID', how='left')

df_fechas_dict = df_fechas.set_index('Fecha_ID').to_dict('index')

print("3. Construyendo el DataFrame Maestro de Logística...")
df_master = pd.merge(df_logistica, df_companias, on='Compania_Envio_ID', how='left')
df_master = pd.merge(df_master, df_clientes_geo, on='Cliente_ID', how='left')

df_master = df_master.fillna('N/A')

print("4. Estructurando Documentos Embebidos para MongoDB...")
documentos_mongodb = []

def obtener_datos_fecha(fecha_id):
    f = df_fechas_dict.get(fecha_id, {})
    return {
        "Fecha_ID": int(fecha_id),
        "Dia": int(f.get('Dia', 0)),
        "Mes": int(f.get('Mes', 0)),
        "Nombre_Mes": str(f.get('Nombre_Mes', 'Sin Mes')),
        "Trimestre": int(f.get('Trimestre', 0)),
        "Nombre_Trimestre": str(f.get('Nombre_Trimestre', 'Sin Trimestre')),
        "Anio": int(f.get('Año', 0))
    }

for index, row in df_master.iterrows():
    
    documento = {
        "Logistica_ID": int(row['Logistica_ID']) if row['Logistica_ID'] != 'N/A' else None,
        
        "Metricas_Envio": {
            "Costo_Flete": float(row['Costo_Flete']) if row['Costo_Flete'] != 'N/A' else 0.0,
            "Dias_Preparacion": int(row['Dias_Preparacion']) if row['Dias_Preparacion'] != 'N/A' else 0,
            "Dias_Retraso": int(row['Dias_Retraso']) if row['Dias_Retraso'] != 'N/A' else 0
        },

        "Tiempos": {
            "Fecha_Orden": obtener_datos_fecha(row['Fecha_Orden_ID']),
            "Fecha_Requerida": obtener_datos_fecha(row['Fecha_Requerida_ID']),
            "Fecha_Envio": obtener_datos_fecha(row['Fecha_Envio_ID'])
        },
        
        "Compania_Envio": {
            "Compania_Envio_ID": int(row['Compania_Envio_ID']) if row['Compania_Envio_ID'] != 'N/A' else 0,
            "Nombre_Compania": str(row['Compania_Envio']),
            "Telefono": str(row['Telefono'])
        },

        "Cliente": {
            "Cliente_ID": str(row['Cliente_ID']),
            "Compania": str(row['Compania']),
            "Geografia_Cliente": {
                "Geografia_ID": int(row['Geografia_ID']) if row['Geografia_ID'] != 'N/A' else 0,
                "Pais": str(row['Pais']) if row['Pais'] != 'N/A' else "Desconocido",
                "Ciudad": str(row['Ciudad']) if row['Ciudad'] != 'N/A' else "Desconocida",
                "Estado": str(row['Estado']) if row['Estado'] != 'N/A' else "N/A"
            }
        }
    }
    documentos_mongodb.append(documento)

print("5. Exportando a JSON...")
with open('logistica_mongodb.json', 'w', encoding='utf-8') as f:
    json.dump(documentos_mongodb, f, ensure_ascii=False, indent=4)

print(f"¡JSON de Logística Generado! {len(documentos_mongodb)} documentos listos.")