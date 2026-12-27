import os
import glob
import shutil
import gc
import pandas as pd
import numpy as np
import duckdb

from config_loader import get_paths

# =============================================================================
# 1. CONFIGURACIÓN DE ENTORNO Y RUTAS (PORTABLES VÍA config.local.yaml)
# =============================================================================
PATHS = get_paths()
BASE_DIR = str(PATHS["base_dir"])
carpeta_nuevos_datos = str(PATHS["nuevos_datos"])
carpeta_historico = str(PATHS["historico_txt"])
base_datos = str(PATHS["db_local"])
archivo_parquet_final = str(PATHS["parquet_matriculaciones"])
archivo_parquet_sql = PATHS["parquet_matriculaciones"].as_posix()

# Garantizar la existencia de directorios necesarios
os.makedirs(carpeta_historico, exist_ok=True)
os.makedirs(os.path.dirname(base_datos), exist_ok=True)
os.makedirs(os.path.dirname(archivo_parquet_final), exist_ok=True)

# -----------------------------------------------------------------------------
# Posiciones de corte de ancho fijo según especificación (formato 0-indexed de Python)
# Incluye campos originales y nuevas variables analíticas del diccionario DGT (MATRABA)
# -----------------------------------------------------------------------------
columnas_posiciones = [
    (0, 8),      # fec_matricula
    (17, 47),    # marca
    (47, 69),    # modelo
    (69, 70),    # cod_procedencia
    (91, 93),    # cod_tipo
    (93, 94),    # cod_propulsion
    (447, 452),  # co2_itv (Emisiones g/km)
    (453, 457),  # cod_categoria_electrico
    (189, 192),  # cod_servicio
    (128, 152),  # localidad_vehiculo
    (152, 154),  # cod_provincia_veh
    (154, 156),  # cod_provincia_mat
    (178, 179),  # ind_nuevo_usado
    (227, 234),  # kw_itv
    # Nuevas variables clave analíticas (MATRABA)
    (197, 202),  # cod_municipio_ine_veh (Campo 30 MATRABA)
    (188, 189),  # persona_fisica_juridica (Campo 27 MATRABA)
    (248, 249),  # renting (Campo 35 MATRABA)
    (457, 463),  # autonomia_electrica (Campo 55 MATRABA)
    (443, 447),  # consumo_whkm (Campo 52 MATRABA)
    (170, 178),  # fec_prim_matriculacion (Campo 25 MATRABA)
    (156, 157),  # clave_tramite (Campo 22 MATRABA)
]

nombres_columnas = [
    "fec_matricula", "marca", "modelo", "cod_procedencia", 
    "cod_tipo", "cod_propulsion", "co2_itv", "cod_categoria_electrico", "cod_servicio",
    "localidad_vehiculo", "cod_provincia_veh", "cod_provincia_mat",
    "ind_nuevo_usado", "kw_itv",
    # Nuevas variables clave analíticas (MATRABA)
    "cod_municipio_ine_veh", "persona_fisica_juridica", "renting",
    "autonomia_electrica", "consumo_whkm", "fec_prim_matriculacion", "clave_tramite"
]

# Tablas maestras de normalización técnica
traduccion_propulsion = {
    '0': 'GASOLINA', '1': 'DIESEL', '2': 'ELÉCTRICO', '3': 'OTROS',
    '4': 'BUTANO', '5': 'SOLAR', '6': 'GLP', '7': 'GNC',
    '8': 'GNL', '9': 'HIDRÓGENO', 'A': 'BIOMETANO', 'B': 'ETANOL', 'C': 'BIODIESEL'
}

traduccion_servicio = {
    'A00': 'PÚBLICO-S.E', 'A01': 'ALQUILER SIN COND.', 'A02': 'ALQUILER CON COND.',
    'A04': 'TAXI', 'B00': 'PARTICULAR-S.E', 'B17': 'VIVIENDA'
}

