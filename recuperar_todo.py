import duckdb
from config_loader import get_paths

paths = get_paths()
base_datos = paths["db_local"]
base_datos.parent.mkdir(parents=True, exist_ok=True)
archivo_parquet_recuperado = paths["parquet_matriculaciones"].as_posix()

print(f"Conectando a la base de datos DuckDB: {base_datos}")
con = duckdb.connect(str(base_datos))

# 1. Aseguramos que las tablas existan
con.execute("CREATE TABLE IF NOT EXISTS archivos_procesados (nombre_archivo TEXT)")

print("\n[1/4] Leyendo los registros desde el Parquet restaurado...")
con.execute(
    f"CREATE TABLE IF NOT EXISTS matriculaciones AS SELECT * FROM '{archivo_parquet_recuperado}'"
)

total_inicial = con.execute("SELECT COUNT(*) FROM matriculaciones").fetchone()[0]
print(f"  -> Cargados {total_inicial} registros históricos con éxito.")

print("\n[2/4] Eliminando los registros defectuosos de los primeros días de Junio...")
con.execute(
    "DELETE FROM matriculaciones WHERE fec_matricula IN ('01062026', '02062026', '03062026', '04062026')"
)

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
print("\n[ÉXITO] Fase de rescate completada.")
