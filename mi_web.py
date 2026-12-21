import hashlib
import hmac
import html
import io
import json
import os
import re
import secrets
import shutil
import tempfile
import time
import unicodedata
import uuid
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime
from urllib.parse import unquote, urljoin

import feedparser
import pandas as pd
import requests
import streamlit as st
from google import genai
from google.genai import types
from xhtml2pdf import pisa

# ==============================================================================
# --- 1. CONFIGURACIÓN DE LA PÁGINA ---
# ==============================================================================
st.set_page_config(page_title="Radar Pro SaaS · Licitaciones IA", page_icon="📡", layout="wide")

# ==============================================================================
# --- 2. CONSTANTES Y CONFIGURACIÓN GLOBAL ---
# ==============================================================================
URL_FEED_BASE = (
    "https://contrataciondelestado.es/sindicacion/sindicacion_643/"
    "licitacionesPerfilesContratanteCompleto3.atom"
)
URL_FEED_AGREGADAS = (
    "https://contrataciondelestado.es/sindicacion/sindicacion_1044/"
    "PlataformasAgregadasSinMenores.atom"
)

CARPETA_SAAS = "datos_saas"
ARCHIVO_ORGANIZACIONES = os.path.join(CARPETA_SAAS, "organizaciones.json")

# Rutas legadas (para migración automática de ANERPRO al nuevo formato multi-tenant)
LEGADO_HISTORIAL = "historial_licitaciones.json"
LEGADO_INFORMES = "historial_informes.json"
LEGADO_CARPETA_PDF = "informes_guardados"
LEGADO_CONFIG = "config_busqueda.json"

MESES_CORTO_ES = (
    "ene", "feb", "mar", "abr", "may", "jun",
    "jul", "ago", "sept", "oct", "nov", "dic",
)

FUENTE_ESTADO = "🏛️ Estado (PLACE)"
FUENTE_ANDALUCIA = "🟢 Junta de Andalucía"
FUENTE_MADRID = "🔵 Comunidad de Madrid"
FUENTE_CATALUNA = "🟡 Cataluña"
FUENTE_PAIS_VASCO = "🔴 País Vasco"
FUENTE_GALICIA = "⚪ Galicia"
FUENTE_NAVARRA = "🟠 Navarra"
FUENTE_LA_RIOJA = "🟣 La Rioja"
FUENTE_OTRAS_AGREGADAS = "🗺️ Otras agregadas"

MAPA_ORIGEN_AGREGADAS = {
    FUENTE_ANDALUCIA: "Junta de Andalucía",
    FUENTE_MADRID: "Comunidad de Madrid",
    FUENTE_CATALUNA: "Cataluña",
    FUENTE_PAIS_VASCO: "País Vasco",
    FUENTE_GALICIA: "Galicia",
    FUENTE_NAVARRA: "Navarra",
    FUENTE_LA_RIOJA: "La Rioja",
    FUENTE_OTRAS_AGREGADAS: "CC.AA. Agregada",
}

FUENTES_OPCIONES = [FUENTE_ESTADO] + list(MAPA_ORIGEN_AGREGADAS.keys())
FUENTES_DEFAULT = [FUENTE_ESTADO]

KEYWORDS_ANERPRO = [
    "Confederación", "Hidrográfica", "Canales", "energia", "nuclear", "hidrogeno",
    "eficiencia", "energetica", "energética", "cae", "biomasa", "biogas", "edar",
    "tratamiento", "agua", "automatizacion", "industria 4.0", "scada", "certificado",
    "autoconsumo", "plc", "desalinizacion", "desaladora", "ciclo del agua",
    "telecontrol", "digitalizacion industrial", "gemelo digital", "auditoria energetica",
    "PERTE",
]

CERTIFICACIONES_CATALOGO = [
    "ISO 9001 (Calidad)",
    "ISO 14001 (Medio Ambiente)",
    "ISO 45001 (Seguridad y Salud)",
    "ISO 50001 (Gestión Energética)",
    "ISO 27001 (Seguridad de la Información)",
    "ENS (Esquema Nacional de Seguridad)",
    "EMAS",
    "Habilitación Instalador BT / AT",
    "Habilitación Equipos a Presión (EIP-2 / ERP-2)",
    "RITE / Instalaciones Térmicas",
]

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    "Accept-Language": "es-ES,es;q=0.9",
}

HTTP_HEADERS_DOCS = {
    "User-Agent": HTTP_HEADERS["User-Agent"],
    "Accept": "application/pdf, application/zip, application/octet-stream, text/html;q=0.8, */*;q=0.5",
    "Accept-Language": "es-ES,es;q=0.9",
}

HTTP_HEADERS_HTML = {
    "User-Agent": HTTP_HEADERS["User-Agent"],
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-ES,es;q=0.9",
}

MAX_MB_POR_ARCHIVO = 25
MAX_MB_TOTAL = 45


# ==============================================================================
# --- 3. CSS CORPORATIVO DINÁMICO (MARCA BLANCA MULTI-EMPRESA) ---
# ==============================================================================
def inyectar_css(color_primario="#002C5F"):
    """Inyecta el CSS corporativo adaptando la paleta al color de la empresa activa."""
    color_seguro = color_primario if re.match(r"^#[0-9A-Fa-f]{6}$", str(color_primario or "")) else "#002C5F"
    st.markdown(
        f"""
        <style>
            :root {{
                --coral-red: #FF4B4B;
                --brand-primary: {color_seguro};
                --anerpro-blue: {color_seguro};
                --soft-bg: #F4F7FA;
            }}

            /* Ocultar navegación y cabecera nativa de Streamlit */
            [data-testid="stSidebarNav"] {{ display: none !important; }}
            [data-testid="stSidebarHeader"] {{ display: none !important; }}

            .block-container {{
                padding-top: 2.8rem !important;
            }}

            /* Cabecera corporativa */
            .radar-header {{
                display: flex;
                align-items: center;
                gap: 15px;
                margin-bottom: 20px;
                border-bottom: 1px solid #e6e9ef;
                padding-bottom: 14px;
            }}
            .radar-title {{
                font-size: 2.25rem;
                font-weight: 700;
                color: #1F242D;
                margin: 0;
                line-height: 1.1;
            }}

            /* Insignia de empresa en sidebar */
            .tenant-pill {{
                background: #F4F7FA;
                border: 1px solid #E2E8F0;
                border-left: 4px solid var(--brand-primary);
                border-radius: 10px;
                padding: 9px 11px;
                margin: 8px 0 14px 0;
            }}
            .tenant-pill-name {{
                font-weight: 700;
                font-size: 0.95rem;
                color: var(--brand-primary);
                margin-bottom: 2px;
            }}
            .tenant-pill-sub {{
                font-size: 0.78rem;
                color: #64748B;
            }}

            /* Métricas */
            [data-testid="stMetric"] {{
                background-color: var(--soft-bg);
                border: 1px solid #e6ecf5;
                border-radius: 10px;
                padding: 12px 16px;
            }}
            [data-testid="stMetricValue"] {{
                color: var(--brand-primary);
                font-weight: 700;
            }}

            /* Botones primarios */
            .stButton button[kind="primary"], [data-testid="stFormSubmitButton"] button {{
                background-color: var(--coral-red) !important;
                color: white !important;
                border: none !important;
                padding: 0.45rem 1rem !important;
                font-weight: 600 !important;
                border-radius: 8px !important;
                transition: opacity 0.2s ease;
            }}
            .stButton button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] button:hover {{
                opacity: 0.92;
            }}

            /* Botón secundario en sidebar */
            [data-testid="stSidebar"] button[kind="secondary"] {{
                border: 1px solid #ddd !important;
                color: #666 !important;
                background-color: transparent !important;
                border-radius: 8px !important;
                font-weight: 500 !important;
                transition: all 0.25s ease;
            }}
            [data-testid="stSidebar"] button[kind="secondary"]:hover {{
                border-color: var(--coral-red) !important;
                color: var(--coral-red) !important;
            }}

            /* Sidebar y menú */
            [data-testid="stSidebar"] {{ background-color: #fcfcfc; }}
            [data-testid="stSidebarContent"] {{ padding-top: 1.4rem !important; }}
            .st-expander {{ margin-top: 0px !important; }}
            .st-expanderContent {{ padding: 0px 5px !important; }}
            div[data-testid="stRadio"] > div {{ gap: 0px !important; }}
            [data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label {{
                overflow: visible !important;
                padding: 5px 0px !important;
                display: flex !important;
                align-items: center !important;
                width: 100% !important;
            }}
            [data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label p {{
                font-size: 0.95rem !important;
                white-space: nowrap !important;
                margin-left: 6px !important;
                margin-bottom: 0px !important;
            }}
            .st-expanderHeader {{
                font-weight: bold !important;
                color: #31333F !important;
                border: 1px solid #f0f2f6 !important;
                border-radius: 8px !important;
                background-color: white !important;
            }}

            /* Alertas de líneas rojas */
            .dealbreaker-box {{
                border-radius: 10px;
                padding: 10px 14px;
                margin-bottom: 8px;
                border-left: 4px solid #CBD5E1;
                background-color: #F8FAFC;
                font-size: 0.93rem;
            }}
            .dealbreaker-alarma {{
                border-left-color: #DC2626;
                background-color: #FEF2F2;
            }}
            .dealbreaker-ok {{
                border-left-color: #16A34A;
                background-color: #F0FDF4;
            }}

            /* Biblioteca estilo NotebookLM */
            div[data-testid="stVerticalBlockBorderWrapper"] {{
                background-color: #F6F7F9 !important;
                border: 1px solid #E7EBF0 !important;
                border-radius: 18px !important;
                padding: 14px 16px 12px 16px !important;
                transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease !important;
                margin-bottom: 10px !important;
            }}
            div[data-testid="stVerticalBlockBorderWrapper"]:hover {{
                transform: translateY(-2px);
                box-shadow: 0 8px 20px rgba(0, 44, 95, 0.08) !important;
                border-color: #CFD8E6 !important;
                background-color: #F2F5F9 !important;
            }}
            div[data-testid="stVerticalBlockBorderWrapper"] button[kind="secondary"] {{
                background-color: rgba(255, 255, 255, 0.92) !important;
                border: 1px solid #DFE5EE !important;
                color: #2B3340 !important;
                border-radius: 10px !important;
                font-size: 0.85rem !important;
                font-weight: 600 !important;
                padding: 0.3rem 0.65rem !important;
                min-height: 34px !important;
            }}
            div[data-testid="stVerticalBlockBorderWrapper"] button[kind="secondary"]:hover {{
                border-color: var(--brand-primary) !important;
                color: var(--brand-primary) !important;
                background-color: #FFFFFF !important;
            }}
            .nlm-card-head {{
                display: flex;
                align-items: center;
                gap: 10px;
                min-height: 40px;
            }}
            .nlm-icon {{ font-size: 1.95rem; line-height: 1; }}
            .nlm-score-badge {{
                font-size: 0.76rem;
                font-weight: 700;
                padding: 3px 9px;
                border-radius: 999px;
                letter-spacing: 0.01em;
                white-space: nowrap;
            }}
            .nlm-card-body {{
                min-height: 82px;
                display: flex;
                flex-direction: column;
                justify-content: flex-end;
                margin: 8px 0 12px 0;
            }}
            .nlm-card-title {{
                font-size: 1.02rem;
                font-weight: 650;
                color: #1F242D;
                line-height: 1.32;
                margin-bottom: 6px;
                display: -webkit-box;
                -webkit-line-clamp: 2;
                -webkit-box-orient: vertical;
                overflow: hidden;
                text-overflow: ellipsis;
                min-height: 2.64em;
            }}
            .nlm-card-meta {{
                font-size: 0.81rem;
                color: #6B7280;
                white-space: nowrap;
                overflow: hidden;
                text-overflow: ellipsis;
            }}
            .nlm-section-label {{
                font-size: 1.25rem;
                font-weight: 600;
                color: #1F242D;
                margin: 8px 0 14px 0;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# ==============================================================================
# --- 4. UTILIDADES GENERALES Y SEGURIDAD MULTI-TENANT ---
# ==============================================================================
def obtener_secreto(clave):
    """Lee un secreto de Streamlit de forma segura sin romper la app si falta secrets.toml."""
    try:
        return st.secrets[clave]
    except Exception:
        return None


def normalizar(texto):
    """Convierte a minúsculas y elimina tildes/diacríticos para búsqueda consistente."""
    if not texto:
        return ""
    return "".join(
        c for c in unicodedata.normalize("NFD", str(texto).lower())
        if unicodedata.category(c) != "Mn"
    )


def sanitizar_nombre_archivo(texto, max_len=45):
    """Convierte un título en un identificador o nombre de archivo seguro."""
    base = normalizar(texto or "Licitacion")
    base = re.sub(r"[^a-z0-9]+", "_", base).strip("_")
    return (base[:max_len] or "Licitacion").strip("_")


def hashear_password(password, salt_hex=None):
    """Genera un hash seguro PBKDF2-HMAC-SHA256 con salt aleatorio (librería estándar)."""
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", str(password).encode("utf-8"), salt, 120_000)
    return f"{salt.hex()}${dk.hex()}"


def verificar_password(password, hash_almacenado):
    """Verifica una contraseña frente al hash almacenado de forma resistente a ataques de tiempo."""
    try:
        salt_hex, expected_hex = str(hash_almacenado).split("$", 1)
        calculado = hashear_password(password, salt_hex=salt_hex).split("$", 1)[1]
        return hmac.compare_digest(calculado, expected_hex)
    except Exception:
        return False


def ruta_tenant(tenant_id, *subrutas):
    """Construye una ruta estrictamente aislada dentro del directorio de la empresa activa."""
    tid_seguro = re.sub(r"[^a-z0-9_-]", "", str(tenant_id).lower()) or "default"
    base = os.path.join(CARPETA_SAAS, tid_seguro)
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, *subrutas) if subrutas else base


def perfil_default_anerpro():
    """Perfil estratégico preconfigurado de ANERPRO (cuenta fundadora por defecto)."""
    return {
        "nombre_empresa": "ANERPRO",
        "color_primario": "#002C5F",
        "descripcion": (
            "Empresa EPCista, instaladora y de Servicios que trabaja en la industria y el sector terciario. "
            "Suministramos y montamos equipos a presión, instalaciones térmicas, ciclo del agua, MT/BT, "
            "y contamos con un equipo propio de automatización (Industria 4.0)."
        ),
        "ambito_geografico": "España (nacional, con foco especial en industria y ciclo del agua)",
        "objetivos_estrategicos": [
            "Tratamiento de Aguas (Control y Automatización)",
            "Centrales Hidráulicas",
            "Biogás / Biometano",
            "Hidrógeno",
            "Energía Nuclear",
            "Eficiencia Energética (CAE)",
            "Sector Naval",
            "Operación y Mantenimiento Industrial",
        ],
        "rolece": [
            "I-5-2", "I-6-3", "I-8-1", "I-9-3",
            "J-2-3", "J-3-2", "J-4-3", "J-5-4",
            "K-9-1",
            "O-1-1", "O-4-1",
            "P-1-4", "P-2-5", "P-3-4", "P-5-1",
            "Q-1-4",
        ],
        "facturacion_media_anual": 0,
        "certificaciones": [
            "ISO 9001 (Calidad)",
            "ISO 14001 (Medio Ambiente)",
            "ISO 45001 (Seguridad y Salud)",
        ],
        "experiencia_referencia": (
            "Proyectos llave en mano (EPC), montaje mecánico y eléctrico MT/BT, "
            "equipos a presión, plantas de biogás/tratamiento de aguas y sistemas SCADA/PLC."
        ),
        "lineas_rojas": [
            "Subrogación obligatoria de personal en gran volumen o sin detalle salarial claro",
            "Obra civil superior al 40% del presupuesto base de licitación",
            "Penalizaciones contractuales abusivas o responsabilidad ilimitada",
            "Visita obligatoria a obra con fecha límite inminente o vencida",
        ],
        "pesos_scoring": {
            "encaje_tecnico": 40,
            "solvencia_rolece": 25,
            "volumen_economico": 20,
            "riesgo_contractual": 15,
        },
        "incluir_desglose_presupuesto": True,
        "incluir_garantias_subcontratacion": False,
        "notas_adicionales": "",
        "version": 1,
    }


def perfil_default_nueva_empresa(nombre_empresa, sector=""):
    """Plantilla inicial limpia para cualquier nueva empresa que se dé de alta en el SaaS."""
    desc = (
        f"{nombre_empresa} es una empresa especializada en {sector}."
        if sector.strip()
        else f"{nombre_empresa} es una empresa licitadora en contratación pública en España."
    )
    return {
        "nombre_empresa": nombre_empresa.strip(),
        "color_primario": "#002C5F",
        "descripcion": desc,
        "ambito_geografico": "España",
        "objetivos_estrategicos": [sector.strip()] if sector.strip() else ["Servicios y proyectos llave en mano"],
        "rolece": [],
        "facturacion_media_anual": 0,
        "certificaciones": ["ISO 9001 (Calidad)"],
        "experiencia_referencia": "",
        "lineas_rojas": [
            "Subrogación obligatoria de personal no detallada",
            "Penalizaciones contractuales desproporcionadas",
            "Visita obligatoria a instalaciones con fecha inminente",
        ],
        "pesos_scoring": {
            "encaje_tecnico": 40,
            "solvencia_rolece": 25,
            "volumen_economico": 20,
            "riesgo_contractual": 15,
        },
        "incluir_desglose_presupuesto": True,
        "incluir_garantias_subcontratacion": True,
        "notas_adicionales": "",
        "version": 1,
    }


def cargar_registro_organizaciones():
    """Lee el índice maestro de organizaciones y usuarios del SaaS."""
    os.makedirs(CARPETA_SAAS, exist_ok=True)
    if os.path.exists(ARCHIVO_ORGANIZACIONES):
        try:
            with open(ARCHIVO_ORGANIZACIONES, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and "organizaciones" in data:
                    return data
        except Exception:
            pass
    return {"organizaciones": {}}


def guardar_registro_organizaciones(data):
    """Persiste el índice maestro de organizaciones en disco."""
    os.makedirs(CARPETA_SAAS, exist_ok=True)
    with open(ARCHIVO_ORGANIZACIONES, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def cargar_perfil_empresa(tenant_id):
    """Carga el perfil corporativo y parámetros de análisis IA de la empresa activa."""
    ruta = ruta_tenant(tenant_id, "perfil_empresa.json")
    base = perfil_default_anerpro() if tenant_id == "anerpro" else perfil_default_nueva_empresa(tenant_id.upper())
    if os.path.exists(ruta):
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                cargado = json.load(f)
                if isinstance(cargado, dict):
                    base.update(cargado)
        except Exception:
            pass
    # Asegurar integridad del diccionario de pesos
    pesos_def = {"encaje_tecnico": 40, "solvencia_rolece": 25, "volumen_economico": 20, "riesgo_contractual": 15}
    pesos_act = base.get("pesos_scoring") or {}
    for k, v in pesos_def.items():
        if k not in pesos_act:
            pesos_act[k] = v
    base["pesos_scoring"] = pesos_act
    return base


def guardar_perfil_empresa(tenant_id, perfil):
    """Guarda el perfil de la empresa incrementando su versión y sincronizando el nombre."""
    perfil["version"] = int(perfil.get("version", 0)) + 1
    perfil["actualizado_en"] = datetime.now().isoformat(timespec="seconds")
    ruta = ruta_tenant(tenant_id, "perfil_empresa.json")
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(perfil, f, indent=4, ensure_ascii=False)

    # Sincronizar nombre visible en el índice de organizaciones
    reg = cargar_registro_organizaciones()
    if tenant_id in reg["organizaciones"]:
        reg["organizaciones"][tenant_id]["nombre"] = perfil.get("nombre_empresa", tenant_id)
        guardar_registro_organizaciones(reg)
    return True


def obtener_ruta_logo_tenant(tenant_id):
    """Devuelve la ruta al logotipo propio del tenant (con respaldo para ANERPRO si existe logo.png)."""
    for nombre in ("logo.png", "logo.jpg", "logo.jpeg"):
        candidato = ruta_tenant(tenant_id, nombre)
        if os.path.exists(candidato):
            return candidato
    if tenant_id == "anerpro":
        for legado in ("logo.png", "logo2.png", "logo2.jpg"):
            if os.path.exists(legado):
                return legado
    return None


def guardar_logo_tenant(tenant_id, archivo_subido):
    """Guarda el logotipo de marca blanca del tenant eliminando versiones previas."""
    ext = os.path.splitext(archivo_subido.name)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg"):
        ext = ".png"
    for viejo in ("logo.png", "logo.jpg", "logo.jpeg"):
        ruta_v = ruta_tenant(tenant_id, viejo)
        if os.path.exists(ruta_v):
            try:
                os.remove(ruta_v)
            except Exception:
                pass
    ruta_dest = ruta_tenant(tenant_id, f"logo{ext}")
    with open(ruta_dest, "wb") as f:
        f.write(archivo_subido.getvalue())
    return ruta_dest


def inicializar_almacenamiento_saas():
    """
    Inicializa el entorno SaaS multi-empresa.
    Crea la organización inicial ANERPRO y migra automáticamente los datos previos
    si existían en la raíz del proyecto, preservando el historial y biblioteca actuales.
    """
    reg = cargar_registro_organizaciones()
    if "anerpro" not in reg["organizaciones"]:
        pwd_inicial = obtener_secreto("PASSWORD_WEB") or "anerpro2026"
        reg["organizaciones"]["anerpro"] = {
            "id": "anerpro",
            "nombre": "ANERPRO",
            "plan": "Enterprise (Fundador)",
            "creada_en": datetime.now().isoformat(timespec="seconds"),
            "usuarios": [
                {
                    "email": "admin@anerpro.com",
                    "nombre": "Dirección ANERPRO",
                    "rol": "admin",
                    "password_hash": hashear_password(pwd_inicial),
                }
            ],
        }
        guardar_registro_organizaciones(reg)

        # Guardar perfil inicial de ANERPRO
        ruta_perfil = ruta_tenant("anerpro", "perfil_empresa.json")
        if not os.path.exists(ruta_perfil):
            with open(ruta_perfil, "w", encoding="utf-8") as f:
                json.dump(perfil_default_anerpro(), f, indent=4, ensure_ascii=False)

        # Migrar archivos legados de ANERPRO sin borrar los originales por seguridad
        migraciones = [
            (LEGADO_CONFIG, ruta_tenant("anerpro", "config_busqueda.json")),
            (LEGADO_HISTORIAL, ruta_tenant("anerpro", "historial_licitaciones.json")),
            (LEGADO_INFORMES, ruta_tenant("anerpro", "historial_informes.json")),
        ]
        for origen, destino in migraciones:
            if os.path.exists(origen) and not os.path.exists(destino):
                try:
                    shutil.copy2(origen, destino)
                except Exception:
                    pass

        if os.path.exists(LEGADO_CARPETA_PDF):
            dest_pdf_dir = ruta_tenant("anerpro", "informes_pdf")
            os.makedirs(dest_pdf_dir, exist_ok=True)
            for fname in os.listdir(LEGADO_CARPETA_PDF):
                src = os.path.join(LEGADO_CARPETA_PDF, fname)
                dst = os.path.join(dest_pdf_dir, fname)
                if os.path.isfile(src) and not os.path.exists(dst):
                    try:
                        shutil.copy2(src, dst)
                    except Exception:
                        pass

        if os.path.exists("logo.png") and not os.path.exists(ruta_tenant("anerpro", "logo.png")):
            try:
                shutil.copy2("logo.png", ruta_tenant("anerpro", "logo.png"))
            except Exception:
                pass


def autenticar_usuario(email_input, password_input):
    """
    Autentica por email + contraseña en cualquier empresa del SaaS.
    Compatibilidad extra: si el usuario deja el email como 'admin@anerpro.com' (o vacío)
    e introduce la clave `PASSWORD_WEB` de Streamlit Secrets, permite acceso directo a ANERPRO.
    """
    reg = cargar_registro_organizaciones()
    email_limpio = (email_input or "").strip().lower()
    pwd_limpia = str(password_input or "")

    for tid, org in reg["organizaciones"].items():
        for usr in org.get("usuarios", []):
            if usr.get("email", "").lower() == email_limpio:
                if verificar_password(pwd_limpia, usr.get("password_hash", "")):
                    return tid, org, usr

    # Respaldo compatible con PASSWORD_WEB de Streamlit Secrets para la cuenta ANERPRO
    secret_pwd = obtener_secreto("PASSWORD_WEB")
    if (
        secret_pwd
        and email_limpio in ("", "admin@anerpro.com", "anerpro")
        and hmac.compare_digest(pwd_limpia, str(secret_pwd))
        and "anerpro" in reg["organizaciones"]
    ):
        org = reg["organizaciones"]["anerpro"]
        usr = org["usuarios"][0]
        return "anerpro", org, usr

    return None, None, None


def registrar_nueva_empresa(nombre_empresa, sector, email_admin, nombre_admin, password):
    """Da de alta una nueva organización cliente con espacio aislado en el SaaS."""
    nombre_limpio = (nombre_empresa or "").strip()
    email_limpio = (email_admin or "").strip().lower()
    if len(nombre_limpio) < 2:
        return False, "Introduce un nombre de empresa válido (mínimo 2 caracteres).", None
    if "@" not in email_limpio or "." not in email_limpio.split("@")[-1]:
        return False, "Introduce un correo electrónico corporativo válido.", None
    if len(str(password or "")) < 6:
        return False, "La contraseña debe tener al menos 6 caracteres.", None

    reg = cargar_registro_organizaciones()
    for org in reg["organizaciones"].values():
        for usr in org.get("usuarios", []):
            if usr.get("email", "").lower() == email_limpio:
                return False, "Ese correo electrónico ya está registrado en el sistema.", None

    slug_base = sanitizar_nombre_archivo(nombre_limpio, max_len=24) or "empresa"
    tenant_id = slug_base
    if tenant_id in reg["organizaciones"]:
        tenant_id = f"{slug_base}_{uuid.uuid4().hex[:4]}"

    nuevo_usuario = {
        "email": email_limpio,
        "nombre": (nombre_admin or "Administrador").strip(),
        "rol": "admin",
        "password_hash": hashear_password(password),
    }
    nueva_org = {
        "id": tenant_id,
        "nombre": nombre_limpio,
        "plan": "Pro SaaS (Trial)",
        "creada_en": datetime.now().isoformat(timespec="seconds"),
        "usuarios": [nuevo_usuario],
    }
    reg["organizaciones"][tenant_id] = nueva_org
    guardar_registro_organizaciones(reg)

    # Crear perfil y configuración de búsqueda iniciales aislados
    perfil_ini = perfil_default_nueva_empresa(nombre_limpio, sector=sector)
    guardar_perfil_empresa(tenant_id, perfil_ini)

    kw_iniciales = [k.strip() for k in re.split(r"[,;/]+", sector or "") if len(k.strip()) >= 3]
    guardar_configuracion(
        tenant_id,
        kw_iniciales or ["ingenieria", "mantenimiento", "instalaciones", "servicios"],
        100000,
        datetime.now().date(),
        15,
        FUENTES_DEFAULT,
    )
    return True, f"Empresa '{nombre_limpio}' registrada correctamente.", (tenant_id, nueva_org, nuevo_usuario)


def limpiar_estado_sesion_tenant():
    """Limpia los datos en memoria de la sesión al cambiar de empresa o cerrar sesión."""
    claves_borrar = [
        "auth_tenant_id",
        "auth_user",
        "ultima_busqueda",
        "ultimo_informe",
        "ultimo_informe_busq",
        "ultimo_informe_arch",
        "informe_abierto_id",
        "confirmar_borrar_informe",
        "confirmar_reset_historial",
        "mostrar_creador_manual",
        "docs_descubiertos_cache",
        "kws_sugeridas_ia",
    ]
    for k in claves_borrar:
        st.session_state.pop(k, None)
    for k in list(st.session_state.keys()):
        if k.startswith(("kw_input_", "kw_pending_")):
            st.session_state.pop(k, None)


def mostrar_cabecera(titulo, tipo_icono="radar"):
    """Muestra la cabecera corporativa de cada sección con su icono SVG personalizado."""
    if tipo_icono == "lupa":
        svg_code = """<svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#31333F" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="11" cy="11" r="8"></circle>
            <line x1="21" y1="21" x2="16.65" y2="16.65" stroke="#FF4B4B" stroke-width="3"></line>
        </svg>"""
    elif tipo_icono == "carpeta":
        svg_code = """<svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#31333F" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path>
            <line x1="12" y1="11" x2="12" y2="17" stroke="#FF4B4B" stroke-width="2.5"></line>
            <line x1="9" y1="14" x2="15" y2="14" stroke="#FF4B4B" stroke-width="2.5"></line>
        </svg>"""
    elif tipo_icono == "biblioteca":
        svg_code = """<svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#31333F" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="3" width="7" height="7" rx="1.8"></rect>
            <rect x="14" y="3" width="7" height="7" rx="1.8" stroke="#FF4B4B"></rect>
            <rect x="3" y="14" width="7" height="7" rx="1.8" stroke="#FF4B4B"></rect>
            <rect x="14" y="14" width="7" height="7" rx="1.8"></rect>
        </svg>"""
    elif tipo_icono == "ajustes":
        svg_code = """<svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#31333F" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="3" stroke="#FF4B4B" stroke-width="2.5"></circle>
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"></path>
        </svg>"""
    else:
        svg_code = """<svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#31333F" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="10" stroke-width="1" opacity="0.2"></circle>
            <line x1="12" y1="12" x2="19" y2="5" stroke="#FF4B4B" stroke-width="2.5"></line>
            <circle cx="12" cy="12" r="2.5" fill="#FF4B4B" stroke="#FF4B4B"></circle>
            <path d="M12 2a10 10 0 0 1 10 10" opacity="0.4" stroke="#FF4B4B"></path>
        </svg>"""

    st.markdown(
        f"""
        <div class="radar-header">
            {svg_code}
            <div class="radar-title">{html.escape(titulo)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def pantalla_acceso_saas():
    """Pantalla de acceso Multi-Empresa: Iniciar Sesión o Registrar Nueva Empresa."""
    inicializar_almacenamiento_saas()
    if st.session_state.get("auth_tenant_id"):
        return True

    st.write("")
    _, col_centro, _ = st.columns([1.2, 1.4, 1.2])
    with col_centro:
        for logo_candidato in ("logo2.png", "logo2.jpg", "logo.png"):
            if os.path.exists(logo_candidato):
                _, mid_logo, _ = st.columns([1, 1.2, 1])
                with mid_logo:
                    st.image(logo_candidato, width="stretch")
                break

        st.markdown(
            "<h2 style='text-align: center; color: #002C5F; margin-bottom: 2px;'>Radar Pro SaaS</h2>"
            "<p style='text-align: center; color: #64748B; margin-top: 0; font-size: 0.95rem;'>"
            "Plataforma Multi-Empresa de Licitaciones e Informes de Viabilidad con IA</p>",
            unsafe_allow_html=True,
        )

        tab_login, tab_registro = st.tabs(["🔐 Iniciar Sesión", "🏢 Registrar Nueva Empresa"])

        with tab_login:
            with st.form("login_saas_form"):
                email_in = st.text_input(
                    "Correo corporativo:",
                    value="admin@anerpro.com",
                    placeholder="usuario@tuempresa.com",
                )
                pwd_in = st.text_input("Contraseña:", type="password")
                if st.form_submit_button("Entrar al panel", width="stretch"):
                    tid, org, usr = autenticar_usuario(email_in, pwd_in)
                    if tid:
                        st.session_state["auth_tenant_id"] = tid
                        st.session_state["auth_user"] = {
                            "email": usr.get("email", ""),
                            "nombre": usr.get("nombre", ""),
                            "rol": usr.get("rol", "admin"),
                            "org_nombre": org.get("nombre", tid),
                            "plan": org.get("plan", "Pro SaaS"),
                        }
                        st.rerun()
                    else:
                        st.error("❌ Correo o contraseña incorrectos.")

            st.caption(
                "💡 Cuenta inicial ANERPRO: `admin@anerpro.com` con tu contraseña corporativa "
                "(`PASSWORD_WEB`). También puedes crear otra empresa en la pestaña contigua."
            )

        with tab_registro:
            with st.form("registro_saas_form"):
                reg_empresa = st.text_input(
                    "Nombre de la empresa *",
                    placeholder="Ej: Ingeniería Solar Ibérica S.L.",
                )
                reg_sector = st.text_input(
                    "Sector principal / especialidades",
                    placeholder="Ej: Fotovoltaica, climatización, mantenimiento industrial",
                )
                reg_nombre = st.text_input("Tu nombre y apellidos", placeholder="Ej: Laura Martínez")
                reg_email = st.text_input("Correo corporativo *", placeholder="laura@empresa.com")
                reg_pwd = st.text_input("Contraseña (mín. 6 caracteres) *", type="password")
                reg_pwd2 = st.text_input("Repetir contraseña *", type="password")

                if st.form_submit_button("🚀 Crear cuenta de empresa", width="stretch"):
                    if reg_pwd != reg_pwd2:
                        st.error("❌ Las contraseñas no coinciden.")
                    else:
                        ok, msg, datos_auth = registrar_nueva_empresa(
                            reg_empresa, reg_sector, reg_email, reg_nombre, reg_pwd
                        )
                        if ok and datos_auth:
                            tid, org, usr = datos_auth
                            st.session_state["auth_tenant_id"] = tid
                            st.session_state["auth_user"] = {
                                "email": usr["email"],
                                "nombre": usr["nombre"],
                                "rol": usr["rol"],
                                "org_nombre": org["nombre"],
                                "plan": org["plan"],
                            }
                            st.session_state["menu_destino_inicial"] = "⚙️ Perfil de Empresa"
                            st.success(f"✅ {msg} Redirigiendo a tu Perfil de Empresa...")
                            st.rerun()
                        else:
                            st.error(f"❌ {msg}")
    return False


# ==============================================================================
# --- 5. PERSISTENCIA AISLADA POR TENANT ---
# ==============================================================================
def cargar_configuracion(tenant_id):
    """Carga los filtros de búsqueda propios de la empresa activa."""
    defaults = {
        "keywords": KEYWORDS_ANERPRO if tenant_id == "anerpro" else ["ingenieria", "mantenimiento", "instalaciones"],
        "limite": 200000 if tenant_id == "anerpro" else 100000,
        "fecha_minima": datetime.now().strftime("%Y-%m-%d"),
        "paginas": 15,
        "fuentes": FUENTES_DEFAULT,
    }
    ruta = ruta_tenant(tenant_id, "config_busqueda.json")
    if os.path.exists(ruta):
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                defaults.update(json.load(f))
        except Exception:
            pass

    fuentes_raw = defaults.get("fuentes", FUENTES_DEFAULT)
    fuentes_expandidas = []
    for f_opt in fuentes_raw:
        if f_opt == "🗺️ Resto de CC.AA. Agregadas":
            fuentes_expandidas.extend([opt for opt in MAPA_ORIGEN_AGREGADAS if opt != FUENTE_ANDALUCIA])
        elif f_opt in FUENTES_OPCIONES:
            fuentes_expandidas.append(f_opt)
    defaults["fuentes"] = list(dict.fromkeys(fuentes_expandidas)) or FUENTES_DEFAULT
    return defaults


def guardar_configuracion(tenant_id, keywords, limite, fecha_min, paginas, fuentes):
    """Guarda los filtros de búsqueda propios de la empresa activa."""
    try:
        ruta = ruta_tenant(tenant_id, "config_busqueda.json")
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "keywords": keywords,
                    "limite": int(limite),
                    "fecha_minima": fecha_min.strftime("%Y-%m-%d"),
                    "paginas": int(paginas),
                    "fuentes": list(fuentes),
                },
                f,
                indent=4,
                ensure_ascii=False,
            )
        return True
    except Exception:
        return False