traduccion_provincias = {
    'A': 'ALICANTE', 'AB': 'ALBACETE', 'AL': 'ALMERIA', 'AV': 'AVILA', 'B': 'BARCELONA',
    'BA': 'BADAJOZ', 'BI': 'BIZKAIA', 'BU': 'BURGOS', 'C': 'CORUÑA', 'CA': 'CADIZ',
    'CC': 'CACERES', 'CE': 'CEUTA', 'CO': 'CORDOBA', 'CR': 'CIUDAD REAL', 'CS': 'CASTELLON',
    'CU': 'CUENCA', 'GC': 'PALMAS (LAS)', 'GI': 'GIRONA', 'GR': 'GRANADA', 'GU': 'GUADALAJARA',
    'H': 'HUELVA', 'HU': 'HUESCA', 'J': 'JAEN', 'L': 'LLEIDA', 'LE': 'LEON', 'LO': 'RIOJA',
    'LU': 'LUGO', 'M': 'MADRID', 'MA': 'MALAGA', 'ML': 'MELILLA', 'MU': 'MURCIA', 
    'NA': 'NAVARRA', 'O': 'ASTURIAS', 'OU': 'OURENSE', 'P': 'PALENCIA', 'PM': 'BALEARES', 
    'PO': 'PONTEVEDRA', 'S': 'CANTABRIA', 'SA': 'SALAMANCA', 'SE': 'SEVILLA', 'SG': 'SEGOVIA', 
    'SO': 'SORIA', 'SS': 'GIPUZKOA', 'T': 'TARRAGONA', 'TE': 'TERUEL', 'TF': 'TENERIFE', 
    'TO': 'TOLEDO', 'V': 'VALENCIA', 'VA': 'VALLADOLID', 'VI': 'ALAVA', 'Z': 'ZARAGOZA', 'ZA': 'ZAMORA'
}

