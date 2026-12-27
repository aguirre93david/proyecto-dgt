import duckdb
from config_loader import get_paths

paths = get_paths()
base_datos = str(paths["db_local"])
archivo_parquet = paths["parquet_matriculaciones"]
archivo_parquet.parent.mkdir(parents=True, exist_ok=True)
parquet_sql = archivo_parquet.as_posix()

print(f"Conectando a la base de datos: {base_datos}")
con = duckdb.connect(base_datos)

print("Exportando filas a Parquet...")
con.execute(f"COPY matriculaciones TO '{parquet_sql}' (FORMAT PARQUET)")

con.close()
print(f"¡Éxito! Archivo Parquet creado en: {archivo_parquet}")