def cargar_historial(tenant_id):
    """Carga el historial de licitaciones aislado de la empresa activa."""
    ruta = ruta_tenant(tenant_id, "historial_licitaciones.json")
    if os.path.exists(ruta):
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []
    return []


def guardar_historial(tenant_id, lista_ofertas):
    """Persiste el historial de licitaciones de la empresa activa."""
    ruta = ruta_tenant(tenant_id, "historial_licitaciones.json")
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(lista_ofertas, f, indent=4, ensure_ascii=False)


def cargar_biblioteca_informes(tenant_id):
    """Carga el índice de informes de viabilidad propios de la empresa activa."""
    ruta = ruta_tenant(tenant_id, "historial_informes.json")
    if os.path.exists(ruta):
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []
    return []


def guardar_biblioteca_informes(tenant_id, lista_informes):
    """Persiste el índice JSON de informes de la empresa activa."""
    ruta = ruta_tenant(tenant_id, "historial_informes.json")
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(lista_informes, f, indent=4, ensure_ascii=False)


def guardar_informe_en_biblioteca(tenant_id, perfil, resultado, metadata=None):
    """Guarda automáticamente el informe JSON y su PDF en el espacio aislado del tenant."""
    meta = metadata or {}
    datos = resultado.get("datos") or {}
    docs_usados = resultado.get("documentos_usados") or []
    informe_id = f"inf_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"

    carpeta_pdf = ruta_tenant(tenant_id, "informes_pdf")
    os.makedirs(carpeta_pdf, exist_ok=True)
    ruta_pdf = os.path.join(carpeta_pdf, f"{informe_id}.pdf")
    try:
        with open(ruta_pdf, "wb") as f_pdf:
            f_pdf.write(resultado["pdf_bytes"])
    except Exception:
        ruta_pdf = ""

    registro = {
        "id": informe_id,
        "fecha_iso": datetime.now().isoformat(timespec="seconds"),
        "titulo": datos.get("titulo_oferta") or meta.get("titulo") or "Informe de Viabilidad",
        "organismo": meta.get("organismo") or "",
        "origen": meta.get("origen") or "Carga manual",
        "importe": meta.get("importe") or "",
        "enlace_oficial": meta.get("enlace_oficial") or "",
        "puntuacion": datos.get("valoracion_puntuacion") or "",
        "perfil_version": perfil.get("version", 1),
        "empresa_nombre": perfil.get("nombre_empresa", tenant_id),
        "documentos_usados": docs_usados,
        "num_fuentes": len(docs_usados),
        "nombre_pdf": resultado.get("nombre_pdf") or f"{informe_id}.pdf",
        "ruta_pdf": ruta_pdf,
        "datos": datos,
    }

    biblioteca = cargar_biblioteca_informes(tenant_id)
    biblioteca.insert(0, registro)
    guardar_biblioteca_informes(tenant_id, biblioteca)
    return registro


def eliminar_informe_de_biblioteca(tenant_id, informe_id):
    """Elimina un informe y su PDF del espacio del tenant."""
    biblioteca = cargar_biblioteca_informes(tenant_id)
    nueva_lista = []
    for item in biblioteca:
        if item.get("id") == informe_id:
            ruta = item.get("ruta_pdf")
            if ruta and os.path.exists(ruta):
                try:
                    os.remove(ruta)
                except Exception:
                    pass
        else:
            nueva_lista.append(item)
    guardar_biblioteca_informes(tenant_id, nueva_lista)


def obtener_pdf_informe(tenant_id, perfil, registro):
    """Devuelve los bytes del PDF guardado o lo recompila en marca blanca si no está en disco."""
    ruta = registro.get("ruta_pdf") or ""
    if ruta and os.path.exists(ruta):
        try:
            with open(ruta, "rb") as f:
                return f.read()
        except Exception:
            pass

    # Comprobar si existe en la ruta migrada dentro del tenant
    carpeta_pdf = ruta_tenant(tenant_id, "informes_pdf")
    candidato = os.path.join(carpeta_pdf, f"{registro.get('id', 'informe')}.pdf")
    if os.path.exists(candidato):
        try:
            with open(candidato, "rb") as f:
                return f.read()
        except Exception:
            pass

    datos = registro.get("datos") or {}
    pdf_bytes = construir_pdf_informe(datos, perfil, tenant_id)
    try:
        os.makedirs(carpeta_pdf, exist_ok=True)
        with open(candidato, "wb") as f:
            f.write(pdf_bytes)
    except Exception:
        pass
    return pdf_bytes


# ==============================================================================
# --- 6. MOTOR DE EXTRACCIÓN XML PLACE / CC.AA. Y FILTROS ---
# ==============================================================================
def compilar_patrones_keywords(keywords):
    """Compila regex precisas (evita falsos positivos en siglas cortas como 'cae' o 'plc')."""
    patrones = []
    vistas = set()
    for kw in keywords:
        kw_limpia = kw.strip()
        kw_norm = normalizar(kw_limpia)
        if not kw_norm or kw_norm in vistas:
            continue
        vistas.add(kw_norm)
        if len(kw_norm) <= 3:
            regex = re.compile(rf"\b{re.escape(kw_norm)}s?\b")
        else:
            regex = re.compile(rf"\b{re.escape(kw_norm)}")
        patrones.append((kw_limpia.upper(), regex))
    return patrones


