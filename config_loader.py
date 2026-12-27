"""Cargador centralizado de rutas portables para proyecto-dgt."""

from pathlib import Path
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent


def load_config() -> dict:
    """Carga config.local.yaml si existe; si no, recurre a config.example.yaml."""
    local_cfg = PROJECT_ROOT / "config.local.yaml"
    example_cfg = PROJECT_ROOT / "config.example.yaml"

    if local_cfg.exists():
        cfg_path = local_cfg
    elif example_cfg.exists():
        cfg_path = example_cfg
    else:
        raise FileNotFoundError(
            f"No se encontró config.local.yaml ni config.example.yaml en {PROJECT_ROOT}"
        )

    with cfg_path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    required = ["ruta_historico_txt", "ruta_datos_salida", "ruta_db_local"]
    missing = [k for k in required if not data.get(k)]
    if missing:
        raise KeyError(f"Faltan claves obligatorias en {cfg_path.name}: {missing}")

    data["ruta_historico_txt_path"] = Path(data["ruta_historico_txt"])
    data["ruta_datos_salida_path"] = Path(data["ruta_datos_salida"])
    data["ruta_db_local_path"] = Path(data["ruta_db_local"])
    data["ruta_miteco_csv_path"] = Path(
        data.get("ruta_miteco_csv", "C:/Proyectos_Datos/03_recarga_espana/datos/originales")
    )
    data["config_file_loaded"] = str(cfg_path)
    return data


def get_paths() -> dict:
    cfg = load_config()
    return {
        "base_dir": PROJECT_ROOT,
        "nuevos_datos": PROJECT_ROOT / "datos_originales",
        "historico_txt": cfg["ruta_historico_txt_path"],
        "datos_salida": cfg["ruta_datos_salida_path"],
        "db_local": cfg["ruta_db_local_path"],
        "parquet_matriculaciones": cfg["ruta_datos_salida_path"] / "matriculaciones_clean.parquet",
        "parquet_cargadores": cfg["ruta_datos_salida_path"] / "puntos_recarga_clean.parquet",
        "miteco_csv_dir": cfg["ruta_miteco_csv_path"],
        "config_file": cfg["config_file_loaded"],
    }