catalogo_tipos = {
    "00": "CAMIÓN", "01": "CAMIÓN PLATAFORMA", "02": "CAMIÓN CAJA", "03": "CAMIÓN FURGÓN",
    "04": "CAMIÓN BOTELLERO", "05": "CAMIÓN CISTERNA", "06": "CAMIÓN JAULA", "07": "CAMIÓN FRIGORÍFICO",
    "08": "CAMIÓN TALLER", "09": "CAMIÓN PARA CANTERA", "0A": "CAMIÓN PORTAVEHÍCULOS", "0B": "CAMIÓN MIXTO",
    "0C": "CAMIÓN PORTACONTENEDORES", "0D": "CAMIÓN BASURERO", "0E": "CAMIÓN ISOTERMO", "0F": "CAMIÓN SILO",
    "0G": "VEHICULO MIXTO ADAPTABLE", "10": "CAMIÓN ARTICULADO", "11": "CAMIÓN ARTICULADO PLATAFORMA",
    "12": "CAMIÓN ARTICULADO CAJA", "13": "CAMIÓN ARTICULADO FURGÓN", "14": "CAMIÓN ARTICULADO BOTELLERO",
    "15": "CAMIÓN ARTICULADO CISTERNA", "16": "CAMIÓN ARTICULADO JAULA", "17": "CAMIÓN ARTICULADO FRIGORÍFICO",
    "18": "CAMIÓN ARTICULADO TALLER", "19": "CAMIÓN ARTICULADO PARA CANTERA", "1A": "CAMIÓN ARTICULADO VIVIENDA O CARAVANA",
    "1C": "CAMIÓN ARTICULADO HORMIGONERA", "1D": "CAMIÓN ARTICULADO VOLQUETE", "1E": "CAMIÓN ARTICULADO GRÚA",
    "1F": "CAMIÓN ARTICULADO CONTRA INCENDIOS", "20": "FURGONETA", "21": "FURGONETA MIXTA", "22": "AMBULANCIA",
    "23": "COCHE FÚNEBRE", "24": "CAMIONETA", "25": "TODO TERRENO", "30": "AUTOBÚS", "31": "AUTOBÚS ARTICULADO",
    "32": "AUTOBÚS MIXTO", "33": "BIBLIOBÚS", "34": "AUTOBÚS LABORATORIO", "35": "AUTOBÚS TALLER",
    "36": "AUTOBÚS SANITARIO", "40": "TURISMO", "50": "MOTOCICLETA DE 2 RUEDAS SIN SIDECAR",
    "51": "MOTOCICLETA CON SIDECAR", "52": "MOTOCARRO", "53": "AUTOMÓVIL DE 3 RUEDAS", "54": "CUATRICICLO PESADO",
    "60": "COCHE DE INVÁLIDO", "70": "VEHÍCULO ESPECIAL", "71": "PALA CARGADORA", "72": "PALA EXCAVADORA",
    "73": "CARRETILLA ELEVADORA", "74": "MONIVELADORA", "75": "COMPACTADORA", "76": "APISONADORA",
    "77": "GIROGRAVILLADORA", "78": "MACHACADORA", "79": "QUITANIEVES", "7A": "VIVIENDA", "7B": "BARREDORA",
    "7C": "HORMIGONERA", "7D": "VOLQUETE DE CANTERAS", "7E": "GRÚA", "7F": "SERVICIO CONTRA INCENDIOS",
    "7G": "ASPIRADORA DE FANGOS", "7H": "MOTOCULTOR", "7I": "MAQUINARIA AGRÍCOLA AUTOMOTRIZ",
    "7J": "PALA CARGADORA-RETROEXCAVADORA", "7K": "TREN HASTA 160 PLAZAS", "80": "TRACTOR", "81": "TRACTOCAMIÓN",
    "82": "TRACTOCARRO", "90": "CICLOMOTOR DE 2 RUEDAS", "91": "CICLOMOTOR DE 3 RUEDAS", "92": "CUATRICICLO LIGERO",
    "EX": "EXTRANJERO", "R0": "REMOLQUE", "R1": "REMOLQUE PLATAFORMA", "R2": "REMOLQUE CAJA", "R3": "REMOLQUE FURGÓN",
    "R4": "REMOLQUE BOTELLERO", "R5": "REMOLQUE CISTERNA", "R6": "REMOLQUE JAULA", "R7": "REMOLQUE FRIGORÍFICO",
    "R8": "REMOLQUE TALLER", "R9": "REMOLQUE PARA CANTERAS", "RA": "REMOLQUE VIVIENDA O CARAVANA",
    "RB": "REMOLQUE DE VIAJEROS O DE AUTOBÚS", "RC": "REMOLQUE HORMIGONERA", "RD": "REMOLQUE VOLQUETE DE CANTERA",
    "RE": "REMOLQUE DE GRÚA", "RF": "REMOLQUE CONTRA INCENDIOS", "RH": "MAQ.AGRÍCOLA ARRASTRADA DE 2 EJES",
    "S0": "SEMIRREMOLQUE", "S1": "SEMIRREMOLQUE PLATAFORMA", "S2": "SEMIRREMOLQUE CAJA", "S3": "SEMIRREMOLQUE FURGÓN",
    "S4": "SEMIRREMOLQUE BOTELLERO", "S5": "SEMIRREMOLQUE CISTERNA", "S6": "SEMIRREMOLQUE JAULA",
    "S7": "SEMIRREMOLQUE FRIGORÍFICO", "S8": "SEMIRREMOLQUE TALLER", "S9": "SEMIRREMOLQUE CANTERA",
    "SA": "SEMIRREMOLQUE VIVIENDA O CARAVANA", "SB": "SEMIRREMOLQUE VIAJEROS O AUTOBÚS", "SC": "SEMIRREMOLQUE HORMIGONERA",
    "SD": "SEMIRREMOLQUE VOLQUETE DE CANTERA", "SE": "SEMIRREMOLQUE GRÚA", "SF": "SEMIRREMOLQUE CONTRA INCENDIOS",
    "SH": "MAQ.AGRICOLA ARRASTRADA DE 1 EJE"
}

# =============================================================================
# 2. CONEXIÓN Y CREACIÓN DE ESTRUCTURA DUCKDB (MODO INCREMENTAL)
# =============================================================================
con = duckdb.connect(base_datos)

con.execute("CREATE TABLE IF NOT EXISTS archivos_procesados (nombre_archivo TEXT);")

con.execute("""
    CREATE TABLE IF NOT EXISTS matriculaciones (
        fec_matricula TEXT,
        fecha_formateada TIMESTAMP,
        marca TEXT,
        modelo TEXT,
        cod_propulsion TEXT,
        propulsion_desc TEXT,
        cod_provincia_veh TEXT,
        provincia_veh_desc TEXT,
        cod_provincia_mat TEXT,
        provincia_mat_desc TEXT,
        localidad_vehiculo TEXT,
        cod_servicio TEXT,
        servicio_desc TEXT,
        ind_nuevo_usado TEXT,
        kw_itv TEXT,
        co2_gkm INTEGER,
        cod_categoria_electrico TEXT,
        cod_tipo TEXT,
        tipo_vehiculo_desc TEXT,
        cod_municipio_ine_veh TEXT,
        persona_fisica_juridica TEXT,
        renting TEXT,
        autonomia_electrica INTEGER,
        consumo_whkm INTEGER,
        fec_prim_matriculacion TEXT,
        anio_prim_matriculacion INTEGER,
        clave_tramite TEXT
    )
""")