def parsear_numero_espanol(cadena):
    """Convierte importes en formato español o internacional a float de forma precisa."""
    if cadena is None:
        return None
    limpia = "".join(c for c in str(cadena) if c.isdigit() or c in ".,")
    if not limpia:
        return None
    try:
        if "." in limpia and "," in limpia:
            if limpia.rfind(",") > limpia.rfind("."):
                limpia = limpia.replace(".", "").replace(",", ".")
            else:
                limpia = limpia.replace(",", "")
        elif "," in limpia:
            partes = limpia.split(",")
            if len(partes) == 2 and len(partes[1]) in (1, 2):
                limpia = limpia.replace(",", ".")
            else:
                limpia = limpia.replace(",", "")
        elif "." in limpia:
            partes = limpia.split(".")
            if len(partes) > 2 or (len(partes) == 2 and len(partes[1]) == 3):
                limpia = limpia.replace(".", "")
        return float(limpia)
    except ValueError:
        return None


def formatear_moneda(valor):
    """Formatea un importe al estándar español (ej. 250.000,00 €)."""
    if valor is None:
        return "Ver en PDF"
    if isinstance(valor, (int, float)):
        num = float(valor)
    else:
        if "PDF" in str(valor):
            return str(valor)
        num = parsear_numero_espanol(valor)
        if num is None:
            return str(valor)
    return f"{num:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " €"


def _tag_local(elemento):
    """Devuelve el nombre local de una etiqueta XML sin su prefijo de namespace."""
    tag = getattr(elemento, "tag", "")
    return tag.split("}", 1)[-1] if "}" in tag else tag


def clasificar_tipo_documento(tag_name, nombre=""):
    """Clasifica un documento adjunto en PCAP, PPT, Anexo o Documento."""
    t = (tag_name or "").lower()
    n = normalizar(nombre or "")
    if "legaldocument" in t or any(k in n for k in ("pcap", "clausulas administrativas", "administrativ", "cuadro de caracteristicas")):
        return "PCAP"
    if "technicaldocument" in t or any(k in n for k in ("ppt", "prescripciones tecnicas", "pliego tecnico", "memoria tecnica")):
        return "PPT"
    if "additionaldocument" in t or any(k in n for k in ("anexo", "presupuesto", "mediciones", "planos", "memoria")):
        return "Anexo / Adicional"
    return "Documento"


def extraer_metadatos_xml_feed(xml_bytes):
    """
    Analiza el XML Atom/CODICE devuelto por PLACE (sindicacion_643 y sindicacion_1044)
    y extrae por cada licitación:
      - Estado oficial (ContractFolderStatusCode: PUB, ADJ, RES, EV, ANUL, PRE).
      - Fecha exacta límite de presentación de ofertas (TenderSubmissionDeadlinePeriod/EndDate).
      - Presupuesto base sin IVA o valor estimado.
      - Órgano de contratación, entidad padre, URI del perfil y código NUTS territorial.
      - Lista de documentos oficiales (PCAP, PPT, Anexos) con sus enlaces de descarga.
    """
    meta_por_clave = {}
    if not xml_bytes:
        return meta_por_clave

    try:
        root = ET.fromstring(xml_bytes)
    except Exception:
        return meta_por_clave

    for elem in root:
        if _tag_local(elem) != "entry":
            continue

        entry_id = ""
        link_alt = ""
        for hijo in elem:
            t_loc = _tag_local(hijo)
            if t_loc == "id" and hijo.text:
                entry_id = hijo.text.strip()
            elif t_loc == "link":
                href = (hijo.attrib.get("href") or "").strip()
                rel = (hijo.attrib.get("rel") or "").strip().lower()
                if href and (rel == "alternate" or not link_alt):
                    link_alt = href

        meta = {
            "estado_codigo": "",
            "fecha_plazo": "",
            "importe_xml": None,
            "organismo_xml": "",
            "entidad_padre_xml": "",
            "perfil_uri": "",
            "subentidad_codigo": "",
            "subentidad_nombre": "",
            "documentos": [],
        }

        urls_docs_vistas = set()

        for nodo in elem.iter():
            t = _tag_local(nodo)
            txt = (nodo.text or "").strip()

            if t == "ContractFolderStatusCode" and txt and not meta["estado_codigo"]:
                meta["estado_codigo"] = txt.upper()

            elif t == "TenderSubmissionDeadlinePeriod" and not meta["fecha_plazo"]:
                for sub in nodo.iter():
                    if _tag_local(sub) == "EndDate" and (sub.text or "").strip():
                        meta["fecha_plazo"] = sub.text.strip()
                        break

            elif t in ("BudgetAmount", "ProcurementProject") and meta["importe_xml"] is None:
                for sub in nodo.iter():
                    st_name = _tag_local(sub)
                    if st_name in ("TaxExclusiveAmount", "EstimatedOverallContractAmount", "TotalAmount") and (sub.text or "").strip():
                        val = parsear_numero_espanol(sub.text.strip())
                        if val is not None and val > 0:
                            meta["importe_xml"] = val
                            break

            elif t == "ContractingParty" and not meta["organismo_xml"]:
                for sub in nodo.iter():
                    st_name = _tag_local(sub)
                    st_txt = (sub.text or "").strip()
                    if st_name == "BuyerProfileURIID" and st_txt and not meta["perfil_uri"]:
                        meta["perfil_uri"] = st_txt
                    elif st_name == "Party" and not meta["organismo_xml"]:
                        for psub in sub.iter():
                            if _tag_local(psub) == "Name" and (psub.text or "").strip():
                                meta["organismo_xml"] = psub.text.strip()
                                break
                    elif st_name == "ParentLocatedParty" and not meta["entidad_padre_xml"]:
                        for psub in sub.iter():
                            if _tag_local(psub) == "Name" and (psub.text or "").strip():
                                meta["entidad_padre_xml"] = psub.text.strip()
                                break

            elif t == "CountrySubentityCode" and txt and not meta["subentidad_codigo"]:
                meta["subentidad_codigo"] = txt.upper()

            elif t == "CountrySubentity" and txt and not meta["subentidad_nombre"]:
                meta["subentidad_nombre"] = txt

            elif t in ("LegalDocumentReference", "TechnicalDocumentReference", "AdditionalDocumentReference"):
                doc_uri = ""
                doc_name = ""
                doc_mime = ""
                for sub in nodo.iter():
                    st_name = _tag_local(sub)
                    st_txt = (sub.text or "").strip()
                    if st_name == "URI" and st_txt and not doc_uri:
                        doc_uri = st_txt
                    elif st_name == "FileName" and st_txt and not doc_name:
                        doc_name = st_txt
                    elif st_name == "ID" and st_txt and not doc_name:
                        doc_name = st_txt
                    elif st_name == "MimeCode" and st_txt and not doc_mime:
                        doc_mime = st_txt

                if doc_uri and doc_uri.startswith(("http://", "https://")) and doc_uri not in urls_docs_vistas:
                    urls_docs_vistas.add(doc_uri)
                    nombre_limpio = doc_name or unquote(doc_uri.split("/")[-1].split("?")[0] or t)
                    meta["documentos"].append(
                        {
                            "tipo": clasificar_tipo_documento(t, nombre_limpio),
                            "nombre": nombre_limpio[:130],
                            "url": doc_uri,
                            "mime": doc_mime,
                        }
                    )

        orden_tipos = {"PCAP": 0, "PPT": 1, "Anexo / Adicional": 2, "Documento": 3}
        meta["documentos"].sort(key=lambda x: orden_tipos.get(x["tipo"], 9))

        if link_alt:
            meta_por_clave[link_alt] = meta
        if entry_id:
            meta_por_clave[entry_id] = meta

    return meta_por_clave


def extraer_organismo(entry, resumen, meta_xml=None):
    """Extrae el órgano de contratación desde XML CODICE, resumen o metadatos Atom."""
    meta = meta_xml or {}
    if meta.get("organismo_xml"):
        return meta["organismo_xml"]
    try:
        m = re.search(
            r"(?:Órgano de Contratación|Organo de Contratacion)\s*:\s*(.*?)(?:;|\n|\||<|$)",
            resumen or "",
            re.I | re.S,
        )
        if m:
            limpio = re.sub(r"<[^>]*>", "", m.group(1)).strip()
            if limpio:
                return limpio
        if entry.get("author"):
            return entry.author.strip()
    except Exception:
        pass
    return "No detectado"


def extraer_valor_numerico(resumen, meta_xml=None):
    """Extrae el importe numérico en euros desde XML CODICE o resumen."""
    meta = meta_xml or {}
    if meta.get("importe_xml") is not None:
        return meta["importe_xml"]
    if not resumen:
        return None
    try:
        texto = re.sub(r"<[^>]*>", " ", resumen)
        patrones = [
            r"(?:Importe|Valor estimado|Presupuesto(?:\s+base)?(?:\s+de\s+licitaci.n)?)\s*[\w\s\(\)]*:\s*([\d\.\s]+(?:,\d{1,2})?)",
            r"([\d\.]+(?:,\d{1,2})?)\s*(?:EUR|€)",
        ]
        for patron in patrones:
            m = re.search(patron, texto, re.I)
            if m:
                valor = parsear_numero_espanol(m.group(1).strip())
                if valor is not None and valor > 0:
                    return valor
    except Exception:
        pass
    return None


def extraer_estado_licitacion(entry, resumen, meta_xml=None):
    """Determina el código oficial de estado del expediente ('PUB' = abierta en plazo)."""
    meta = meta_xml or {}
    codigo_xml = (meta.get("estado_codigo") or "").strip().upper()
    if codigo_xml:
        return codigo_xml

    if resumen:
        m = re.search(r"Estado\s*:\s*([^;<\n|]+)", resumen, re.I)
        if m:
            est_norm = normalizar(re.sub(r"<[^>]*>", "", m.group(1)).strip())
            if est_norm in ("pub", "publicada", "en plazo") or "publicada" in est_norm:
                return "PUB"
            if "adj" in est_norm:
                return "ADJ"
            if "res" in est_norm or "formaliz" in est_norm:
                return "RES"
            if est_norm == "ev" or "evaluac" in est_norm or "pendiente" in est_norm:
                return "EV"
            if any(p in est_norm for p in ("anul", "desiert", "desist", "renunc")):
                return "ANUL"
            if est_norm == "pre" or "previo" in est_norm:
                return "PRE"

    try:
        m_raw = re.search(
            r"contractfolderstatuscode['\"]?\s*:\s*['\"]([a-zA-Z_]+)['\"]",
            str(entry),
            re.I,
        )
        if m_raw:
            return m_raw.group(1).strip().upper()
    except Exception:
        pass
    return "DESCONOCIDO"


