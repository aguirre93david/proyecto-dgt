import duckdb
from config_loader import get_paths

paths = get_paths()
base_datos = str(paths["db_local"])

print(f"Conectando a la base de datos: {base_datos}")
con = duckdb.connect(base_datos)

print("Vaciando tablas para recarga masiva...")
con.execute("DROP TABLE IF EXISTS matriculaciones")
con.execute("DROP TABLE IF EXISTS archivos_procesados")

con.commit()
con.close()
print("[OK] Base de datos limpia y lista para la gran recarga.")