# Migración dinámica de esquema: compatibilidad con bases de datos preexistentes
nuevas_columnas_esquema = [
    ("cod_municipio_ine_veh", "TEXT"),
    ("persona_fisica_juridica", "TEXT"),
    ("renting", "TEXT"),
    ("autonomia_electrica", "INTEGER"),
    ("consumo_whkm", "INTEGER"),
    ("fec_prim_matriculacion", "TEXT"),
    ("anio_prim_matriculacion", "INTEGER"),
    ("clave_tramite", "TEXT")
]

columnas_existentes = [r[0].lower() for r in con.execute("DESCRIBE matriculaciones").fetchall()]
for col_nombre, col_tipo in nuevas_columnas_esquema:
    if col_nombre.lower() not in columnas_existentes:
        print(f"Evolución de esquema detectada: Añadiendo columna '{col_nombre}' ({col_tipo}) a 'matriculaciones'...")
        con.execute(f"ALTER TABLE matriculaciones ADD COLUMN IF NOT EXISTS {col_nombre} {col_tipo}")

# =============================================================================
# 3. DETECCIÓN Y PROCESAMIENTO DE ARCHIVOS TXT NUEVOS
# =============================================================================
archivos_txt = glob.glob(os.path.join(carpeta_nuevos_datos, "*.txt"))
forzar_parquet = False

if not archivos_txt:
    print(f"--- No hay archivos TXT nuevos en {carpeta_nuevos_datos} ---")