def extraer_fecha_cierre(entry, texto, meta_xml=None):
    """Extrae la fecha límite de presentación de ofertas en formato DD/MM/AAAA."""
    meta = meta_xml or {}
    fecha_xml = meta.get("fecha_plazo")
    if fecha_xml:
        try:
            return datetime.strptime(fecha_xml[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
        except Exception:
            pass

    try:
        raw = str(entry).lower()
        m1 = re.search(r"['\"]?(?:cbc_)?enddate['\"]?\s*:\s*['\"](\d{4}-\d{2}-\d{2})", raw)
        if m1:
            return datetime.strptime(m1.group(1), "%Y-%m-%d").strftime("%d/%m/%Y")
    except Exception:
        pass

    if texto:
        try:
            m_html = re.search(
                r"(?:plazo|presentaci.n|l.mite|hasta).*?(?:>|:|\s)(?:&nbsp;|\s)*(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})",
                texto,
                re.IGNORECASE | re.DOTALL,
            )
            if m_html:
                f = m_html.group(1)
                return datetime.strptime(f, "%Y-%m-%d").strftime("%d/%m/%Y") if "-" in f else f

            t_limpio = re.sub(r"<[^>]*>", " ", texto).lower()
            m_txt = re.search(
                r"(?:plazo|presentaci.n|l.mite|hasta).{0,60}?(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})",
                t_limpio,
            )
            if m_txt:
                f = m_txt.group(1)
                return datetime.strptime(f, "%Y-%m-%d").strftime("%d/%m/%Y") if "-" in f else f
        except Exception:
            pass

    return "No indicada"


def fecha_esta_vigente(fecha_str, fecha_referencia=None):
    """Comprueba si una fecha DD/MM/AAAA es igual o posterior a la fecha de referencia."""
    if not fecha_str or fecha_str == "No indicada":
        return True
    ref = fecha_referencia or datetime.now().date()
    try:
        return datetime.strptime(fecha_str, "%d/%m/%Y").date() >= ref
    except Exception:
        return True


def detectar_origen_agregada(link_oficial, meta_xml, organismo="", resumen=""):
    """Identifica la comunidad autónoma de origen en el canal agregado sindicacion_1044."""
    meta = meta_xml or {}
    uris = f"{link_oficial or ''} {meta.get('perfil_uri') or ''}".lower()
    nuts = (meta.get("subentidad_codigo") or "").upper()
    texto_entidad = normalizar(
        f"{meta.get('entidad_padre_xml') or ''} {meta.get('organismo_xml') or ''} "
        f"{organismo or ''} {meta.get('subentidad_nombre') or ''}"
    )
    res_norm = normalizar(resumen or "")

    if (
        "juntadeandalucia.es" in uris
        or nuts.startswith("ES61")
        or any(k in texto_entidad for k in ("junta de andalucia", "andalucia", "andaluza", "andaluz"))
        or "junta de andalucia" in res_norm
    ):
        return "Junta de Andalucía"
    if (
        "contractaciopublica" in uris
        or "gencat.cat" in uris
        or nuts.startswith("ES51")
        or any(k in texto_entidad for k in ("catalunya", "cataluna", "generalitat"))
    ):
        return "Cataluña"
    if (
        "comunidad.madrid" in uris
        or "madrid.org" in uris
        or nuts.startswith("ES30")
        or "comunidad de madrid" in texto_entidad
    ):
        return "Comunidad de Madrid"
    if (
        "euskadi.eus" in uris
        or "euskadi.net" in uris
        or nuts.startswith("ES21")
        or any(k in texto_entidad for k in ("euskadi", "pais vasco", "eusko jaurlaritza"))
    ):
        return "País Vasco"
    if (
        "contratosdegalicia" in uris
        or "xunta.gal" in uris
        or "xunta.es" in uris
        or nuts.startswith("ES11")
        or any(k in texto_entidad for k in ("xunta de galicia", "galicia"))
    ):
        return "Galicia"
    if "navarra.es" in uris or nuts.startswith("ES22") or "navarra" in texto_entidad:
        return "Navarra"
    if "larioja.org" in uris or nuts.startswith("ES23") or "la rioja" in texto_entidad:
        return "La Rioja"
    return "CC.AA. Agregada"


def descargar_pagina_feed(session, url, timeout=20):
    """Descarga una página Atom y devuelve (feed_parseado, metadatos_xml)."""
    try:
        respuesta = session.get(url, headers=HTTP_HEADERS, timeout=timeout)
        respuesta.raise_for_status()
    except Exception:
        if "contrataciondelestado.es" in url:
            url_alt = url.replace("contrataciondelestado.es", "contrataciondelsectorpublico.gob.es")
            respuesta = session.get(url_alt, headers=HTTP_HEADERS, timeout=timeout)
            respuesta.raise_for_status()
        else:
            raise
    return feedparser.parse(respuesta.content), extraer_metadatos_xml_feed(respuesta.content)


# ==============================================================================
# --- 7. DESCUBRIMIENTO Y DESCARGA AUTOMÁTICA DE PLIEGOS ---
# ==============================================================================
def _extraer_contexto_enlace(html_txt, pos_inicio):
    """Recupera el nombre del documento situado justo antes de un botón genérico 'Descargar'."""
    ventana = html_txt[max(0, pos_inicio - 700) : pos_inicio]
    cortes = [
        m.start()
        for m in re.finditer(
            r"<(?:li|tr|article|section|h[1-6]|dt|dd)\b|</(?:li|tr|ul|ol|table|h[1-6])>",
            ventana,
            re.IGNORECASE,
        )
    ]
    if cortes:
        ventana = ventana[cortes[-1] :]

    texto = re.sub(r"<script\b[^>]*>.*?</script>", " ", ventana, flags=re.IGNORECASE | re.DOTALL)
    texto = re.sub(r"<style\b[^>]*>.*?</style>", " ", texto, flags=re.IGNORECASE | re.DOTALL)
    texto = re.sub(r"<[^>]+>", " ", texto)
    texto = re.sub(r"\s+", " ", html.unescape(texto)).strip(" ·-•|:")
    texto = re.sub(r"\b\d+(?:[.,]\d+)?\s*(?:KB|MB|GB|B)\b", "", texto, flags=re.IGNORECASE).strip(" ·-•|:")
    return texto[-140:].strip() if texto else ""


def descubrir_documentos_desde_enlace(url_licitacion, timeout=18):
    """Inspecciona la ficha web oficial (PLACE, Comunidad de Madrid y portales autonómicos)."""
    if not url_licitacion:
        return [], "La licitación no dispone de enlace oficial."

    encontrados = []
    respaldo_zip = []
    vistos = set()

    try:
        resp = requests.get(
            url_licitacion,
            headers=HTTP_HEADERS_HTML,
            timeout=timeout,
            allow_redirects=True,
        )
        if resp.status_code >= 400:
            return [], f"El portal devolvió HTTP {resp.status_code} al abrir la ficha."
        html_txt = resp.text or ""
        url_base = resp.url or url_licitacion
    except Exception as ex:
        return [], f"No se pudo conectar con la ficha oficial ({ex})."

    patron_links = re.compile(
        r'<a\b([^>]*)href=["\']([^"\']+)["\']([^>]*)>(.*?)</a>',
        re.IGNORECASE | re.DOTALL,
    )

    for match in patron_links.finditer(html_txt):
        attrs = f"{match.group(1) or ''} {match.group(3) or ''}"
        href_limpio = html.unescape((match.group(2) or "").strip())
        texto_inner = match.group(4) or ""

        if not href_limpio or href_limpio.startswith(("javascript:", "#", "mailto:", "tel:")):
            continue
        url_abs = urljoin(url_base, href_limpio)
        if url_abs in vistos:
            continue

        url_low = url_abs.lower()
        if url_low.endswith((".xml", ".xsd", ".xsl", ".css", ".js", ".png", ".jpg", ".jpeg", ".svg", ".ico")):
            continue
        if "/print/pdf/node/" in url_low:
            continue

        etiqueta = re.sub(r"<[^>]+>", " ", texto_inner)
        etiqueta = re.sub(r"\s+", " ", html.unescape(etiqueta)).strip()
        etiq_sin_peso = re.sub(r"\b\d+(?:[.,]\d+)?\s*(?:KB|MB|GB|B)\b", "", etiqueta, flags=re.IGNORECASE).strip()

        m_title = re.search(r'(?:title|aria-label)=["\']([^"\']+)["\']', attrs, re.IGNORECASE)
        attr_title = html.unescape(m_title.group(1).strip()) if m_title else ""
        tiene_attr_download = bool(re.search(r"\bdownload\b", attrs, re.IGNORECASE))

        etiq_norm = normalizar(etiq_sin_peso)
        es_boton_generico = (
            not etiq_norm
            or etiq_norm in ("descargar", "descarga", "ver", "abrir", "pdf", "documento", "archivo", "fichero")
            or etiq_norm.startswith("descargar ")
        )

        contexto = _extraer_contexto_enlace(html_txt, match.start()) if es_boton_generico else ""
        texto_combinado = normalizar(f"{etiq_sin_peso} {attr_title} {contexto}")

        es_madrid_media = bool(re.search(r"/media/\d+/download(?:\b|/|\?)", url_low))
        es_madrid_zip = "/generate-zip/" in url_low
        es_place_doc = ("getdocumentbyidservlet" in url_low) or ("docacccmpnt" in url_low)
        es_archivo_directo = bool(re.search(r"\.(?:pdf|zip)(?:\?|$)", url_low)) or (
            "/sites/default/files/" in url_low and not url_low.endswith((".html", ".htm"))
        )
        es_url_descarga_generica = any(
            k in url_low
            for k in (
                "/download", "descarga", "descargardocumento", "verdocumento",
                "obtenerdocumento", "documento", "fichero", "archivo", "adjunto",
            )
        )
        tiene_pista_pliego = any(
            k in texto_combinado
            for k in (
                "pcap", "ppt", "pliego", "anexo", "cuadro de caracteristicas",
                "memoria", "presupuesto", "modelo", "proposicion", "rectificado",
                "condiciones", "resolucion", "anuncio",
            )
        )

        if es_madrid_zip:
            vistos.add(url_abs)
            nombre_zip = contexto or etiq_sin_peso or "Todos los archivos (ZIP)"
            respaldo_zip.append(
                {
                    "tipo": "Anexo / Adicional",
                    "nombre": f"{nombre_zip[:100]} (ZIP)",
                    "url": url_abs,
                    "mime": "application/zip",
                }
            )
            continue

        es_doc_directo = (
            es_place_doc
            or es_madrid_media
            or es_archivo_directo
            or (tiene_attr_download and (tiene_pista_pliego or es_url_descarga_generica))
            or (es_url_descarga_generica and (tiene_pista_pliego or "descargar" in etiq_norm))
        )
        if not es_doc_directo:
            continue

        if any(
            ruido in texto_combinado
            for ruido in ("accesibilidad", "aviso legal", "politica de privacidad", "cookies", "manual de usuario")
        ):
            continue

        vistos.add(url_abs)
        if not es_boton_generico and len(etiq_sin_peso) > 2:
            nombre = etiq_sin_peso
        elif contexto and len(contexto) > 2:
            nombre = contexto
        elif attr_title and normalizar(attr_title) not in ("descargar", "descarga", "abrir en nueva ventana"):
            nombre = attr_title
        else:
            nombre = unquote(url_abs.split("/")[-1].split("?")[0] or "Pliego")

        encontrados.append(
            {
                "tipo": clasificar_tipo_documento("", f"{nombre} {url_abs}"),
                "nombre": nombre[:130],
                "url": url_abs,
                "mime": "",
            }
        )

    if not encontrados and respaldo_zip:
        encontrados = respaldo_zip

    orden_tipos = {"PCAP": 0, "PPT": 1, "Anexo / Adicional": 2, "Documento": 3}
    encontrados.sort(key=lambda x: orden_tipos.get(x["tipo"], 9))
    return encontrados, None


def _extraer_nombre_cabecera(response, fallback):
    """Obtiene el nombre real del fichero desde Content-Disposition si el servidor lo envía."""
    cd = response.headers.get("Content-Disposition", "")
    m = re.search(r'filename\*?=(?:UTF-8\'\')?"?([^";\r\n]+)"?', cd, re.IGNORECASE)
    if m:
        nombre = unquote(m.group(1).strip().strip('"').strip("'"))
        if nombre:
            return os.path.basename(nombre)
    return fallback


def descargar_documentos_licitacion(docs_seleccionados, referer_url=None):
    """Descarga PDFs directos o extrae PDFs de archivos ZIP respetando límites seguros de tamaño."""
    pdfs_descargados = []
    avisos = []
    bytes_acumulados = 0
    max_por_archivo = MAX_MB_POR_ARCHIVO * 1024 * 1024
    max_total = MAX_MB_TOTAL * 1024 * 1024

    headers_req = dict(HTTP_HEADERS_DOCS)
    if referer_url:
        headers_req["Referer"] = referer_url

    with requests.Session() as session:
        for idx, doc in enumerate(docs_seleccionados, start=1):
            url = doc.get("url", "")
            tipo = doc.get("tipo", "Documento")
            nombre_base = doc.get("nombre") or f"{tipo}_{idx}"
            if not url:
                continue

            if bytes_acumulados >= max_total:
                avisos.append(
                    f"Se omitió '{nombre_base}' al alcanzarse el límite de {MAX_MB_TOTAL} MB por análisis."
                )
                continue

            try:
                resp = session.get(
                    url,
                    headers=headers_req,
                    timeout=25,
                    allow_redirects=True,
                    stream=True,
                )
                resp.raise_for_status()

                buf = io.BytesIO()
                excedido = False
                for chunk in resp.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    buf.write(chunk)
                    if buf.tell() > max_por_archivo:
                        excedido = True
                        break

                if excedido:
                    avisos.append(
                        f"'{nombre_base}' supera los {MAX_MB_POR_ARCHIVO} MB (posibles planos) y se omitió."
                    )
                    continue

                contenido = buf.getvalue()
                if not contenido:
                    avisos.append(f"'{nombre_base}' devolvió un archivo vacío.")
                    continue

                nombre_real = _extraer_nombre_cabecera(resp, nombre_base)
                prefijo_tipo = sanitizar_nombre_archivo(tipo, max_len=15).upper()

                if contenido[:8].lstrip().startswith(b"%PDF"):
                    if bytes_acumulados + len(contenido) > max_total:
                        avisos.append(f"'{nombre_real}' excede el límite conjunto de {MAX_MB_TOTAL} MB.")
                        continue
                    slug_doc = sanitizar_nombre_archivo(re.sub(r"\.pdf$", "", nombre_real, flags=re.I), max_len=55)
                    pdfs_descargados.append((f"{prefijo_tipo}_{slug_doc}.pdf", contenido))
                    bytes_acumulados += len(contenido)

                elif contenido[:4] == b"PK\x03\x04":
                    extraidos_zip = 0
                    try:
                        with zipfile.ZipFile(io.BytesIO(contenido)) as zf:
                            for info_zip in zf.infolist():
                                if info_zip.is_dir():
                                    continue
                                zname = info_zip.filename
                                if "__MACOSX" in zname or not zname.lower().endswith(".pdf"):
                                    continue
                                if info_zip.file_size > max_por_archivo:
                                    avisos.append(
                                        f"Dentro del ZIP '{nombre_real}', '{os.path.basename(zname)}' supera {MAX_MB_POR_ARCHIVO} MB."
                                    )
                                    continue
                                data_interna = zf.read(info_zip)
                                if not data_interna[:8].lstrip().startswith(b"%PDF"):
                                    continue
                                if bytes_acumulados + len(data_interna) > max_total:
                                    avisos.append(f"Límite de {MAX_MB_TOTAL} MB alcanzado dentro del ZIP.")
                                    break
                                base_int = sanitizar_nombre_archivo(
                                    re.sub(r"\.pdf$", "", os.path.basename(zname), flags=re.I),
                                    max_len=55,
                                )
                                pdfs_descargados.append((f"{prefijo_tipo}_{base_int}.pdf", data_interna))
                                bytes_acumulados += len(data_interna)
                                extraidos_zip += 1
                    except zipfile.BadZipFile:
                        avisos.append(f"'{nombre_real}' parecía un ZIP pero no pudo abrirse.")
                        continue

                    if extraidos_zip == 0:
                        avisos.append(f"El ZIP '{nombre_real}' no contenía pliegos PDF utilizables.")
                else:
                    ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip()
                    avisos.append(
                        f"'{nombre_base}' devolvió formato '{ctype or 'desconocido'}' en lugar de PDF."
                    )
            except Exception as ex:
                avisos.append(f"No se pudo descargar '{nombre_base}': {ex}")

    return pdfs_descargados, avisos


# ==============================================================================
# --- 8. CONSTRUCTOR DINÁMICO DE PROMPTS (MULTI-EMPRESA) + MOTOR IA ---
# ==============================================================================
def construir_prompt_dinamico(perfil):
    """
    Ensambla el prompt en 3 capas seguras:
      1. Capa de Sistema (inmutable): rol jurídico-técnico y reglas de cita/JSON.
      2. Capa de Perfil de Empresa (dinámica): identidad, ROLECE, facturación, ISOs, líneas rojas.
      3. Capa de Evaluación y Esquema: scoring ponderado y secciones activadas por el cliente.
    """
    nombre_emp = perfil.get("nombre_empresa", "La Empresa")
    descripcion = perfil.get("descripcion", "Empresa licitadora en contratación pública.")
    ambito = perfil.get("ambito_geografico", "España")
    objetivos = ", ".join(perfil.get("objetivos_estrategicos") or []) or "No especificados"
    rolece_lista = perfil.get("rolece") or []
    rolece_txt = "; ".join(rolece_lista) if rolece_lista else "No cuenta con clasificaciones ROLECE cargadas."
    facturacion = float(perfil.get("facturacion_media_anual") or 0)
    facturacion_txt = formatear_moneda(facturacion) if facturacion > 0 else "No especificada"
    certs_txt = ", ".join(perfil.get("certificaciones") or []) or "No especificadas"
    exp_txt = perfil.get("experiencia_referencia") or "No detallada"
    lineas_rojas = [lr.strip() for lr in (perfil.get("lineas_rojas") or []) if lr.strip()]
    lineas_rojas_txt = "\n".join(f"  - {lr}" for lr in lineas_rojas) if lineas_rojas else "  - Ninguna definida"
    notas_extra = (perfil.get("notas_adicionales") or "").strip()

    # Normalizar pesos de scoring a 100%
    pesos_raw = perfil.get("pesos_scoring") or {}
    p_tec = int(pesos_raw.get("encaje_tecnico", 40))
    p_sol = int(pesos_raw.get("solvencia_rolece", 25))
    p_eco = int(pesos_raw.get("volumen_economico", 20))
    p_rie = int(pesos_raw.get("riesgo_contractual", 15))
    suma_pesos = p_tec + p_sol + p_eco + p_rie
    if suma_pesos <= 0:
        p_tec, p_sol, p_eco, p_rie = 40, 25, 20, 15
    elif suma_pesos != 100:
        p_tec = round(p_tec * 100 / suma_pesos)
        p_sol = round(p_sol * 100 / suma_pesos)
        p_eco = round(p_eco * 100 / suma_pesos)
        p_rie = max(0, 100 - (p_tec + p_sol + p_eco))

    fila_extra_garantias = ""
    if perfil.get("incluir_garantias_subcontratacion", False):
        fila_extra_garantias = (
            '    {"concepto": "1.9 Garantías y Subcontratación", '
            '"detalle": "Garantía provisional/definitiva, plazo de garantía y límites de subcontratación (Documento - Pág X)"},\n'
        )

    instruccion_desglose = (
        "Incluye el desglose del presupuesto estimado en Instalaciones, Obra Civil y Servicios/Mantenimiento "
        "(si no consta en los pliegos, indícalo expresamente)."
        if perfil.get("incluir_desglose_presupuesto", True)
        else "Si los pliegos contienen un desglose económico relevante, resúmelo; si no, deja la lista vacía []."
    )

    return f"""
Actúa como un Analista Experto en Contratación Pública en España.
Tu misión es leer con extrema atención los pliegos adjuntos (PCAP, PPT, Cuadro de Características, Anexos) y generar el contenido del "INFORME DE VIABILIDAD" dirigido a la Dirección de la empresa cliente definida en el bloque <perfil_empresa>.

<perfil_empresa>
- Empresa: {nombre_emp}
- Descripción corporativa: {descripcion}
- Ámbito geográfico: {ambito}
- Objetivos estratégicos de negocio: {objetivos}
- Clasificaciones ROLECE vigentes: {rolece_txt}
- Cifra de negocio / Facturación anual media (últimos 3 años): {facturacion_txt}
- Certificaciones y habilitaciones vigentes: {certs_txt}
- Experiencia acreditable de referencia: {exp_txt}
- Líneas rojas (Deal-Breakers que DEBES verificar explícitamente en los pliegos):
{lineas_rojas_txt}
{f'- Instrucciones particulares de la empresa: {notas_extra}' if notas_extra else ''}
</perfil_empresa>

REGLAS ESTRICTAS DE ANÁLISIS Y SEGURIDAD:
1. Tono estrictamente corporativo, técnico y profesional. Sin saludos, introducciones ni despedidas.
2. En el apartado 1 (DATOS INICIALES), añade obligatoriamente entre paréntesis el documento y la página exacta de extracción (Ej: PCAP - Pág 14). Si un dato no figura en los pliegos, indícalo expresamente sin inventar.
3. En el apartado 1.6 (Clasificación o Solvencia), cruza exactamente las clasificaciones exigidas con el listado ROLECE de <perfil_empresa> indicando claramente "¿Cumplimos?: SÍ" o "¿Cumplimos?: NO". Si se indica facturación media anual, cruza también la solvencia económica. Si no cumplimos o no exigen clasificación, detalla los requisitos exactos de Solvencia Económica y Técnica alternativos.
4. En el apartado 2 (RESUMEN TÉCNICO EJECUTIVO), redacta en párrafos claros, directos y técnicos (máximo equivalente a 1 página) los aspectos y alcances físicos/tecnológicos más relevantes.
5. Verifica CADA UNA de las "Líneas rojas" definidas en <perfil_empresa> y devuélvelas en `alertas_lineas_rojas` con estado exacto "ALARMA" (si el pliego activa ese riesgo), "OK" (si se confirma que no aplica o cumple) o "NO CONSTA", citando documento y página cuando proceda.
6. {instruccion_desglose}
7. Calcula la puntuación de viabilidad de forma transparente y matemática usando EXACTAMENTE estos pesos configurados por {nombre_emp}:
   - Encaje técnico y estratégico: {p_tec}%
   - Solvencia técnica, económica y ROLECE: {p_sol}%
   - Atractivo económico y criterios de adjudicación: {p_eco}%
   - Riesgo contractual, plazos y penalizaciones: {p_rie}%
   Puntúa cada criterio de 0 a 10 y calcula la nota ponderada final en `valoracion_puntuacion` con formato "X.X/10".

DEVUELVE ÚNICA Y EXCLUSIVAMENTE UN OBJETO JSON VÁLIDO con esta estructura exacta (sin bloques Markdown ni texto fuera del JSON):

{{
  "titulo_oferta": "Nombre exacto del expediente o proyecto",
  "datos_iniciales": [
    {{"concepto": "1.1 Ubicación", "detalle": "Localidad y provincia (Documento - Pág X)"}},
    {{"concepto": "1.2 Expediente", "detalle": "Entidad licitante y número de expediente (Documento - Pág X)"}},
    {{"concepto": "1.3 Visita", "detalle": "¿Se requiere visita obligatoria? Lugar y fecha límite si la hay (Documento - Pág X)"}},
    {{"concepto": "1.4 Plazos", "detalle": "Fecha y hora límite de entrega de la oferta. Plazo de ejecución (Documento - Pág X)"}},
    {{"concepto": "1.5 Presupuesto", "detalle": "Importe de licitación - Base Imponible sin IVA (Documento - Pág X)"}},
    {{"concepto": "1.6 Clasificación o Solvencia", "detalle": "Clasificaciones exigidas, cruce ROLECE (¿Cumplimos? SÍ/NO) y solvencia económica/técnica alternativa (Documento - Pág X)"}},
    {{"concepto": "1.7 Medios exigidos", "detalle": "Resumen de medios materiales y personales mínimos exigidos (Documento - Pág X)"}},
    {{"concepto": "1.8 Criterios de Adjudicación", "detalle": "Desglose en % o puntos: Fórmula económica, Memoria técnica, Mejoras, etc. (Documento - Pág X)"}},
{fila_extra_garantias}  ],
  "resumen_tecnico": [
    "Párrafo 1: objeto y alcance principal...",
    "Párrafo 2: requerimientos técnicos, equipos, sistemas o servicios clave...",
    "Párrafo 3: condicionantes relevantes de ejecución, normativa o mantenimiento..."
  ],
  "alertas_lineas_rojas": [
    {{"regla": "Nombre de la línea roja", "estado": "ALARMA | OK | NO CONSTA", "detalle": "Explicación concisa con referencia (Doc - Pág X)"}}
  ],
  "desglose_presupuesto": [
    {{"partida": "Instalaciones", "detalle": "Importe/% estimado (Doc - Pág X) o 'No desglosado en los pliegos'"}},
    {{"partida": "Obra Civil", "detalle": "Importe/% estimado (Doc - Pág X) o 'No desglosado en los pliegos'"}},
    {{"partida": "Servicios / Mantenimiento", "detalle": "Importe/% estimado (Doc - Pág X) o 'No desglosado en los pliegos'"}}
  ],
  "pros": ["Ventaja competitiva 1...", "Ventaja 2..."],
  "contras": ["Riesgo o penalización 1...", "Riesgo 2..."],
  "desglose_scoring": [
    {{"criterio": "Encaje técnico y estratégico", "peso": {p_tec}, "nota": 8.0, "justificacion": "Motivo breve"}},
    {{"criterio": "Solvencia y ROLECE", "peso": {p_sol}, "nota": 7.5, "justificacion": "Motivo breve"}},
    {{"criterio": "Atractivo económico y criterios", "peso": {p_eco}, "nota": 7.0, "justificacion": "Motivo breve"}},
    {{"criterio": "Riesgo contractual y plazos", "peso": {p_rie}, "nota": 6.5, "justificacion": "Motivo breve"}}
  ],
  "valoracion_puntuacion": "X.X/10",
  "valoracion_texto": "Conclusión ejecutiva de recomendación (Presentarse / Estudiar en detalle / Descartar) adaptada a {nombre_emp}."
}}
"""


def extraer_json_limpio(texto_respuesta):
    """Decodifica el JSON devuelto por la IA incluso si incluye texto residual o Markdown."""
    limpio = (texto_respuesta or "").strip()
    limpio = re.sub(r"^```(?:json)?\s*", "", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"\s*```$", "", limpio)
    # Limpiar posibles comas finales antes de ] o } que a veces aparecen en JSON generado
    limpio = re.sub(r",\s*([\]}])", r"\1", limpio)

    try:
        return json.loads(limpio)
    except json.JSONDecodeError:
        inicio = limpio.find("{")
        fin = limpio.rfind("}")
        if inicio != -1 and fin != -1 and fin > inicio:
            candidato = re.sub(r",\s*([\]}])", r"\1", limpio[inicio : fin + 1])
            return json.loads(candidato)
        raise ValueError("La IA no devolvió un JSON válido.")


def autocompletar_perfil_con_ia(archivos_pdf, perfil_actual):
    """
    Onboarding mágico con IA: lee el certificado ROLECE y/o dosier corporativo en PDF
    y extrae los campos estructurados del perfil de la empresa.
    """
    api_key = obtener_secreto("GEMINI_API_KEY")
    if not api_key or api_key == "TU_CLAVE_API_DE_GEMINI_AQUI":
        raise ValueError("Falta configurar `GEMINI_API_KEY` en `.streamlit/secrets.toml`.")

    prompt_onboarding = """
Analiza los documentos corporativos adjuntos (certificado ROLECE, dosier comercial, cuentas o certificaciones ISO) y extrae el perfil estructurado de la empresa para licitaciones públicas en España.
Devuelve ÚNICA Y EXCLUSIVAMENTE un JSON válido con esta estructura (deja vacío o [] lo que no aparezca en los documentos):

{
  "nombre_empresa": "Razón social o nombre comercial",
  "descripcion": "Descripción corporativa concisa (2-4 frases) de qué hace la empresa y sus capacidades técnicas.",
  "ambito_geografico": "Ámbito de actuación detectado (ej. España, Andalucía, Europa...)",
  "objetivos_estrategicos": ["Línea de negocio 1", "Línea de negocio 2"],
  "rolece": ["I-5-2", "P-1-4"],
  "facturacion_media_anual": 0,
  "certificaciones": ["ISO 9001 (Calidad)", "ISO 14001 (Medio Ambiente)"],
  "experiencia_referencia": "Resumen breve de tipos de proyectos ejecutados y sectores clave.",
  "keywords_sugeridas": ["palabra1", "palabra2", "palabra3"]
}
"""
    client = genai.Client(api_key=api_key)
    docs_ia = []
    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            for idx, (nombre_f, bytes_f) in enumerate(archivos_pdf, start=1):
                base = sanitizar_nombre_archivo(re.sub(r"\.pdf$", "", nombre_f, flags=re.I), max_len=50)
                ruta = os.path.join(tmp_dir, f"{idx:02d}_{base}.pdf")
                with open(ruta, "wb") as out:
                    out.write(bytes_f)
                docs_ia.append(client.files.upload(file=ruta))

            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[prompt_onboarding] + docs_ia,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )
            extraido = extraer_json_limpio(resp.text)
            actualizado = dict(perfil_actual)
            if extraido.get("nombre_empresa"):
                actualizado["nombre_empresa"] = str(extraido["nombre_empresa"]).strip()
            if extraido.get("descripcion"):
                actualizado["descripcion"] = str(extraido["descripcion"]).strip()
            if extraido.get("ambito_geografico"):
                actualizado["ambito_geografico"] = str(extraido["ambito_geografico"]).strip()
            if isinstance(extraido.get("objetivos_estrategicos"), list) and extraido["objetivos_estrategicos"]:
                actualizado["objetivos_estrategicos"] = [str(x).strip() for x in extraido["objetivos_estrategicos"] if str(x).strip()]
            if isinstance(extraido.get("rolece"), list) and extraido["rolece"]:
                actualizado["rolece"] = sorted({str(x).strip().upper() for x in extraido["rolece"] if str(x).strip()})
            if extraido.get("facturacion_media_anual"):
                try:
                    actualizado["facturacion_media_anual"] = float(extraido["facturacion_media_anual"])
                except Exception:
                    pass
            if isinstance(extraido.get("certificaciones"), list) and extraido["certificaciones"]:
                actualizado["certificaciones"] = list(dict.fromkeys([str(x).strip() for x in extraido["certificaciones"] if str(x).strip()]))
            if extraido.get("experiencia_referencia"):
                actualizado["experiencia_referencia"] = str(extraido["experiencia_referencia"]).strip()
            return actualizado, extraido.get("keywords_sugeridas") or []
    finally:
        for doc in docs_ia:
            try:
                client.files.delete(name=doc.name)
            except Exception:
                pass


def sugerir_keywords_con_ia(perfil):
    """
    Genera 20-25 términos de búsqueda optimizados para PLACE y portales autonómicos
    a partir de la descripción, objetivos estratégicos, ROLECE y experiencia de la empresa.
    """
    api_key = obtener_secreto("GEMINI_API_KEY")
    if not api_key or api_key == "TU_CLAVE_API_DE_GEMINI_AQUI":
        raise ValueError("Falta configurar una clave válida `GEMINI_API_KEY` en `.streamlit/secrets.toml`.")

    nombre_emp = perfil.get("nombre_empresa", "La Empresa")
    descripcion = perfil.get("descripcion", "")
    objetivos = ", ".join(perfil.get("objetivos_estrategicos") or []) or "No especificados"
    rolece = "; ".join(perfil.get("rolece") or []) or "No especificadas"
    certs = ", ".join(perfil.get("certificaciones") or []) or "No especificadas"
    experiencia = perfil.get("experiencia_referencia", "") or "No detallada"
    ambito = perfil.get("ambito_geografico", "España")

    prompt_kw = f"""
Actúa como un Especialista Senior en Licitaciones Públicas en España (Plataforma de Contratación del Sector Público - PLACE y portales autonómicos).

Analiza el siguiente perfil corporativo y genera entre 20 y 25 palabras clave o expresiones cortas (1 a 3 palabras máximo cada una) altamente efectivas para detectar licitaciones relevantes en títulos y resúmenes de expedientes públicos.

<perfil_empresa>
- Empresa: {nombre_emp}
- Descripción: {descripcion}
- Ámbito geográfico: {ambito}
- Objetivos estratégicos: {objetivos}
- Clasificaciones ROLECE: {rolece}
- Certificaciones: {certs}
- Experiencia acreditable: {experiencia}
</perfil_empresa>

REGLAS ESTRICTAS:
1. Devuelve entre 20 y 25 términos específicos y realistas tal como aparecen redactados en expedientes públicos españoles (incluye siglas técnicas habituales del sector cuando apliquen).
2. PROHIBIDO incluir términos demasiado genéricos que generen ruido masivo por sí solos (como "contrato", "obra", "obras", "servicio", "servicios", "suministro", "mantenimiento", "proyecto", "gestión", "España", "público", "licitacion").
3. Evita duplicados o variantes redundantes (no repitas el mismo término con y sin tilde).
4. Devuelve ÚNICA Y EXCLUSIVAMENTE un objeto JSON válido con esta estructura:
{{"keywords": ["termino 1", "termino 2", "..."]}}
"""

    client = genai.Client(api_key=api_key)
    max_reintentos = 4
    tiempo_espera = 2
    response = None

    for intento in range(max_reintentos):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[prompt_kw],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.3,
                ),
            )
            break
        except Exception as api_e:
            error_str = str(api_e)
            if any(c in error_str for c in ("503", "UNAVAILABLE", "429")) and intento < max_reintentos - 1:
                time.sleep(tiempo_espera)
                tiempo_espera *= 2
                continue
            raise api_e

    data = extraer_json_limpio(response.text)
    brutas = data.get("keywords") if isinstance(data, dict) else []
    limpias = []
    vistas = set()
    for item in brutas or []:
        t = str(item).strip().strip('"').strip("'")
        t_norm = normalizar(t)
        if len(t_norm) >= 2 and t_norm not in vistas:
            vistas.add(t_norm)
            limpias.append(t)
    return limpias[:25]


