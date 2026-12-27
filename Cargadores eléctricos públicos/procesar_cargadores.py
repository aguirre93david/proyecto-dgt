import os
import sys
import glob
import re
from pathlib import Path
import pandas as pd
import numpy as np

# Cargar rutas portables desde la raíz del proyecto
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config_loader import get_paths

PATHS = get_paths()
CARPETA_LOCAL = os.path.dirname(os.path.abspath(__file__))
CARPETA_DATOS = str(PATHS["miteco_csv_dir"]) if PATHS["miteco_csv_dir"].exists() else CARPETA_LOCAL
PATHS["datos_salida"].mkdir(parents=True, exist_ok=True)
archivo_parquet_salida = str(PATHS["parquet_cargadores"])

# Detección del fichero CSV
patron_busqueda = os.path.join(CARPETA_DATOS, "Puntos de recarga*.csv")
archivos_encontrados = glob.glob(patron_busqueda)

if not archivos_encontrados:
    archivos_encontrados = [
        f for f in glob.glob(os.path.join(CARPETA_DATOS, "Puntos de recarga*")) 
        if not f.endswith(('.parquet', '.py', '.db'))
    ]

if not archivos_encontrados:
    raise FileNotFoundError(f"No se ha encontrado el archivo CSV en: {CARPETA_DATOS}")

archivos_encontrados.sort(key=lambda x: os.path.getmtime(x), reverse=True)
archivo_csv_origen = archivos_encontrados[0]
nombre_fichero = os.path.basename(archivo_csv_origen)

print(f"Procesando archivo: {nombre_fichero}")

# Extracción de fecha del snapshot
patron_fecha = re.search(r'(\d{2})[.\-_/](\d{2})[.\-_/](\d{4})', nombre_fichero)
if patron_fecha:
    dia, mes, anio = patron_fecha.groups()
    fecha_snapshot_str = f"{anio}-{mes}-{dia}"
else:
    fecha_snapshot_str = pd.Timestamp.fromtimestamp(os.path.getmtime(archivo_csv_origen)).strftime('%Y-%m-%d')

# Lectura UTF-16LE
df = pd.read_csv(
    archivo_csv_origen,
    encoding="utf-16-le",
    sep=";",
    on_bad_lines="skip",
    dtype=str
)

print(f"Registros leídos: {len(df)}")

# Clave unívoca del conector y fechas
df['id_conector_unico'] = df['ID. PUNTO DE RECARGA'].fillna('') + "_" + df['ID. CONECTOR'].fillna('')
df['fecha_modificacion_dt'] = pd.to_datetime(
    df['FECHA DE ULTIMA MODIFICACION'], 
    format="%d/%m/%Y %H:%M:%S", 
    errors='coerce'
)
df['fecha_snapshot'] = pd.to_datetime(fecha_snapshot_str)
df['fecha_alta_observada'] = df['fecha_modificacion_dt'].dt.date

# Limpieza técnica
def limpiar_coord(val):
    if pd.isna(val): return np.nan
    s = str(val).replace('=', '').replace('"', '').strip()
    try: return float(s)
    except: return np.nan

def limpiar_potencia(val):
    if pd.isna(val): return np.nan
    s = str(val).replace('kW', '').replace(',', '.').replace('"', '').strip()
    try: return float(s)
    except: return np.nan

df['latitud'] = df['LATITUD'].apply(limpiar_coord)
df['longitud'] = df['LONGITUD'].apply(limpiar_coord)
df['potencia_kw'] = df['POTENCIA MAXIMA'].apply(limpiar_potencia)

def clasificar_potencia(kw):
    if pd.isna(kw) or kw <= 0: return "Desconocida"
    elif kw <= 7.4: return "Lenta (<= 7.4 kW)"
    elif kw <= 22: return "Semi-rápida (7.5 - 22 kW)"
    elif kw <= 50: return "Rápida (22.1 - 50 kW)"
    elif kw <= 150: return "Súper Rápida (50.1 - 150 kW)"
    else: return "Ultra Rápida / HPC (> 150 kW)"

df['tramo_potencia'] = df['potencia_kw'].apply(clasificar_potencia)