else:
    archivos_ya_procesados = [r[0] for r in con.execute("SELECT nombre_archivo FROM archivos_procesados").fetchall()]
    print(f"Archivos detectados en carpeta: {len(archivos_txt)}. Verificando novedades...")
    
    for archivo in archivos_txt:
        nombre_fichero = os.path.basename(archivo)
        
        # Evitar duplicados si el archivo ya figura como procesado
        if nombre_fichero in archivos_ya_procesados:
            destino = os.path.join(carpeta_historico, nombre_fichero)
            if not os.path.exists(destino):
                shutil.move(archivo, destino)
            continue
            
        print(f"Procesando archivo nuevo: {nombre_fichero}...")
        df = None
        
        try:
            df = pd.read_fwf(
                archivo, 
                colspecs=columnas_posiciones, 
                names=nombres_columnas, 
                encoding="latin-1", 
                skiprows=1,
                dtype=str
            )
            
            df = df.apply(lambda x: x.str.strip())
            
            # Validar registros con formato numérico de 8 caracteres en fecha
            df = df[df['fec_matricula'].str.isnumeric()]
            df = df[df['fec_matricula'].str.len() == 8]
            
            if len(df) == 0:
                print(f"  -> [AVISO] {nombre_fichero} no contiene registros válidos. Moviendo a Histórico...")
                shutil.move(archivo, os.path.join(carpeta_historico, nombre_fichero))
                continue
                
            # Parseo robusto de fecha de matriculación
            primera_fila = df['fec_matricula'].iloc[0]
            if primera_fila.startswith(('201', '202')):
                df['fecha_formateada'] = pd.to_datetime(df['fec_matricula'], format='%Y%m%d', errors='coerce')
            else:
                df['fecha_formateada'] = pd.to_datetime(df['fec_matricula'], format='%d%m%Y', errors='coerce')
            
            df = df.dropna(subset=['fecha_formateada']).reset_index(drop=True)

            if len(df) == 0:
                print(f"  -> [AVISO] {nombre_fichero} no contiene fechas con formato válido. Moviendo a Histórico...")
                shutil.move(archivo, os.path.join(carpeta_historico, nombre_fichero))
                continue

            # 1. Limpieza de MODELO: sustituir '?' y '¿' por espacios y colapsar espacios repetidos
            df['modelo'] = df['modelo'].fillna('NO ESPECIFICADO').replace(['', ' ', 'NAN', 'NaN', 'nan'], 'NO ESPECIFICADO')
            df['modelo'] = df['modelo'].str.upper()
            df['modelo'] = df['modelo'].str.replace('?', ' ', regex=False).str.replace('¿', ' ', regex=False)
            df['modelo'] = df['modelo'].str.replace(r'\s+', ' ', regex=True).str.strip()

            # 2. Limpieza de MARCA: Unificar Volkswagen/VW sin sobreescribir Volkner Mobil
            df['marca'] = df['marca'].str.upper()
            df['marca'] = df['marca'].apply(
                lambda x: 'VOLKSWAGEN' if ('VOLKSWAGEN' in x or x == 'VW' or x.startswith('VW ') or x.endswith(' VW')) and 'VOLKNER' not in x else x
            )

            # 3. Limpieza y casteo del valor CO2
            df['co2_gkm'] = pd.to_numeric(df['co2_itv'], errors='coerce').fillna(0).astype(int)

            # 4. Normalización de descripciones maestras
            df['cod_propulsion'] = df['cod_propulsion'].str[0]
            df['propulsion_desc'] = df['cod_propulsion'].map(traduccion_propulsion).fillna("OTRO/DESCONOCIDO")
            df['provincia_veh_desc'] = df['cod_provincia_veh'].str.upper().map(traduccion_provincias).fillna("DESCONOCIDO")
            df['provincia_mat_desc'] = df['cod_provincia_mat'].str.upper().map(traduccion_provincias).fillna("DESCONOCIDO")
            df['servicio_desc'] = df['cod_servicio'].str.upper().map(traduccion_servicio).fillna("OTROS SERVICIOS")
            df['cod_tipo'] = df['cod_tipo'].str.upper()
            df['tipo_vehiculo_desc'] = df['cod_tipo'].map(catalogo_tipos).fillna("SIN ESPECIFICAR")

            # 5. Transformaciones ETL para nuevas columnas analíticas
            # cod_municipio_ine_veh: Rellenar nulos o vacíos con '99999' y asegurar longitud de 5 caracteres
            df['cod_municipio_ine_veh'] = (
                df['cod_municipio_ine_veh']
                .fillna('99999')
                .replace(['', ' ', 'nan', 'NAN', 'NaN'], '99999')
                .apply(lambda x: str(x).zfill(5)[:5] if x else '99999')
            )

            # persona_fisica_juridica: Reemplazar vacíos por 'D' (o mantener 'DESCONOCIDO' si no es D/X)
            def limpiar_persona(val):
                if pd.isna(val) or val is None:
                    return 'D'
                val_limpio = str(val).strip().upper()
                if val_limpio in ('D', 'X'):
                    return val_limpio
                if val_limpio == '' or val_limpio in ('NAN', 'NONE', 'NULL'):
                    return 'D'
                return 'DESCONOCIDO'

            df['persona_fisica_juridica'] = df['persona_fisica_juridica'].apply(limpiar_persona)

            # renting: Estandarizar valores: si es 'S' mantener 'S', si no 'N'
            df['renting'] = (
                df['renting']
                .fillna('N')
                .astype(str)
                .str.strip()
                .str.upper()
                .apply(lambda x: 'S' if x == 'S' else 'N')
            )

            # autonomia_electrica: Convertir a entero numérico en km
            df['autonomia_electrica'] = pd.to_numeric(df['autonomia_electrica'], errors='coerce').fillna(0).astype(int)

            # consumo_whkm: Convertir a entero numérico
            df['consumo_whkm'] = pd.to_numeric(df['consumo_whkm'], errors='coerce').fillna(0).astype(int)

            # fec_prim_matriculacion & anio_prim_matriculacion:
            # Extraer año de los últimos 4 dígitos o asignar año de fecha_formateada si viene en blanco o no es válido
            df['fec_prim_matriculacion'] = df['fec_prim_matriculacion'].fillna('').astype(str).str.strip()
            ultimos_4_anios = df['fec_prim_matriculacion'].str[-4:]
            es_anio_valido = (
                ultimos_4_anios.str.isnumeric() & 
                (ultimos_4_anios.str.len() == 4) & 
                (pd.to_numeric(ultimos_4_anios, errors='coerce') > 1900)
            )
            df['anio_prim_matriculacion'] = np.where(
                es_anio_valido,
                pd.to_numeric(ultimos_4_anios, errors='coerce'),
                df['fecha_formateada'].dt.year
            ).astype(int)

            # clave_tramite: Mantener como cadena de 1 carácter limpia
            df['clave_tramite'] = df['clave_tramite'].fillna('').astype(str).str.strip().str[:1]

            # -----------------------------------------------------------------
            # Selección ordenada y alineada de columnas para persistencia
            # -----------------------------------------------------------------
            columnas_finales = [
                "fec_matricula", "fecha_formateada", "marca", "modelo", 
                "cod_propulsion", "propulsion_desc", 
                "cod_provincia_veh", "provincia_veh_desc",
                "cod_provincia_mat", "provincia_mat_desc",
                "localidad_vehiculo", "cod_servicio", "servicio_desc",
                "ind_nuevo_usado", "kw_itv", "co2_gkm", "cod_categoria_electrico",
                "cod_tipo", "tipo_vehiculo_desc",
                "cod_municipio_ine_veh", "persona_fisica_juridica", "renting",
                "autonomia_electrica", "consumo_whkm", "fec_prim_matriculacion",
                "anio_prim_matriculacion", "clave_tramite"
            ]
            
            df = df[columnas_finales]

            if len(df) > 0:
                cols_str = ", ".join(columnas_finales)
                query_insert = f"INSERT INTO matriculaciones ({cols_str}) SELECT {cols_str} FROM df"
                con.execute(query_insert)
                con.execute("INSERT INTO archivos_procesados VALUES (?)", [nombre_fichero])
                print(f"  -> [OK] Insertadas {len(df)} filas del archivo {nombre_fichero}")
                
                # Mover archivo procesado a la carpeta Historico
                destino = os.path.join(carpeta_historico, nombre_fichero)
                shutil.move(archivo, destino)
                print(f"  -> [MOVIDO] {nombre_fichero} -> datos_originales\\Historico\\")
                
                forzar_parquet = True

        finally:
            # Limpieza explícita de DataFrames pesados en memoria tras cada archivo
            if df is not None:
                del df
            gc.collect()

