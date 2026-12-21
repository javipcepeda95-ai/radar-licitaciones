import hmac
import html
import io
import json
import os
import re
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
st.set_page_config(page_title="Radar Pro Anerpro", page_icon="📡", layout="wide")

# ==============================================================================
# --- 2. CSS AVANZADO (DISEÑO CORPORATIVO LIMPIO Y SEGURO) ---
# ==============================================================================
st.markdown(
    """
    <style>
        :root { --coral-red: #FF4B4B; --anerpro-blue: #002C5F; --soft-bg: #F4F7FA; }

        /* Ocultar navegación y cabecera nativa de Streamlit */
        [data-testid="stSidebarNav"] { display: none !important; }
        [data-testid="stSidebarHeader"] { display: none !important; }

        /* Subir la cabecera del cuerpo principal */
        .block-container {
            padding-top: 3.0rem !important;
        }

        /* Estilo de Cabecera con SVG */
        .radar-header {
            display: flex;
            align-items: center;
            gap: 15px;
            margin-bottom: 20px;
            border-bottom: 1px solid #e6e9ef;
            padding-bottom: 14px;
        }

        .radar-title {
            font-size: 2.3rem;
            font-weight: 700;
            color: #31333F;
            margin: 0;
            line-height: 1.1;
        }

        /* Tarjetas de métricas limpias */
        [data-testid="stMetric"] {
            background-color: var(--soft-bg);
            border: 1px solid #e6ecf5;
            border-radius: 10px;
            padding: 12px 16px;
        }
        [data-testid="stMetricValue"] {
            color: var(--anerpro-blue);
            font-weight: 700;
        }

        /* --- BOTONES --- */
        .stButton button[kind="primary"], [data-testid="stFormSubmitButton"] button {
            background-color: var(--coral-red) !important;
            color: white !important;
            border: none !important;
            padding: 0.45rem 1rem !important;
            font-weight: 600 !important;
            border-radius: 8px !important;
            transition: opacity 0.2s ease;
        }
        .stButton button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] button:hover {
            opacity: 0.92;
        }

        /* Botón de Cerrar Sesión (Estilo Secundario en Sidebar) */
        [data-testid="stSidebar"] button[kind="secondary"] {
            border: 1px solid #ddd !important;
            color: #777 !important;
            background-color: transparent !important;
            border-radius: 8px !important;
            font-weight: 500 !important;
            transition: all 0.25s ease;
        }
        [data-testid="stSidebar"] button[kind="secondary"]:hover {
            border-color: var(--coral-red) !important;
            color: var(--coral-red) !important;
        }

        /* --- SIDEBAR Y MENÚ --- */
        [data-testid="stSidebar"] {
            background-color: #fcfcfc;
        }

        [data-testid="stSidebarContent"] {
            padding-top: 1.5rem !important;
        }

        .st-expander {
            margin-top: 0px !important;
        }
        .st-expanderContent {
            padding: 0px 5px !important;
        }
        div[data-testid="stRadio"] > div {
            gap: 0px !important;
        }

        [data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label {
            overflow: visible !important;
            padding: 5px 0px !important;
            display: flex !important;
            align-items: center !important;
            width: 100% !important;
        }
        [data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label p {
            font-size: 0.95rem !important;
            white-space: nowrap !important;
            margin-left: 6px !important;
            margin-bottom: 0px !important;
        }

        .st-expanderHeader {
            font-weight: bold !important;
            color: #31333F !important;
            border: 1px solid #f0f2f6 !important;
            border-radius: 8px !important;
            background-color: white !important;
        }

        /* --- BIBLIOTECA DE INFORMES (ESTÉTICA NOTEBOOKLM) --- */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #F6F7F9 !important;
            border: 1px solid #E7EBF0 !important;
            border-radius: 18px !important;
            padding: 14px 16px 12px 16px !important;
            transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease !important;
            margin-bottom: 10px !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:hover {
            transform: translateY(-2px);
            box-shadow: 0 8px 20px rgba(0, 44, 95, 0.08) !important;
            border-color: #CFD8E6 !important;
            background-color: #F2F5F9 !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] button[kind="secondary"] {
            background-color: rgba(255, 255, 255, 0.92) !important;
            border: 1px solid #DFE5EE !important;
            color: #2B3340 !important;
            border-radius: 10px !important;
            font-size: 0.85rem !important;
            font-weight: 600 !important;
            padding: 0.3rem 0.65rem !important;
            min-height: 34px !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] button[kind="secondary"]:hover {
            border-color: var(--anerpro-blue) !important;
            color: var(--anerpro-blue) !important;
            background-color: #FFFFFF !important;
        }
        .nlm-card-head {
            display: flex;
            align-items: center;
            gap: 10px;
            min-height: 40px;
        }
        .nlm-icon {
            font-size: 1.95rem;
            line-height: 1;
        }
        .nlm-score-badge {
            font-size: 0.76rem;
            font-weight: 700;
            padding: 3px 9px;
            border-radius: 999px;
            letter-spacing: 0.01em;
            white-space: nowrap;
        }
        .nlm-card-body {
            min-height: 82px;
            display: flex;
            flex-direction: column;
            justify-content: flex-end;
            margin: 8px 0 12px 0;
        }
        .nlm-card-title {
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
        }
        .nlm-card-meta {
            font-size: 0.81rem;
            color: #6B7280;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .nlm-section-label {
            font-size: 1.25rem;
            font-weight: 600;
            color: #1F242D;
            margin: 8px 0 14px 0;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# --- 3. CONSTANTES Y CONFIGURACIÓN GLOBAL ---
# ==============================================================================
URL_FEED_BASE = (
    "https://contrataciondelestado.es/sindicacion/sindicacion_643/"
    "licitacionesPerfilesContratanteCompleto3.atom"
)
URL_FEED_AGREGADAS = (
    "https://contrataciondelestado.es/sindicacion/sindicacion_1044/"
    "PlataformasAgregadasSinMenores.atom"
)
ARCHIVO_HISTORIAL = "historial_licitaciones.json"
ARCHIVO_INFORMES = "historial_informes.json"
CARPETA_INFORMES_PDF = "informes_guardados"
ARCHIVO_CONFIG = "config_busqueda.json"
MESES_CORTO_ES = (
    "ene", "feb", "mar", "abr", "may", "jun",
    "jul", "ago", "sept", "oct", "nov", "dic",
)

# ==============================================================================
# --- 3. CONSTANTES Y CONFIGURACIÓN GLOBAL ---
# ==============================================================================
URL_FEED_BASE = (
    "https://contrataciondelestado.es/sindicacion/sindicacion_643/"
    "licitacionesPerfilesContratanteCompleto3.atom"
)
URL_FEED_AGREGADAS = (
    "https://contrataciondelestado.es/sindicacion/sindicacion_1044/"
    "PlataformasAgregadasSinMenores.atom"
)
ARCHIVO_HISTORIAL = "historial_licitaciones.json"
ARCHIVO_CONFIG = "config_busqueda.json"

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
KEYWORDS_DEFAULT = [
    "Confederación", "Hidrográfica", "Canales", "energia", "nuclear", "hidrogeno",
    "eficiencia", "energetica", "energética", "cae", "biomasa", "biogas", "edar",
    "tratamiento", "agua", "automatizacion", "industria 4.0", "scada", "certificado",
    "autoconsumo", "plc", "desalinizacion", "desaladora", "ciclo del agua",
    "telecontrol", "digitalizacion industrial", "gemelo digital", "auditoria energetica",
    "PERTE",
]
PROMPT_MAESTRO = """
Actúa como un Analista Experto en Contratación Pública en España.

CONTEXTO DE LA EMPRESA (ANERPRO):
Somos una empresa EPCista, instaladora y de Servicios que trabaja en la industria y el sector terciario. Suministramos y montamos equipos a presión, instalaciones térmicas, ciclo del agua, MT/BT, y tenemos un equipo de automatización (Industria 4.0).
Nuestros objetivos estratégicos de Nuevo Negocio son: Tratamiento de Aguas (Control/Automatización), Centrales Hidráulicas, Biogás/Biometano, Hidrógeno, Energía Nuclear, Eficiencia Energética (CAE), naval, y Operación y Mantenimiento.

NUESTRAS CLASIFICACIONES ROLECE VIGENTES SON:
I-5-2; I-6-3; I-8-1; I-9-3; J-2-3; J-3-2; J-4-3; J-5-4; K-9-1; O-1-1; O-4-1; P-1-4; P-2-5; P-3-4; P-5-1; Q-1-4.

TAREAS A REALIZAR:
Lee con extrema atención los pliegos adjuntos (PCAP, PPT, Cuadro de Características, etc.) y genera el contenido para el "INFORME DE VIABILIDAD" dirigido a la Dirección de ANERPRO.

REGLAS ESTRICTAS:
1. Tono estrictamente corporativo, técnico y profesional. Sin saludos, introducciones ni despedidas.
2. En el apartado 1 (DATOS INICIALES), para CADA dato añade obligatoriamente entre paréntesis el documento y la página exacta de donde lo has extraído (Ej: PCAP - Pág 14). Si un dato no figura en los documentos adjuntos, indícalo explícitamente.
3. En el apartado 1.6 (Clasificación o Solvencia), cruza exactamente las clasificaciones exigidas con nuestro listado ROLECE vigente indicando claramente "¿Cumplimos?: SÍ" o "¿Cumplimos?: NO". Si NO cumplimos o no exigen clasificación, detalla los requisitos exactos de Solvencia Económica y Técnica alternativos que piden los pliegos.
4. En el apartado 2 (RESUMEN TÉCNICO EJECUTIVO), redacta en párrafos claros, directos y técnicos (extensión máxima equivalente a 1 página) los aspectos técnicos más importantes, poniendo especial atención en los alcances físicos y tecnológicos solicitados.
5. En el apartado 3 (ANÁLISIS DE NEGOCIO Y VIABILIDAD), incluye:
   - Desglose del presupuesto estimado en: Instalaciones, Obra Civil y Servicios/Mantenimiento (si los pliegos no detallan alguna parte, indícalo expresamente).
   - Pros y Contras: ventajas competitivas y riesgos reales (ej. penalizaciones abusivas, plazos ajustados, garantías, subcontratación).
   - Encaje Estratégico: valoración numérica del 1 al 10 ("X/10") basada en los objetivos estratégicos de ANERPRO y justificación ejecutiva.

DEVUELVE ÚNICA Y EXCLUSIVAMENTE UN OBJETO JSON VÁLIDO con esta estructura exacta (sin texto adicional ni bloques Markdown):

{
  "titulo_oferta": "Nombre exacto del expediente o proyecto",
  "datos_iniciales": [
    {"concepto": "1.1 Ubicación", "detalle": "Localidad y provincia (Documento - Pág X)"},
    {"concepto": "1.2 Expediente", "detalle": "Entidad licitante y número de expediente (Documento - Pág X)"},
    {"concepto": "1.3 Visita", "detalle": "¿Se requiere visita obligatoria? Lugar y fecha límite si la hay (Documento - Pág X)"},
    {"concepto": "1.4 Plazos", "detalle": "Fecha y hora límite de entrega de la oferta. Plazo de ejecución de la obra/servicio (Documento - Pág X)"},
    {"concepto": "1.5 Presupuesto", "detalle": "Importe de licitación - Base Imponible sin IVA (Documento - Pág X)"},
    {"concepto": "1.6 Clasificación o Solvencia", "detalle": "Clasificaciones exigidas, cruce con ROLECE vigente (¿Cumplimos? SÍ/NO) y requisitos exactos de Solvencia Económica y Técnica alternativos (Documento - Pág X)"},
    {"concepto": "1.7 Medios exigidos", "detalle": "Resumen de medios materiales y personales mínimos exigidos para la adscripción al contrato (Documento - Pág X)"},
    {"concepto": "1.8 Criterios de Adjudicación", "detalle": "Desglose en % o puntos: Fórmula económica, Memoria técnica sujeta a juicio de valor, Mejoras, etc. (Documento - Pág X)"}
  ],
  "resumen_tecnico": [
    "Párrafo 1: descripción clara y técnica del objeto y alcance físico principal...",
    "Párrafo 2: sistemas, equipos, instalaciones, control/automatización y requerimientos tecnológicos...",
    "Párrafo 3: condicionantes clave de ejecución, normativa, puesta en marcha o mantenimiento..."
  ],
  "desglose_presupuesto": [
    {"partida": "Instalaciones", "detalle": "Importe/porcentaje estimado según pliegos (Documento - Pág X) o 'No desglosado en los pliegos'"},
    {"partida": "Obra Civil", "detalle": "Importe/porcentaje estimado según pliegos (Documento - Pág X) o 'No desglosado en los pliegos'"},
    {"partida": "Servicios / Mantenimiento", "detalle": "Importe/porcentaje estimado según pliegos (Documento - Pág X) o 'No desglosado en los pliegos'"}
  ],
  "pros": ["Ventaja 1...", "Ventaja 2..."],
  "contras": ["Riesgo o penalización 1...", "Riesgo 2..."],
  "valoracion_puntuacion": "X/10",
  "valoracion_texto": "Justificación ejecutiva del encaje estratégico con los objetivos de ANERPRO."
}
"""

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
# --- 4. UTILIDADES DE INTERFAZ Y SEGURIDAD ---
# ==============================================================================
def obtener_secreto(clave):
    """Lee un secreto de Streamlit de forma segura sin romper la app si falta secrets.toml."""
    try:
        return st.secrets[clave]
    except Exception:
        return None


def mostrar_cabecera(titulo, tipo_icono="radar"):
    """Muestra la cabecera corporativa con icono SVG personalizado."""
    if tipo_icono == "lupa":
        svg_code = """<svg width="42" height="42" viewBox="0 0 24 24" fill="none" stroke="#31333F" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="11" cy="11" r="8"></circle>
            <line x1="21" y1="21" x2="16.65" y2="16.65" stroke="#FF4B4B" stroke-width="3"></line>
        </svg>"""
    elif tipo_icono == "carpeta":
        svg_code = """<svg width="42" height="42" viewBox="0 0 24 24" fill="none" stroke="#31333F" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path>
            <line x1="12" y1="11" x2="12" y2="17" stroke="#FF4B4B" stroke-width="2.5"></line>
            <line x1="9" y1="14" x2="15" y2="14" stroke="#FF4B4B" stroke-width="2.5"></line>
        </svg>"""
    elif tipo_icono == "documento":
        svg_code = """<svg width="42" height="42" viewBox="0 0 24 24" fill="none" stroke="#31333F" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
            <polyline points="14 2 14 8 20 8" stroke="#FF4B4B" stroke-width="2"></polyline>
            <line x1="16" y1="13" x2="8" y2="13" stroke="#FF4B4B" stroke-width="2.5"></line>
            <line x1="16" y1="17" x2="8" y2="17" stroke="#FF4B4B" stroke-width="2.5"></line>
        </svg>"""
    elif tipo_icono == "biblioteca":
        svg_code = """<svg width="42" height="42" viewBox="0 0 24 24" fill="none" stroke="#31333F" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="3" width="7" height="7" rx="1.8"></rect>
            <rect x="14" y="3" width="7" height="7" rx="1.8" stroke="#FF4B4B"></rect>
            <rect x="3" y="14" width="7" height="7" rx="1.8" stroke="#FF4B4B"></rect>
            <rect x="14" y="14" width="7" height="7" rx="1.8"></rect>
        </svg>"""
    else:
        svg_code = """<svg width="42" height="42" viewBox="0 0 24 24" fill="none" stroke="#31333F" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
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


def check_password():
    """Gestiona el acceso corporativo con manejo seguro de secretos."""
    if "password_correct" not in st.session_state:
        st.session_state["password_correct"] = False
    if st.session_state["password_correct"]:
        return True

    st.write("")
    st.write("")
    st.write("")

    _, col2, _ = st.columns([1.5, 1, 1.5])

    with col2:
        for logo_candidato in ("logo2.png", "logo2.jpg", "logo.png"):
            if os.path.exists(logo_candidato):
                _, mid_logo, _ = st.columns([1, 1.2, 1])
                with mid_logo:
                    st.image(logo_candidato, width="stretch")
                break

        st.markdown(
            "<h3 style='text-align: center; color: #31333F; margin-top: 10px;'>"
            "bib analista de licitaciones</h3>",
            unsafe_allow_html=True,
        )

        secret_pwd = obtener_secreto("PASSWORD_WEB")
        if not secret_pwd:
            st.error(
                "⚠️ No se encontró la clave `PASSWORD_WEB` en `.streamlit/secrets.toml` "
                "(o en los Secrets de Streamlit Cloud)."
            )
            return False

        with st.form("login_form"):
            pwd = st.text_input("Contraseña corporativa:", type="password")
            if st.form_submit_button("Entrar", width="stretch"):
                if hmac.compare_digest(str(pwd), str(secret_pwd)):
                    st.session_state["password_correct"] = True
                    st.rerun()
                else:
                    st.error("❌ Contraseña incorrecta")
    return False


# ==============================================================================
# --- 5. FUNCIONES DE EXTRACCIÓN, LIMPIEZA Y MEMORIA ---
# ==============================================================================
def cargar_configuracion():
    """Carga los filtros persistentes desde disco."""
    defaults = {
        "keywords": KEYWORDS_DEFAULT,
        "limite": 200000,
        "fecha_minima": datetime.now().strftime("%Y-%m-%d"),
        "paginas": 15,
        "fuentes": FUENTES_DEFAULT,
    }
    if os.path.exists(ARCHIVO_CONFIG):
        try:
            with open(ARCHIVO_CONFIG, "r", encoding="utf-8") as f:
                data = json.load(f)
                defaults.update(data)
        except Exception:
            pass
    # Migrar la antigua opción global si existía en config_busqueda.json
    fuentes_raw = defaults.get("fuentes", FUENTES_DEFAULT)
    fuentes_expandidas = []
    for f in fuentes_raw:
        if f == "🗺️ Resto de CC.AA. Agregadas":
            fuentes_expandidas.extend(
                [opt for opt in MAPA_ORIGEN_AGREGADAS if opt != FUENTE_ANDALUCIA]
            )
        elif f in FUENTES_OPCIONES:
            fuentes_expandidas.append(f)
    # Eliminar duplicados preservando el orden
    fuentes_validas = list(dict.fromkeys(fuentes_expandidas))
    defaults["fuentes"] = fuentes_validas or FUENTES_DEFAULT
    return defaults


def guardar_configuracion(keywords, limite, fecha_min, paginas, fuentes):
    """Guarda los filtros del usuario en archivo JSON."""
    try:
        with open(ARCHIVO_CONFIG, "w", encoding="utf-8") as f:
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


def normalizar(texto):
    """Convierte a minúsculas y elimina tildes/diacríticos para búsqueda consistente."""
    if not texto:
        return ""
    return "".join(
        c for c in unicodedata.normalize("NFD", str(texto).lower())
        if unicodedata.category(c) != "Mn"
    )


def compilar_patrones_keywords(keywords):
    """
    Compila expresiones regulares optimizadas por palabra clave:
    - Siglas o términos muy cortos (<= 3 letras, ej. 'cae', 'plc'): exige palabra completa
      (o plural opcional con 's') para evitar falsos positivos como 'caer' o 'recae'.
    - Términos más largos: exige frontera al inicio para evitar coincidencias en medio de otra palabra.
    """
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
    """
    Convierte cadenas monetarias en formato español o internacional a float de forma precisa.
    Corrige el error clásico donde '250.000' se interpretaba como 250.0 en lugar de 250000.0.
    """
    if cadena is None:
        return None
    limpia = "".join(c for c in str(cadena) if c.isdigit() or c in ".,")
    if not limpia:
        return None

    try:
        # Caso 1: Tiene punto y coma -> determinar cuál va al final como separador decimal
        if "." in limpia and "," in limpia:
            if limpia.rfind(",") > limpia.rfind("."):
                limpia = limpia.replace(".", "").replace(",", ".")
            else:
                limpia = limpia.replace(",", "")
        # Caso 2: Solo comas
        elif "," in limpia:
            partes = limpia.split(",")
            if len(partes) == 2 and len(partes[1]) in (1, 2):
                limpia = limpia.replace(",", ".")
            else:
                limpia = limpia.replace(",", "")
        # Caso 3: Solo puntos -> distinguir miles ('250.000' o '1.250.000') de decimales ('250000.50')
        elif "." in limpia:
            partes = limpia.split(".")
            if len(partes) > 2 or (len(partes) == 2 and len(partes[1]) == 3):
                limpia = limpia.replace(".", "")
        return float(limpia)
    except ValueError:
        return None


def formatear_moneda(valor):
    """Formatea un valor numérico o cadena al formato estándar español (ej. 250.000,00 €)."""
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


def extraer_organismo(entry, resumen, meta_xml=None):
    """Extrae el órgano de contratación desde el XML CODICE, el resumen o los metadatos Atom."""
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
    """Extrae el presupuesto numérico en euros desde el XML CODICE o el resumen."""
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
    """
    Determina el estado oficial del expediente en PLACE:
    - 'PUB': Publicada (abierta en plazo de presentación de ofertas).
    - 'EV': Evaluación / pendiente de adjudicación.
    - 'ADJ': Adjudicada / parcialmente adjudicada.
    - 'RES': Resuelta / formalizada.
    - 'ANUL': Anulada / desierta / desistida.
    - 'PRE': Anuncio previo.
    """
    meta = meta_xml or {}
    codigo_xml = (meta.get("estado_codigo") or "").strip().upper()
    if codigo_xml:
        return codigo_xml

    # Respaldo 1: extraer desde el texto del resumen ("Estado: ...")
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

    # Respaldo 2: buscar el código CODICE dentro de los atributos parseados del entry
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
    # Prioridad 1: fecha exacta de presentación de ofertas del XML CODICE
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
        fecha_obj = datetime.strptime(fecha_str, "%d/%m/%Y").date()
        return fecha_obj >= ref
    except Exception:
        return True


def cargar_historial():
    """Carga el historial de licitaciones desde archivo JSON."""
    if os.path.exists(ARCHIVO_HISTORIAL):
        try:
            with open(ARCHIVO_HISTORIAL, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []
    return []


def guardar_historial(lista_ofertas):
    """Persiste el historial de licitaciones en disco."""
    with open(ARCHIVO_HISTORIAL, "w", encoding="utf-8") as f:
        json.dump(lista_ofertas, f, indent=4, ensure_ascii=False)


def cargar_biblioteca_informes():
    """Carga el histórico de informes de viabilidad guardados en disco."""
    if os.path.exists(ARCHIVO_INFORMES):
        try:
            with open(ARCHIVO_INFORMES, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []
    return []


def guardar_biblioteca_informes(lista_informes):
    """Persiste el índice JSON de informes de viabilidad en disco."""
    with open(ARCHIVO_INFORMES, "w", encoding="utf-8") as f:
        json.dump(lista_informes, f, indent=4, ensure_ascii=False)


def guardar_informe_en_biblioteca(resultado, metadata=None):
    """
    Registra automáticamente un informe recién generado en la Biblioteca de Informes
    (guardando sus datos estructurados en JSON y su PDF en disco).
    """
    meta = metadata or {}
    datos = resultado.get("datos") or {}
    docs_usados = resultado.get("documentos_usados") or []
    informe_id = f"inf_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"

    os.makedirs(CARPETA_INFORMES_PDF, exist_ok=True)
    ruta_pdf = os.path.join(CARPETA_INFORMES_PDF, f"{informe_id}.pdf")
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
        "documentos_usados": docs_usados,
        "num_fuentes": len(docs_usados),
        "nombre_pdf": resultado.get("nombre_pdf") or f"{informe_id}.pdf",
        "ruta_pdf": ruta_pdf,
        "datos": datos,
    }

    biblioteca = cargar_biblioteca_informes()
    biblioteca.insert(0, registro)
    guardar_biblioteca_informes(biblioteca)
    return registro


def eliminar_informe_de_biblioteca(informe_id):
    """Elimina un informe del índice JSON y borra su PDF asociado en disco si existe."""
    biblioteca = cargar_biblioteca_informes()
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
    guardar_biblioteca_informes(nueva_lista)


def obtener_pdf_informe(registro):
    """
    Devuelve los bytes del PDF de un informe guardado.
    Si el archivo físico no existiese, lo recompila automáticamente desde los datos JSON.
    """
    ruta = registro.get("ruta_pdf") or ""
    if ruta and os.path.exists(ruta):
        try:
            with open(ruta, "rb") as f:
                return f.read()
        except Exception:
            pass

    datos = registro.get("datos") or {}
    pdf_bytes = construir_pdf_informe(datos)
    if ruta:
        try:
            os.makedirs(os.path.dirname(ruta) or CARPETA_INFORMES_PDF, exist_ok=True)
            with open(ruta, "wb") as f:
                f.write(pdf_bytes)
        except Exception:
            pass
    return pdf_bytes


def formatear_fecha_corta_es(fecha_iso):
    """Convierte una fecha ISO en formato compacto tipo NotebookLM (ej. '21 dic 2026')."""
    try:
        dt = datetime.fromisoformat(str(fecha_iso))
        return f"{dt.day} {MESES_CORTO_ES[dt.month - 1]} {dt.year}"
    except Exception:
        return "Fecha desconocida"


def extraer_nota_numerica(puntuacion_str):
    """Extrae la calificación numérica sobre 10 (float) desde cadenas como '8/10' o '7,5 / 10'."""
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
    """Asigna un icono temático estilo NotebookLM y los colores de la insignia de puntuación."""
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
    elif any(k in texto for k in ("scada", "plc", "automatiz", "telecontrol", "digitaliz", "industria 4.0", "gemelo")):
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
    return meta_por_clave


def clasificar_tipo_documento(tag_name, nombre=""):
    """Clasifica un documento adjunto del XML o HTML en PCAP, PPT, Anexo o Documento."""
    t = (tag_name or "").lower()
    n = normalizar(nombre or "")
    if "legaldocument" in t or any(k in n for k in ("pcap", "clausulas administrativas", "administrativ", "cuadro de caracteristicas")):
        return "PCAP"
    if "technicaldocument" in t or any(k in n for k in ("ppt", "prescripciones tecnicas", "pliego tecnico", "memoria tecnica")):
        return "PPT"
    if "additionaldocument" in t or any(k in n for k in ("anexo", "presupuesto", "mediciones", "planos", "memoria")):
        return "Anexo / Adicional"
    return "Documento"


def _extraer_contexto_enlace(html_txt, pos_inicio):
    """
    Recupera el título real de un documento cuando el botón <a> solo dice 'Descargar'
    (como ocurre en la Comunidad de Madrid y otros portales autonómicos), leyendo
    el texto visible inmediatamente anterior dentro del mismo bloque HTML.
    """
    ventana = html_txt[max(0, pos_inicio - 700) : pos_inicio]
    # Recortar al inicio del elemento contenedor más cercano (<li>, <tr>, encabezado, etc.)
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
    # Quitar coletillas de tamaño o etiquetas residuales de otros enlaces cercanos
    texto = re.sub(r"\b\d+(?:[.,]\d+)?\s*(?:KB|MB|GB|B)\b", "", texto, flags=re.IGNORECASE).strip(" ·-•|:")
    return texto[-140:].strip() if texto else ""


def descubrir_documentos_desde_enlace(url_licitacion, timeout=18):
    """
    Plan B automático: inspecciona la ficha web oficial para localizar enlaces de descarga
    de pliegos (compatible con PLACE, Comunidad de Madrid '/media/.../download',
    Drupal '/sites/default/files/' y portales autonómicos con botones 'Descargar').
    Devuelve (lista_documentos, mensaje_error_o_None).
    """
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
        # Descartar recursos técnicos, fichas de impresión o metadatos no-pliego
        if url_low.endswith((".xml", ".xsd", ".xsl", ".css", ".js", ".png", ".jpg", ".jpeg", ".svg", ".ico")):
            continue
        if "/print/pdf/node/" in url_low:
            continue

        etiqueta = re.sub(r"<[^>]+>", " ", texto_inner)
        etiqueta = re.sub(r"\s+", " ", html.unescape(etiqueta)).strip()
        etiq_sin_peso = re.sub(
            r"\b\d+(?:[.,]\d+)?\s*(?:KB|MB|GB|B)\b", "", etiqueta, flags=re.IGNORECASE
        ).strip()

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

        # Detección de enlaces directos de descarga en PLACE, Madrid y otros portales
        es_madrid_media = bool(re.search(r"/media/\d+/download(?:\b|/|\?)", url_low))
        es_madrid_zip = "/generate-zip/" in url_low
        es_place_doc = ("getdocumentbyidservlet" in url_low) or ("docacccmpnt" in url_low)
        es_archivo_directo = bool(re.search(r"\.(?:pdf|zip)(?:\?|$)", url_low)) or (
            "/sites/default/files/" in url_low and not url_low.endswith((".html", ".htm"))
        )
        es_url_descarga_generica = any(
            k in url_low
            for k in (
                "/download",
                "descarga",
                "descargardocumento",
                "verdocumento",
                "obtenerdocumento",
                "documento",
                "fichero",
                "archivo",
                "adjunto",
            )
        )
        tiene_pista_pliego = any(
            k in texto_combinado
            for k in (
                "pcap",
                "ppt",
                "pliego",
                "anexo",
                "cuadro de caracteristicas",
                "memoria",
                "presupuesto",
                "modelo",
                "proposicion",
                "rectificado",
                "condiciones",
                "resolucion",
                "anuncio",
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

        # Evitar enlaces genéricos de pie de página (guías, accesibilidad, cookies)
        if any(
            ruido in texto_combinado
            for ruido in ("accesibilidad", "aviso legal", "politica de privacidad", "cookies", "manual de usuario")
        ):
            continue

        vistos.add(url_abs)

        # Elegir el nombre más descriptivo disponible para el usuario y para Gemini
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

    # Si no se hallaron archivos individuales pero sí enlaces ZIP globales (ej. "Descargar todos los archivos"), usarlos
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
    """
    Descarga en memoria los documentos seleccionados de una licitación.
    - Detecta PDFs reales por firma binaria (%PDF) aunque la URL no termine en .pdf.
    - Descomprime automáticamente archivos .zip para extraer los PDFs internos.
    - Aplica límites de tamaño para proteger la memoria y la cuota de IA.
    Devuelve (lista_pdfs, avisos) donde lista_pdfs es [(nombre_pdf, bytes_pdf), ...].
    """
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
                    f"Se omitió '{nombre_base}' porque se alcanzó el límite máximo de {MAX_MB_TOTAL} MB por análisis."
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
                        f"'{nombre_base}' supera los {MAX_MB_POR_ARCHIVO} MB (posibles planos pesados) y se omitió automáticamente."
                    )
                    continue

                contenido = buf.getvalue()
                if not contenido:
                    avisos.append(f"'{nombre_base}' devolvió un archivo vacío.")
                    continue

                nombre_real = _extraer_nombre_cabecera(resp, nombre_base)
                prefijo_tipo = sanitizar_nombre_archivo(tipo, max_len=15).upper()

                # Caso 1: PDF directo (firma binaria %PDF)
                if contenido[:8].lstrip().startswith(b"%PDF"):
                    if bytes_acumulados + len(contenido) > max_total:
                        avisos.append(
                            f"'{nombre_real}' se omitió para no superar el límite conjunto de {MAX_MB_TOTAL} MB."
                        )
                        continue
                    slug_doc = sanitizar_nombre_archivo(re.sub(r"\.pdf$", "", nombre_real, flags=re.I), max_len=55)
                    nombre_pdf = f"{prefijo_tipo}_{slug_doc}.pdf"
                    pdfs_descargados.append((nombre_pdf, contenido))
                    bytes_acumulados += len(contenido)

                # Caso 2: Archivo ZIP -> extraer PDFs internos válidos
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
                                        f"Dentro del ZIP '{nombre_real}', '{os.path.basename(zname)}' supera {MAX_MB_POR_ARCHIVO} MB y se omitió."
                                    )
                                    continue
                                data_interna = zf.read(info_zip)
                                if not data_interna[:8].lstrip().startswith(b"%PDF"):
                                    continue
                                if bytes_acumulados + len(data_interna) > max_total:
                                    avisos.append(
                                        f"Límite de {MAX_MB_TOTAL} MB alcanzado al extraer '{os.path.basename(zname)}' del ZIP."
                                    )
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
                        avisos.append(f"El ZIP '{nombre_real}' no contenía pliegos en formato PDF utilizables.")

                # Caso 3: El enlace devuelve HTML u otro formato no-PDF
                else:
                    ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip()
                    avisos.append(
                        f"'{nombre_base}' devolvió formato '{ctype or 'desconocido'}' en lugar de PDF "
                        "(posible visor web del portal; puedes descargarlo manualmente desde el enlace)."
                    )
            except Exception as ex:
                avisos.append(f"No se pudo descargar '{nombre_base}': {ex}")

    return pdfs_descargados, avisos

def ejecutar_analisis_ia(archivos_pdf, contexto_licitacion="", metadata_extra=None):
    """
    Sube una lista de PDFs [(nombre_archivo, bytes_pdf), ...] a Gemini 2.5 Flash,
    genera el Informe de Viabilidad estructurado, compila el PDF corporativo
    y lo archiva automáticamente en la Biblioteca de Informes.
    Limpia siempre los archivos locales temporales y remotos de Google.
    """
    api_key = obtener_secreto("GEMINI_API_KEY")
    if not api_key or api_key == "TU_CLAVE_API_DE_GEMINI_AQUI":
        raise ValueError(
            "Falta configurar una clave válida `GEMINI_API_KEY` en `.streamlit/secrets.toml`."
        )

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

            prompt_completo = PROMPT_MAESTRO
            if contexto_licitacion:
                prompt_completo = (
                    f"{PROMPT_MAESTRO}\n\n"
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
                        contents=[prompt_completo] + docs_ia,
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
            pdf_bytes = construir_pdf_informe(datos)
            slug = sanitizar_nombre_archivo(datos.get("titulo_oferta", ""))
            nombre_pdf = f"Informe_Viabilidad_{datetime.now().strftime('%Y%m%d')}_{slug}.pdf"

            resultado = {
                "datos": datos,
                "pdf_bytes": pdf_bytes,
                "nombre_pdf": nombre_pdf,
                "documentos_usados": [n for n, _ in archivos_pdf],
            }
            registro_bib = guardar_informe_en_biblioteca(resultado, metadata=metadata_extra)
            resultado["informe_id"] = registro_bib["id"]
            return resultado
    finally:
        aviso_estado.empty()
        for doc in docs_ia:
            try:
                client.files.delete(name=doc.name)
            except Exception:
                pass


def preparar_dataframe_vista(lista_ofertas):
    """
    Construye un DataFrame limpio para st.dataframe y exportación a Excel,
    resumiendo los documentos adjuntos en la columna 'Pliegos' y ocultando la lista bruta.
    """
    filas_limpias = []
    for o in lista_ofertas:
        docs = o.get("Documentos", [])
        n_docs = len(docs) if isinstance(docs, list) else 0
        etiqueta_docs = f"{n_docs} adj." if n_docs > 0 else "En enlace"
        filas_limpias.append(
            {
                "Origen": o.get("Origen") or "Estado (PLACE)",
                "Publicado": o.get("Publicado", ""),
                "Organismo": o.get("Organismo", ""),
                "Título": o.get("Título", ""),
                "Importe": o.get("Importe", ""),
                "Fin Plazo": o.get("Fin Plazo", ""),
                "Pliegos": etiqueta_docs,
                "Palabras Detectadas": o.get("Palabras Detectadas", ""),
                "Enlace Oficial": o.get("Enlace Oficial", ""),
            }
        )
    return pd.DataFrame(filas_limpias)


def renderizar_panel_analisis_rapido(ofertas_lista, key_prefix):
    """
    Panel integrado debajo de las tablas de Búsqueda y Archivo que permite:
    1. Elegir una licitación interesante.
    2. Ver y marcar los pliegos detectados automáticamente (PCAP, PPT, Anexos).
    3. Añadir PDFs extra opcionales (modo híbrido / Plan B).
    4. Descargar los pliegos y generar el Informe de Viabilidad en un solo clic.
    """
    if not ofertas_lista:
        return

    st.markdown("---")
    st.markdown(
        "<h4 style='color: var(--anerpro-blue); margin-bottom: 6px;'>"
        "⚡ Análisis Rápido con IA (Descarga Automática de Pliegos)</h4>",
        unsafe_allow_html=True,
    )
    st.caption(
        "Selecciona una licitación de la tabla superior para descargar sus pliegos automáticamente "
        "y generar el Informe de Viabilidad sin salir de esta pantalla."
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

    # Resumen rápido de la licitación seleccionada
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

    # Documentos detectados (desde el XML o descubiertos bajo demanda en la web)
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
                        # Actualizar también en historial si existe
                        hist_actual = cargar_historial()
                        actualizado = False
                        for item in hist_actual:
                            if item.get("Enlace Oficial") == enlace:
                                item["Documentos"] = docs_web
                                actualizado = True
                        if actualizado:
                            guardar_historial(hist_actual)
                        st.success(f"✅ Se detectaron {len(docs_web)} documentos en la ficha oficial.")
                        st.rerun()
                    elif err_web:
                        st.warning(
                            f"⚠️ {err_web} Puedes abrir la ficha oficial arriba y adjuntar los PDFs abajo."
                        )
                    else:
                        st.warning(
                            "No se detectaron enlaces directos descargables en esa ficha "
                            "(algunos portales cargan los documentos mediante JavaScript o sesión). "
                            "Puedes abrir la ficha oficial arriba y adjuntar los PDFs abajo."
                        )

    docs_marcados = []
    if docs_disponibles:
        st.markdown("**📄 Documentos detectados para descarga automática:**")
        for j, d in enumerate(docs_disponibles):
            tipo = d.get("tipo", "Documento")
            nombre = d.get("nombre", f"Documento {j + 1}")
            nombre_norm = normalizar(nombre)
            # Marcar por defecto PCAP, PPT y anexos relevantes (evitando planos y modelos Word/Excel por defecto)
            es_secundario = any(
                k in nombre_norm for k in ("plano", "modelo proposicion", "proposicion economica", "anuncio", "acta")
            )
            marcado_def = (tipo in ("PCAP", "PPT")) or (not es_secundario and j < 4)
            chk = st.checkbox(
                f"[{tipo}] {nombre}",
                value=marcado_def,
                key=f"{key_prefix}_doc_{idx_sel}_{j}_{hash(d.get('url', '')) % 100000}",
            )
            if chk:
                docs_marcados.append(d)
    else:
        st.info(
            "Esta licitación no incluye enlaces directos a pliegos en el XML. "
            "Puedes pulsar **'Buscar pliegos en la página oficial'** o subir los PDFs en el desplegable inferior."
        )

    # Modo híbrido / Plan B: permitir adjuntar PDFs locales adicionales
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
            st.warning("⚠️ Marca al menos un documento automático o adjunta algún PDF manual para generar el informe.")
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
                    "❌ Ninguno de los enlaces seleccionados devolvió un PDF válido para analizar. "
                    "Abre la ficha oficial, descarga los pliegos y súbelos en el desplegable de arriba."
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
                with st.spinner("🧠 Analizando pliegos y redactando Informe de Viabilidad con Gemini 2.5 Flash..."):
                    try:
                        meta_exp = {
                            "titulo": oferta.get("Título", ""),
                            "organismo": oferta.get("Organismo", ""),
                            "origen": oferta.get("Origen", ""),
                            "importe": oferta.get("Importe", ""),
                            "enlace_oficial": enlace,
                        }
                        resultado = ejecutar_analisis_ia(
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
                            st.error(
                                "❌ **Google Gemini Caído**: Los servidores están sufriendo una "
                                "caída temporal. Inténtalo de nuevo en unos minutos."
                            )
                        elif "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                            st.error(
                                "❌ **Límite alcanzado**: Has agotado tu cuota de Gemini. "
                                "Revisa Google AI Studio."
                            )
                        else:
                            st.error(f"❌ Error interno al generar el informe: {e}")

    if f"ultimo_informe_{key_prefix}" in st.session_state:
        info = st.session_state[f"ultimo_informe_{key_prefix}"]
        renderizar_informe_pantalla(
            info["datos"],
            info["pdf_bytes"],
            info["nombre_pdf"],
            key_suffix=key_prefix,
            documentos_usados=info.get("documentos_usados"),
        )


def detectar_origen_agregada(link_oficial, meta_xml, organismo="", resumen=""):
    """
    Identifica la comunidad autónoma / plataforma de origen de una licitación
    procedente del canal oficial de plataformas agregadas (sindicacion_1044).
    """
    meta = meta_xml or {}
    uris = f"{link_oficial or ''} {meta.get('perfil_uri') or ''}".lower()
    nuts = (meta.get("subentidad_codigo") or "").upper()
    texto_entidad = normalizar(
        f"{meta.get('entidad_padre_xml') or ''} {meta.get('organismo_xml') or ''} "
        f"{organismo or ''} {meta.get('subentidad_nombre') or ''}"
    )
    res_norm = normalizar(resumen or "")

    # 1. Junta de Andalucía (URL oficial, código NUTS ES61* o mención institucional)
    if (
        "juntadeandalucia.es" in uris
        or nuts.startswith("ES61")
        or any(
            k in texto_entidad
            for k in ("junta de andalucia", "andalucia", "andaluza", "andaluz")
        )
        or "junta de andalucia" in res_norm
    ):
        return "Junta de Andalucía"

    # 2. Resto de plataformas autonómicas agregadas en PLACE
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
    if (
        "navarra.es" in uris
        or nuts.startswith("ES22")
        or "navarra" in texto_entidad
    ):
        return "Navarra"
    if (
        "larioja.org" in uris
        or nuts.startswith("ES23")
        or "la rioja" in texto_entidad
    ):
        return "La Rioja"

    return "CC.AA. Agregada"


def descargar_pagina_feed(session, url, timeout=20):
    """
    Descarga una página del feed Atom y devuelve (feed_parseado, metadatos_xml).
    Si el dominio principal falla puntualmente, reintenta en el dominio espejo oficial.
    """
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


def extraer_json_limpio(texto_respuesta):
    """Extrae y decodifica un objeto JSON incluso si el modelo añade texto o bloques Markdown."""
    limpio = (texto_respuesta or "").strip()
    limpio = re.sub(r"^```(?:json)?\s*", "", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"\s*```$", "", limpio)

    try:
        return json.loads(limpio)
    except json.JSONDecodeError:
        inicio = limpio.find("{")
        fin = limpio.rfind("}")
        if inicio != -1 and fin != -1 and fin > inicio:
            return json.loads(limpio[inicio : fin + 1])
        raise ValueError("La IA no devolvió un JSON válido.")


def sanitizar_nombre_archivo(texto, max_len=45):
    """Convierte un título de oferta en un nombre de archivo seguro para Windows/Mac/Linux."""
    base = normalizar(texto or "Licitacion")
    base = re.sub(r"[^a-z0-9]+", "_", base).strip("_")
    return (base[:max_len] or "Licitacion").strip("_")


def normalizar_parrafos_resumen(datos):
    """Devuelve el resumen técnico ejecutivo como lista limpia de párrafos."""
    raw = datos.get("resumen_tecnico")
    if isinstance(raw, list) and raw:
        return [str(p).strip() for p in raw if str(p).strip()]
    if isinstance(raw, str) and raw.strip():
        return [p.strip() for p in re.split(r"\n+", raw) if p.strip()]
    # Compatibilidad con informes previos que usaban 'alcance'
    return [str(i).strip() for i in datos.get("alcance", []) if str(i).strip()]


def normalizar_desglose_presupuesto(datos):
    """Normaliza el desglose presupuestario a una lista de pares (partida, detalle)."""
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


def construir_pdf_informe(datos):
    """Genera el PDF corporativo escapando correctamente HTML/XML para evitar fallos en xhtml2pdf."""
    esc = lambda s: html.escape(str(s or ""))

    html_filas_tabla = "".join(
        f"<tr><td><strong>{esc(fila.get('concepto', ''))}</strong></td>"
        f"<td>{esc(fila.get('detalle', ''))}</td></tr>\n"
        for fila in datos.get("datos_iniciales", [])
    )
    parrafos_tecnicos = normalizar_parrafos_resumen(datos)
    html_resumen_tecnico = "".join(
        f'<p class="parrafo-tecnico">{esc(p)}</p>\n' for p in parrafos_tecnicos
    )

    filas_desglose = normalizar_desglose_presupuesto(datos)
    if filas_desglose:
        html_filas_desglose = "".join(
            f"<tr><td><strong>{esc(partida)}</strong></td><td>{esc(detalle)}</td></tr>\n"
            for partida, detalle in filas_desglose
        )
        html_desglose = f"""
        <div class="subseccion">3.1 Desglose del Presupuesto Estimado</div>
        <table>
            <tr><th width="28%">PARTIDA</th><th>ESTIMACIÓN / DETALLE</th></tr>
            {html_filas_desglose}
        </table>
        """
    else:
        html_desglose = (
            '<div class="subseccion">3.1 Desglose del Presupuesto Estimado</div>'
            '<p class="texto-justificado">Los pliegos no detallan desglose por partidas.</p>'
        )

    html_pros = "".join(f"<li>{esc(i)}</li>" for i in datos.get("pros", []))
    html_contras = "".join(f"<li>{esc(i)}</li>" for i in datos.get("contras", []))

    ruta_logo = os.path.abspath("logo.png")
    etiqueta_logo = f'<img src="{esc(ruta_logo)}" height="25" />' if os.path.exists(ruta_logo) else ""

    html_final = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="UTF-8">
    <style>
        @page {{
            size: A4;
            margin-top: 3.2cm;
            margin-bottom: 2.3cm;
            margin-left: 1.5cm;
            margin-right: 1.5cm;

            @frame header_frame {{
                -pdf-frame-content: header_content;
                top: 1cm;
                margin-left: 1.5cm;
                margin-right: 1.5cm;
                height: 1.5cm;
            }}

            @frame footer_frame {{
                -pdf-frame-content: footer_content;
                bottom: 1cm;
                margin-left: 1.5cm;
                margin-right: 1.5cm;
                height: 1cm;
            }}
        }}

        body {{ font-family: "Aptos", Helvetica, Arial, sans-serif; font-size: 11pt; color: #333333; }}
        #header_content {{ text-align: right; }}
        #footer_content {{ text-align: right; font-size: 9.5pt; color: #888888; }}

        .titulo-principal {{
            text-align: center; color: #002C5F; font-size: 15pt; font-weight: bold;
            border-bottom: 1.5pt solid #002C5F; padding-bottom: 5pt; margin-bottom: 16pt;
            text-transform: uppercase;
        }}
        .seccion {{
            background-color: #F0F4F8; color: #002C5F; padding: 5pt 8pt; font-size: 12.5pt;
            font-weight: bold; border-left: 3px solid #002C5F; margin-top: 14pt;
            margin-bottom: 8pt; text-transform: uppercase;
        }}
        .subseccion {{
            color: #002C5F; font-size: 11.5pt; font-weight: bold;
            margin-top: 10pt; margin-bottom: 6pt;
        }}
        table {{ width: 100%; border-collapse: collapse; margin-bottom: 12pt; }}
        th {{ background-color: #002C5F; color: white; padding: 6pt 8pt; text-align: left; font-size: 10.5pt; }}
        td {{ padding: 6pt 8pt; border-bottom: 1pt solid #DDDDDD; font-size: 10.5pt; vertical-align: top; line-height: 1.35; }}
        tr:nth-child(even) {{ background-color: #FBFBFB; }}
        ul {{ margin-top: 4pt; margin-bottom: 12pt; padding-left: 18pt; }}
        li {{ margin-bottom: 4pt; text-align: justify; line-height: 1.4; }}
        .parrafo-tecnico {{ text-align: justify; line-height: 1.45; margin-top: 0pt; margin-bottom: 8pt; }}
        .nota {{ font-size: 13pt; font-weight: bold; color: #002C5F; margin-bottom: 5pt; }}
        .pros {{ color: #006600; font-weight: bold; margin-bottom: 3pt; font-size: 11pt; }}
        .contras {{ color: #990000; font-weight: bold; margin-bottom: 3pt; margin-top: 8pt; font-size: 11pt; }}
        .texto-justificado {{ text-align: justify; line-height: 1.45; }}
    </style>
    </head>
    <body>
        <div id="header_content">{etiqueta_logo}</div>
        <div id="footer_content">Página <pdf:pagenumber> de <pdf:pagecount></div>

        <div class="titulo-principal">INFORME DE VIABILIDAD - {esc(datos.get('titulo_oferta', ''))}</div>

        <div class="seccion">1. DATOS INICIALES</div>
        <table>
            <tr><th width="26%">CONCEPTO</th><th>DETALLE (CON REFERENCIA DOCUMENTO / PÁGINA)</th></tr>
            {html_filas_tabla}
        </table>

        <div class="seccion">2. RESUMEN TÉCNICO EJECUTIVO</div>
        {html_resumen_tecnico}

        <div class="seccion">3. ANÁLISIS DE NEGOCIO Y VIABILIDAD</div>
        {html_desglose}

        <div class="subseccion">3.2 Pros y Contras</div>
        <div class="pros">VENTAJAS (PROS):</div>
        <ul>{html_pros}</ul>
        <div class="contras">RIESGOS Y PENALIZACIONES (CONTRAS):</div>
        <ul>{html_contras}</ul>

        <div class="subseccion">3.3 Encaje Estratégico</div>
        <div class="nota">VALORACIÓN ESTRATÉGICA: {esc(datos.get('valoracion_puntuacion', ''))}</div>
        <div class="texto-justificado">{esc(datos.get('valoracion_texto', ''))}</div>
    </body>
    </html>
    """

    pdf_buf = io.BytesIO()
    pisa_status = pisa.CreatePDF(html_final, dest=pdf_buf)
    if pisa_status.err:
        raise RuntimeError("No se pudo compilar el PDF corporativo con xhtml2pdf.")
    return pdf_buf.getvalue()
def renderizar_informe_pantalla(datos, pdf_bytes, nombre_pdf, key_suffix="main", documentos_usados=None):
    """Dibuja el informe de viabilidad en Streamlit y muestra el botón de descarga persistente."""
    st.markdown("---")
    st.markdown(
        f"<h2 style='text-align: center; color: var(--anerpro-blue);'>"
        f"INFORME DE VIABILIDAD - {html.escape(datos.get('titulo_oferta', 'Licitación'))}</h2>",
        unsafe_allow_html=True,
    )
    if documentos_usados:
        st.caption(f"📎 Documentos analizados: {', '.join(documentos_usados)}")

    # 1. Datos Iniciales
    st.markdown(
        "<h4 style='color: var(--anerpro-blue); margin-top: 15px; margin-bottom: 10px;'>"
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
        "<h4 style='color: var(--anerpro-blue); margin-top: 20px; margin-bottom: 10px;'>"
        "2. Resumen Técnico Ejecutivo</h4>",
        unsafe_allow_html=True,
    )
    for parrafo in normalizar_parrafos_resumen(datos):
        st.markdown(parrafo)

    # 3. Análisis de Negocio y Viabilidad
    st.markdown(
        "<h4 style='color: var(--anerpro-blue); margin-top: 20px; margin-bottom: 10px;'>"
        "3. Análisis de Negocio y Viabilidad</h4>",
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
        "<h5 style='color: var(--anerpro-blue); margin-top: 18px;'>🎯 Encaje Estratégico</h5>",
        unsafe_allow_html=True,
    )
    st.markdown(f"**VALORACIÓN ESTRATÉGICA:** {datos.get('valoracion_puntuacion', '')}")
    st.info(datos.get("valoracion_texto", ""))

    st.markdown("---")
    _, col_descarga, _ = st.columns([1, 2, 1])
    with col_descarga:
        st.success("✅ Informe de Viabilidad (PDF) listo para Dirección.")
        st.download_button(
            "📥 Descargar Informe de Viabilidad (PDF)",
            data=pdf_bytes,
            file_name=nombre_pdf,
            mime="application/pdf",
            key=f"download_pdf_informe_{key_suffix}",
            width="stretch",
        )


# ==============================================================================
# --- 6. APLICACIÓN PRINCIPAL ---
# ==============================================================================
if check_password():
    # --- BARRA LATERAL ---
    with st.sidebar:
        if os.path.exists("logo.png"):
            st.image("logo.png", width=140)

        st.markdown(
            '<hr style="margin: 5px 0px 15px 0px; border-top: 1.5px solid #e6e9ef;">',
            unsafe_allow_html=True,
        )

        with st.expander("Menu", expanded=True):
            opcion = st.radio(
                "Navegación",
                ["🔍 Búsqueda Licitaciones", "📁 Archivo Licitaciones", "📚 Biblioteca de Informes"],
                label_visibility="collapsed",
            )

        st.markdown("<div style='height: 38vh;'></div>", unsafe_allow_html=True)

        if st.button("Cerrar Sesión", width="stretch"):
            st.session_state["password_correct"] = False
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
    # --- VISTA 1: BÚSQUEDA ---
    # ==========================================================================
    if "Búsqueda" in opcion:
        mostrar_cabecera("Buscador de Licitaciones", "lupa")
        st.write(
            "Escáner en tiempo real de la Plataforma de Contratación del Estado (PLACE) "
            "y de la Junta de Andalucía / plataformas autonómicas agregadas — "
            "solo licitaciones abiertas en plazo de presentación."
        )

        config_actual = cargar_configuracion()
        default_kw_str = ", ".join(config_actual.get("keywords", KEYWORDS_DEFAULT))
        default_limite = int(config_actual.get("limite", 200000))
        default_paginas = int(config_actual.get("paginas", 15))
        default_fuentes = config_actual.get("fuentes", FUENTES_DEFAULT)
        hoy = datetime.now().date()
        try:
            fecha_guardada = datetime.strptime(
                config_actual.get("fecha_minima", hoy.strftime("%Y-%m-%d")),
                "%Y-%m-%d",
            ).date()
            # Si la fecha guardada ya quedó en el pasado, actualizar automáticamente a hoy
            default_fecha = max(fecha_guardada, hoy)
        except Exception:
            default_fecha = hoy

        # 1. Cajetín de palabras clave
        col_keywords, _ = st.columns([5, 1])
        with col_keywords:
            st.markdown(
                "<p style='font-size: 1rem; font-weight: 600; margin-bottom: 5px; "
                "color: var(--anerpro-blue);'>Filtros de Búsqueda (separados por comas):</p>",
                unsafe_allow_html=True,
            )
            keywords_input = st.text_area(
                "Filtros", value=default_kw_str, height=85, label_visibility="collapsed"
            )

        # 2. Selector de fuentes de contratación
        col_fuentes, _ = st.columns([5, 1])
        with col_fuentes:
            st.markdown(
                "<p style='font-size: 0.95rem; font-weight: 600; margin-bottom: 4px; "
                "color: var(--anerpro-blue);'>Plataformas de contratación a analizar:</p>",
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
                "ℹ️ El resto de CC.AA. (C. Valenciana, Castilla y León, Aragón, Canarias, "
                "Baleares, Murcia, Asturias, Cantabria, Extremadura y Castilla-La Mancha) "
                "publican directamente dentro de 🏛️ Estado (PLACE)."
            )

        # 3. Importe mínimo, Fecha Fin de Plazo y Profundidad de Escaneo
        col_imp, col_fec, col_pag, _ = st.columns([1.1, 1.1, 1.1, 1.7])
        with col_imp:
            st.markdown(
                "<p style='font-size: 0.95rem; font-weight: 600; margin-bottom: 4px; "
                "color: var(--anerpro-blue);'>Importe mínimo (€):</p>",
                unsafe_allow_html=True,
            )
            limite_presupuesto = st.number_input(
                "Importe", value=default_limite, min_value=0, step=50000, format="%d",
                label_visibility="collapsed",
            )
        with col_fec:
            st.markdown(
                "<p style='font-size: 0.95rem; font-weight: 600; margin-bottom: 4px; "
                "color: var(--anerpro-blue);'>Fecha Fin de Plazo mínima:</p>",
                unsafe_allow_html=True,
            )
            fecha_minima = st.date_input(
                "Fecha", value=default_fecha, format="DD/MM/YYYY", label_visibility="collapsed"
            )
        with col_pag:
            st.markdown(
                "<p style='font-size: 0.95rem; font-weight: 600; margin-bottom: 4px; "
                "color: var(--anerpro-blue);'>Páginas por canal:</p>",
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

        # 4. Botones de acción
        st.write("")
        col_btn_guardar, col_btn_buscar, _ = st.columns([1.4, 1.6, 3.0])
        with col_btn_guardar:
            btn_guardar = st.button("💾 Guardar Filtros", width="stretch")
        with col_btn_buscar:
            btn_buscar = st.button("🔍 Buscar Licitaciones", type="primary", width="stretch")

        if btn_guardar:
            if guardar_configuracion(
                keywords_activas,
                limite_presupuesto,
                fecha_minima,
                paginas_a_escanear,
                fuentes_seleccionadas,
            ):
                st.success("✅ ¡Filtros guardados! Se cargarán automáticamente en futuras sesiones.")
            else:
                st.error("❌ No se pudo guardar la configuración en disco.")

        if btn_buscar:
            if not keywords_activas:
                st.warning("⚠️ Introduce al menos una palabra clave para iniciar la búsqueda.")
            elif not fuentes_seleccionadas:
                st.warning("⚠️ Selecciona al menos una plataforma de contratación para buscar.")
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
                    if len(origenes_agregados_activos) == 1:
                        etiqueta_agreg = next(iter(origenes_agregados_activos))
                    else:
                        etiqueta_agreg = (
                            f"CC.AA. Agregadas ({len(origenes_agregados_activos)} seleccionadas)"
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

                                    # Determinar y filtrar el origen antes de computar métricas
                                    if tipo_canal == "estado":
                                        origen = "Estado (PLACE)"
                                    else:
                                        origen = detectar_origen_agregada(
                                            link_oficial, meta_xml, organismo, res
                                        )
                                        if origen not in origenes_agregados_activos:
                                            continue

                                    txt = normalizar(f"{titulo} {res} {organismo}")

                                    coin = sorted(
                                        {etiqueta for etiqueta, rx in patrones_kw if rx.search(txt)}
                                    )
                                    if not coin:
                                        continue

                                    # Filtrar estrictamente expedientes abiertos en plazo (PUB)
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
                    st.error(
                        "❌ No se pudo conectar con las plataformas seleccionadas: "
                        + " | ".join(errores_red)
                    )
                else:
                    if errores_red:
                        st.warning(
                            "⚠️ Incidencia parcial de conexión en algún canal: "
                            + " | ".join(errores_red)
                        )

                    hist = cargar_historial()
                    vistos = {o.get("Enlace Oficial") for o in hist}
                    nuevas = [o for o in encontradas if o["Enlace Oficial"] not in vistos]

                    if nuevas:
                        hist.extend(nuevas)
                        guardar_historial(hist)
                    else:
                        # Actualizar enlaces de documentos en expedientes ya guardados si antes no tenían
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
                            guardar_historial(hist)

                    # Guardar resultado en sesión para poder interactuar y analizar sin perder la tabla
                    st.session_state["ultima_busqueda"] = {
                        "paginas_leidas": paginas_leidas,
                        "total_revisadas": total_revisadas,
                        "descartadas_estado": descartadas_estado,
                        "descartadas_precio": descartadas_precio,
                        "descartadas_fecha": descartadas_fecha,
                        "nuevas": nuevas,
                        "encontradas": encontradas,
                    }

        # Renderizar resultados de la última búsqueda (persiste al seleccionar una licitación)
        if "ultima_busqueda" in st.session_state:
            res_busq = st.session_state["ultima_busqueda"]
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric(
                "Páginas escaneadas",
                f"{res_busq['paginas_leidas']} ({res_busq['total_revisadas']} ítems)",
            )
            m2.metric("Nuevas en plazo", len(res_busq["nuevas"]))
            m3.metric("Adjudicadas / Cerradas", res_busq["descartadas_estado"])
            m4.metric("Descartadas por importe", res_busq["descartadas_precio"])
            m5.metric("Descartadas por plazo", res_busq["descartadas_fecha"])
            st.write("")

            nuevas_res = res_busq["nuevas"]
            encontradas_res = res_busq["encontradas"]

            if nuevas_res:
                st.success(
                    f"¡Detectadas {len(nuevas_res)} nuevas licitaciones y guardadas en el Archivo!"
                )
                st.dataframe(
                    preparar_dataframe_vista(nuevas_res),
                    column_config=config_tabla,
                    hide_index=True,
                    width="stretch",
                )
                renderizar_panel_analisis_rapido(nuevas_res, key_prefix="busq")
            elif encontradas_res:
                st.info(
                    f"Se detectaron {len(encontradas_res)} ofertas que cumplen tus criterios "
                    "(ya estaban guardadas en 'Archivo e Informes'). Puedes analizar cualquiera abajo:"
                )
                st.dataframe(
                    preparar_dataframe_vista(encontradas_res),
                    column_config=config_tabla,
                    hide_index=True,
                    width="stretch",
                )
                renderizar_panel_analisis_rapido(encontradas_res, key_prefix="busq")
            else:
                st.info(
                    "No se ha encontrado ninguna licitación vigente con tus filtros actuales."
                )

    # ==========================================================================
    # --- VISTA 2: ARCHIVO ---
    # ==========================================================================
    elif "Archivo" in opcion:
        mostrar_cabecera("Historial de Licitaciones", "carpeta")
        hist = cargar_historial()

        if hist:
            lista_ordenada = list(reversed(hist))
            for item in lista_ordenada:
                if not item.get("Origen"):
                    item["Origen"] = "Estado (PLACE)"

            total_hist = len(lista_ordenada)
            vigentes_hist = sum(
                1 for o in lista_ordenada if fecha_esta_vigente(o.get("Fin Plazo", ""))
            )

            col_f1, col_f2, col_f3 = st.columns([2.2, 1.4, 1.2])
            with col_f1:
                busq = st.text_input("🔍 Filtrar por Organismo, Título o Palabras clave:")
            with col_f2:
                origenes_disp = sorted({o["Origen"] for o in lista_ordenada})
                origen_sel = st.multiselect(
                    "Filtrar por Origen:",
                    options=origenes_disp,
                    default=origenes_disp,
                )
            with col_f3:
                st.write("")
                st.write("")
                solo_vigentes = st.checkbox("Solo en plazo", value=False)

            ofertas_filtradas = [
                o for o in lista_ordenada if o["Origen"] in origen_sel
            ] if origen_sel else []

            if busq:
                busq_norm = normalizar(busq)
                ofertas_filtradas = [
                    o
                    for o in ofertas_filtradas
                    if busq_norm
                    in normalizar(
                        f"{o.get('Origen', '')} {o.get('Organismo', '')} "
                        f"{o.get('Título', '')} {o.get('Palabras Detectadas', '')}"
                    )
                ]

            if solo_vigentes:
                ofertas_filtradas = [
                    o for o in ofertas_filtradas if fecha_esta_vigente(o.get("Fin Plazo", ""))
                ]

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
                st.download_button(
                    "📥 Descargar Excel",
                    data=buffer.getvalue(),
                    file_name=f"Radar_Anerpro_{datetime.now().strftime('%Y%m%d')}.xlsx",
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
                        if os.path.exists(ARCHIVO_HISTORIAL):
                            os.remove(ARCHIVO_HISTORIAL)
                        st.session_state["confirmar_reset_historial"] = False
                        st.session_state.pop("ultimo_informe_arch", None)
                        st.rerun()
                    if st.button("Cancelar", width="stretch"):
                        st.session_state["confirmar_reset_historial"] = False
                        st.rerun()

            # Panel de descarga automática y generación directa de informe desde el Archivo
            renderizar_panel_analisis_rapido(ofertas_filtradas, key_prefix="arch")
        else:
            st.info("El historial está vacío.")

    # ==========================================================================
    # --- VISTA 3: GENERACIÓN INFORMES ---
    # ==========================================================================
    # --- VISTA 3: BIBLIOTECA DE INFORMES (ESTÉTICA NOTEBOOKLM) ---
    # ==========================================================================
    elif "Biblioteca" in opcion:
        mostrar_cabecera("Biblioteca de Informes", "biblioteca")
        biblioteca = cargar_biblioteca_informes()
        informe_abierto_id = st.session_state.get("informe_abierto_id")

        # --- MODO LECTURA DE UN INFORME SELECCIONADO ---
        if informe_abierto_id:
            registro_sel = next((x for x in biblioteca if x.get("id") == informe_abierto_id), None)
            if not registro_sel:
                st.session_state.pop("informe_abierto_id", None)
                st.rerun()
            else:
                try:
                    pdf_sel = obtener_pdf_informe(registro_sel)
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
                        st.link_button(
                            "🔗 Ficha oficial",
                            registro_sel["enlace_oficial"],
                            width="stretch",
                        )
                with nav4:
                    if st.session_state.get("confirmar_borrar_informe") != informe_abierto_id:
                        if st.button("🗑️ Eliminar", width="stretch"):
                            st.session_state["confirmar_borrar_informe"] = informe_abierto_id
                            st.rerun()
                    else:
                        if st.button("⚠️ Confirmar", type="primary", width="stretch"):
                            eliminar_informe_de_biblioteca(informe_abierto_id)
                            st.session_state.pop("informe_abierto_id", None)
                            st.session_state.pop("confirmar_borrar_informe", None)
                            st.rerun()

                # Meta-resumen del informe abierto
                partes_meta = [f"📅 {formatear_fecha_corta_es(registro_sel.get('fecha_iso'))}"]
                if registro_sel.get("origen"):
                    partes_meta.append(f"🏛️ {registro_sel['origen']}")
                if registro_sel.get("organismo"):
                    partes_meta.append(registro_sel["organismo"])
                if registro_sel.get("importe"):
                    partes_meta.append(f"💶 {registro_sel['importe']}")
                st.caption(" · ".join(partes_meta))

                if pdf_sel:
                    renderizar_informe_pantalla(
                        registro_sel.get("datos", {}),
                        pdf_sel,
                        registro_sel.get("nombre_pdf", "Informe_Viabilidad.pdf"),
                        key_suffix=f"bib_view_{informe_abierto_id}",
                        documentos_usados=registro_sel.get("documentos_usados"),
                    )

        # --- MODO CUADRÍCULA (ESTÉTICA NOTEBOOKLM) ---
        else:
            # Barra superior: buscador, orden y botón para crear informe desde PDFs locales
            tb1, tb2, tb3 = st.columns([2.8, 1.4, 1.5])
            with tb1:
                filtro_bib = st.text_input(
                    "Buscar informe",
                    placeholder="🔍 Buscar por proyecto, organismo, origen o palabras clave...",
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

            # Panel desplegable para generar un informe manual subiendo PDFs locales
            if st.session_state.get("mostrar_creador_manual", False):
                with st.container(border=True):
                    st.markdown(
                        "<h4 style='color: var(--anerpro-blue); margin-top: 0;'>"
                        "📄 Nuevo Informe de Viabilidad (Carga Manual de Pliegos)</h4>",
                        unsafe_allow_html=True,
                    )
                    st.caption(
                        "Sube los pliegos PDF (PCAP, PPT, Cuadro de Características). "
                        "El informe se guardará automáticamente en tu biblioteca."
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
                        btn_analizar_manual = st.button(
                            "🧠 Generar y Guardar",
                            type="primary",
                            width="stretch",
                        )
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
                                        st.error(
                                            "❌ **Google Gemini Caído**: Los servidores están sufriendo una "
                                            "caída temporal. Inténtalo de nuevo en unos minutos."
                                        )
                                    elif "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                                        st.error(
                                            "❌ **Límite alcanzado**: Has agotado tu cuota de Gemini. "
                                            "Revisa Google AI Studio."
                                        )
                                    else:
                                        st.error(f"❌ Error interno al analizar el documento: {e}")

            # Filtrado y ordenación de la biblioteca
            informes_filtrados = list(biblioteca)
            if filtro_bib:
                q = normalizar(filtro_bib)
                informes_filtrados = [
                    inf
                    for inf in informes_filtrados
                    if q
                    in normalizar(
                        f"{inf.get('titulo', '')} {inf.get('organismo', '')} "
                        f"{inf.get('origen', '')} {' '.join(inf.get('documentos_usados', []))}"
                    )
                ]

            if orden_bib == "Mejor puntuación":
                informes_filtrados.sort(
                    key=lambda x: (
                        extraer_nota_numerica(x.get("puntuacion", "")) or -1.0,
                        x.get("fecha_iso", ""),
                    ),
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
                        "**➕ Nuevo informe manual** arriba: todos se archivarán aquí automáticamente."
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
                            pdf_tarjeta = obtener_pdf_informe(inf)
                        except Exception:
                            pdf_tarjeta = None

                        with col:
                            with st.container(border=True):
                                c_head, c_menu = st.columns([4.5, 1.1])
                                with c_head:
                                    st.markdown(
                                        f"<div class='nlm-card-head'>"
                                        f"<span class='nlm-icon'>{icono}</span>"
                                        f"{badge_html}"
                                        f"</div>",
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
                                            st.link_button(
                                                "🔗 Abrir ficha oficial",
                                                inf["enlace_oficial"],
                                                width="stretch",
                                            )
                                        if st.button(
                                            "🗑️ Eliminar informe",
                                            key=f"pop_del_{inf_id}",
                                            width="stretch",
                                        ):
                                            eliminar_informe_de_biblioteca(inf_id)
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
                                    if st.button(
                                        "📖 Abrir",
                                        key=f"card_open_{inf_id}",
                                        width="stretch",
                                    ):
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