# Homologación provincial con tu base de matriculaciones DGT
mapeo_provincias = {
    'Albacete': ('02', 'ALBACETE'), 'Alicante/Alacant': ('03', 'ALICANTE'),
    'Almería': ('04', 'ALMERIA'), 'Araba/Álava': ('01', 'ALAVA'),
    'Asturias': ('33', 'ASTURIAS'), 'Badajoz': ('06', 'BADAJOZ'),
    'Balears, Illes': ('07', 'BALEARES'), 'Barcelona': ('08', 'BARCELONA'),
    'Bizkaia': ('48', 'VIZCAYA'), 'Burgos': ('09', 'BURGOS'),
    'Cantabria': ('39', 'CANTABRIA'), 'Castellón/Castelló': ('12', 'CASTELLON'),
    'Ceuta': ('51', 'CEUTA'), 'Ciudad Real': ('13', 'CIUDAD REAL'),
    'Coruña, A': ('15', 'CORUÑA'), 'Cuenca': ('16', 'CUENCA'),
    'Cáceres': ('10', 'CACERES'), 'Cádiz': ('11', 'CADIZ'),
    'Córdoba': ('14', 'CORDOBA'), 'Gipuzkoa': ('20', 'GUIPUZCOA'),
    'Girona': ('17', 'GERONA'), 'Granada': ('18', 'GRANADA'),
    'Guadalajara': ('19', 'GUADALAJARA'), 'Huelva': ('21', 'HUELVA'),
    'Huesca': ('22', 'HUESCA'), 'Jaén': ('23', 'JAEN'),
    'León': ('24', 'LEON'), 'Lleida': ('25', 'LERIDA'),
    'Lugo': ('27', 'LUGO'), 'Madrid': ('28', 'MADRID'),
    'Murcia': ('30', 'MURCIA'), 'Málaga': ('29', 'MALAGA'),
    'Navarra': ('31', 'NAVARRA'), 'Ourense': ('32', 'ORENSE'),
    'Palencia': ('34', 'PALENCIA'), 'Palmas, Las': ('35', 'PALMAS (LAS)'),
    'Pontevedra': ('36', 'PONTEVEDRA'), 'Rioja, La': ('26', 'LA RIOJA'),
    'Salamanca': ('37', 'SALAMANCA'), 'Santa Cruz de Tenerife': ('38', 'STA. CRUZ DE TENERIFE'),
    'Segovia': ('40', 'SEGOVIA'), 'Sevilla': ('41', 'SEVILLA'),
    'Soria': ('42', 'SORIA'), 'Tarragona': ('43', 'TARRAGONA'),
    'Teruel': ('44', 'TERUEL'), 'Toledo': ('45', 'TOLEDO'),
    'Valencia/València': ('46', 'VALENCIA'), 'Valladolid': ('47', 'VALLADOLID'),
    'Zamora': ('49', 'ZAMORA'), 'Zaragoza': ('50', 'ZARAGOZA'),
    'Ávila': ('05', 'AVILA')
}

df['cod_provincia'] = df['PROVINCIA'].map(lambda x: mapeo_provincias.get(x, (np.nan, np.nan))[0])
df['provincia'] = df['PROVINCIA'].map(lambda x: mapeo_provincias.get(x, (np.nan, str(x).upper()))[1])
df['estado_censo'] = 'Activo'

columnas_finales = [
    'id_conector_unico', 'fecha_snapshot', 'fecha_alta_observada', 'fecha_modificacion_dt',
    'estado_censo', 'COD.INSTALACION', 'NOMBRE INSTALACION', 'NOMBRE OPERADOR',
    'COMUNIDAD AUTONOMA', 'provincia', 'cod_provincia', 'MUNICIPIO',
    'latitud', 'longitud', 'ID. PUNTO DE RECARGA', 'TIPO CONECTOR',
    'TIPO DE CARGA', 'potencia_kw', 'tramo_potencia'
]

renombrar = {
    'COD.INSTALACION': 'id_estacion',
    'NOMBRE INSTALACION': 'nombre_estacion',
    'NOMBRE OPERADOR': 'operador',
    'COMUNIDAD AUTONOMA': 'comunidad_autonoma',
    'MUNICIPIO': 'municipio',
    'ID. PUNTO DE RECARGA': 'id_poste',
    'TIPO CONECTOR': 'tipo_conector',
    'TIPO DE CARGA': 'modo_carga',
    'fecha_modificacion_dt': 'fecha_ultima_modificacion'
}

df_export = df[columnas_finales].rename(columns=renombrar)
df_export.to_parquet(archivo_parquet_salida, index=False)
print(f"¡Éxito! Archivo Parquet creado en: {archivo_parquet_salida}")