# =============================================================================
# 4. DEPURACIÓN HISTÓRICA PUNTUAL EN BD
# =============================================================================
if forzar_parquet:
    print("\nVerificando homogeneización de marcas en DuckDB...")
    con.execute("""
        UPDATE matriculaciones 
        SET marca = 'VOLKSWAGEN'
        WHERE (UPPER(marca) LIKE '%VOLKSWAGEN%' OR UPPER(marca) = 'VW' OR UPPER(marca) LIKE 'VW %' OR UPPER(marca) LIKE '% VW')
          AND UPPER(marca) NOT LIKE '%VOLKNER%';
    """)

# =============================================================================
# 5. EXPORTACIÓN A ARCHIVO PARQUET
# =============================================================================
if forzar_parquet or not os.path.exists(archivo_parquet_final):
    print(f"\nGenerando/Actualizando archivo Parquet en {archivo_parquet_final}...")
    con.execute(f"COPY matriculaciones TO '{archivo_parquet_sql}' (FORMAT PARQUET);")
    print(f"¡Éxito! Archivo Parquet actualizado.")
else:
    print("\nNo se detectaron nuevos registros; el archivo Parquet permanece inalterado.")

total = con.execute("SELECT COUNT(*) FROM matriculaciones").fetchone()[0]
print(f"\n--- RESUMEN ---")
print(f"Total registros consolidados en la base de datos: {total}")

# =============================================================================
# 6. GENERACIÓN AUTOMATIZADA DE INFOGRAFÍAS EN CARRUSEL (CIERRE DE MES)
# =============================================================================
try:
    from generador_infografia import es_ultimo_dia_mes, generar_carrusel_mensual

    fecha_maxima = con.execute("SELECT max(fecha_formateada) FROM matriculaciones").fetchone()[0]
    if fecha_maxima and es_ultimo_dia_mes(fecha_maxima, con):
        carpeta_carrusel = os.path.join(BASE_DIR, "informes", "infografias", f"carrusel_{fecha_maxima.year}_{fecha_maxima.month:02d}")
        if forzar_parquet or not os.path.exists(carpeta_carrusel):
            print(f"\n[CIERRE DE MES DETECTADO] Generando infografías en carrusel para {fecha_maxima.year}-{fecha_maxima.month:02d}...")
            generar_carrusel_mensual(fecha_maxima.year, fecha_maxima.month, db_path=base_datos)
except Exception as e:
    print(f"\n[AVISO] No se pudo ejecutar el módulo de infografías: {e}")

con.close()
