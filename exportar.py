import duckdb

print("Conectando a la base de datos...")
con = duckdb.connect(r"E:\Proyecto_DGT\datos_vehiculos.db")

print("Exportando 19 millones de filas a Parquet (esto tardará unos segundos)...")
con.execute(
    r"COPY matriculaciones TO 'E:\Proyecto_DGT\matriculaciones_clean.parquet' (FORMAT PARQUET)"
)

con.close()
print("¡Éxito absoluto! Archivo 'matriculaciones_clean.parquet' creado.")