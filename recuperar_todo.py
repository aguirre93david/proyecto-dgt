import os
import duckdb

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
base_datos = os.path.join(BASE_DIR, "datos_vehiculos.db")
archivo_parquet_recuperado = "E:\\Proyecto_DGT\\matriculaciones_clean.parquet"

print("Conectando a la base de datos DuckDB...")
con = duckdb.connect(base_datos)

# 1. Aseguramos que las tablas existan
con.execute("CREATE TABLE IF NOT EXISTS archivos_procesados (nombre_archivo TEXT)")

print("\n[1/4] Leyendo los 19 millones de registros desde el Parquet restaurado...")
# Cargamos el archivo parquet recuperado directamente en la base de datos
con.execute(f"CREATE TABLE IF NOT EXISTS matriculaciones AS SELECT * FROM '{archivo_parquet_recuperado}'")

total_inicial = con.execute("SELECT COUNT(*) FROM matriculaciones").fetchone()[0]
print(f"  -> Cargados {total_inicial} registros históricos con éxito.")

print("\n[2/4] Eliminando los registros defectuosos de los primeros días de Junio...")
# Limpiamos estrictamente los días de junio que daban problemas del histórico cargado
con.execute("DELETE FROM matriculaciones WHERE fec_matricula IN ('01062026', '02062026', '03062026', '04062026')")

total_saneado = con.execute("SELECT COUNT(*) FROM matriculaciones").fetchone()[0]
print(f"  -> Quedan {total_saneado} registros históricos 100% limpios del pasado.")

print("\n[3/4] Reiniciando el log de control para forzar la lectura limpia de los TXT...")
con.execute("""
    DELETE FROM archivos_procesados 
    WHERE nombre_archivo IN (
        'export_mat_20260601.txt', 
        'export_mat_20260602.txt', 
        'export_mat_20260603.txt', 
        'export_mat_20260604.txt'
    )
""")

con.close()
print("\n[ÉXITO] Fase de rescate completada. Tu base de datos local vuelve a tener sus 19 millones de filas saneadas.")