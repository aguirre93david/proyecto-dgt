import os
import duckdb

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
base_datos = os.path.join(BASE_DIR, "datos_vehiculos.db")

print("Conectando a la base de datos...")
con = duckdb.connect(base_datos)

print("Vaciando tablas para recarga masiva...")
con.execute("DROP TABLE IF EXISTS matriculaciones")
con.execute("DROP TABLE IF EXISTS archivos_procesados")

con.commit()
con.close()
print("[OK] Base de datos limpia y lista para la gran recarga.")