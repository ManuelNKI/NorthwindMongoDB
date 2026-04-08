import pandas as pd
import json

print("1. Leyendo archivos Excel...")

df_cotas = pd.read_excel('Reporte_Final.xlsx', sheet_name='Fact_Cotas_Ventas')

df_geo = pd.read_excel('Limpieza_Geografia.xlsx', keep_default_na=False)

df_empleados = pd.read_excel('Reporte_Final.xlsx', sheet_name='Dim_Empleado', keep_default_na=False)
df_fechas = pd.read_excel('Reporte_Final.xlsx', sheet_name='Dim_Fecha', keep_default_na=False)

df_territorios = pd.read_excel('Reporte_Final.xlsx', sheet_name='Dim_Territorio', keep_default_na=False)
df_regiones = pd.read_excel('Reporte_Final.xlsx', sheet_name='Dim_Region', keep_default_na=False)
df_puente_emp_terr = pd.read_excel('Reporte_Final.xlsx', sheet_name='Dim_Territorios_Empleado', keep_default_na=False)


print("2. Resolviendo Relación Muchos a Muchos (Empleados y Territorios)...")
df_terr_region = pd.merge(df_territorios, df_regiones, on='Region_ID', how='left')
df_puente_completa = pd.merge(df_puente_emp_terr, df_terr_region, on='Territorio_ID', how='left')

diccionario_territorios = df_puente_completa.groupby('Empleado_ID').apply(
    lambda x: x[['Territorio_ID', 'Territorio', 'Region_ID', 'Region']].to_dict('records')
).to_dict()


print("3. Cruzando datos y resolviendo jerarquías geográficas...")
df_empleados_geo = pd.merge(df_empleados, df_geo, on='Geografia_ID', how='left')
df_empleados_geo = df_empleados_geo.rename(columns={'Pais': 'Pais_Emp', 'Ciudad': 'Ciudad_Emp', 'Estado': 'Estado_Emp'})


print("4. Construyendo el DataFrame Maestro de Cotas...")
df_master = pd.merge(df_cotas, df_empleados_geo, on='Empleado_ID', how='left')
df_master = pd.merge(df_master, df_fechas, on='Fecha_ID', how='left')

df_master = df_master.fillna('N/A')


print("5. Estructurando Documentos Embebidos para MongoDB...")
documentos_mongodb = []

for index, row in df_master.iterrows():
    
    emp_id = row['Empleado_ID']
    lista_territorios_bruta = diccionario_territorios.get(emp_id, [])
    
    lista_territorios_limpia = []
    for t in lista_territorios_bruta:
        lista_territorios_limpia.append({
            "Territorio_ID": str(t['Territorio_ID']),
            "Territorio": str(t['Territorio']),
            "Region": {
                "Region_ID": int(t['Region_ID']) if t['Region_ID'] != 'N/A' else 0,
                "Region_Nombre": str(t['Region'])
            }
        })

    documento = {
        "Cota_ID": int(row['Cota_ID']) if row['Cota_ID'] != 'N/A' else None,
        "Monto_Meta_Mensual": float(row['Monto_Meta_Mensual']) if row['Monto_Meta_Mensual'] != 'N/A' else 0.0,

        "Fecha": {
            "Fecha_ID": int(row['Fecha_ID']) if row['Fecha_ID'] != 'N/A' else 0,
            "Dia": int(row['Dia']) if row['Dia'] != 'N/A' else 0,
            "Mes": int(row['Mes']) if row['Mes'] != 'N/A' else 0,
            "Nombre_Mes": str(row['Nombre_Mes']) if 'Nombre_Mes' in row and row['Nombre_Mes'] != 'N/A' else "Sin Mes",
            "Trimestre": int(row['Trimestre']) if row['Trimestre'] != 'N/A' else 0,
            "Nombre_Trimestre": str(row['Nombre_Trimestre']) if 'Nombre_Trimestre' in row and row['Nombre_Trimestre'] != 'N/A' else "Sin Trimestre",
            "Anio": int(row['Año']) if row['Año'] != 'N/A' else 0 
        },
        
        "Empleado": {
            "Empleado_ID": int(row['Empleado_ID']) if row['Empleado_ID'] != 'N/A' else 0,
            "Empleado_Nombre": str(row['Empleado']) if row['Empleado'] != 'N/A' else "Sin Asignar",
            "Cargo": str(row['Cargo']) if row['Cargo'] != 'N/A' else "Sin Cargo",
            
            "Geografia_Empleado": {
                "Geografia_ID": int(row['Geografia_ID']) if row['Geografia_ID'] != 'N/A' else 0,
                "Pais": str(row['Pais_Emp']) if row['Pais_Emp'] != 'N/A' else "Desconocido",
                "Ciudad": str(row['Ciudad_Emp']) if row['Ciudad_Emp'] != 'N/A' else "Desconocida",
                "Estado": str(row['Estado_Emp']) if row['Estado_Emp'] != 'N/A' else "N/A"
            },
            
            "Territorios_Asignados": lista_territorios_limpia
        }
    }
    documentos_mongodb.append(documento)

print("6. Exportando a JSON...")
with open('cotas_mongodb.json', 'w', encoding='utf-8') as f:
    json.dump(documentos_mongodb, f, ensure_ascii=False, indent=4)

print(f"¡JSON Generado! {len(documentos_mongodb)} documentos de Metas listos para MongoDB.")