def ejecutar_analisis_ia(tenant_id, perfil, archivos_pdf, contexto_licitacion="", metadata_extra=None):
    """Sube los PDFs a Gemini 2.5 Flash usando el prompt dinámico de la empresa, compila el PDF y lo archiva."""
    api_key = obtener_secreto("GEMINI_API_KEY")
    if not api_key or api_key == "TU_CLAVE_API_DE_GEMINI_AQUI":
        raise ValueError("Falta configurar una clave válida `GEMINI_API_KEY` en `.streamlit/secrets.toml`.")

    client = genai.Client(api_key=api_key)
    docs_ia = []
    aviso_estado = st.empty()

    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            for idx, (nombre_archivo, contenido_bytes) in enumerate(archivos_pdf, start=1):
                base_limpia = sanitizar_nombre_archivo(
                    re.sub(r"\.pdf$", "", str(nombre_archivo or f"pliego_{idx}"), flags=re.I),
                    max_len=65,
                )
                ruta_pdf = os.path.join(tmp_dir, f"{idx:02d}_{base_limpia}.pdf")
                with open(ruta_pdf, "wb") as f_out:
                    f_out.write(contenido_bytes)
                docs_ia.append(client.files.upload(file=ruta_pdf))

            prompt_dinamico = construir_prompt_dinamico(perfil)
            if contexto_licitacion:
                prompt_dinamico = (
                    f"{prompt_dinamico}\n\n"
                    f"METADATOS DE REFERENCIA DEL EXPEDIENTE EN PLATAFORMA:\n{contexto_licitacion}\n"
                    f"DOCUMENTOS ADJUNTOS ENVIADOS: {', '.join(n for n, _ in archivos_pdf)}"
                )

            max_reintentos = 5
            response = None
            tiempo_espera = 2

            for intento in range(max_reintentos):
                try:
                    response = client.models.generate_content(
                        model="gemini-2.5-flash",
                        contents=[prompt_dinamico] + docs_ia,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            temperature=0.2,
                        ),
                    )
                    aviso_estado.empty()
                    break
                except Exception as api_e:
                    error_str = str(api_e)
                    if any(c in error_str for c in ("503", "UNAVAILABLE", "429")):
                        if intento < max_reintentos - 1:
                            aviso_estado.warning(
                                f"⏳ Servidores de Google saturados. "
                                f"Reintentando en {tiempo_espera}s... "
                                f"(Intento {intento + 1}/{max_reintentos})"
                            )
                            time.sleep(tiempo_espera)
                            tiempo_espera *= 2
                            continue
                    raise api_e

            datos = extraer_json_limpio(response.text)
            pdf_bytes = construir_pdf_informe(datos, perfil, tenant_id)
            slug = sanitizar_nombre_archivo(datos.get("titulo_oferta", ""))
            emp_slug = sanitizar_nombre_archivo(perfil.get("nombre_empresa", "Empresa"), max_len=18)
            nombre_pdf = f"Viabilidad_{emp_slug}_{datetime.now().strftime('%Y%m%d')}_{slug}.pdf"

            resultado = {
                "datos": datos,
                "pdf_bytes": pdf_bytes,
                "nombre_pdf": nombre_pdf,
                "documentos_usados": [n for n, _ in archivos_pdf],
            }
            registro_bib = guardar_informe_en_biblioteca(tenant_id, perfil, resultado, metadata=metadata_extra)
            resultado["informe_id"] = registro_bib["id"]
            return resultado
    finally:
        aviso_estado.empty()
        for doc in docs_ia:
            try:
                client.files.delete(name=doc.name)
            except Exception:
                pass


# ==============================================================================
# --- 9. GENERACIÓN DE PDF EN MARCA BLANCA Y RENDERIZADO EN PANTALLA ---
# ==============================================================================
def normalizar_parrafos_resumen(datos):
    """Devuelve el resumen técnico ejecutivo como lista limpia de párrafos."""
    raw = datos.get("resumen_tecnico")
    if isinstance(raw, list) and raw:
        return [str(p).strip() for p in raw if str(p).strip()]
    if isinstance(raw, str) and raw.strip():
        return [p.strip() for p in re.split(r"\n+", raw) if p.strip()]
    return [str(i).strip() for i in datos.get("alcance", []) if str(i).strip()]


def normalizar_desglose_presupuesto(datos):
    """Normaliza el desglose presupuestario a pares (partida, detalle)."""
    raw = datos.get("desglose_presupuesto", [])
    filas = []
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                filas.append((str(item.get("partida", "")), str(item.get("detalle", ""))))
            elif str(item).strip():
                filas.append(("Partida", str(item).strip()))
    elif isinstance(raw, dict):
        for k, v in raw.items():
            filas.append((str(k), str(v)))
    elif isinstance(raw, str) and raw.strip():
        filas.append(("Desglose", raw.strip()))
    return filas


