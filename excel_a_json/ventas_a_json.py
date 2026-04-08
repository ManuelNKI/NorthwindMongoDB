import pandas as pd
import json

print("1. Leyendo archivos Excel...")
df_ventas = pd.read_excel('Reporte_Final.xlsx', sheet_name='Fact_Ventas')

df_clientes = pd.read_excel('Limpieza_Clientes.xlsx', keep_default_na=False)
df_geo = pd.read_excel('Limpieza_Geografia.xlsx', keep_default_na=False)
df_proveedor = pd.read_excel('Limpieza_Proveedor.xlsx', keep_default_na=False)

df_empleados = pd.read_excel('Reporte_Final.xlsx', sheet_name='Dim_Empleado', keep_default_na=False)
df_productos = pd.read_excel('Reporte_Final.xlsx', sheet_name='Dim_Producto', keep_default_na=False)
df_fechas = pd.read_excel('Reporte_Final.xlsx', sheet_name='Dim_Fecha', keep_default_na=False)
df_categorias = pd.read_excel('Reporte_Final.xlsx', sheet_name='Dim_Categoria', keep_default_na=False)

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
df_clientes_geo = pd.merge(df_clientes, df_geo, on='Geografia_ID', how='left')
df_clientes_geo = df_clientes_geo.rename(columns={'Pais': 'Pais_Cli', 'Ciudad': 'Ciudad_Cli', 'Estado': 'Estado_Cli'})

df_proveedor_geo = pd.merge(df_proveedor, df_geo, on='Geografia_ID', how='left')
df_proveedor_geo = df_proveedor_geo.rename(columns={'Pais': 'Pais_Prov', 'Ciudad': 'Ciudad_Prov', 'Estado': 'Estado_Prov'})

df_empleados_geo = pd.merge(df_empleados, df_geo, on='Geografia_ID', how='left')
df_empleados_geo = df_empleados_geo.rename(columns={'Pais': 'Pais_Emp', 'Ciudad': 'Ciudad_Emp', 'Estado': 'Estado_Emp'})

df_prod_completo = pd.merge(df_productos, df_categorias, on='Categoria_ID', how='left')
df_prod_completo = pd.merge(df_prod_completo, df_proveedor_geo, on='Proveedor_ID', how='left')


print("4. Construyendo el DataFrame Maestro...")
df_master = pd.merge(df_ventas, df_clientes_geo, on='Cliente_ID', how='left')
df_master = pd.merge(df_master, df_empleados_geo, on='Empleado_ID', how='left')
df_master = pd.merge(df_master, df_prod_completo, on='Producto_ID', how='left')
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
        "Ventas_Detalle_ID": int(row['Ventas_Detalle_ID']) if row['Ventas_Detalle_ID'] != 'N/A' else None,
        "Numero_Orden": int(row['Numero_Orden']) if row['Numero_Orden'] != 'N/A' else 0,
        
        "Finanzas": {
            "Cantidad": int(row['Cantidad']) if row['Cantidad'] != 'N/A' else 0,
            "Ingreso_Bruto": float(row['Ingreso_Bruto']) if row['Ingreso_Bruto'] != 'N/A' else 0.0,
            "Monto_Descontado": float(row['Monto_Descontado']) if row['Monto_Descontado'] != 'N/A' else 0.0,
            "Ingreso_Neto": float(row['Ingreso_Neto']) if row['Ingreso_Neto'] != 'N/A' else 0.0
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
                    "Geografia_ID": int(row['Geografia_ID_y']) if 'Geografia_ID_y' in row and row['Geografia_ID_y'] != 'N/A' else 0, # Mantiene ID
                    "Pais": str(row['Pais_Prov']) if row['Pais_Prov'] != 'N/A' else "Desconocido",
                    "Ciudad": str(row['Ciudad_Prov']) if row['Ciudad_Prov'] != 'N/A' else "Desconocida",
                    "Estado": str(row['Estado_Prov']) if row['Estado_Prov'] != 'N/A' else "N/A"
                }
            }
        },
        
        "Empleado": {
            "Empleado_ID": int(row['Empleado_ID']) if row['Empleado_ID'] != 'N/A' else 0,
            "Empleado_Nombre": str(row['Empleado']),
            "Cargo": str(row['Cargo']) if row['Cargo'] != 'N/A' else "Sin Cargo",
            
            "Geografia_Empleado": {
                "Geografia_ID": int(row['Geografia_ID_y']) if 'Geografia_ID_y' in row and row['Geografia_ID_y'] != 'N/A' else 0, # Mantiene ID
                "Pais": str(row['Pais_Emp']) if row['Pais_Emp'] != 'N/A' else "Desconocido",
                "Ciudad": str(row['Ciudad_Emp']) if row['Ciudad_Emp'] != 'N/A' else "Desconocida",
                "Estado": str(row['Estado_Emp']) if row['Estado_Emp'] != 'N/A' else "N/A"
            },
            
            "Territorios_Asignados": lista_territorios_limpia
        },

        "Cliente": {
            "Cliente_ID": str(row['Cliente_ID']),
            "Compania": str(row['Compania_x']) if 'Compania_x' in row else str(row['Compania']),
            "Geografia_Cliente": {
                "Geografia_ID": int(row['Geografia_ID_x']) if 'Geografia_ID_x' in row and row['Geografia_ID_x'] != 'N/A' else 0, # Mantiene ID
                "Pais": str(row['Pais_Cli']) if row['Pais_Cli'] != 'N/A' else "Desconocido",
                "Ciudad": str(row['Ciudad_Cli']) if row['Ciudad_Cli'] != 'N/A' else "Desconocida",
                "Estado": str(row['Estado_Cli']) if row['Estado_Cli'] != 'N/A' else "N/A"
            }
        }
    }
    documentos_mongodb.append(documento)

print("6. Exportando a JSON...")
with open('ventas_mongodb.json', 'w', encoding='utf-8') as f:
    json.dump(documentos_mongodb, f, ensure_ascii=False, indent=4)

print("¡JSON Generado! Relaciones muchos a muchos, geografías resueltas y nombres de meses listos para Power BI.")