def construir_pdf_informe(datos, perfil, tenant_id):
    """Compila el PDF corporativo en marca blanca usando el logo, nombre y color de la empresa."""
    esc = lambda s: html.escape(str(s or ""))
    color_marca = perfil.get("color_primario", "#002C5F")
    if not re.match(r"^#[0-9A-Fa-f]{6}$", str(color_marca or "")):
        color_marca = "#002C5F"
    nombre_emp = perfil.get("nombre_empresa", "Empresa")

    html_filas_tabla = "".join(
        f"<tr><td><strong>{esc(fila.get('concepto', ''))}</strong></td>"
        f"<td>{esc(fila.get('detalle', ''))}</td></tr>\n"
        for fila in datos.get("datos_iniciales", [])
    )
    html_resumen_tecnico = "".join(
        f'<p class="parrafo-tecnico">{esc(p)}</p>\n' for p in normalizar_parrafos_resumen(datos)
    )

    # Alertas de líneas rojas
    alertas_lr = datos.get("alertas_lineas_rojas") or []
    html_lineas_rojas = ""
    if alertas_lr:
        filas_lr = ""
        for al in alertas_lr:
            est = str(al.get("estado", "NO CONSTA")).upper()
            color_est = "#B91C1C" if "ALARMA" in est else ("#15803D" if est == "OK" else "#475569")
            filas_lr += (
                f"<tr><td><strong>{esc(al.get('regla', ''))}</strong></td>"
                f"<td style='color:{color_est}; font-weight:bold;'>{esc(est)}</td>"
                f"<td>{esc(al.get('detalle', ''))}</td></tr>\n"
            )
        html_lineas_rojas = f"""
        <div class="subseccion">Control de Líneas Rojas ({esc(nombre_emp)})</div>
        <table>
            <tr><th width="30%">REGLA / RIESGO</th><th width="14%">ESTADO</th><th>DETALLE</th></tr>
            {filas_lr}
        </table>
        """

    # Desglose presupuesto
    filas_desglose = normalizar_desglose_presupuesto(datos)
    if filas_desglose:
        html_filas_desglose = "".join(
            f"<tr><td><strong>{esc(partida)}</strong></td><td>{esc(detalle)}</td></tr>\n"
            for partida, detalle in filas_desglose
        )
        html_desglose = f"""
        <div class="subseccion">Desglose del Presupuesto Estimado</div>
        <table>
            <tr><th width="28%">PARTIDA</th><th>ESTIMACIÓN / DETALLE</th></tr>
            {html_filas_desglose}
        </table>
        """
    else:
        html_desglose = ""

    # Desglose de scoring ponderado
    scoring_items = datos.get("desglose_scoring") or []
    html_scoring = ""
    if scoring_items:
        filas_sc = ""
        for sc in scoring_items:
            filas_sc += (
                f"<tr><td><strong>{esc(sc.get('criterio', ''))}</strong></td>"
                f"<td>{esc(sc.get('peso', ''))}%</td>"
                f"<td><strong>{esc(sc.get('nota', ''))}/10</strong></td>"
                f"<td>{esc(sc.get('justificacion', ''))}</td></tr>\n"
            )
        html_scoring = f"""
        <table>
            <tr><th width="28%">CRITERIO</th><th width="10%">PESO</th><th width="12%">NOTA</th><th>JUSTIFICACIÓN</th></tr>
            {filas_sc}
        </table>
        """

    html_pros = "".join(f"<li>{esc(i)}</li>" for i in datos.get("pros", []))
    html_contras = "".join(f"<li>{esc(i)}</li>" for i in datos.get("contras", []))

    ruta_logo = obtener_ruta_logo_tenant(tenant_id)
    if ruta_logo and os.path.exists(ruta_logo):
        etiqueta_logo = f'<img src="{esc(os.path.abspath(ruta_logo))}" height="26" />'
    else:
        etiqueta_logo = f'<span style="color:{color_marca}; font-weight:bold; font-size:12pt;">{esc(nombre_emp)}</span>'

    html_final = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="UTF-8">
    <style>
        @page {{
            size: A4;
            margin-top: 3.1cm;
            margin-bottom: 2.2cm;
            margin-left: 1.5cm;
            margin-right: 1.5cm;

            @frame header_frame {{
                -pdf-frame-content: header_content;
                top: 0.9cm;
                margin-left: 1.5cm;
                margin-right: 1.5cm;
                height: 1.5cm;
            }}
            @frame footer_frame {{
                -pdf-frame-content: footer_content;
                bottom: 0.9cm;
                margin-left: 1.5cm;
                margin-right: 1.5cm;
                height: 1cm;
            }}
        }}

        body {{ font-family: "Aptos", Helvetica, Arial, sans-serif; font-size: 10.5pt; color: #333333; }}
        #header_content {{ text-align: right; }}
        #footer_content {{ text-align: right; font-size: 9pt; color: #777777; }}

        .titulo-principal {{
            text-align: center; color: {color_marca}; font-size: 14.5pt; font-weight: bold;
            border-bottom: 1.8pt solid {color_marca}; padding-bottom: 5pt; margin-bottom: 14pt;
            text-transform: uppercase;
        }}
        .seccion {{
            background-color: #F0F4F8; color: {color_marca}; padding: 5pt 8pt; font-size: 12pt;
            font-weight: bold; border-left: 3.5px solid {color_marca}; margin-top: 13pt;
            margin-bottom: 8pt; text-transform: uppercase;
        }}
        .subseccion {{
            color: {color_marca}; font-size: 11pt; font-weight: bold;
            margin-top: 10pt; margin-bottom: 5pt;
        }}
        table {{ width: 100%; border-collapse: collapse; margin-bottom: 11pt; }}
        th {{ background-color: {color_marca}; color: white; padding: 5pt 7pt; text-align: left; font-size: 10pt; }}
        td {{ padding: 5pt 7pt; border-bottom: 1pt solid #DDDDDD; font-size: 10pt; vertical-align: top; line-height: 1.35; }}
        tr:nth-child(even) {{ background-color: #FBFBFB; }}
        ul {{ margin-top: 4pt; margin-bottom: 10pt; padding-left: 18pt; }}
        li {{ margin-bottom: 4pt; text-align: justify; line-height: 1.4; }}
        .parrafo-tecnico {{ text-align: justify; line-height: 1.42; margin-top: 0pt; margin-bottom: 7pt; }}
        .nota {{ font-size: 12.5pt; font-weight: bold; color: {color_marca}; margin-bottom: 5pt; }}
        .pros {{ color: #15803D; font-weight: bold; margin-bottom: 3pt; font-size: 10.5pt; }}
        .contras {{ color: #B91C1C; font-weight: bold; margin-bottom: 3pt; margin-top: 7pt; font-size: 10.5pt; }}
        .texto-justificado {{ text-align: justify; line-height: 1.42; }}
    </style>
    </head>
    <body>
        <div id="header_content">{etiqueta_logo}</div>
        <div id="footer_content">{esc(nombre_emp)} · Confidencial · Página <pdf:pagenumber> de <pdf:pagecount></div>

        <div class="titulo-principal">INFORME DE VIABILIDAD - {esc(datos.get('titulo_oferta', ''))}</div>

        <div class="seccion">1. DATOS INICIALES</div>
        <table>
            <tr><th width="26%">CONCEPTO</th><th>DETALLE (CON REFERENCIA DOCUMENTO / PÁGINA)</th></tr>
            {html_filas_tabla}
        </table>

        <div class="seccion">2. RESUMEN TÉCNICO EJECUTIVO</div>
        {html_resumen_tecnico}

        <div class="seccion">3. ANÁLISIS DE NEGOCIO Y VIABILIDAD</div>
        {html_lineas_rojas}
        {html_desglose}

        <div class="subseccion">Pros y Contras</div>
        <div class="pros">VENTAJAS (PROS):</div>
        <ul>{html_pros}</ul>
        <div class="contras">RIESGOS Y PENALIZACIONES (CONTRAS):</div>
        <ul>{html_contras}</ul>

        <div class="subseccion">Encaje Estratégico y Puntuación Ponderada</div>
        {html_scoring}
        <div class="nota">VALORACIÓN GLOBAL: {esc(datos.get('valoracion_puntuacion', ''))}</div>
        <div class="texto-justificado">{esc(datos.get('valoracion_texto', ''))}</div>
    </body>
    </html>
    """

    pdf_buf = io.BytesIO()
    pisa_status = pisa.CreatePDF(html_final, dest=pdf_buf)
    if pisa_status.err:
        raise RuntimeError("No se pudo compilar el PDF corporativo con xhtml2pdf.")
    return pdf_buf.getvalue()


def renderizar_informe_pantalla(datos, pdf_bytes, nombre_pdf, perfil, key_suffix="main", documentos_usados=None):
    """Muestra el informe completo en pantalla con líneas rojas, scoring ponderado y descarga PDF."""
    nombre_emp = perfil.get("nombre_empresa", "Dirección")
    st.markdown("---")
    st.markdown(
        f"<h2 style='text-align: center; color: var(--brand-primary);'>"
        f"INFORME DE VIABILIDAD - {html.escape(datos.get('titulo_oferta', 'Licitación'))}</h2>",
        unsafe_allow_html=True,
    )
    if documentos_usados:
        st.caption(f"📎 Documentos analizados: {', '.join(documentos_usados)}")

    # 1. Datos Iniciales
    st.markdown(
        "<h4 style='color: var(--brand-primary); margin-top: 14px; margin-bottom: 8px;'>"
        "1. Datos Iniciales</h4>",
        unsafe_allow_html=True,
    )
    df_datos = pd.DataFrame(datos.get("datos_iniciales", []))
    if not df_datos.empty and {"concepto", "detalle"}.issubset(df_datos.columns):
        df_mostrar = df_datos[["concepto", "detalle"]].copy()
        df_mostrar.columns = ["Concepto", "Detalle (Documento - Página)"]
        st.dataframe(df_mostrar, hide_index=True, width="stretch")

    # 2. Resumen Técnico Ejecutivo
    st.markdown(
        "<h4 style='color: var(--brand-primary); margin-top: 18px; margin-bottom: 8px;'>"
        "2. Resumen Técnico Ejecutivo</h4>",
        unsafe_allow_html=True,
    )
    for parrafo in normalizar_parrafos_resumen(datos):
        st.markdown(parrafo)

    # 3. Análisis de Negocio y Viabilidad
    st.markdown(
        "<h4 style='color: var(--brand-primary); margin-top: 18px; margin-bottom: 8px;'>"
        "3. Análisis de Negocio y Viabilidad</h4>",
        unsafe_allow_html=True,
    )

    alertas_lr = datos.get("alertas_lineas_rojas") or []
    if alertas_lr:
        st.markdown(f"**🚨 Control de Líneas Rojas ({nombre_emp}):**")
        for al in alertas_lr:
            est = str(al.get("estado", "NO CONSTA")).upper()
            if "ALARMA" in est:
                clase, emoji = "dealbreaker-alarma", "🔴 ALARMA"
            elif est == "OK":
                clase, emoji = "dealbreaker-ok", "🟢 OK"
            else:
                clase, emoji = "", "⚪ NO CONSTA"
            st.markdown(
                f"<div class='dealbreaker-box {clase}'>"
                f"<strong>{emoji} · {html.escape(str(al.get('regla', '')))}:</strong> "
                f"{html.escape(str(al.get('detalle', '')))}</div>",
                unsafe_allow_html=True,
            )

    filas_desglose = normalizar_desglose_presupuesto(datos)
    if filas_desglose:
        st.markdown("**📊 Desglose del Presupuesto Estimado:**")
        df_desglose = pd.DataFrame(filas_desglose, columns=["Partida", "Estimación / Detalle"])
        st.dataframe(df_desglose, hide_index=True, width="stretch")

    col_pros, col_contras = st.columns(2)
    with col_pros:
        st.markdown("**🟢 VENTAJAS (PROS):**")
        for item in datos.get("pros", []):
            st.markdown(f"- {item}")
    with col_contras:
        st.markdown("**🔴 RIESGOS Y PENALIZACIONES (CONTRAS):**")
        for item in datos.get("contras", []):
            st.markdown(f"- {item}")

    st.markdown(
        "<h5 style='color: var(--brand-primary); margin-top: 16px;'>🎯 Encaje Estratégico y Scoring Ponderado</h5>",
        unsafe_allow_html=True,
    )
    scoring_items = datos.get("desglose_scoring") or []
    if scoring_items:
        df_sc = pd.DataFrame(scoring_items)
        cols_ok = [c for c in ("criterio", "peso", "nota", "justificacion") if c in df_sc.columns]
        if cols_ok:
            df_sc = df_sc[cols_ok].copy()
            renombre = {"criterio": "Criterio", "peso": "Peso (%)", "nota": "Nota (/10)", "justificacion": "Justificación"}
            df_sc.columns = [renombre[c] for c in cols_ok]
            st.dataframe(df_sc, hide_index=True, width="stretch")

    st.markdown(f"**VALORACIÓN GLOBAL:** {datos.get('valoracion_puntuacion', '')}")
    st.info(datos.get("valoracion_texto", ""))

    st.markdown("---")
    _, col_descarga, _ = st.columns([1, 2, 1])
    with col_descarga:
        st.success(f"✅ Informe de Viabilidad en marca blanca ({nombre_emp}) listo.")
        st.download_button(
            f"📥 Descargar Informe {nombre_emp} (PDF)",
            data=pdf_bytes,
            file_name=nombre_pdf,
            mime="application/pdf",
            key=f"download_pdf_informe_{key_suffix}",
            width="stretch",
        )


# ==============================================================================
# --- 10. HELPERS DE BIBLIOTECA Y PANEL DE ANÁLISIS RÁPIDO ---
# ==============================================================================
def formatear_fecha_corta_es(fecha_iso):
    """Convierte fecha ISO a formato corto español (ej. '21 dic 2026')."""
    try:
        dt = datetime.fromisoformat(str(fecha_iso))
        return f"{dt.day} {MESES_CORTO_ES[dt.month - 1]} {dt.year}"
    except Exception:
        return "Fecha desconocida"


def extraer_nota_numerica(puntuacion_str):
    """Extrae la calificación numérica sobre 10 desde cadenas como '8.2/10'."""
    if not puntuacion_str:
        return None
    m = re.search(r"(\d+(?:[.,]\d+)?)", str(puntuacion_str))
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", "."))
    except ValueError:
        return None


def obtener_icono_y_badge_informe(registro):
    """Asigna icono temático y colores de puntuación para las tarjetas NotebookLM."""
    texto = normalizar(
        f"{registro.get('titulo', '')} {registro.get('organismo', '')} "
        f"{(registro.get('datos') or {}).get('valoracion_texto', '')}"
    )
    if any(k in texto for k in ("edar", "etap", "agua", "hidrograf", "desal", "canal de isabel", "aqualia", "saneamiento")):
        icono = "💧"
    elif any(k in texto for k in ("biogas", "biometano", "biomasa", "renovable", "bioetanol")):
        icono = "🌱"
    elif any(k in texto for k in ("nuclear", "radiolog")):
        icono = "☢️"
    elif any(k in texto for k in ("naval", "puerto", "maritim", "buque", "astillero")):
        icono = "⚓"
    elif any(k in texto for k in ("energia", "electric", "autoconsumo", "fotovolta", "minicentral", "hidraulic", "cae", "eficiencia", "mt/bt")):
        icono = "⚡"
    elif any(k in texto for k in ("scada", "plc", "automatiz", "telecontrol", "digitaliz", "industria 4.0", "gemelo", "software", "ciber")):
        icono = "🏭"
    elif any(k in texto for k in ("obra", "epc", "construc", "remodelac", "montaje", "instalacion")):
        icono = "🏗️"
    else:
        icono = "📄"

    nota = extraer_nota_numerica(registro.get("puntuacion", ""))
    if nota is None:
        return icono, None, "#EDF1F7", "#4B5563"
    etiqueta_nota = f"{nota:g}/10"
    if nota >= 7.5:
        return icono, etiqueta_nota, "#E6F4EA", "#137333"
    if nota >= 5.0:
        return icono, etiqueta_nota, "#FEF7E0", "#B06000"
    return icono, etiqueta_nota, "#FCE8E6", "#C5221F"


def preparar_dataframe_vista(lista_ofertas):
    """Genera un DataFrame limpio para tabla y exportación a Excel."""
    filas_limpias = []
    for o in lista_ofertas:
        docs = o.get("Documentos", [])
        n_docs = len(docs) if isinstance(docs, list) else 0
        filas_limpias.append(
            {
                "Origen": o.get("Origen") or "Estado (PLACE)",
                "Publicado": o.get("Publicado", ""),
                "Organismo": o.get("Organismo", ""),
                "Título": o.get("Título", ""),
                "Importe": o.get("Importe", ""),
                "Fin Plazo": o.get("Fin Plazo", ""),
                "Pliegos": f"{n_docs} adj." if n_docs > 0 else "En enlace",
                "Palabras Detectadas": o.get("Palabras Detectadas", ""),
                "Enlace Oficial": o.get("Enlace Oficial", ""),
            }
        )
    return pd.DataFrame(filas_limpias)


def renderizar_panel_analisis_rapido(tenant_id, perfil, ofertas_lista, key_prefix):
    """Panel integrado para descargar pliegos y lanzar el informe IA adaptado a la empresa activa."""
    if not ofertas_lista:
        return

    st.markdown("---")
    st.markdown(
        f"<h4 style='color: var(--brand-primary); margin-bottom: 6px;'>"
        f"⚡ Análisis Rápido con IA · Perfil {html.escape(perfil.get('nombre_empresa', ''))}</h4>",
        unsafe_allow_html=True,
    )
    st.caption(
        "Selecciona una licitación de la tabla superior para descargar sus pliegos automáticamente "
        "y evaluarla según las condiciones, ROLECE y líneas rojas de tu empresa."
    )

    opciones_idx = list(range(len(ofertas_lista)))

    def _formatear_opcion(i):
        o = ofertas_lista[i]
        docs = o.get("Documentos", [])
        n_docs = len(docs) if isinstance(docs, list) else 0
        badge = f"[{n_docs} pliegos]" if n_docs > 0 else "[sin pliegos en XML]"
        titulo = (o.get("Título") or "Sin título").strip()
        titulo_corto = titulo if len(titulo) <= 95 else titulo[:92] + "..."
        return f"{badge} {o.get('Importe', 'Ver en PDF')} | {titulo_corto}"

    idx_sel = st.selectbox(
        "Licitación a analizar:",
        options=opciones_idx,
        format_func=_formatear_opcion,
        key=f"{key_prefix}_sel_licitacion",
    )
    oferta = ofertas_lista[idx_sel]
    enlace = oferta.get("Enlace Oficial", "")

    c_info, c_link = st.columns([4, 1.2])
    with c_info:
        st.markdown(
            f"**Organismo:** {oferta.get('Organismo', 'No detectado')}  \n"
            f"**Origen:** {oferta.get('Origen', 'Estado (PLACE)')} · "
            f"**Importe:** {oferta.get('Importe', 'Ver en PDF')} · "
            f"**Fin Plazo:** {oferta.get('Fin Plazo', 'No indicada')}"
        )
    with c_link:
        if enlace:
            st.link_button("🔗 Abrir ficha oficial", enlace, width="stretch")

    cache_docs = st.session_state.setdefault("docs_descubiertos_cache", {})
    docs_disponibles = oferta.get("Documentos") or cache_docs.get(enlace) or []

    if not docs_disponibles and enlace:
        col_desc, _ = st.columns([2.2, 3.8])
        with col_desc:
            if st.button(
                "🔎 Buscar pliegos en la página oficial",
                key=f"{key_prefix}_btn_descubrir_{idx_sel}",
                width="stretch",
            ):
                with st.spinner("Inspeccionando la ficha oficial en busca de enlaces a pliegos..."):
                    docs_web, err_web = descubrir_documentos_desde_enlace(enlace)
                    cache_docs[enlace] = docs_web
                    if docs_web:
                        oferta["Documentos"] = docs_web
                        hist_actual = cargar_historial(tenant_id)
                        actualizado = False
                        for item in hist_actual:
                            if item.get("Enlace Oficial") == enlace:
                                item["Documentos"] = docs_web
                                actualizado = True
                        if actualizado:
                            guardar_historial(tenant_id, hist_actual)
                        st.success(f"✅ Se detectaron {len(docs_web)} documentos en la ficha oficial.")
                        st.rerun()
                    elif err_web:
                        st.warning(f"⚠️ {err_web} Puedes abrir la ficha oficial arriba y adjuntar los PDFs abajo.")
                    else:
                        st.warning(
                            "No se detectaron enlaces directos descargables en esa ficha. "
                            "Puedes abrir la ficha oficial arriba y adjuntar los PDFs abajo."
                        )

    docs_marcados = []
    if docs_disponibles:
        st.markdown("**📄 Documentos detectados para descarga automática:**")
        for j, d in enumerate(docs_disponibles):
            tipo = d.get("tipo", "Documento")
            nombre = d.get("nombre", f"Documento {j + 1}")
            nombre_norm = normalizar(nombre)
            es_secundario = any(
                k in nombre_norm for k in ("plano", "modelo proposicion", "proposicion economica", "anuncio", "acta")
            )
            marcado_def = (tipo in ("PCAP", "PPT")) or (not es_secundario and j < 4)
            chk = st.checkbox(
                f"[{tipo}] {nombre}",
                value=marcado_def,
                key=f"{key_prefix}_doc_{idx_sel}_{j}_{abs(hash(d.get('url', ''))) % 100000}",
            )
            if chk:
                docs_marcados.append(d)
    else:
        st.info(
            "Esta licitación no incluye enlaces directos a pliegos en el XML. "
            "Puedes pulsar **'Buscar pliegos en la página oficial'** o subir los PDFs abajo."
        )

    with st.expander("📎 Añadir PDFs manuales adicionales (opcional / Plan B)", expanded=not bool(docs_disponibles)):
        pdfs_extra = st.file_uploader(
            "Adjunta PDFs extra si deseas combinarlos con los pliegos automáticos:",
            type="pdf",
            accept_multiple_files=True,
            key=f"{key_prefix}_extra_pdfs_{idx_sel}",
        )

    col_go, _ = st.columns([2.2, 3.8])
    with col_go:
        btn_auto_analizar = st.button(
            "⚡ Descargar Pliegos y Generar Informe",
            type="primary",
            key=f"{key_prefix}_btn_analizar_{idx_sel}",
            width="stretch",
        )

    if btn_auto_analizar:
        if not docs_marcados and not pdfs_extra:
            st.warning("⚠️ Marca al menos un documento automático o adjunta algún PDF manual.")
        else:
            archivos_para_ia = []
            avisos_descarga = []

            if docs_marcados:
                with st.spinner(f"📥 Descargando {len(docs_marcados)} documento(s) oficial(es)..."):
                    pdfs_auto, avisos_descarga = descargar_documentos_licitacion(
                        docs_marcados, referer_url=enlace
                    )
                    archivos_para_ia.extend(pdfs_auto)

            if pdfs_extra:
                for f_extra in pdfs_extra:
                    archivos_para_ia.append((f_extra.name, f_extra.getvalue()))

            for av in avisos_descarga:
                st.warning(f"⚠️ {av}")

            if not archivos_para_ia:
                st.error(
                    "❌ Ninguno de los enlaces seleccionados devolvió un PDF válido. "
                    "Abre la ficha oficial, descarga los pliegos y súbelos manualmente abajo."
                )
            else:
                st.info(
                    f"📑 Enviando {len(archivos_para_ia)} PDF(s) a Gemini 2.5 Flash: "
                    + ", ".join(n for n, _ in archivos_para_ia)
                )
                contexto_exp = (
                    f"- Título en plataforma: {oferta.get('Título', '')}\n"
                    f"- Organismo: {oferta.get('Organismo', '')}\n"
                    f"- Origen: {oferta.get('Origen', '')}\n"
                    f"- Importe publicado: {oferta.get('Importe', '')}\n"
                    f"- Fin de plazo publicado: {oferta.get('Fin Plazo', '')}\n"
                    f"- Enlace oficial: {enlace}"
                )
                with st.spinner("🧠 Analizando pliegos según el perfil de tu empresa..."):
                    try:
                        meta_exp = {
                            "titulo": oferta.get("Título", ""),
                            "organismo": oferta.get("Organismo", ""),
                            "origen": oferta.get("Origen", ""),
                            "importe": oferta.get("Importe", ""),
                            "enlace_oficial": enlace,
                        }
                        resultado = ejecutar_analisis_ia(
                            tenant_id,
                            perfil,
                            archivos_para_ia,
                            contexto_licitacion=contexto_exp,
                            metadata_extra=meta_exp,
                        )
                        st.session_state["ultimo_informe"] = resultado
                        st.session_state[f"ultimo_informe_{key_prefix}"] = resultado
                        st.toast("📚 Informe archivado en tu Biblioteca de Informes.")
                    except Exception as e:
                        error_str = str(e)
                        if "503" in error_str or "UNAVAILABLE" in error_str:
                            st.error("❌ **Google Gemini Caído**: Inténtalo de nuevo en unos minutos.")
                        elif "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                            st.error("❌ **Límite alcanzado**: Has agotado tu cuota de Gemini.")
                        else:
                            st.error(f"❌ Error interno al generar el informe: {e}")

    if f"ultimo_informe_{key_prefix}" in st.session_state:
        info = st.session_state[f"ultimo_informe_{key_prefix}"]
        renderizar_informe_pantalla(
            info["datos"],
            info["pdf_bytes"],
            info["nombre_pdf"],
            perfil,
            key_suffix=key_prefix,
            documentos_usados=info.get("documentos_usados"),
        )


# ==============================================================================
# --- 11. APLICACIÓN PRINCIPAL SAAS ---
# ==============================================================================
# Aplicar CSS base antes del login
inyectar_css("#002C5F")

if pantalla_acceso_saas():
    tenant_id = st.session_state["auth_tenant_id"]
    usuario_activo = st.session_state.get("auth_user", {})
    perfil_empresa = cargar_perfil_empresa(tenant_id)

    # Re-inyectar CSS con el color corporativo propio de la empresa logueada
    inyectar_css(perfil_empresa.get("color_primario", "#002C5F"))

    # --- BARRA LATERAL ---
    with st.sidebar:
        ruta_logo_activo = obtener_ruta_logo_tenant(tenant_id)
        if ruta_logo_activo:
            st.image(ruta_logo_activo, width=145)
        else:
            st.markdown(
                f"<h3 style='color: var(--brand-primary); margin: 0;'>🏢 {html.escape(perfil_empresa.get('nombre_empresa', tenant_id))}</h3>",
                unsafe_allow_html=True,
            )

        num_informes_tenant = len(cargar_biblioteca_informes(tenant_id))
        st.markdown(
            f"<div class='tenant-pill'>"
            f"<div class='tenant-pill-name'>{html.escape(perfil_empresa.get('nombre_empresa', tenant_id))}</div>"
            f"<div class='tenant-pill-sub'>{html.escape(usuario_activo.get('email', ''))}<br/>"
            f"Plan: {html.escape(usuario_activo.get('plan', 'Pro SaaS'))} · {num_informes_tenant} informes</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

        opciones_menu = [
            "🔍 Búsqueda Licitaciones",
            "📁 Archivo Licitaciones",
            "📚 Biblioteca de Informes",
            "⚙️ Perfil de Empresa",
        ]

        # Si acaba de registrarse una nueva empresa, dirigirla inicialmente a Perfil de Empresa
        destino_ini = st.session_state.pop("menu_destino_inicial", None)
        idx_menu = opciones_menu.index(destino_ini) if destino_ini in opciones_menu else 0

        with st.expander("Menú", expanded=True):
            opcion = st.radio(
                "Navegación",
                opciones_menu,
                index=idx_menu,
                label_visibility="collapsed",
                key="nav_radio_saas",
            )

        st.markdown("<div style='height: 28vh;'></div>", unsafe_allow_html=True)

        if st.button("Cerrar Sesión / Cambiar Empresa", width="stretch"):
            limpiar_estado_sesion_tenant()
            st.rerun()

    config_tabla = {
        "Enlace Oficial": st.column_config.LinkColumn("Enlace", display_text="Ver Licitación"),
        "Origen": st.column_config.TextColumn("Origen", width="medium"),
        "Publicado": st.column_config.TextColumn("Publicado", width="small"),
        "Fin Plazo": st.column_config.TextColumn("Fin Plazo", width="small"),
        "Importe": st.column_config.TextColumn("Importe", width="medium"),
        "Pliegos": st.column_config.TextColumn("Pliegos", width="small"),
        "Organismo": st.column_config.TextColumn("Organismo", width="large"),
    }

    # ==========================================================================
    # --- VISTA 1: BÚSQUEDA LICITACIONES ---
    # ==========================================================================
    if "Búsqueda" in opcion:
        mostrar_cabecera("Buscador de Licitaciones", "lupa")
        st.write(
            f"Escáner en tiempo real para **{perfil_empresa.get('nombre_empresa')}** "
            "(PLACE y plataformas autonómicas agregadas — solo expedientes abiertos en plazo)."
        )

        config_actual = cargar_configuracion(tenant_id)
        default_kw_str = ", ".join(config_actual.get("keywords", []))
        default_limite = int(config_actual.get("limite", 100000))
        default_paginas = int(config_actual.get("paginas", 15))
        default_fuentes = config_actual.get("fuentes", FUENTES_DEFAULT)
        hoy = datetime.now().date()
        try:
            fecha_guardada = datetime.strptime(
                config_actual.get("fecha_minima", hoy.strftime("%Y-%m-%d")),
                "%Y-%m-%d",
            ).date()
            default_fecha = max(fecha_guardada, hoy)
        except Exception:
            default_fecha = hoy

        kw_state_key = f"kw_input_{tenant_id}"
        kw_pending_key = f"kw_pending_{tenant_id}"
        if kw_pending_key in st.session_state:
            st.session_state[kw_state_key] = st.session_state.pop(kw_pending_key)
        elif kw_state_key not in st.session_state:
            st.session_state[kw_state_key] = default_kw_str

        col_keywords, _ = st.columns([5, 1])
        with col_keywords:
            c_kw_lbl, c_kw_ia = st.columns([3.0, 2.0])
            with c_kw_lbl:
                st.markdown(
                    "<p style='font-size: 1rem; font-weight: 600; margin-top: 6px; margin-bottom: 5px; "
                    "color: var(--brand-primary);'>Filtros de Búsqueda (separados por comas):</p>",
                    unsafe_allow_html=True,
                )
            with c_kw_ia:
                btn_sugerir_kw = st.button(
                    "✨ Sugerir palabras clave con IA",
                    key=f"btn_sugerir_kw_{tenant_id}",
                    width="stretch",
                    help="Genera 20–25 términos de contratación pública a partir de tu Perfil de Empresa.",
                )

            keywords_input = st.text_area(
                "Filtros",
                height=95,
                label_visibility="collapsed",
                key=kw_state_key,
            )

            if btn_sugerir_kw:
                with st.spinner(
                    f"🧠 Generando 20–25 términos de licitación para {perfil_empresa.get('nombre_empresa')}..."
                ):
                    try:
                        kws_gen = sugerir_keywords_con_ia(perfil_empresa)
                        if kws_gen:
                            st.session_state["kws_sugeridas_ia"] = kws_gen
                        else:
                            st.warning("⚠️ La IA no devolvió sugerencias. Completa primero tu Perfil de Empresa.")
                    except Exception as ex:
                        err_s = str(ex)
                        if "503" in err_s or "UNAVAILABLE" in err_s:
                            st.error("❌ **Google Gemini Caído**: Inténtalo en unos minutos.")
                        elif "429" in err_s or "RESOURCE_EXHAUSTED" in err_s:
                            st.error("❌ **Límite alcanzado**: Has agotado tu cuota de Gemini.")
                        else:
                            st.error(f"❌ No se pudieron sugerir palabras clave: {ex}")

            sugeridas_ia = st.session_state.get("kws_sugeridas_ia") or []
            if sugeridas_ia:
                with st.container(border=True):
                    st.markdown(
                        f"**✨ {len(sugeridas_ia)} términos sugeridos para "
                        f"{perfil_empresa.get('nombre_empresa')}** "
                        "(desmarca los que no te interesen antes de aplicar):"
                    )
                    kws_elegidas = st.multiselect(
                        "Términos sugeridos por la IA",
                        options=sugeridas_ia,
                        default=sugeridas_ia,
                        label_visibility="collapsed",
                        key=f"ms_kws_ia_{tenant_id}",
                    )
                    cs1, cs2, cs3 = st.columns([1.6, 1.6, 1.0])
                    with cs1:
                        if st.button("➕ Añadir a mis filtros", type="primary", width="stretch"):
                            actuales = [k.strip() for k in keywords_input.split(",") if k.strip()]
                            vistas_norm = {normalizar(k) for k in actuales}
                            combinadas = list(actuales)
                            nuevas_cnt = 0
                            for k in kws_elegidas:
                                kn = normalizar(k)
                                if kn and kn not in vistas_norm:
                                    vistas_norm.add(kn)
                                    combinadas.append(k)
                                    nuevas_cnt += 1
                            st.session_state[kw_pending_key] = ", ".join(combinadas)
                            st.session_state.pop("kws_sugeridas_ia", None)
                            st.toast(f"✅ Se añadieron {nuevas_cnt} términos. Pulsa 'Guardar Filtros' si deseas fijarlos.")
                            st.rerun()
                    with cs2:
                        if st.button("🔄 Sustituir mis filtros", width="stretch"):
                            st.session_state[kw_pending_key] = ", ".join(kws_elegidas)
                            st.session_state.pop("kws_sugeridas_ia", None)
                            st.toast("✅ Filtros actualizados. Pulsa 'Guardar Filtros' si deseas fijarlos.")
                            st.rerun()
                    with cs3:
                        if st.button("✖️ Cerrar", width="stretch"):
                            st.session_state.pop("kws_sugeridas_ia", None)
                            st.rerun()

        col_fuentes, _ = st.columns([5, 1])
        with col_fuentes:
            st.markdown(
                "<p style='font-size: 0.95rem; font-weight: 600; margin-bottom: 4px; "
                "color: var(--brand-primary);'>Plataformas de contratación a analizar:</p>",
                unsafe_allow_html=True,
            )
            fuentes_seleccionadas = st.multiselect(
                "Plataformas",
                options=FUENTES_OPCIONES,
                default=default_fuentes,
                placeholder="Selecciona una o varias plataformas o comunidades...",
                label_visibility="collapsed",
            )
            st.caption(
                "ℹ️ El resto de CC.AA. (C. Valenciana, Castilla y León, Aragón, Canarias, Baleares, "
                "Murcia, Asturias, Cantabria, Extremadura y Castilla-La Mancha) publican dentro de 🏛️ Estado (PLACE)."
            )

        col_imp, col_fec, col_pag, _ = st.columns([1.1, 1.1, 1.1, 1.7])
        with col_imp:
            st.markdown(
                "<p style='font-size: 0.95rem; font-weight: 600; margin-bottom: 4px; "
                "color: var(--brand-primary);'>Importe mínimo (€):</p>",
                unsafe_allow_html=True,
            )
            limite_presupuesto = st.number_input(
                "Importe", value=default_limite, min_value=0, step=50000, format="%d",
                label_visibility="collapsed",
            )
        with col_fec:
            st.markdown(
                "<p style='font-size: 0.95rem; font-weight: 600; margin-bottom: 4px; "
                "color: var(--brand-primary);'>Fecha Fin de Plazo mínima:</p>",
                unsafe_allow_html=True,
            )
            fecha_minima = st.date_input(
                "Fecha", value=default_fecha, format="DD/MM/YYYY", label_visibility="collapsed"
            )
        with col_pag:
            st.markdown(
                "<p style='font-size: 0.95rem; font-weight: 600; margin-bottom: 4px; "
                "color: var(--brand-primary);'>Páginas por canal:</p>",
                unsafe_allow_html=True,
            )
            paginas_a_escanear = st.number_input(
                "Páginas", min_value=1, max_value=40, value=default_paginas, step=5,
                label_visibility="collapsed",
            )

        keywords_activas = (
            [k.strip() for k in keywords_input.split(",") if k.strip()]
            if keywords_input.strip()
            else []
        )

        st.write("")
        col_btn_guardar, col_btn_buscar, _ = st.columns([1.4, 1.6, 3.0])
        with col_btn_guardar:
            btn_guardar = st.button("💾 Guardar Filtros", width="stretch")
        with col_btn_buscar:
            btn_buscar = st.button("🔍 Buscar Licitaciones", type="primary", width="stretch")

        if btn_guardar:
            if guardar_configuracion(
                tenant_id,
                keywords_activas,
                limite_presupuesto,
                fecha_minima,
                paginas_a_escanear,
                fuentes_seleccionadas,
            ):
                st.success("✅ ¡Filtros guardados para tu empresa!")
            else:
                st.error("❌ No se pudo guardar la configuración.")

        if btn_buscar:
            if not keywords_activas:
                st.warning("⚠️ Introduce al menos una palabra clave para iniciar la búsqueda.")
            elif not fuentes_seleccionadas:
                st.warning("⚠️ Selecciona al menos una plataforma de contratación.")
            else:
                patrones_kw = compilar_patrones_keywords(keywords_activas)
                encontradas = []
                enlaces_escaneados = set()

                incluir_estado = FUENTE_ESTADO in fuentes_seleccionadas
                origenes_agregados_activos = {
                    MAPA_ORIGEN_AGREGADAS[f]
                    for f in fuentes_seleccionadas
                    if f in MAPA_ORIGEN_AGREGADAS
                }

                canales_a_escanear = []
                if incluir_estado:
                    canales_a_escanear.append(("Estado (PLACE)", URL_FEED_BASE, "estado"))
                if origenes_agregados_activos:
                    etiqueta_agreg = (
                        next(iter(origenes_agregados_activos))
                        if len(origenes_agregados_activos) == 1
                        else f"CC.AA. Agregadas ({len(origenes_agregados_activos)} seleccionadas)"
                    )
                    canales_a_escanear.append((etiqueta_agreg, URL_FEED_AGREGADAS, "agregadas"))

                paginas_leidas = 0
                total_revisadas = 0
                descartadas_estado = 0
                descartadas_precio = 0
                descartadas_fecha = 0
                errores_red = []

                total_pasos = max(1, len(canales_a_escanear) * int(paginas_a_escanear))
                paso_actual = 0
                progreso_texto = st.empty()
                barra_progreso = st.progress(0)

                with requests.Session() as session:
                    for nombre_canal, url_inicial, tipo_canal in canales_a_escanear:
                        url_actual = url_inicial
                        for pagina in range(int(paginas_a_escanear)):
                            paso_actual += 1
                            if not url_actual:
                                barra_progreso.progress(min(1.0, paso_actual / total_pasos))
                                continue

                            progreso_texto.info(
                                f"📡 Escaneando {nombre_canal} — página {pagina + 1} de {int(paginas_a_escanear)}..."
                            )
                            try:
                                feed, metadatos_xml = descargar_pagina_feed(session, url_actual, timeout=20)
                                if not feed.entries:
                                    url_actual = None
                                    barra_progreso.progress(min(1.0, paso_actual / total_pasos))
                                    continue
                            except Exception as ex:
                                errores_red.append(f"{nombre_canal}: {ex}")
                                url_actual = None
                                barra_progreso.progress(min(1.0, paso_actual / total_pasos))
                                continue

                            paginas_leidas += 1

                            for e in feed.entries:
                                total_revisadas += 1
                                try:
                                    link_oficial = e.get("link", "")
                                    if not link_oficial or link_oficial in enlaces_escaneados:
                                        continue

                                    res = e.get("summary", "")
                                    titulo = e.get("title", "Sin título")
                                    meta_xml = (
                                        metadatos_xml.get(link_oficial)
                                        or metadatos_xml.get(e.get("id", ""))
                                        or {}
                                    )
                                    organismo = extraer_organismo(e, res, meta_xml)

                                    if tipo_canal == "estado":
                                        origen = "Estado (PLACE)"
                                    else:
                                        origen = detectar_origen_agregada(link_oficial, meta_xml, organismo, res)
                                        if origen not in origenes_agregados_activos:
                                            continue

                                    txt = normalizar(f"{titulo} {res} {organismo}")
                                    coin = sorted({etiqueta for etiqueta, rx in patrones_kw if rx.search(txt)})
                                    if not coin:
                                        continue

                                    estado = extraer_estado_licitacion(e, res, meta_xml)
                                    if estado != "PUB":
                                        descartadas_estado += 1
                                        continue

                                    f_cierre = extraer_fecha_cierre(e, res, meta_xml)
                                    if not fecha_esta_vigente(f_cierre, fecha_minima):
                                        descartadas_fecha += 1
                                        continue

                                    val_num = extraer_valor_numerico(res, meta_xml)
                                    if val_num is not None and val_num < limite_presupuesto:
                                        descartadas_precio += 1
                                        continue

                                    try:
                                        f_pub = datetime(*e.published_parsed[:3]).strftime("%d/%m/%Y")
                                    except Exception:
                                        f_pub = datetime.now().strftime("%d/%m/%Y")

                                    enlaces_escaneados.add(link_oficial)
                                    encontradas.append(
                                        {
                                            "Origen": origen,
                                            "Publicado": f_pub,
                                            "Organismo": organismo,
                                            "Título": titulo,
                                            "Importe": formatear_moneda(val_num),
                                            "Fin Plazo": f_cierre,
                                            "Palabras Detectadas": ", ".join(coin),
                                            "Enlace Oficial": link_oficial,
                                            "Documentos": meta_xml.get("documentos", []),
                                        }
                                    )
                                except Exception:
                                    continue

                            url_siguiente = None
                            if hasattr(feed, "feed") and "links" in feed.feed:
                                for link in feed.feed.links:
                                    if link.get("rel") == "next":
                                        url_siguiente = link.get("href")
                                        break
                            url_actual = url_siguiente
                            barra_progreso.progress(min(1.0, paso_actual / total_pasos))

                progreso_texto.empty()
                barra_progreso.empty()

                if errores_red and paginas_leidas == 0:
                    st.error("❌ No se pudo conectar con las plataformas: " + " | ".join(errores_red))
                else:
                    if errores_red:
                        st.warning("⚠️ Incidencia parcial de conexión: " + " | ".join(errores_red))

                    hist = cargar_historial(tenant_id)
                    vistos = {o.get("Enlace Oficial") for o in hist}
                    nuevas = [o for o in encontradas if o["Enlace Oficial"] not in vistos]

                    if nuevas:
                        hist.extend(nuevas)
                        guardar_historial(tenant_id, hist)
                    else:
                        docs_por_enlace = {
                            o["Enlace Oficial"]: o.get("Documentos", [])
                            for o in encontradas
                            if o.get("Documentos")
                        }
                        actualizado_hist = False
                        for item in hist:
                            url_item = item.get("Enlace Oficial")
                            if url_item in docs_por_enlace and not item.get("Documentos"):
                                item["Documentos"] = docs_por_enlace[url_item]
                                actualizado_hist = True
                        if actualizado_hist:
                            guardar_historial(tenant_id, hist)

                    st.session_state["ultima_busqueda"] = {
                        "paginas_leidas": paginas_leidas,
                        "total_revisadas": total_revisadas,
                        "descartadas_estado": descartadas_estado,
                        "descartadas_precio": descartadas_precio,
                        "descartadas_fecha": descartadas_fecha,
                        "nuevas": nuevas,
                        "encontradas": encontradas,
                    }

        if "ultima_busqueda" in st.session_state:
            res_busq = st.session_state["ultima_busqueda"]
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Páginas escaneadas", f"{res_busq['paginas_leidas']} ({res_busq['total_revisadas']} ítems)")
            m2.metric("Nuevas en plazo", len(res_busq["nuevas"]))
            m3.metric("Adjudicadas / Cerradas", res_busq["descartadas_estado"])
            m4.metric("Descartadas por importe", res_busq["descartadas_precio"])
            m5.metric("Descartadas por plazo", res_busq["descartadas_fecha"])
            st.write("")

            nuevas_res = res_busq["nuevas"]
            encontradas_res = res_busq["encontradas"]

            if nuevas_res:
                st.success(f"¡Detectadas {len(nuevas_res)} nuevas licitaciones y guardadas en tu Archivo!")
                st.dataframe(
                    preparar_dataframe_vista(nuevas_res),
                    column_config=config_tabla,
                    hide_index=True,
                    width="stretch",
                )
                renderizar_panel_analisis_rapido(tenant_id, perfil_empresa, nuevas_res, key_prefix="busq")
            elif encontradas_res:
                st.info(
                    f"Se detectaron {len(encontradas_res)} ofertas vigentes (ya guardadas en tu Archivo). "
                    "Puedes lanzar el análisis IA de cualquiera abajo:"
                )
                st.dataframe(
                    preparar_dataframe_vista(encontradas_res),
                    column_config=config_tabla,
                    hide_index=True,
                    width="stretch",
                )
                renderizar_panel_analisis_rapido(tenant_id, perfil_empresa, encontradas_res, key_prefix="busq")
            else:
                st.info("No se ha encontrado ninguna licitación vigente con tus filtros actuales.")

    # ==========================================================================
    # --- VISTA 2: ARCHIVO LICITACIONES ---
    # ==========================================================================
    elif "Archivo" in opcion:
        mostrar_cabecera("Historial de Licitaciones", "carpeta")
        hist = cargar_historial(tenant_id)

        if hist:
            lista_ordenada = list(reversed(hist))
            for item in lista_ordenada:
                if not item.get("Origen"):
                    item["Origen"] = "Estado (PLACE)"

            total_hist = len(lista_ordenada)
            vigentes_hist = sum(1 for o in lista_ordenada if fecha_esta_vigente(o.get("Fin Plazo", "")))

            col_f1, col_f2, col_f3 = st.columns([2.2, 1.4, 1.2])
            with col_f1:
                busq = st.text_input("🔍 Filtrar por Organismo, Título o Palabras clave:")
            with col_f2:
                origenes_disp = sorted({o["Origen"] for o in lista_ordenada})
                origen_sel = st.multiselect("Filtrar por Origen:", options=origenes_disp, default=origenes_disp)
            with col_f3:
                st.write("")
                st.write("")
                solo_vigentes = st.checkbox("Solo en plazo", value=False)

            ofertas_filtradas = [o for o in lista_ordenada if o["Origen"] in origen_sel] if origen_sel else []
            if busq:
                busq_norm = normalizar(busq)
                ofertas_filtradas = [
                    o for o in ofertas_filtradas
                    if busq_norm in normalizar(
                        f"{o.get('Origen', '')} {o.get('Organismo', '')} "
                        f"{o.get('Título', '')} {o.get('Palabras Detectadas', '')}"
                    )
                ]
            if solo_vigentes:
                ofertas_filtradas = [o for o in ofertas_filtradas if fecha_esta_vigente(o.get("Fin Plazo", ""))]

            df = preparar_dataframe_vista(ofertas_filtradas)

            a1, a2, a3 = st.columns(3)
            a1.metric("Total en archivo", total_hist)
            a2.metric("Vigentes (en plazo)", vigentes_hist)
            a3.metric("Mostradas con filtro", len(df))
            st.write("")

            st.dataframe(df, column_config=config_tabla, hide_index=True, width="stretch")

            col1, col2, _ = st.columns([1.6, 1.6, 4.8])
            with col1:
                buffer = io.BytesIO()
                with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
                    df.to_excel(writer, index=False)
                emp_slug = sanitizar_nombre_archivo(perfil_empresa.get("nombre_empresa", "Empresa"), max_len=20)
                st.download_button(
                    "📥 Descargar Excel",
                    data=buffer.getvalue(),
                    file_name=f"Radar_{emp_slug}_{datetime.now().strftime('%Y%m%d')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    width="stretch",
                )
            with col2:
                if not st.session_state.get("confirmar_reset_historial", False):
                    if st.button("🗑️ Reset Historial", width="stretch"):
                        st.session_state["confirmar_reset_historial"] = True
                        st.rerun()
                else:
                    if st.button("⚠️ Confirmar borrado", type="primary", width="stretch"):
                        ruta_h = ruta_tenant(tenant_id, "historial_licitaciones.json")
                        if os.path.exists(ruta_h):
                            os.remove(ruta_h)
                        st.session_state["confirmar_reset_historial"] = False
                        st.session_state.pop("ultimo_informe_arch", None)
                        st.rerun()
                    if st.button("Cancelar", width="stretch"):
                        st.session_state["confirmar_reset_historial"] = False
                        st.rerun()

            renderizar_panel_analisis_rapido(tenant_id, perfil_empresa, ofertas_filtradas, key_prefix="arch")
        else:
            st.info("El historial de tu empresa está vacío todavía.")

    # ==========================================================================
    # --- VISTA 3: BIBLIOTECA DE INFORMES (ESTÉTICA NOTEBOOKLM) ---
    # ==========================================================================
    elif "Biblioteca" in opcion:
        mostrar_cabecera("Biblioteca de Informes", "biblioteca")
        biblioteca = cargar_biblioteca_informes(tenant_id)
        informe_abierto_id = st.session_state.get("informe_abierto_id")

        if informe_abierto_id:
            registro_sel = next((x for x in biblioteca if x.get("id") == informe_abierto_id), None)
            if not registro_sel:
                st.session_state.pop("informe_abierto_id", None)
                st.rerun()
            else:
                try:
                    pdf_sel = obtener_pdf_informe(tenant_id, perfil_empresa, registro_sel)
                except Exception as ex:
                    pdf_sel = None
                    st.error(f"❌ No se pudo generar el PDF de este informe: {ex}")

                nav1, nav2, nav3, nav4 = st.columns([1.6, 1.8, 1.5, 1.1])
                with nav1:
                    if st.button("← Volver a la biblioteca", width="stretch"):
                        st.session_state.pop("informe_abierto_id", None)
                        st.session_state.pop("confirmar_borrar_informe", None)
                        st.rerun()
                with nav2:
                    if pdf_sel:
                        st.download_button(
                            "📥 Descargar PDF",
                            data=pdf_sel,
                            file_name=registro_sel.get("nombre_pdf", "Informe_Viabilidad.pdf"),
                            mime="application/pdf",
                            type="primary",
                            key=f"dl_top_{informe_abierto_id}",
                            width="stretch",
                        )
                with nav3:
                    if registro_sel.get("enlace_oficial"):
                        st.link_button("🔗 Ficha oficial", registro_sel["enlace_oficial"], width="stretch")
                with nav4:
                    if st.session_state.get("confirmar_borrar_informe") != informe_abierto_id:
                        if st.button("🗑️ Eliminar", width="stretch"):
                            st.session_state["confirmar_borrar_informe"] = informe_abierto_id
                            st.rerun()
                    else:
                        if st.button("⚠️ Confirmar", type="primary", width="stretch"):
                            eliminar_informe_de_biblioteca(tenant_id, informe_abierto_id)
                            st.session_state.pop("informe_abierto_id", None)
                            st.session_state.pop("confirmar_borrar_informe", None)
                            st.rerun()

                partes_meta = [f"📅 {formatear_fecha_corta_es(registro_sel.get('fecha_iso'))}"]
                if registro_sel.get("origen"):
                    partes_meta.append(f"🏛️ {registro_sel['origen']}")
                if registro_sel.get("organismo"):
                    partes_meta.append(registro_sel["organismo"])
                if registro_sel.get("importe"):
                    partes_meta.append(f"💶 {registro_sel['importe']}")
                if registro_sel.get("perfil_version"):
                    partes_meta.append(f"⚙️ Perfil v{registro_sel['perfil_version']}")
                st.caption(" · ".join(partes_meta))

                if pdf_sel:
                    renderizar_informe_pantalla(
                        registro_sel.get("datos", {}),
                        pdf_sel,
                        registro_sel.get("nombre_pdf", "Informe_Viabilidad.pdf"),
                        perfil_empresa,
                        key_suffix=f"bib_view_{informe_abierto_id}",
                        documentos_usados=registro_sel.get("documentos_usados"),
                    )
        else:
            tb1, tb2, tb3 = st.columns([2.8, 1.4, 1.5])
            with tb1:
                filtro_bib = st.text_input(
                    "Buscar informe",
                    placeholder="🔍 Buscar por proyecto, organismo, origen o documentos...",
                    label_visibility="collapsed",
                )
            with tb2:
                orden_bib = st.selectbox(
                    "Ordenar por",
                    ["Más recientes", "Mejor puntuación", "Título (A-Z)"],
                    label_visibility="collapsed",
                )
            with tb3:
                mostrar_creador = st.session_state.get("mostrar_creador_manual", False)
                texto_btn_crear = "✖️ Cerrar carga manual" if mostrar_creador else "➕ Nuevo informe manual"
                if st.button(texto_btn_crear, type="primary" if not mostrar_creador else "secondary", width="stretch"):
                    st.session_state["mostrar_creador_manual"] = not mostrar_creador
                    st.rerun()

            if st.session_state.get("mostrar_creador_manual", False):
                with st.container(border=True):
                    st.markdown(
                        f"<h4 style='color: var(--brand-primary); margin-top: 0;'>"
                        f"📄 Nuevo Informe de Viabilidad · {html.escape(perfil_empresa.get('nombre_empresa', ''))}</h4>",
                        unsafe_allow_html=True,
                    )
                    st.caption(
                        "Sube los pliegos PDF (PCAP, PPT, Cuadro de Características). "
                        "El análisis se generará con los parámetros de tu Perfil de Empresa."
                    )
                    if "uploader_key" not in st.session_state:
                        st.session_state["uploader_key"] = 1

                    archivos_manual = st.file_uploader(
                        "Subir pliegos PDF",
                        type="pdf",
                        accept_multiple_files=True,
                        key=f"pdf_uploader_{st.session_state['uploader_key']}",
                    )
                    cm1, cm2, _ = st.columns([1.6, 1.4, 4.0])
                    with cm1:
                        btn_analizar_manual = st.button("🧠 Generar y Guardar", type="primary", width="stretch")
                    with cm2:
                        if st.button("Limpiar adjuntos", width="stretch"):
                            st.session_state["uploader_key"] += 1
                            st.rerun()

                    if btn_analizar_manual:
                        if not archivos_manual:
                            st.warning("⚠️ Sube al menos un archivo PDF antes de generar el informe.")
                        else:
                            with st.spinner("🧠 Analizando pliegos con Gemini 2.5 Flash..."):
                                try:
                                    lista_manual = [(f.name, f.getvalue()) for f in archivos_manual]
                                    res_manual = ejecutar_analisis_ia(
                                        tenant_id,
                                        perfil_empresa,
                                        lista_manual,
                                        metadata_extra={"origen": "Carga manual"},
                                    )
                                    st.session_state["ultimo_informe"] = res_manual
                                    st.session_state["mostrar_creador_manual"] = False
                                    st.session_state["informe_abierto_id"] = res_manual["informe_id"]
                                    st.rerun()
                                except Exception as e:
                                    error_str = str(e)
                                    if "503" in error_str or "UNAVAILABLE" in error_str:
                                        st.error("❌ **Google Gemini Caído**: Inténtalo en unos minutos.")
                                    elif "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                                        st.error("❌ **Límite alcanzado**: Has agotado tu cuota de Gemini.")
                                    else:
                                        st.error(f"❌ Error interno al analizar el documento: {e}")

            informes_filtrados = list(biblioteca)
            if filtro_bib:
                q = normalizar(filtro_bib)
                informes_filtrados = [
                    inf for inf in informes_filtrados
                    if q in normalizar(
                        f"{inf.get('titulo', '')} {inf.get('organismo', '')} "
                        f"{inf.get('origen', '')} {' '.join(inf.get('documentos_usados', []))}"
                    )
                ]

            if orden_bib == "Mejor puntuación":
                informes_filtrados.sort(
                    key=lambda x: (extraer_nota_numerica(x.get("puntuacion", "")) or -1.0, x.get("fecha_iso", "")),
                    reverse=True,
                )
            elif orden_bib == "Título (A-Z)":
                informes_filtrados.sort(key=lambda x: normalizar(x.get("titulo", "")))
            else:
                informes_filtrados.sort(key=lambda x: x.get("fecha_iso", ""), reverse=True)

            st.markdown(
                f"<div class='nlm-section-label'>Mis informes ({len(informes_filtrados)})</div>",
                unsafe_allow_html=True,
            )

            if not informes_filtrados:
                if biblioteca:
                    st.info("No hay informes que coincidan con tu búsqueda.")
                else:
                    st.info(
                        "Tu biblioteca está vacía todavía. Genera cualquier análisis desde "
                        "**🔍 Búsqueda Licitaciones**, **📁 Archivo Licitaciones** o pulsa "
                        "**➕ Nuevo informe manual** arriba."
                    )
            else:
                num_cols = 3
                for fila_inicio in range(0, len(informes_filtrados), num_cols):
                    cols = st.columns(num_cols, gap="medium")
                    lote = informes_filtrados[fila_inicio : fila_inicio + num_cols]

                    for col, inf in zip(cols, lote):
                        inf_id = inf.get("id", f"idx_{fila_inicio}")
                        icono, badge_nota, bg_badge, fg_badge = obtener_icono_y_badge_informe(inf)
                        fecha_corta = formatear_fecha_corta_es(inf.get("fecha_iso"))
                        n_fuentes = int(inf.get("num_fuentes") or len(inf.get("documentos_usados") or []))
                        txt_fuentes = f"{n_fuentes} fuente" if n_fuentes == 1 else f"{n_fuentes} fuentes"
                        origen_txt = inf.get("origen", "")
                        meta_linea = f"{fecha_corta} · {txt_fuentes}"
                        if origen_txt and origen_txt != "Carga manual":
                            meta_linea += f" · {origen_txt}"

                        badge_html = (
                            f"<span class='nlm-score-badge' style='background:{bg_badge}; color:{fg_badge};'>"
                            f"{html.escape(badge_nota)}</span>"
                            if badge_nota
                            else ""
                        )

                        try:
                            pdf_tarjeta = obtener_pdf_informe(tenant_id, perfil_empresa, inf)
                        except Exception:
                            pdf_tarjeta = None

                        with col:
                            with st.container(border=True):
                                c_head, c_menu = st.columns([4.5, 1.1])
                                with c_head:
                                    st.markdown(
                                        f"<div class='nlm-card-head'>"
                                        f"<span class='nlm-icon'>{icono}</span>"
                                        f"{badge_html}</div>",
                                        unsafe_allow_html=True,
                                    )
                                with c_menu:
                                    with st.popover("⋮"):
                                        st.caption(inf.get("organismo") or inf.get("origen") or "Informe de Viabilidad")
                                        if inf.get("importe"):
                                            st.markdown(f"**Importe:** {inf['importe']}")
                                        if pdf_tarjeta:
                                            st.download_button(
                                                "📥 Descargar PDF",
                                                data=pdf_tarjeta,
                                                file_name=inf.get("nombre_pdf", "Informe_Viabilidad.pdf"),
                                                mime="application/pdf",
                                                key=f"pop_dl_{inf_id}",
                                                width="stretch",
                                            )
                                        if inf.get("enlace_oficial"):
                                            st.link_button("🔗 Abrir ficha oficial", inf["enlace_oficial"], width="stretch")
                                        if st.button("🗑️ Eliminar informe", key=f"pop_del_{inf_id}", width="stretch"):
                                            eliminar_informe_de_biblioteca(tenant_id, inf_id)
                                            st.rerun()

                                st.markdown(
                                    f"<div class='nlm-card-body'>"
                                    f"<div class='nlm-card-title' title='{html.escape(inf.get('titulo', ''))}'>"
                                    f"{html.escape(inf.get('titulo', 'Informe sin título'))}</div>"
                                    f"<div class='nlm-card-meta'>{html.escape(meta_linea)}</div>"
                                    f"</div>",
                                    unsafe_allow_html=True,
                                )

                                c_btn_open, c_btn_dl = st.columns([1.35, 1.0], gap="small")
                                with c_btn_open:
                                    if st.button("📖 Abrir", key=f"card_open_{inf_id}", width="stretch"):
                                        st.session_state["informe_abierto_id"] = inf_id
                                        st.rerun()
                                with c_btn_dl:
                                    if pdf_tarjeta:
                                        st.download_button(
                                            "📥 PDF",
                                            data=pdf_tarjeta,
                                            file_name=inf.get("nombre_pdf", "Informe_Viabilidad.pdf"),
                                            mime="application/pdf",
                                            key=f"card_dl_{inf_id}",
                                            width="stretch",
                                        )

    # ==========================================================================
    # --- VISTA 4: PERFIL DE EMPRESA (CONFIGURACIÓN SAAS SIN CÓDIGO) ---
    # ==========================================================================
    elif "Perfil" in opcion:
        mostrar_cabecera("Perfil de Empresa y Reglas de IA", "ajustes")
        st.write(
            f"Personaliza cómo la IA evalúa los pliegos y maqueta los PDFs en marca blanca para "
            f"**{perfil_empresa.get('nombre_empresa')}** (Versión actual: `v{perfil_empresa.get('version', 1)}`)."
        )

        tab_marca, tab_solv, tab_estrat, tab_ia = st.tabs(
            [
                "🎨 Identidad y Marca Blanca",
                "🏗️ ROLECE y Solvencia",
                "🎯 Estrategia, Líneas Rojas y Scoring",
                "✨ Autocompletar con IA",
            ]
        )

        # --- PESTAÑA A: IDENTIDAD Y MARCA BLANCA ---
        with tab_marca:
            c_m1, c_m2 = st.columns([2.2, 1.2])
            with c_m1:
                with st.form("form_identidad_marca"):
                    p_nombre = st.text_input(
                        "Nombre comercial de la empresa *",
                        value=perfil_empresa.get("nombre_empresa", ""),
                    )
                    p_color = st.color_picker(
                        "Color corporativo (se aplica a la app y a todos los PDFs):",
                        value=perfil_empresa.get("color_primario", "#002C5F"),
                    )
                    p_ambito = st.text_input(
                        "Ámbito geográfico de actuación:",
                        value=perfil_empresa.get("ambito_geografico", "España"),
                    )
                    p_desc = st.text_area(
                        "Descripción corporativa (capacidades, actividad y propuesta de valor):",
                        value=perfil_empresa.get("descripcion", ""),
                        height=130,
                    )
                    if st.form_submit_button("💾 Guardar Identidad y Marca", width="stretch"):
                        perfil_empresa["nombre_empresa"] = p_nombre.strip() or perfil_empresa["nombre_empresa"]
                        perfil_empresa["color_primario"] = p_color
                        perfil_empresa["ambito_geografico"] = p_ambito.strip()
                        perfil_empresa["descripcion"] = p_desc.strip()
                        guardar_perfil_empresa(tenant_id, perfil_empresa)
                        st.session_state["auth_user"]["org_nombre"] = perfil_empresa["nombre_empresa"]
                        st.success("✅ Identidad y color corporativo guardados.")
                        st.rerun()

            with c_m2:
                st.markdown("**🖼️ Logotipo corporativo (Marca Blanca)**")
                logo_act = obtener_ruta_logo_tenant(tenant_id)
                if logo_act:
                    st.image(logo_act, width=180)
                else:
                    st.info("Sin logotipo cargado. Los PDFs mostrarán el nombre de la empresa.")

                nuevo_logo = st.file_uploader(
                    "Subir nuevo logotipo (PNG o JPG):",
                    type=["png", "jpg", "jpeg"],
                    key="upload_logo_tenant",
                )
                if nuevo_logo and st.button("📤 Aplicar Logotipo", type="primary", width="stretch"):
                    guardar_logo_tenant(tenant_id, nuevo_logo)
                    st.success("✅ Logotipo actualizado para la app y los informes PDF.")
                    st.rerun()

        # --- PESTAÑA B: ROLECE, SOLVENCIA Y CERTIFICACIONES ---
        with tab_solv:
            with st.form("form_rolece_solvencia"):
                rolece_str = "; ".join(perfil_empresa.get("rolece") or [])
                p_rolece_in = st.text_area(
                    "Clasificaciones ROLECE vigentes (separadas por punto y coma o comas):",
                    value=rolece_str,
                    height=85,
                    placeholder="Ej: I-5-2; I-6-3; J-2-3; P-1-4; Q-1-4",
                )

                c_s1, c_s2 = st.columns([1.2, 2.0])
                with c_s1:
                    p_facturacion = st.number_input(
                        "Facturación anual media últimos 3 años (€):",
                        min_value=0,
                        step=100000,
                        value=int(perfil_empresa.get("facturacion_media_anual") or 0),
                        help="Permite a la IA comprobar automáticamente si cumplís la solvencia económica exigida.",
                    )
                with c_s2:
                    certs_actuales = perfil_empresa.get("certificaciones") or []
                    opciones_certs = list(dict.fromkeys(CERTIFICACIONES_CATALOGO + certs_actuales))
                    p_certs = st.multiselect(
                        "Certificaciones y habilitaciones vigentes:",
                        options=opciones_certs,
                        default=certs_actuales,
                    )

                p_certs_extra = st.text_input(
                    "Otras certificaciones / habilitaciones (separadas por comas):",
                    placeholder="Ej: REPRO, REA, Certificado F-Gas...",
                )
                p_exp = st.text_area(
                    "Experiencia acreditable y proyectos de referencia (últimos 3-5 años):",
                    value=perfil_empresa.get("experiencia_referencia", ""),
                    height=110,
                    placeholder="Resume tipologías de proyectos ejecutados, importes habituales y clientes...",
                )

                if st.form_submit_button("💾 Guardar Solvencia y ROLECE", width="stretch"):
                    cods_rolece = [
                        c.strip().upper()
                        for c in re.split(r"[;,\n]+", p_rolece_in)
                        if c.strip()
                    ]
                    extras = [c.strip() for c in p_certs_extra.split(",") if c.strip()]
                    perfil_empresa["rolece"] = list(dict.fromkeys(cods_rolece))
                    perfil_empresa["facturacion_media_anual"] = float(p_facturacion)
                    perfil_empresa["certificaciones"] = list(dict.fromkeys(p_certs + extras))
                    perfil_empresa["experiencia_referencia"] = p_exp.strip()
                    guardar_perfil_empresa(tenant_id, perfil_empresa)
                    st.success("✅ Clasificaciones ROLECE, facturación y certificaciones actualizadas.")
                    st.rerun()

        # --- PESTAÑA C: ESTRATEGIA, LÍNEAS ROJAS Y SCORING ---
        with tab_estrat:
            with st.form("form_estrategia_scoring"):
                p_obj_in = st.text_area(
                    "Objetivos estratégicos / líneas de negocio prioritarias (una por línea):",
                    value="\n".join(perfil_empresa.get("objetivos_estrategicos") or []),
                    height=130,
                )
                p_lr_in = st.text_area(
                    "🚨 Líneas Rojas / Deal-Breakers (una por línea — la IA emitirá alerta roja si aparecen en el pliego):",
                    value="\n".join(perfil_empresa.get("lineas_rojas") or []),
                    height=120,
                )

                st.markdown("**⚖️ Fórmula de Puntuación Ponderada (debe sumar 100%):**")
                pesos_act = perfil_empresa.get("pesos_scoring") or {}
                ps1, ps2, ps3, ps4 = st.columns(4)
                with ps1:
                    w_tec = st.slider("Encaje técnico (%)", 0, 100, int(pesos_act.get("encaje_tecnico", 40)), 5)
                with ps2:
                    w_sol = st.slider("Solvencia / ROLECE (%)", 0, 100, int(pesos_act.get("solvencia_rolece", 25)), 5)
                with ps3:
                    w_eco = st.slider("Atractivo económico (%)", 0, 100, int(pesos_act.get("volumen_economico", 20)), 5)
                with ps4:
                    w_rie = st.slider("Riesgo contractual (%)", 0, 100, int(pesos_act.get("riesgo_contractual", 15)), 5)

                suma_w = w_tec + w_sol + w_eco + w_rie
                if suma_w == 100:
                    st.caption("✅ Suma actual: **100%** (correcto)")
                else:
                    st.warning(f"⚠️ Los pesos suman **{suma_w}%** (lo ideal es 100%; si guardas así, se normalizarán automáticamente).")

                st.markdown("**📑 Módulos adicionales en el Informe y PDF:**")
                mc1, mc2 = st.columns(2)
                with mc1:
                    p_inc_desg = st.checkbox(
                        "Incluir desglose presupuestario (Instalaciones / Obra Civil / Servicios)",
                        value=bool(perfil_empresa.get("incluir_desglose_presupuesto", True)),
                    )
                with mc2:
                    p_inc_gar = st.checkbox(
                        "Incluir fila 1.9 de Garantías y Límites de Subcontratación",
                        value=bool(perfil_empresa.get("incluir_garantias_subcontratacion", False)),
                    )

                p_notas = st.text_area(
                    "Instrucciones particulares adicionales para el analista IA (opcional):",
                    value=perfil_empresa.get("notas_adicionales", ""),
                    height=80,
                    placeholder="Ej: Priorizar licitaciones con margen recurrente de mantenimiento superior a 2 años...",
                )

                if st.form_submit_button("💾 Guardar Estrategia y Scoring", width="stretch"):
                    perfil_empresa["objetivos_estrategicos"] = [
                        x.strip() for x in p_obj_in.splitlines() if x.strip()
                    ]
                    perfil_empresa["lineas_rojas"] = [
                        x.strip() for x in p_lr_in.splitlines() if x.strip()
                    ]
                    perfil_empresa["pesos_scoring"] = {
                        "encaje_tecnico": w_tec,
                        "solvencia_rolece": w_sol,
                        "volumen_economico": w_eco,
                        "riesgo_contractual": w_rie,
                    }
                    perfil_empresa["incluir_desglose_presupuesto"] = p_inc_desg
                    perfil_empresa["incluir_garantias_subcontratacion"] = p_inc_gar
                    perfil_empresa["notas_adicionales"] = p_notas.strip()
                    guardar_perfil_empresa(tenant_id, perfil_empresa)
                    st.success("✅ Estrategia, líneas rojas y pesos de scoring guardados.")
                    st.rerun()

            with st.expander("👁️ Ver vista previa del Prompt Dinámico generado para tu empresa"):
                st.code(construir_prompt_dinamico(perfil_empresa), language="markdown")

        # --- PESTAÑA D: ONBOARDING MÁGICO CON IA ---
        with tab_ia:
            st.markdown(
                "<h4 style='color: var(--brand-primary);'>✨ Autocompletar Perfil desde Documentos Corporativos</h4>",
                unsafe_allow_html=True,
            )
            st.write(
                "Sube el **certificado ROLECE**, el **dosier corporativo** o certificados ISO en PDF. "
                "Gemini extraerá automáticamente los datos y actualizará el perfil de tu empresa."
            )
            docs_onboarding = st.file_uploader(
                "Subir documentos de la empresa (PDF):",
                type="pdf",
                accept_multiple_files=True,
                key="upload_onboarding_pdfs",
            )
            actualizar_kw_auto = st.checkbox(
                "Añadir también las palabras clave sugeridas al Buscador de Licitaciones",
                value=True,
            )
            if st.button("🚀 Analizar y Autocompletar Perfil", type="primary"):
                if not docs_onboarding:
                    st.warning("⚠️ Sube al menos un PDF corporativo o certificado ROLECE.")
                else:
                    with st.spinner("🧠 Leyendo documentación corporativa con Gemini 2.5 Flash..."):
                        try:
                            lista_onb = [(f.name, f.getvalue()) for f in docs_onboarding]
                            nuevo_perfil, kws_sug = autocompletar_perfil_con_ia(lista_onb, perfil_empresa)
                            guardar_perfil_empresa(tenant_id, nuevo_perfil)
                            if actualizar_kw_auto and kws_sug:
                                cfg_act = cargar_configuracion(tenant_id)
                                kw_merged = list(dict.fromkeys((cfg_act.get("keywords") or []) + kws_sug))
                                guardar_configuracion(
                                    tenant_id,
                                    kw_merged,
                                    cfg_act.get("limite", 100000),
                                    datetime.now().date(),
                                    cfg_act.get("paginas", 15),
                                    cfg_act.get("fuentes", FUENTES_DEFAULT),
                                )
                                st.session_state.pop(f"kw_input_{tenant_id}", None)
                            st.success(
                                "✅ ¡Perfil de empresa autocompletado con éxito! "
                                "Revisa las pestañas anteriores para verificar los datos."
                            )
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ No se pudo autocompletar el perfil: {e}")
