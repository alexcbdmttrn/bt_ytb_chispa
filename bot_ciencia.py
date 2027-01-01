# -*- coding: utf-8 -*-
import asyncio, bisect, json, os, random, re, sys, time, traceback, unicodedata, ssl, socket
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import edge_tts, numpy as np, requests, urllib3
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from moviepy.editor import AudioFileClip, CompositeAudioClip, VideoClip, VideoFileClip, concatenate_audioclips
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
try: import json5
except ImportError: json5 = None
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ================= CONFIGURACIÓN =================
TZ = ZoneInfo("America/Mexico_City")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
DEEPSEEK_URL = "https://api.deepseek.com/v1/chat/completions"
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY")
YOUTUBE_USER_TOKEN = json.loads(os.getenv("YOUTUBE_USER_TOKEN") or "{}")
PLAYLIST_ID = os.getenv("YOUTUBE_PLAYLIST_ID", "")

# --- CANAL_LINK correcto para Chispas Inquietas ---
CANAL_LINK = "https://www.youtube.com/@chispasinquietas"
FACEBOOK_LINK = os.getenv("FACEBOOK_LINK", "")
ESTADO_FILE = "estado_musica.json"
TITULOS_FILE = "titulos_publicados.json"
TEMAS_FILE = "temas_shorts.json"
CHECKLIST_FILE = "checklist_manual.md"
CATEGORY_ID = "27"
DURACION_MINIMA_SEGUNDOS = 480
DURACION_MAXIMA_SEGUNDOS = 600
NUM_PUNTOS = 4
MAX_INTENTOS_EXPANSION = 1
SEG_MAX_PALABRAS = 45
SEG_ESCENA = 18.0
W, H, FPS = 1920, 1080, 24
VOL_FONDO = 0.10
USAR_IMAGENES_IA = os.getenv("USAR_IMAGENES_IA", "true").lower() == "true"

CLOUDFLARE_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID")
CLOUDFLARE_API_TOKEN  = os.getenv("CLOUDFLARE_API_TOKEN")
CLOUDFLARE_MODEL      = os.getenv("CLOUDFLARE_MODEL", "@cf/black-forest-labs/flux-1-schnell")

GENERAR_SHORT = os.getenv("GENERAR_SHORT", "true").lower() == "true"
PROGRAMAR_PICO = os.getenv("PROGRAMAR_PICO", "true").lower() == "true"

# --- CICLO DE 2 DÍAS ---
CICLO_DIAS = int(os.getenv("CICLO_DIAS", "2"))
HORA_LARGO = int(os.getenv("HORA_LARGO", "14"))
HORA_SHORT_1 = int(os.getenv("HORA_SHORT_1", "20"))
HORA_SHORT_2 = int(os.getenv("HORA_SHORT_2", "11"))

VARIACION_MINUTOS_LARGO = int(os.getenv("VARIACION_MINUTOS_LARGO", "30"))
VARIACION_MINUTOS_SHORT_1 = int(os.getenv("VARIACION_MINUTOS_SHORT_1", "45"))
VARIACION_MINUTOS_SHORT_2 = int(os.getenv("VARIACION_MINUTOS_SHORT_2", "60"))
INTERVALO_MIN_HORAS = float(os.getenv("INTERVALO_MIN_HORAS", "48"))

ACTIVAR_DISCLOSURE_IA = True

DISCLOSURE_TEXT = """

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📢 CONTENIDO CON ASISTENCIA DE IA

• Guion: investigado y recreado con asistencia de IA
• Narración: voz sintética neural
• Imágenes: generadas con IA y recursos libres de regalías
• Edición: automatizada con supervisión humana

🎯 PROPÓSITO: Divulgar psicología práctica para mujeres de 45+.
⚠️ Contenido informativo con fines educativos. NO sustituye asesoría profesional.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

VOCES_ROTACION = [
    {"voz": "es-MX-DaliaNeural", "estilo": "narrativo_femenino"},
    {"voz": "es-ES-ElviraNeural", "estilo": "femenino_es"},
    {"voz": "es-MX-JorgeNeural", "estilo": "narrativo_masculino"},
    {"voz": "es-US-PalomaNeural", "estilo": "neutro_femenino"}
]
VOZ_CANAL = {"voz": "es-MX-DaliaNeural", "tono": "-2Hz", "rate": "+5%"}
VOCES_RESPALDO = ["es-MX-DaliaNeural", "es-ES-ElviraNeural", "es-MX-JorgeNeural", "es-US-PalomaNeural"]
RATE_ETAPA = {"gancho": "+6%", "contexto": "+4%", "desarrollo": "+3%", "conclusion": "+1%"}
PAUSA_ETAPA = {"gancho": 0.4, "contexto": 0.5, "desarrollo": 0.45, "conclusion": 0.7}
FONDOS_DISPONIBLES = ["Binary Pulse.mp3", "Forward Momentum.mp3", "Peak Momentum.mp3", "The Ascent.mp3"]

# ================= TAGS =================
TAGS_FUERTES_NICHO = [
    "salud mental",
    "cerebro",
    "neurociencia",
    "psicología",
]

TAGS_POR_TEMA = {
    "insomnio_3am": ["dormir bien", "despertar cansada", "sueño profundo", "mientras duermes", "descanso"],
    "perdida_memoria": ["mejorar la memoria", "memoria después de los 50", "olvidos", "concentración", "memoria"],
    "ansiedad_nudo": ["ansiedad", "ansiedad en mujeres", "respiración", "calma", "estrés"],
    "soledad_dolor": ["soledad", "sentirse sola", "soledad en adultos", "dolor emocional", "depresión"],
    "estres_estomago": ["estrés", "estrés crónico", "digestión", "ansiedad", "bienestar emocional"],
    "procrastinacion_cerebro": ["procrastinación", "hábitos", "motivación", "productividad", "autoestima"],
    "azucar_cerebro": ["azúcar", "dopamina", "ansiedad", "comer emocional", "bienestar"],
    "multitarea_mito": ["concentración", "foco", "atención", "multitarea", "salud cerebral"],
    "efecto_placebo": ["placebo", "mente cuerpo", "bienestar", "salud mental", "psicología"],
    "sesgo_confirmacion": ["sesgos cognitivos", "razonamiento", "autoestima", "psicología", "cerebro"],
    "memoria_olor": ["memoria", "recuerdos", "olfato", "salud cerebral", "bienestar emocional"],
    "habitos_21_dias": ["hábitos", "rutinas", "cambio de hábitos", "autoestima", "motivación"],
    "tda_adultos": ["déficit de atención", "TDAH adultos", "concentración", "salud mental", "ansiedad"],
    "respiracion_estres": ["respiración", "calma", "estrés", "ansiedad", "relajación"],
    "cerebro_menopausia": ["menopausia", "cerebro", "hormonas", "mujeres 50", "salud mental"],
    "cafeina_ansiedad": ["cafeína", "ansiedad", "café", "estrés", "sueño"],
    "sueno_reparador": ["dormir bien", "sueño profundo", "descanso", "salud cerebral", "memoria"],
    "empatia_espejo": ["empatía", "inteligencia emocional", "relaciones", "bienestar emocional", "psicología"],
    "luz_azul_ojos": ["luz azul", "sueño", "dormir bien", "melatonina", "descanso"],
    "efecto_mandela": ["memoria", "falsos recuerdos", "cerebro", "psicología", "salud cerebral"],
    "cerebro_soledad": ["soledad", "salud mental", "cerebro", "bienestar emocional", "relaciones"],
}

TAGS_ESPECIFICOS_BACKUP = [
    "mujeres 45",
    "mujeres 50",
    "después de los 50",
    "bienestar emocional",
    "salud cerebral",
    "autoestima",
    "inteligencia emocional",
    "terapia",
    "consejos de salud",
    "bienestar mental",
    "psicología práctica",
    "consejos para mujeres",
]

MINIATURA_BLACKLIST = [
    "brain hands", "brain in hands", "cerebro manos", "brain between hands",
    "black and white scream", "bw scream", "scream bw",
    "gritando blanco negro", "open mouth bw", "bw open mouth",
    "brain model", "brain anatomy", "brain diagram",
]

# ================= TEMAS =================
TEMAS = [
    {"tema": "perdida_memoria", "seed": "por que olvido las cosas", "angulo": "Por qué tu cerebro decide olvidar cosas cotidianas (nombres, llaves) y cómo funciona realmente la memoria a los 45+.", "keywords": ["memoria", "olvidos", "cerebro", "edad", "recordar"], "contextos": ["cerebro abstracto", "persona mayor pensando", "llaves perdidas"], "hashtags": ["#Memoria", "#Neurociencia", "#Salud"]},
    {"tema": "insomnio_3am", "seed": "por que me despierto a las 3 am", "angulo": "La razón científica por la que te despiertas a la misma hora todas las noches y cómo engañar a tu reloj biológico.", "keywords": ["insomnio", "despertar", "3 am", "dormir", "sueño"], "contextos": ["reloj despertador", "cama oscura", "persona desvelada"], "hashtags": ["#Insomnio", "#Sueño", "#Descanso"]},
    {"tema": "ansiedad_nudo", "seed": "como calmar la ansiedad rapido", "angulo": "Qué es el nudo en el estómago cuando tienes ansiedad y técnicas neurocientíficas para deshacerlo sin pastillas.", "keywords": ["ansiedad", "estres", "nervios", "calma", "respirar"], "contextos": ["persona respirando", "pecho abstracto", "naturaleza"], "hashtags": ["#Ansiedad", "#Calma", "#SaludMental"]},
    {"tema": "efecto_mandela", "seed": "que es el efecto mandela", "angulo": "Por qué tu cerebro inventa recuerdos falsos y el extraño fenómeno del efecto Mandela.", "keywords": ["efecto mandela", "falsos recuerdos", "memoria", "sesgo", "cerebro"], "contextos": ["patrones visuales", "ilusión óptica", "neuronas"], "hashtags": ["#EfectoMandela", "#Memoria", "#Ciencia"]},
    {"tema": "estres_estomago", "seed": "el estres afecta el estomago", "angulo": "Cómo el estrés crónico destruye tu flora intestinal y por qué tu estómago es tu segundo cerebro.", "keywords": ["estres", "estomago", "intestino", "digestion", "cerebro"], "contextos": ["estómago abstracto", "intestino", "microscopio"], "hashtags": ["#Estres", "#Digestion", "#Neurociencia"]},
    {"tema": "procrastinacion_cerebro", "seed": "por que procrastino", "angulo": "La procrastinación no es pereza: es tu cerebro protegiéndote del miedo al fracaso. Cómo hackearlo.", "keywords": ["procrastinar", "pereza", "habitos", "cerebro", "motivacion"], "contextos": ["persona en laptop", "reloj", "cerebro abstracto"], "hashtags": ["#Procrastinacion", "#Habitos", "#Psicologia"]},
    {"tema": "azucar_cerebro", "seed": "por que como azucar ansiedad", "angulo": "Por qué tu cerebro te pide azúcar cuando estás ansioso y cómo romper ese ciclo químico de recompensa.", "keywords": ["azucar", "dopamina", "ansiedad", "comida", "cerebro"], "contextos": ["dulces", "cerebro", "quimica abstracta"], "hashtags": ["#Azucar", "#Dopamina", "#Salud"]},
    {"tema": "soledad_dolor", "seed": "la soledad duele fisicamente", "angulo": "La soledad no es solo emocional: tu cerebro la procesa igual que el dolor físico. Por qué necesitas conexión.", "keywords": ["soledad", "dolor", "cerebro", "conexion", "emociones"], "contextos": ["persona sola", "ventana", "cerebro abstracto"], "hashtags": ["#Soledad", "#Emociones", "#Psicologia"]},
    {"tema": "multitarea_mito", "seed": "la multitarea es un mito", "angulo": "Por qué tu cerebro no puede hacer dos cosas a la vez y cómo la multitarea te está haciendo perder el 40% de tu productividad.", "keywords": ["multitarea", "concentracion", "cerebro", "foco", "atencion"], "contextos": ["persona estresada", "pantallas", "cerebro"], "hashtags": ["#Multitarea", "#Foco", "#Cerebro"]},
    {"tema": "efecto_placebo", "seed": "que es el efecto placebo", "angulo": "Cómo tu mente puede curar tu cuerpo: la ciencia detrás del efecto placebo y la conexión mente-cuerpo.", "keywords": ["placebo", "mente", "cuerpo", "salud", "cerebro"], "contextos": ["pastillas abstractas", "cerebro", "cuerpo"], "hashtags": ["#Placebo", "#MenteCuerpo", "#Ciencia"]},
    {"tema": "sesgo_confirmacion", "seed": "por que solo veo lo que quiero ver", "angulo": "El sesgo de confirmación: por qué tu cerebro busca pruebas de que tienes razón y te hace ignorar la realidad.", "keywords": ["sesgo", "confirmacion", "cerebro", "razonamiento", "psicologia"], "contextos": ["ilusion optica", "patrones", "cerebro"], "hashtags": ["#Sesgos", "#Psicologia", "#Cerebro"]},
    {"tema": "memoria_olor", "seed": "por que los olores traen recuerdos", "angulo": "Por qué un olor puede transportarte 20 años al pasado al instante: el misterio de la memoria olfativa.", "keywords": ["olor", "memoria", "recuerdos", "cerebro", "olfato"], "contextos": ["perfume", "cerebro", "recuerdos"], "hashtags": ["#Memoria", "#Olfato", "#Cerebro"]},
    {"tema": "habitos_21_dias", "seed": "mito de los 21 dias para un habito", "angulo": "Por qué el mito de los 21 días para crear un hábito es falso y cuánto tiempo toma realmente en tu cerebro.", "keywords": ["habitos", "21 dias", "cerebro", "rutina", "cambio"], "contextos": ["calendario", "cerebro", "persona haciendo ejercicio"], "hashtags": ["#Habitos", "#Cerebro", "#Productividad"]},
    {"tema": "tda_adultos", "seed": "tengo deficit de atencion adulto", "angulo": "Cómo saber si tienes déficit de atención en la edad adulta (y por qué se confunde con estrés).", "keywords": ["tda", "deficit atencion", "adultos", "cerebro", "psicologia"], "contextos": ["persona distraida", "cerebro", "libros"], "hashtags": ["#TDAH", "#Atencion", "#SaludMental"]},
    {"tema": "respiracion_estres", "seed": "como respirar para calmar el estres", "angulo": "El truco de respiración que usan los Navy SEALs para calmar tu sistema nervioso en 60 segundos.", "keywords": ["respiracion", "estres", "calma", "nervios", "tecnica"], "contextos": ["persona respirando", "naturaleza", "pulmones abstractos"], "hashtags": ["#Respiracion", "#Estres", "#Calma"]},
    {"tema": "cerebro_menopausia", "seed": "por que me siento rara en la menopausia", "angulo": "Los cambios reales en tu cerebro durante la menopausia y por qué la niebla mental no es permanente.", "keywords": ["menopausia", "cerebro", "hormonas", "mujer", "niebla mental"], "contextos": ["mujer pensativa", "cerebro abstracto", "flores"], "hashtags": ["#Menopausia", "#Cerebro", "#Mujer"]},
    {"tema": "cafeina_ansiedad", "seed": "el cafe me da ansiedad", "angulo": "Por qué el café te dispara la ansiedad a partir de los 40 y cómo la cafeína bloquea tu adenosina.", "keywords": ["cafeina", "ansiedad", "cafe", "cerebro", "energia"], "contextos": ["taza de cafe", "cerebro", "nervios"], "hashtags": ["#Cafeina", "#Ansiedad", "#Cafe"]},
    {"tema": "sueno_reparador", "seed": "como dormir profundo", "angulo": "Qué hace tu cerebro mientras duermes para limpiar las toxinas que causan el Alzheimer (y cómo lograrlo).", "keywords": ["dormir", "sueño profundo", "cerebro", "toxinas", "alzheimer"], "contextos": ["cama", "cerebro", "galaxia"], "hashtags": ["#Dormir", "#Sueño", "#Alzheimer"]},
    {"tema": "empatia_espejo", "seed": "por que contagio las emociones", "angulo": "Las neuronas espejo: por qué te contagias de la tristeza o alegría de los demás sin querer.", "keywords": ["empatia", "neuronas espejo", "emociones", "cerebro", "contagio"], "contextos": ["cerebro", "personas conversando", "espejo"], "hashtags": ["#Empatia", "#NeuronasEspejo", "#Psicologia"]},
    {"tema": "luz_azul_ojos", "seed": "la luz del celular daña mis ojos", "angulo": "Cómo la luz azul de las pantallas altera tu melatonina y envejece tu retina (sin ser alarmista).", "keywords": ["luz azul", "celular", "melatonina", "sueño", "retina"], "contextos": ["celular en la oscuridad", "ojo abstracto", "cerebro"], "hashtags": ["#LuzAzul", "#Sueño", "#Tecnologia"]},
]

FORMATOS_NARRACION = [
    {"nombre": "lista_explicativa", "instruccion": "Formato LISTA EDUCATIVA. Presenta 5 micro-revelaciones con un dato práctico, un ejemplo cotidiano y una explicación breve."},
    {"nombre": "caso_de_estudio", "instruccion": "Formato CASO DE ESTUDIO. Presenta a una persona ficticia con un problema (insomnio, ansiedad) y explica cómo la ciencia lo resuelve."},
    {"nombre": "mito_vs_ciencia", "instruccion": "Formato MITO VS EVIDENCIA. Empieza con una creencia popular. Luego revela lo que la ciencia realmente dice, con estudios y mecanismos concretos."},
    {"nombre": "explicacion_cientifica", "instruccion": "Formato EXPLICACIÓN CIENTÍFICA. Explica cómo funciona un mecanismo cerebral de forma sencilla y práctica."},
    {"nombre": "experimento_mental", "instruccion": "Formato EXPERIMENTO MENTAL. Plantea un escenario cotidiano y guía al espectador paso a paso por lo que la neurociencia predice."},
]

PERFILES_NARRADOR = ["psicóloga clínica con consulta privada", "neurocientífica divulgadora", "terapeuta cognitivo-conductual", "coach de hábitos y bienestar", "divulgadora de neurociencia para mujeres 45+", "escritora de desarrollo personal"]

# ================= UTILIDADES =================
def cargar_json(ruta, default):
    try:
        with open(ruta, "r", encoding="utf-8") as f: return json.load(f)
    except Exception: return default

def guardar_json(ruta, data):
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, ruta)

def cargar_estado():
    estado = cargar_json(ESTADO_FILE, {})
    estado.setdefault("ultimos_fondos", [])
    estado.setdefault("videos", [])
    estado.setdefault("temas_recientes", [])
    estado.setdefault("shorts_recientes", [])
    return estado

def parsear_json(texto):
    if not texto: raise ValueError("respuesta vacía")
    t = re.sub(r"```(?:json)?", " ", texto, flags=re.I)
    i, j = t.find("{"), t.rfind("}")
    if i == -1 or j == -1: raise ValueError("sin JSON")
    t = re.sub(r",\s*([}\]])", r"\1", t[i:j + 1])
    if json5:
        try: return json5.loads(t)
        except Exception: pass
    return json.loads(t, strict=False)

def llm(prompt, temperature=0.8, max_tokens=1500, json_mode=False, system=None, intentos=3):
    headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}", "Content-Type": "application/json"}
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    payload = {"model": DEEPSEEK_MODEL, "messages": msgs, "temperature": temperature, "max_tokens": max_tokens}
    if json_mode: payload["response_format"] = {"type": "json_object"}
    for i in range(intentos):
        try:
            r = requests.post(DEEPSEEK_URL, headers=headers, json=payload, timeout=150)
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip()
        except Exception as e:
            print(f"⚠️ LLM intento {i+1}/{intentos}: {e}")
            time.sleep(5 * (i + 1))
    return None

def descargar(url, ruta, max_bytes=20 * 1024 * 1024):
    try:
        with requests.get(url, stream=True, timeout=40) as r:
            r.raise_for_status()
            total = 0
            with open(ruta, "wb") as f:
                for chunk in r.iter_content(1 << 16):
                    total += len(chunk)
                    if total > max_bytes: raise ValueError("grande")
                    f.write(chunk)
            return os.path.getsize(ruta) > 1000
    except Exception as e:
        print(f"⚠️ Descarga: {e}")
        if os.path.exists(ruta): os.remove(ruta)
        return False

def fmt_ts(seg):
    seg = int(seg); h, m, s = seg // 3600, seg % 3600 // 60, seg % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

# ================= HISTORIAL =================
def titulo_ya_publicado(titulo):
    data = cargar_json(TITULOS_FILE, {"titulos": []})
    n = titulo.lower().strip(); p1 = set(re.findall(r"\w+", n))
    for t in data["titulos"]:
        tn = t.lower().strip(); p2 = set(re.findall(r"\w+", tn))
        if n == tn or (len(p1) > 3 and len(p2) > 3 and len(p1 & p2) / min(len(p1), len(p2)) > 0.7): return True
    return False

def titulo_empieza_igual(titulo):
    data = cargar_json(TITULOS_FILE, {"titulos": []})
    primeras3 = titulo.lower().split()[:3]
    for t in data["titulos"][-15:]:
        if t.lower().split()[:3] == primeras3: return True
    tl = titulo.lower()
    if any(x in tl for x in ["paradoja", "tierra", "universo", "cosmos"]): return True
    return False

def guardar_titulo(titulo):
    data = cargar_json(TITULOS_FILE, {"titulos": []})
    if titulo not in data["titulos"]: data["titulos"].append(titulo)
    data["titulos"] = data["titulos"][-100:]
    guardar_json(TITULOS_FILE, data)

def tema_ya_usado(tema, umbral=0.5):
    data = cargar_json(TEMAS_FILE, {"temas": []})
    nuevas = set(re.findall(r"\w+", str(tema).lower()))
    for antiguo in data["temas"][-20:]:
        if isinstance(antiguo, dict): antiguo = antiguo.get("tema", "")
        if not isinstance(antiguo, str) or len(antiguo) > 80: continue
        viejas = set(re.findall(r"\w+", antiguo.lower())); union = nuevas | viejas
        if union and len(nuevas & viejas) / len(union) > umbral: return True
    return False

def guardar_tema(tema):
    data = cargar_json(TEMAS_FILE, {"temas": []})
    data["temas"] = [t for t in data["temas"] if isinstance(t, str) and len(t) < 80]
    if isinstance(tema, str) and len(tema) < 80 and tema not in data["temas"]:
        data["temas"].append(tema)
    data["temas"] = data["temas"][-20:]
    guardar_json(TEMAS_FILE, data)

def crear_cliente_youtube():
    try: return build("youtube", "v3", credentials=Credentials.from_authorized_user_info(YOUTUBE_USER_TOKEN))
    except Exception as e:
        print(f"⚠️ YouTube cliente: {e}"); return None

def sugerencias_youtube(seed):
    try:
        r = requests.get("https://suggestqueries.google.com/complete/search", timeout=10,
                        params={"client": "firefox", "ds": "yt", "hl": "es", "gl": "mx", "q": seed})
        return [s for s in r.json()[1] if isinstance(s, str)][:8]
    except Exception: return []

def actualizar_rendimiento(youtube, estado):
    ids = [v["id"] for v in estado["videos"][-30:] if v.get("id")]
    if not ids or youtube is None: return
    try:
        r = youtube.videos().list(part="statistics", id=",".join(ids)).execute()
        vistas = {i["id"]: int(i["statistics"].get("viewCount", 0)) for i in r.get("items", [])}
        for v in estado["videos"]:
            if v.get("id") in vistas: v["vistas"] = vistas[v["id"]]
    except Exception: pass

def elegir_tema(estado, youtube):
    recientes = estado["temas_recientes"][-10:]
    pool = [t for t in TEMAS if t["tema"] not in recientes] or TEMAS[:]
    return random.choice(pool)

# ================= TÍTULOS =================
GANCHOS = ["dormir bien", "memoria", "despertar cansada", "después de los 50", "soledad", "ansiedad", "cerebro", "salud mental", "estrés", "mujeres 45", "mujeres 50"]
PROHIBIDAS = ["testimonio real", "caso real", "100% real", "verídico"]
GENERICAS = ["misterio", "leyenda", "relato", "paradoja", "tierra", "universo"]
SIGLAS_INTOCABLES = {"ADN", "ARN", "NASA", "ONU", "IA", "EEUU", "COVID", "VIH", "SIDA", "OVNI", "TDAH", "OCD", "IQ", "CI", "OMS"}

def limpiar_titulo(t):
    t = t.strip().strip('"').strip("'"); t = re.sub(r"\s+", " ", t)
    t = re.sub(r"\b(19|20)\d{2}\b", "", t)
    t = re.sub(r"\s*[-|–]\s*relato\s*$", "", t, flags=re.I).rstrip(".")
    return t.strip()

def puntuar_titulo(t):
    s, n, tl = 0, len(t), t.lower()
    if 50 <= n <= 68: s += 6
    elif 45 <= n < 50 or 68 < n <= 75: s += 4
    elif n > 90 or n < 30: s -= 6
    else: s -= 1
    for kw in ["salud cerebral", "después de los 50", "dormir bien", "memoria", "despertar cansada", "soledad", "ansiedad", "cerebro", "salud mental"]:
        if kw in tl: s += 4; break
    if re.search(r"\b(19|20)\d{2}\b", t): s -= 15
    elif re.search(r"\d", t): s += 2
    if any(p in tl for p in PROHIBIDAS): s -= 10
    if any(tl.startswith(g) for g in GENERICAS): s -= 8
    return s

def elegir_titulo(candidatos):
    puntuados = []
    for c in candidatos:
        if not isinstance(c, str): continue
        base = limpiar_titulo(c)
        if len(base) < 25 or titulo_ya_publicado(base) or titulo_empieza_igual(base): continue
        puntuados.append((puntuar_titulo(base), base))
    if not puntuados: return None
    puntuados.sort(reverse=True)
    return puntuados[0][1][:100]

def elegir_texto_portada(opciones, titulo):
    pt = set(re.findall(r"\w+", titulo.lower())); mejor = None
    fallbacks = ["¿NO DUERMES?", "MEMORIA", "SOLEDAD", "ANSIEDAD", "CEREBRO", "45+", "50+", "ESTRÉS"]
    for o in opciones or []:
        if not isinstance(o, str): continue
        o = re.sub(r"[^\w¿?¡! ]", "", o).strip().upper()
        if re.search(r"\b(19|20)\d{2}\b", o): continue
        w = o.split()
        if not 1 <= len(w) <= 2: continue
        solape = len({x.lower() for x in w} & pt) / len(w)
        sc = 3 - 2 * solape
        if any(x in o for x in ["CEREBRO", "MEMORIA", "SOLEDAD", "ANSIEDAD", "DUERME", "DESPIERTA"]): sc += 4
        if mejor is None or sc > mejor[0]: mejor = (sc, o)
    return mejor[1] if mejor else random.choice(fallbacks)

ESQUEMA_PLAN = """{
 "titulos": ["5 títulos DE 50-68 CHARS con keyword buscable OBLIGATORIA: salud cerebral, después de los 50, dormir bien, memoria, soledad, salud mental, cerebro, despertar cansada, ansiedad, estrés. PROHIBIDO paradoja, tierra, universo, cosmos, física. Cada título con estructura DIFERENTE."],
 "tema_central": "...",
 "dato_weird": "dato curioso verificable (SIN inventar %)",
 "gancho": "1-2 frases con situación concreta de mujer 45+",
 "resumen": "sinopsis educativa",
 "palabras_clave": ["5 keywords SEO reales"],
 "palabras_portada": ["3 opciones MAX 2 PALABRAS MAYÚSCULAS"],
 "miniatura_escena": "situación real de mujer 55 (ej: woman 55 alone at table)",
 "descripcion_gancho": "2 líneas con keyword + gancho",
 "titulo_short": "máx 55 chars con keyword",
 "pregunta_comentario": "pregunta ESPECÍFICA para mujeres 45+",
 "tags": ["12-15 tags como frases con espacios"],
 "puntos": [{"titulo": "2-4 palabras", "resumen": "qué pasa"}]
}"""

def generar_plan(tema, contexto, sugerencias, titulos_previos, formato, perfil):
    prev = "\n".join(f"- {t}" for t in titulos_previos) or "Ninguno"
    sug = "\n".join(f"- {s}" for s in sugerencias) or "Ninguna"

    prompt = f"""Eres showrunner de PSICOLOGÍA PRÁCTICA PARA MUJERES DE 45+.

TEMA: {tema['tema']} | ÁNGULO: {tema['angulo']} | CONTEXTO: {contexto}
FORMATO: {formato['nombre'].upper()} {formato['instruccion']}
PERFIL NARRADOR: {perfil}

BÚSQUEDAS REALES: {sug}
TÍTULOS YA PUBLICADOS (no repetir): {prev}

═══ REGLAS DE TÍTULOS (5 variantes obligatorias) ═══
1. Cada título DEBE incluir 1 keyword buscable: dormir bien, memoria, soledad, salud mental, cerebro, despertar cansada, después de los 50, ansiedad, estrés
2. 50-68 caracteres IDEAL
3. PROHIBIDO: "paradoja", "tierra", "universo", "cosmos", "física cuántica"
4. PROHIBIDO: "el secreto de", "la verdad sobre", "lo que nadie te dice"
5. Cada título con ESTRUCTURA DIFERENTE
6. Ejemplos:
   • "Cómo dormir bien después de los 50 (lo que sí funciona)"
   • "Memoria después de los 50: 3 hábitos que ayudan"
   • "Soledad en mujeres 45+: cómo romperla sin depender de otros"
   • "Despertar cansada a los 50 no es normal: la razón real"

═══ PORTADA (máximo 2 palabras) ═══
- 3 opciones MAYÚSCULAS con MÁXIMO 2 PALABRAS
- Específicas: "¿NO DUERMES?", "MEMORIA", "SOLEDAD 45+", "ANSIEDAD", "CEREBRO 50"
- PROHIBIDO: "NO MIRES", "CUIDADO", "PELIGRO"

═══ AFIRMACIONES CIENTÍFICAS ═══
- Todo dato debe ser VERIFICABLE
- PROHIBIDO: "limpieza de toxinas", "% inventados", "estudios demuestran" sin fuente
- PROHIBIDO prometer curas: "esto cura la ansiedad"

═══ COMUNIDAD ═══
- pregunta_comentario: ESPECÍFICA para mujeres 45+

SOLO JSON:
{ESQUEMA_PLAN}"""
    txt = llm(prompt, temperature=0.95, max_tokens=2800, json_mode=True)
    plan = parsear_json(txt)
    if not (isinstance(plan.get("titulos"), list) and len(plan["titulos"]) >= 3
            and isinstance(plan.get("puntos"), list) and len(plan["puntos"]) >= NUM_PUNTOS
            and plan.get("gancho") and plan.get("palabras_portada") and plan.get("dato_weird")):
        raise ValueError("plan incompleto")
    return plan

def limpiar_texto_narracion(t):
    t = re.sub(r"[\U00010000-\U0010ffff]", " ", t)
    t = re.sub(r"(?im)^\s*(punto|cap[ií]tulo|parte)\s*\d+.\s*$", " ", t)
    t = re.sub(r"\[[^\]]*\]", " ", t)
    t = re.sub(r"[*_#>`~]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()

AFIRMACIONES_PROHIBIDAS = [
    "limpieza de toxinas", "desintoxicación cerebral", "elimina toxinas",
    "el 80% de las mujeres", "el 90% de las personas", "estudios demuestran",
    "la ciencia ha comprobado", "milagroso", "cura la ansiedad",
    "cura la depresión", "cura el insomnio", "garantizado",
]

def _contiene_afirmacion_prohibida(texto):
    tl = texto.lower()
    for a in AFIRMACIONES_PROHIBIDAS:
        if a in tl:
            return True, a
    return False, None

def generar_puntos(plan, tema, contexto):
    puntos = plan["puntos"][:NUM_PUNTOS]
    indice = "\n".join(f"{i+1}. {p.get('titulo','')}: {p.get('resumen','')}" for i, p in enumerate(puntos))
    textos = []
    formato = plan.get("_formato_instruccion", "Explicación directa.")
    perfil = plan.get("_perfil_narrador", "divulgador")
    nombre_fmt = plan.get("_nombre_formato", "lista")
    dato_w = plan.get("dato_weird", "dato")

    for i, punto in enumerate(puntos):
        previo = textos[-1][-600:] if textos else ""
        extra = f"Empieza EXACTAMENTE con: \"{plan['gancho']}\" e INTEGRA el dato '{dato_w}'." if i == 0 else (f"Cierra con una síntesis. Menciona '{dato_w}'." if i == len(puntos) - 1 else f"Cliffhanger. Menciona '{dato_w}'.")
        prompt = f"""Escribe el PUNTO {i+1} de {len(puntos)} de un documental de neurociencia para mujeres 45+.

FORMATO: {nombre_fmt.upper()} {formato}
NARRADOR: {perfil} | TEMA: {tema['angulo']} | DATO: {dato_w}
ÍNDICE: {indice}
ESTE PUNTO: {punto.get('titulo', '')}
{extra}
FINAL ANTERIOR: {previo}

═══ REGLAS ═══
- 260-320 palabras. Español neutro. Directo, sin relleno.
- METÁFORA COTIDIANA. PRÁCTICO Y CERCANO.
- Dirigido a MUJERES DE 45+
- NINGÚN dato científico concreto sin respaldo
- Todo dato VERIFICABLE
- Si mencionas %, cita fuente: "según un estudio de..."
- SOLO texto."""
        texto = None
        for intento in range(3):
            t = llm(prompt, temperature=0.85, max_tokens=1000)
            t = limpiar_texto_narracion(t) if t else ""
            if len(t.split()) >= 230:
                prohibida, term = _contiene_afirmacion_prohibida(t)
                if prohibida:
                    print(f"   ⚠️ Punto {i+1} contiene '{term}'. Regenerando...")
                    continue
                texto = t
                break
        if not texto: raise RuntimeError(f"Error punto {i+1}")
        textos.append(texto)
        print(f"   ✅ Punto {i+1}/{len(puntos)}: {len(texto.split())} pal.")
    return textos

def expandir_texto(titulo, texto_actual):
    prompt = f'Relato: "{titulo}". Final:\n"""\n{texto_actual[-500:]}\n"""\nAñade 200-300 palabras educativas para mujeres 45+. SOLO texto.'
    for _ in range(2):
        t = llm(prompt, temperature=0.8, max_tokens=900)
        t = limpiar_texto_narracion(t) if t else ""
        if len(t.split()) > 150:
            prohibida, _ = _contiene_afirmacion_prohibida(t)
            if not prohibida:
                return t
    return ""

OUTROS = [
    "Y hasta aquí llega el video de hoy. Si aprendiste algo nuevo, suscríbete y activa la campanita. Cuéntame en los comentarios: ¿cuál de estos datos te sorprendió más?",
    "Eso fue todo por hoy. Si llegaste hasta el final, déjame un like y suscríbete para no perderte el siguiente. ¿Tú ya sabías alguno de estos datos? Te leo abajo.",
]

# ================= SEGMENTOS Y AUDIO =================
def dividir_en_segmentos(texto, max_palabras=SEG_MAX_PALABRAS):
    oraciones = [o.strip() for o in re.split(r"(?<=[.!?…])\s+", texto) if o.strip()]
    if not oraciones: return [texto]
    segs, actual, cuenta = [], [], 0
    for o in oraciones:
        n = len(o.split())
        if cuenta + n > max_palabras and actual:
            segs.append(" ".join(actual)); actual, cuenta = [o], n
        else:
            actual.append(o); cuenta += n
    if actual: segs.append(" ".join(actual))
    if len(segs) > 1 and len(segs[-1].split()) < 12:
        segs[-2] += " " + segs.pop()
    return segs

def crear_segmentos(puntos_txt):
    segs = []
    for pi, txt in enumerate(puntos_txt):
        for k, p in enumerate(dividir_en_segmentos(txt)):
            segs.append({"punto": pi, "texto": p, "punto_ini": k == 0})
    n = len(segs)
    for i, s in enumerate(segs):
        p = i / max(n - 1, 1)
        s["etapa"] = ("gancho" if p < 0.12 else "contexto" if p < 0.30 else "desarrollo" if p < 0.85 else "conclusion")
    return segs

def duracion_audio(ruta):
    a = AudioFileClip(ruta); d = a.duration; a.close(); return d

def generar_audio(texto, nombre, etapa):
    limpio = re.sub(r'[{}[\]"]', " ", texto)
    limpio = re.sub(r"\s+", " ", limpio).strip()
    if len(limpio) < 10: return None
    ruta = f"temp_audio_{nombre}.mp3"
    rate = RATE_ETAPA.get(etapa, "+4%")
    pitch = VOZ_CANAL.get("tono", "-4Hz")
    voces = [VOZ_CANAL["voz"]] + [v for v in VOCES_RESPALDO if v != VOZ_CANAL["voz"]]
    for voz in voces:
        for intento in range(2):
            async def _go():
                communicate = edge_tts.Communicate(limpio, voz, rate=rate, pitch=pitch)
                await communicate.save(ruta)
            try:
                asyncio.run(_go())
                if os.path.exists(ruta) and os.path.getsize(ruta) > 500: return ruta
            except Exception: time.sleep(2)
    try:
        from gtts import gTTS
        gTTS(text=limpio, lang="es", slow=False).save(ruta)
        if os.path.exists(ruta) and os.path.getsize(ruta) > 500: return ruta
    except Exception: pass
    return None

def sintetizar(segs):
    ok = []
    for i, s in enumerate(segs):
        ruta = generar_audio(s["texto"], s.get("id", i), s["etapa"])
        if not ruta:
            print(f"⚠️ Seg {i} sin audio"); continue
        s["audio"] = ruta
        s["dur_audio"] = duracion_audio(ruta)
        ok.append(s)
        time.sleep(0.2)
    if len(ok) < len(segs) * 0.9: raise RuntimeError("Faltan audios")
    return ok

def construir_timeline(segs):
    t = 0.0
    for s in segs:
        s["inicio"] = t
        s["dur"] = s["dur_audio"] + PAUSA_ETAPA.get(s["etapa"], 0.5)
        t += s["dur"]
    return t

# ================= PEXELS Y CLOUDFLARE =================
POOL_FLUX, POOL_FLUX_INDEX, USADOS_PEXELS = [], 0, set()

def registrar_imagen_flux(ruta):
    if ruta and os.path.exists(ruta) and ruta not in POOL_FLUX:
        POOL_FLUX.append(ruta)

def reutilizar_imagen_flux(idx):
    global POOL_FLUX_INDEX
    if not POOL_FLUX: return None
    original = POOL_FLUX[POOL_FLUX_INDEX % len(POOL_FLUX)]
    POOL_FLUX_INDEX += 1
    if not os.path.exists(original): return None
    try:
        ruta = f"temp_img_{idx}_reused.jpg"
        with open(original, "rb") as src, open(ruta, "wb") as dst:
            dst.write(src.read())
        return ruta
    except Exception: return None

ANTI_DEFORM = ", cinematic wide shot, professional documentary style, 8k, warm natural lighting, mature woman 55 years old in realistic everyday situation, highly detailed, safe to show: woman sitting alone, woman in bed morning, woman by window, woman touching face, no text, no words, no brain, no anatomy"

def generar_imagen_cloudflare(prompt_en, idx, intentos=3):
    if not USAR_IMAGENES_IA or not CLOUDFLARE_ACCOUNT_ID or not CLOUDFLARE_API_TOKEN:
        return None
    url = f"https://api.cloudflare.com/client/v4/accounts/{CLOUDFLARE_ACCOUNT_ID}/ai/run/{CLOUDFLARE_MODEL}"
    headers = {"Authorization": f"Bearer {CLOUDFLARE_API_TOKEN}"}
    payload = {"prompt": prompt_en.strip() + ANTI_DEFORM}
    for i in range(intentos):
        try:
            r = requests.post(url, headers=headers, json=payload, timeout=120)
            if r.status_code == 200:
                ruta = f"temp_img_{idx}.jpg"
                if r.headers.get("Content-Type", "").startswith("image"):
                    with open(ruta, "wb") as f: f.write(r.content)
                else:
                    import base64
                    data = r.json()
                    if "result" in data and "image" in data["result"]:
                        with open(ruta, "wb") as f:
                            f.write(base64.b64decode(data["result"]["image"]))
                    else: continue
                if os.path.exists(ruta) and os.path.getsize(ruta) > 1000:
                    registrar_imagen_flux(ruta)
                    return ruta
            time.sleep(3 * (i + 1))
        except Exception: time.sleep(3)
    return None

def pexels_get(url, params, intentos=3):
    for i in range(intentos):
        try:
            r = requests.get(url, headers={"Authorization": PEXELS_API_KEY}, params=params, timeout=25)
            if r.status_code == 200: time.sleep(0.5); return r.json()
            if r.status_code == 429: time.sleep(20 * (i + 1))
        except Exception: time.sleep(2)
    return None

def buscar_fotos_pexels(query, cantidad=1):
    for pagina in (random.randint(1, 2), 1):
        data = pexels_get("https://api.pexels.com/v1/search",
                         {"query": query, "orientation": "landscape", "size": "large",
                          "per_page": 10, "page": pagina})
        fotos = [f["src"]["large2x"] for f in (data or {}).get("photos", [])]
        random.shuffle(fotos)
        fotos = [u for u in fotos if u not in USADOS_PEXELS]
        if fotos: return fotos[:cantidad]
    return []

def imagen_fallback_pexels(prompt_en, idx):
    if not PEXELS_API_KEY: return None
    query = " ".join(prompt_en.split()[:5])
    urls = buscar_fotos_pexels(query, 1)
    if urls:
        ruta = f"temp_img_{idx}_pexels.jpg"
        if descargar(urls[0], ruta, 15 * 1024 * 1024):
            USADOS_PEXELS.add(urls[0]); return ruta
    return None

def imagen_fallback(idx):
    img = Image.new("RGB", (W, H), (10, 15, 25))
    draw = ImageDraw.Draw(img)
    for y in range(H):
        draw.line([(0, y), (W, y)],
                  fill=(int(10 + 30 * y / H), int(15 + 20 * y / H), int(25 + 40 * y / H)))
    ruta = f"temp_img_{idx}_gradient.jpg"
    img.save(ruta, "JPEG", quality=85)
    return ruta

def planificar_visuales(segs, tema):
    out = [None] * len(segs)
    for ini in range(0, len(segs), 15):
        lote = segs[ini:ini + 15]
        listado = "\n".join(f"{j+1}. {s['texto'][:250]}" for j, s in enumerate(lote))
        prompt = f"""Eres director de fotografía de psicología para mujeres 45+.
Para CADA fragmento devuelve DOS prompts EN INGLÉS:
1. 'flux': 5-8 palabras descriptivas (ej: mature woman 55 alone table night).
2. 'pexels': 3-5 palabras concretas (ej: woman 50s tired morning).

REGLAS:
- Sujeto debe ser MUJER DE 55 AÑOS en situación real (no cerebro, no anatomía)
- PROHIBIDO: brain, anatomy, skull, neuron, hand holding brain

Tema: {tema['tema']}
Fragmentos:
{listado}

SOLO JSON: {{"consultas": [{{"flux": "...", "pexels": "..."}}]}} con {len(lote)} elementos."""
        lista = []
        try: lista = parsear_json(llm(prompt, 0.5, 1200, json_mode=True)).get("consultas", [])
        except Exception: pass
        for j, s in enumerate(lote):
            item = lista[j] if j < len(lista) and isinstance(lista[j], dict) else {}
            q_flux = " ".join(re.sub(r"[^a-zA-Z ]", " ", str(item.get("flux", ""))).split()[:8])
            q_pex = " ".join(re.sub(r"[^a-zA-Z ]", " ", str(item.get("pexels", ""))).split()[:5])
            if any(b in (q_flux + " " + q_pex).lower() for b in MINIATURA_BLACKLIST):
                q_flux = "mature woman 55 realistic everyday situation"
                q_pex = "woman 50s portrait"
            out[ini + j] = {
                "flux": q_flux if len(q_flux) > 10 else "mature woman 55 realistic situation",
                "pexels": q_pex if len(q_pex) > 6 else "woman 50s portrait",
            }
    return out

# ================= RENDER =================
_VIG = {}
def vignette(size, base=1.0, fuerza=0.55):
    k = (size, base)
    if k not in _VIG:
        w, h = size
        y, x = np.ogrid[-1:1:h * 1j, -1:1:w * 1j]
        d = np.clip(np.sqrt(x ** 2 + y ** 2) / 1.414, 0, 1)
        _VIG[k] = ((1 - fuerza * d ** 2.2) * base).astype(np.float32)[..., None]
    return _VIG[k]

def grade(img, etapa):
    img = ImageEnhance.Color(img).enhance(0.92)
    img = ImageEnhance.Contrast(img).enhance({"gancho": 1.10, "conclusion": 1.05}.get(etapa, 1.08))
    img = ImageEnhance.Brightness(img).enhance({"gancho": 1.02, "conclusion": 1.02}.get(etapa, 1.02))
    return Image.blend(img, Image.new("RGB", img.size, (12, 18, 32)), 0.03)

class RenderEscenas:
    def __init__(self, escenas, size, total):
        self.esc, self.size, self.total = escenas, size, total
        self.starts = [e["inicio"] for e in escenas]
        self._ikey = self._img = None
        self.vig_img = vignette(size, 1.0, 0.30)
    def cerrar(self): pass
    def _base(self, e):
        key = (e["path"], e["etapa"])
        if self._ikey != key:
            sz = (int(self.size[0] * 1.2), int(self.size[1] * 1.2))
            im = ImageOps.fit(Image.open(e["path"]).convert("RGB"), sz, Image.LANCZOS)
            arr = np.asarray(grade(im, e["etapa"]), dtype=np.float32) * vignette(sz, 1.0, 0.30)
            self._img, self._ikey = Image.fromarray(arr.astype(np.uint8)), key
        return self._img
    def _frame_img(self, e, lt):
        base = self._base(e); bw, bh = base.size
        p = min(max(lt / e["dur"], 0), 1) if e["dur"] > 0 else 0
        if not e["zin"]: p = 1 - p
        cw = bw / (1 + 0.08 * p); ch = cw * bh / bw
        mx, my = bw - cw, bh - ch
        x0 = min(max(mx / 2 + e["ax"] * mx / 2 * 0.8, 0), mx)
        y0 = min(max(my / 2 + e["ay"] * my / 2 * 0.8, 0), my)
        return np.asarray(base.resize(self.size, Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch)))
    def frame(self, t):
        i = max(0, bisect.bisect_right(self.starts, t) - 1)
        e = self.esc[i]; lt = t - e["inicio"]
        fr = self._frame_img(e, lt); f = 1.0
        if e.get("fade") and lt < 0.6: f = lt / 0.6
        if t > self.total - 1.5: f = min(f, max(0.0, (self.total - t) / 1.5))
        if f < 1.0: fr = (fr.astype(np.float32) * f).astype(np.uint8)
        return fr

def construir_escenas(segs):
    esc = []
    for s in segs:
        n_imgs = max(1, round(s["dur_audio"] / SEG_ESCENA))
        dur_por_img = s["dur"] / n_imgs
        for k in range(n_imgs):
            esc.append({"path": s["medios"][k % len(s["medios"])],
                        "inicio": s["inicio"] + k * dur_por_img,
                        "dur": dur_por_img, "etapa": s["etapa"],
                        "fade": bool(k == 0 and s.get("punto_ini")),
                        "zin": random.random() < 0.65,
                        "ax": random.uniform(-1, 1), "ay": random.uniform(-1, 1)})
    return esc

def mezclar_audio(segs, total, fondo, extras=()):
    clips = [AudioFileClip(s["audio"]).set_start(s["inicio"]) for s in segs] + list(extras)
    narr = CompositeAudioClip(clips)
    capas = [narr]
    if fondo and os.path.exists(fondo):
        try:
            bg = AudioFileClip(fondo)
            bg = concatenate_audioclips([bg] * (int(total / bg.duration) + 1)) if bg.duration < total else bg
            capas.append(bg.subclip(0, total).volumex(VOL_FONDO).audio_fadein(2).audio_fadeout(3))
        except Exception: pass
    return CompositeAudioClip(capas).set_duration(total), clips

def renderizar(escenas, total, audio, size, salida, sufijo=""):
    render = RenderEscenas(escenas, size, total)
    video = VideoClip(render.frame, duration=total).set_audio(audio)
    temp_audio = f"temp_audio_final{sufijo}.m4a"
    video.write_videofile(salida, fps=FPS, codec="libx264", audio_codec="aac",
                          audio_bitrate="192k", threads=4, preset="veryfast",
                          temp_audiofile=temp_audio,
                          ffmpeg_params=["-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart"],
                          logger=None)
    render.cerrar(); video.close()
    try:
        if os.path.exists(temp_audio): os.remove(temp_audio)
    except Exception: pass
    return salida

def obtener_fuente(size, font_idx=0):
    os.makedirs("fonts", exist_ok=True)
    urls = [
        "https://raw.githubusercontent.com/google/fonts/main/ofl/anton/Anton-Regular.ttf",
        "https://raw.githubusercontent.com/google/fonts/main/ofl/oswald/Oswald-Bold.ttf",
        "https://raw.githubusercontent.com/google/fonts/main/ofl/bebasneue/BebasNeue-Regular.ttf",
    ]
    ruta = f"fonts/font_{font_idx}.ttf"
    if not os.path.exists(ruta):
        try:
            r = requests.get(urls[font_idx % len(urls)], timeout=20)
            if r.status_code == 200:
                with open(ruta, "wb") as f: f.write(r.content)
        except Exception: pass
    for p in [ruta, "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        try: return ImageFont.truetype(p, size)
        except Exception: continue
    return ImageFont.load_default()

def buscar_mujer_55_pexels(situacion="", es_short=False):
    if not PEXELS_API_KEY: return None
    queries_base = [
        "woman 55 years old portrait",
        "mature woman 50s sad",
        "woman 50s tired morning",
        "woman 55 alone table",
        "woman 50s thinking window",
        "woman 55 sleeping bed",
        "woman 50s stressed home",
        "woman 50s looking down",
        "mature woman sad face",
        "woman 55 years old alone",
    ]
    if situacion:
        queries_base = [f"{situacion} woman 55"] + queries_base
    queries_base = [q for q in queries_base if not any(b in q.lower() for b in MINIATURA_BLACKLIST)]
    random.shuffle(queries_base)

    for q in queries_base[:5]:
        try:
            data = pexels_get("https://api.pexels.com/v1/search", {
                "query": q,
                "orientation": "portrait" if es_short else "landscape",
                "size": "large",
                "per_page": 10,
                "page": 1,
            })
            fotos = (data or {}).get("photos", [])
            if not fotos: continue
            candidatas = []
            for f in fotos:
                if f["src"]["large2x"] in USADOS_PEXELS: continue
                if f.get("width", 0) < 800: continue
                alt = (f.get("alt", "") + " " + f.get("url", "")).lower()
                if any(b in alt for b in MINIATURA_BLACKLIST): continue
                candidatas.append(f)
            if not candidatas: continue
            foto = random.choice(candidatas[:4])
            ruta = f"temp_thumb_mujer_{random.randint(1000, 9999)}.jpg"
            if descargar(foto["src"]["large2x"], ruta, 15 * 1024 * 1024):
                USADOS_PEXELS.add(foto["src"]["large2x"])
                return ruta
        except Exception: pass
    return None

def dividir_lineas(palabras):
    if len(palabras) <= 2: return palabras[:]
    mejor = None
    for i in range(1, len(palabras)):
        a, b = " ".join(palabras[:i]), " ".join(palabras[i:])
        m = max(len(a), len(b))
        if mejor is None or m < mejor[0]: mejor = (m, [a, b])
    return mejor[1]

def crear_miniatura_ciencia(img_path, texto, salida, font_idx=0, forzar_layout=None, es_short=False):
    if es_short:
        TW, TH = 720, 1280
        layout = 3
    else:
        TW, TH = 1280, 720
        layout = forzar_layout if forzar_layout else random.choice([1, 2, 3, 4])

    try:
        if img_path and os.path.exists(img_path):
            img = Image.open(img_path).convert("RGB")
            img = ImageOps.fit(img, (TW, TH), Image.LANCZOS)
        else:
            img = Image.new("RGB", (TW, TH), (8, 10, 20))
            for y in range(TH):
                ImageDraw.Draw(img).line([(0, y), (TW, y)],
                    fill=(int(5 + 20 * y / TH), int(10 + 25 * y / TH), int(20 + 35 * y / TH)))

        img = ImageEnhance.Contrast(img).enhance(1.35)
        img = ImageEnhance.Color(img).enhance(1.25)
        img = ImageEnhance.Sharpness(img).enhance(2.3)
        img = ImageEnhance.Brightness(img).enhance(1.15)

        grad = Image.new("L", (TW, TH), 0)
        gd = ImageDraw.Draw(grad)
        if es_short:
            for y in range(TH):
                v = int(220 * max(0, 1 - (y / (TH * 0.45))))
                gd.line([(0, y), (TW, y)], fill=v)
        elif layout == 1:
            for x in range(TW): gd.line([(x, 0), (x, TH)], fill=int(200 * max(0, min(1, (x / TW - 0.40) / 0.60))))
        elif layout == 2:
            for x in range(TW): gd.line([(x, 0), (x, TH)], fill=int(200 * max(0, min(1, ((TW - x) / TW - 0.40) / 0.60))))
        elif layout == 3:
            for y in range(TH): gd.line([(0, y), (TW, y)], fill=int(200 * max(0, min(1, (y / TH - 0.35) / 0.65))))
        else:
            for y in range(TH): gd.line([(0, y), (TW, y)], fill=int(200 * max(0, min(1, ((TH - y) / TH - 0.35) / 0.65))))

        img = Image.composite(Image.new("RGB", (TW, TH), (0, 0, 0)), img, grad)
        arr = np.asarray(img, dtype=np.float32) * vignette((TW, TH), 1.0, 0.25)
        img = Image.fromarray(arr.astype(np.uint8)).convert("RGBA")

        texto_upper = texto.upper()
        palabras = texto_upper.split()[:2]
        lineas = dividir_lineas(palabras) if len(palabras) == 2 else palabras

        if es_short:
            x_inicio, max_w = 40, TW - 80
            max_h = int(TH * 0.35)
        elif layout == 1:
            x_inicio, max_w = int(TW * 0.55), TW - int(TW * 0.55) - 40
            max_h = int(TH * 0.75)
        elif layout == 2:
            x_inicio, max_w = 40, int(TW * 0.45) - 40
            max_h = int(TH * 0.75)
        else:
            x_inicio, max_w = 60, TW - 120
            max_h = int(TH * 0.75)

        size_final = 60
        for size in range(180, 55, -6):
            font = obtener_fuente(size, font_idx)
            cajas = [font.getbbox(l) for l in lineas]
            ancho_max = max(b[2] - b[0] for b in cajas)
            alto_total = sum(b[3] - b[1] for b in cajas) + 18 * (len(lineas) - 1)
            if ancho_max <= max_w and alto_total <= max_h:
                size_final = size; break

        font = obtener_fuente(size_final, font_idx)
        cajas = [font.getbbox(l) for l in lineas]
        alto_total = sum(b[3] - b[1] for b in cajas) + 18 * (len(lineas) - 1)

        if es_short:
            y = int(TH * 0.08)
        elif layout in [1, 2]:
            y = (TH - alto_total) // 2
        elif layout == 3:
            y = TH - alto_total - 60
        else:
            y = 60

        pos_lineas = []
        for l, b in zip(lineas, cajas):
            ancho_l = b[2] - b[0]
            x = x_inicio + (max_w - ancho_l) // 2
            pos_lineas.append((l, x, y - b[1]))
            y += (b[3] - b[1]) + 18

        overlay_bg = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
        bg_draw = ImageDraw.Draw(overlay_bg)
        for l, x, yy in pos_lineas:
            bbox = font.getbbox(l)
            bg_draw.rectangle([x - 15, yy - 10, x + (bbox[2] - bbox[0]) + 15, yy + (bbox[3] - bbox[1]) + 10], fill=(0, 0, 0, 160))
        img = Image.alpha_composite(img, overlay_bg)

        estilo = {
            "color_texto": (255, 255, 255),
            "color_acento": (255, 220, 0),
            "stroke": (0, 0, 0),
        }

        glow = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(glow)
        for l, x, yy in pos_lineas:
            gdraw.text((x, yy), l, font=font,
                      fill=estilo["color_acento"] + (255,),
                      stroke_width=14,
                      stroke_fill=estilo["color_acento"] + (255,))
        img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(24)))

        draw = ImageDraw.Draw(img)
        borde = max(8, size_final // 14)
        for i, (l, x, yy) in enumerate(pos_lineas):
            fill = estilo["color_acento"] if (i == len(pos_lineas) - 1) else estilo["color_texto"]
            draw.text((x, yy), l, font=font, fill=fill + (255,),
                     stroke_width=borde, stroke_fill=estilo["stroke"] + (255,))

        rgb = img.convert("RGB")
        for q in (92, 87, 82, 76, 70):
            rgb.save(salida, "JPEG", quality=q, optimize=True)
            if os.path.getsize(salida) < 1_900_000: break

        tipo = "SHORT" if es_short else "LARGO"
        print(f"✅ Miniatura {tipo} [{TW}x{TH}] [Layout {layout}]")
        return True
    except Exception as e:
        print(f"❌ Error miniatura: {e}"); return False

# ================= TAGS =================
def _ascii_tag_yt(t):
    nfd = unicodedata.normalize('NFD', str(t))
    sin_acentos = ''.join(c for c in nfd if unicodedata.category(c) != 'Mn')
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9 ]', '', sin_acentos.lower())).strip()

def _sanitizar_tags_ordenado(tags, max_tags=15, max_chars_tag=50, max_words=6):
    limpios, vistos = [], set()
    for t in tags or []:
        if not isinstance(t, str): continue
        t = _ascii_tag_yt(t)
        if not t or t in vistos or len(t) < 5: continue
        if " " not in t: continue
        if len(t.split()) > max_words: t = " ".join(t.split()[:max_words])
        if len(t) > max_chars_tag: t = t[:max_chars_tag]
        vistos.add(t); limpios.append(t)
        if len(limpios) >= max_tags: break
    return limpios

def construir_tags(tema, plan, es_short=False):
    tema_slug = tema["tema"]
    tags = []
    tags.extend(TAGS_FUERTES_NICHO)
    tema_tags = TAGS_POR_TEMA.get(tema_slug, [])
    for t in tema_tags:
        if t not in tags: tags.append(t)
    for t in plan.get("tags", []):
        if isinstance(t, str) and " " in t:
            if t.lower() not in [x.lower() for x in tags]:
                tags.append(t.lower())
    if len(tags) < 12:
        for b in TAGS_ESPECIFICOS_BACKUP:
            if b.lower() not in [x.lower() for x in tags] and len(tags) < 15:
                tags.append(b.lower())
            if len(tags) >= 12: break
    for kw in tema.get("keywords", []):
        if kw.lower() not in [x.lower() for x in tags] and len(tags) < 15:
            if " " not in kw: kw = kw + " mujeres"
            tags.append(kw.lower())
    limpios = _sanitizar_tags_ordenado(tags, max_tags=15, max_chars_tag=50, max_words=6)
    if len(limpios) < 12:
        for b in TAGS_ESPECIFICOS_BACKUP + ["psicología práctica", "consejos de salud", "mujeres 45+", "bienestar mental"]:
            bl = b.lower()
            if bl not in limpios and len(limpios) < 15:
                limpios.append(bl)
            if len(limpios) >= 12: break
    return limpios[:15]

def validar_tags(tags):
    if len(tags) < 12:
        return False, f"Solo {len(tags)} tags (mínimo 12 requerido)"
    if len(tags) > 15:
        return False, f"{len(tags)} tags (máximo 15)"
    for t in tags:
        if " " not in t:
            return False, f"Tag sin espacios: '{t}'"
        if len(t) > 50:
            return False, f"Tag muy largo: '{t}'"
    total_chars = sum(len(t) for t in tags)
    if total_chars > 500:
        return False, f"Total {total_chars} chars (máx 500)"
    return True, "OK"

def construir_hashtags(tema, plan):
    hs = ["#Psicologia", "#SaludMental", "#Mujeres45", "#Bienestar"] + tema.get("hashtags", [])[:1]
    return " ".join(list(dict.fromkeys(hs))[:5])

def construir_descripcion(plan, tema, caps_ts, sugerencias, hashtags):
    kws = plan.get("palabras_clave", [])
    kw1 = kws[0] if kws else tema["tema"].replace("_", " ")
    dato = plan.get("dato_weird", "")
    resumen = plan.get("resumen", "")
    linea1 = f"🎯 {kw1.title()}: {dato}." if dato else f"🎯 {kw1.title()}: {resumen[:120]}"
    linea2 = f"En este video te explico {plan.get('gancho', '')[:180]}"
    capitulos = "\n".join(f"{ts} {t}" for ts, t in caps_ts)
    rel = ", ".join(sugerencias[:5])
    partes = [
        linea1,
        linea2,
        "",
        f"🔔 SUSCRÍBETE: {CANAL_LINK}?sub_confirmation=1",
        "",
        f"⏰ CAPÍTULOS\n{capitulos}",
        "",
        f"📖 SOBRE ESTE VIDEO\n{resumen}",
        "",
        (f"🔎 BÚSQUEDAS RELACIONADAS: {rel}" if rel else ""),
        "",
        "⚠️ Contenido educativo que NO sustituye consejo profesional. Si tienes síntomas persistentes, consulta a tu médico o psicólogo.",
    ]
    if ACTIVAR_DISCLOSURE_IA: partes.append(DISCLOSURE_TEXT.strip())
    partes.append(hashtags)
    return "\n\n".join(p for p in partes if p)[:4900]

def generar_srt(segs, ruta):
    def ts(x):
        h, m, s = int(x // 3600), int(x % 3600 // 60), x % 60
        return f"{h:02d}:{m:02d}:{int(s):02d},{int((s - int(s)) * 1000):03d}"
    lineas, n = [], 1
    for s in segs:
        pal = s["texto"].split()
        if not pal: continue
        t = s["inicio"]
        for i in range(0, len(pal), 9):
            tr = pal[i:i + 9]
            d = s["dur_audio"] * len(tr) / len(pal)
            lineas.append(f"{n}\n{ts(t)} --> {ts(t + d)}\n{' '.join(tr)}\n")
            n, t = n + 1, t + d
    with open(ruta, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas))
    return ruta

def seleccionar_voz_semana(estado):
    v = random.choice(VOCES_ROTACION)
    return {"voz": v["voz"], "tono": f"{random.randint(-5, 2)}Hz",
            "rate": f"+{random.randint(5, 15)}%"}

def generar_comentario_fijado(plan, tema):
    pregunta = plan.get("pregunta_comentario")
    if not pregunta or len(pregunta) < 20:
        opciones = [
            "¿Tú qué haces cuando no puedes dormir? Cuéntame abajo 👇",
            "¿Te pasa? A los 45+ la memoria cambia. ¿Tú qué notas?",
            "¿Te sientes sola a veces? No eres la única. Cuéntame 👇",
            "¿Has sentido ansiedad después de los 50? Te leo.",
            "¿Qué haces para calmar tu mente? Comparte con otras mujeres.",
        ]
        pregunta = random.choice(opciones)
    return (f"💬 {pregunta}\n\n"
            f"🔔 Suscríbete: {CANAL_LINK}?sub_confirmation=1\n\n"
            f"⚠️ Este contenido es educativo. No sustituye consejo profesional.")

# ================= PUBLICACIÓN =================
def deberia_publicar(estado):
    ult = estado.get("ultima_publicacion")
    if not ult: return True
    try:
        dt = datetime.fromisoformat(ult)
        if dt.tzinfo is None: dt = dt.replace(tzinfo=TZ)
        dias = (datetime.now(TZ).date() - dt.date()).days
        if dias < CICLO_DIAS:
            print(f"⏸️ Ciclo de {CICLO_DIAS} días. Última publicación hace {dias} día(s).")
            return False
        print(f"✅ Ciclo cumplido ({dias} días ≥ {CICLO_DIAS}). Publicando.")
    except ValueError: pass
    return True

def proximo_slot():
    ahora = datetime.now(TZ)
    slot = ahora.replace(hour=HORA_LARGO, minute=0, second=0, microsecond=0)
    if slot - ahora < timedelta(minutes=10): slot += timedelta(days=1)
    return slot

def utc_iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

def subir_video(youtube, ruta, titulo, descripcion, tags, publish_at=None):
    status = {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    if publish_at: status.update({"privacyStatus": "private", "publishAt": publish_at})
    body = {"snippet": {"title": titulo[:100], "description": descripcion[:5000],
                        "tags": tags, "categoryId": CATEGORY_ID,
                        "defaultLanguage": "es", "defaultAudioLanguage": "es"},
            "status": status}
    media = MediaFileUpload(ruta, chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    resp, reintentos = None, 0
    while resp is None:
        try:
            st, resp = req.next_chunk()
            if st: print(f"   ⬆️ {int(st.progress() * 100)}%")
        except (HttpError, ssl.SSLEOFError, ConnectionError, socket.timeout, OSError) as e:
            if isinstance(e, HttpError) and e.resp.status == 400 and "invalidTags" in str(e):
                print(f"⚠️ invalidTags. Reintentando con tags seguros...")
                body["snippet"]["tags"] = _sanitizar_tags_ordenado(tags, max_tags=12, max_chars_tag=25, max_words=3)
                req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
                continue
            es_reintento = (isinstance(e, HttpError) and e.resp.status in (429, 500, 502, 503, 504)) or isinstance(e, (ssl.SSLEOFError, ConnectionError, socket.timeout, OSError))
            if es_reintento and reintentos < 8:
                reintentos += 1; time.sleep(2 ** reintentos); continue
            raise
    print(f"✅ Video subido: https://youtu.be/{resp['id']}" + (f" (programado {publish_at})" if publish_at else ""))
    return resp["id"]

def subir_miniatura(youtube, vid, miniatura_path):
    if miniatura_path and os.path.exists(miniatura_path):
        try:
            youtube.thumbnails().set(videoId=vid,
                media_body=MediaFileUpload(miniatura_path, mimetype="image/jpeg")).execute()
            print(f"✅ Miniatura: {os.path.basename(miniatura_path)}")
            return True
        except Exception as e:
            print(f"⚠️ Miniatura: {e}")
    return False

def extras_post_subida(youtube, vid, miniatura, srt, comentario):
    if miniatura and os.path.exists(miniatura):
        try:
            youtube.thumbnails().set(videoId=vid, media_body=MediaFileUpload(miniatura, mimetype="image/jpeg")).execute()
            print("✅ Miniatura subida")
        except Exception: pass
    if srt and os.path.exists(srt):
        try:
            youtube.captions().insert(part="snippet",
                body={"snippet": {"videoId": vid, "language": "es", "name": "Español", "isDraft": False}},
                media_body=MediaFileUpload(srt, mimetype="application/octet-stream")).execute()
            print("✅ Subtítulos subidos")
        except Exception: pass
    if PLAYLIST_ID:
        try:
            youtube.playlistItems().insert(part="snippet",
                body={"snippet": {"playlistId": PLAYLIST_ID,
                                  "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
            print("✅ Añadido a playlist")
        except Exception: pass
    if comentario:
        try:
            youtube.commentThreads().insert(part="snippet",
                body={"snippet": {"videoId": vid,
                                  "topLevelComment": {"snippet": {"textOriginal": comentario}}}}).execute()
            print("✅ Comentario publicado")
        except Exception as e:
            print(f"⚠️ Comentario: {e}")

# ================= SHORTS =================
def generar_short_scripts(plan, tema):
    puntos_lista = "\n".join(f"- {p.get('titulo','')}: {p.get('resumen','')}" for p in plan.get("puntos", []))
    prompt = f"""Basándote en este video largo de psicología para mujeres 45+, escribe 2 GUIONES para 2 Shorts DIFERENTES.

VIDEO LARGO: {plan.get('titulo_short', '')[:80]}
DATO: {plan.get('dato_weird', '')}
SINOPSIS: {plan.get('resumen', '')[:250]}
PUNTOS:
{puntos_lista}

═══ REGLAS PARA LOS SHORTS ═══
1. Duración: 35-45 segundos (guion 80-110 palabras)
2. GANCHO EN PRIMEROS 3 SEGUNDOS con SITUACIÓN REAL (mujer, edad, problema)
   Ej: "A los 52 años me despertaba a las 3 AM sin razón..."
   Ej: "Después de los 45, la memoria empieza a fallar..."
3. NO usar "te voy a contar", "bienvenidos", "imagínate"
4. Corta ANTES del desenlace
5. Llamada final: "La explicación completa está en el video"
6. Título DIFERENTE cada uno, máx 55 chars con keyword
7. Hashtags DISTINTOS
8. NUNCA uses "debes hacer X para curar Y"
9. NO inventes datos ni porcentajes

SHORT 1 (Regla): título y primera frase con fórmula "Si [situación] después de los 50, no [acción]" en los primeros 3 segundos. Ej: "Si olvidas nombres después de los 50, no es Alzheimer"
SHORT 2 (Solución/Mito): empieza con mito o creencia común

SOLO JSON: {{"short1": {{"titulo": "...", "guion": "...", "hashtags": "#tag1 #tag2"}}, "short2": {{"titulo": "...", "guion": "...", "hashtags": "#tag1 #tag2"}}}}"""
    try:
        txt = llm(prompt, temperature=0.95, max_tokens=1500, json_mode=True)
        data = parsear_json(txt)
        if not (data.get("short1") and data.get("short2")):
            raise ValueError("faltan shorts")
        for k in ("short1", "short2"):
            if len(data[k]["guion"].split()) < 60:
                raise ValueError(f"{k} corto")
        return data
    except Exception as e:
        print(f"⚠️ Error shorts: {e}")
        return None

def crear_short_con_guion(guion_texto, titulo_short, hashtags_short, fondo, indice, salida):
    print(f"   📱 Short {indice} guion: {len(guion_texto.split())} palabras")
    textos = dividir_en_segmentos(guion_texto)
    if not textos: return None, 0
    segs = [{"texto": txt,
             "etapa": "gancho" if i == 0 else ("conclusion" if i == len(textos) - 1 else "desarrollo"),
             "id": f"sh{indice}_{i}"} for i, txt in enumerate(textos)]
    segs = sintetizar(segs)
    if not segs: return None, 0
    total = construir_timeline(segs)
    prompts_short = planificar_visuales(segs, {"tema": "short", "angulo": titulo_short})
    for i, s in enumerate(segs):
        n_imgs = max(1, round(s["dur_audio"] / SEG_ESCENA))
        medios = []
        for k in range(n_imgs):
            img_id = f"sh{indice}_{i}_{k}"
            pv = prompts_short[i] if i < len(prompts_short) else {
                "flux": "mature woman 55 realistic", "pexels": "woman 50s portrait"}
            ruta = (generar_imagen_cloudflare(pv["flux"], img_id)
                    or reutilizar_imagen_flux(img_id)
                    or imagen_fallback_pexels(pv["pexels"], img_id)
                    or imagen_fallback(img_id))
            medios.append(ruta)
        s["medios"] = medios

    fallback_count = sum(1 for s in segs for m in s["medios"] if "gradient" in m)
    total_imgs = sum(len(s["medios"]) for s in segs)
    if total_imgs > 0 and (fallback_count / total_imgs) > 0.5: return None, 0

    cta_texto = random.choice([
        "La explicación completa está en el video del canal.",
        "Esto es solo una parte. El video completo está en el canal.",
    ])
    cta = generar_audio(cta_texto, f"cta_{indice}", "conclusion")
    escenas = construir_escenas(segs)
    extras, total_final = [], total
    if cta:
        d = duracion_audio(cta)
        extras.append(AudioFileClip(cta).set_start(total))
        ult = escenas[-1]
        escenas.append({**ult, "inicio": total, "dur": d + 0.6, "fade": False})
        total_final = total + d + 0.6
    audio, _ = mezclar_audio(segs, total_final, fondo, extras)
    renderizar(escenas, total_final, audio, (1080, 1920), salida, sufijo=f"_s{indice}")
    return salida, total_final

# ================= CHECKLIST MANUAL =================
def generar_checklist_manual(titulo, vid_largo, shorts_info, comentario_texto):
    fecha = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
    short_lines = []
    for i, s in enumerate(shorts_info, 1):
        short_lines.append(f"\n### Short {i}\n- URL: https://youtu.be/{s['vid']}\n- Programado: {s['fecha']}\n- [ ] YouTube Studio → Contenido → buscar este Short\n- [ ] \"Video relacionado\" → pegar URL: https://youtu.be/{vid_largo}\n- [ ] Comentarios → verificar comentario con link fijado (si no, fijarlo manualmente)\n- [ ] Verificar que descripción del Short contiene link al largo\n")
    shorts_section = "".join(short_lines)

    sep = "═" * 60

    lineas = [
        f"# ⚠️ CHECKLIST MANUAL - {fecha}",
        "",
        "## 📹 Video LARGO",
        f"**{titulo}**",
        f"URL: https://youtu.be/{vid_largo}",
        f"Programado para: HOY a las {HORA_LARGO}:00 CDMX",
        "",
        "### Pasos obligatorios en YouTube Studio:",
        "",
        "- [ ] Abrir YouTube Studio → Contenido → este video",
        "- [ ] **Pantalla final** → agregar \"Video anterior del mismo tema\"",
        "- [ ] **Pantalla final** → agregar botón \"Suscripción\"",
        "- [ ] **Comentario fijado** → copiar el texto entre las líneas de iguales y FIJARLO:",
        "",
        sep,
        comentario_texto,
        sep,
        "",
        "- [ ] Verificar que la suscripción dice **@chispasinquietas**",
        "- [ ] Verificar que el video está en la playlist correcta",
        "- [ ] Verificar subtítulos en español",
        "",
        shorts_section,
        "## 📊 Recordatorio 48 horas después",
        "",
        "- [ ] Abrir YouTube Studio → Analytics",
        "- [ ] Registrar VISTAS del largo: ______",
        "- [ ] Registrar CTR del largo: ______%",
        "- [ ] Registrar DURACIÓN PROMEDIO del largo: ______",
        "- [ ] Registrar VISTAS de cada Short",
        "- [ ] Si CTR < 2.5% tras 5K impresiones: cambiar SOLO miniatura",
        "- [ ] **NO cambiar título y miniatura al mismo tiempo**",
        "",
        "## 🔄 Ciclo automático",
        "",
        f"- Video LARGO nuevo: cada {CICLO_DIAS} días (cron 06:00 CDMX)",
        f"- Short 1: mismo día del largo a las {HORA_SHORT_1}:00 CDMX",
        f"- Short 2: día siguiente a las {HORA_SHORT_2}:00 CDMX",
        "",
        "---",
        "**Generado por bot_ciencia.py v12**",
    ]
    with open(CHECKLIST_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas))
    print(f"✅ Checklist: {CHECKLIST_FILE}")

def analizar_48h(youtube, video_id):
    try:
        yta = build("youtubeAnalytics", "v2",
                    credentials=Credentials.from_authorized_user_info(YOUTUBE_USER_TOKEN))
        end = datetime.now(timezone.utc).date()
        start = end - timedelta(days=3)
        r = yta.reports().query(
            ids="channel==MINE",
            startDate=start.isoformat(),
            endDate=end.isoformat(),
            metrics="views,impressions,impressionsCtr,averageViewDuration,averageViewPercentage",
            filters=f"video=={video_id}"
        ).execute()
        rows = r.get("rows", [])
        if not rows: return None
        views, imp, ctr, avg_dur, avg_pct = rows[0]
        return {
            "views": int(views),
            "impressions": int(imp),
            "ctr": round(ctr * 100, 2),
            "avg_duration_seg": int(avg_dur),
            "avg_pct": round(avg_pct * 100, 1),
        }
    except Exception as e:
        print(f"⚠️ Analytics 48h: {e}")
        return None

# ================= MAIN =================
def buscar_archivo(nombre):
    for root, _, files in os.walk("."):
        if "/." in root or "\\." in root: continue
        if nombre in files: return os.path.join(root, nombre)
    return None

def seleccionar_fondo(estado):
    ultimos = estado["ultimos_fondos"]
    disp = [f for f in FONDOS_DISPONIBLES if f not in ultimos[-3:]] or FONDOS_DISPONIBLES[:]
    random.shuffle(disp)
    for f in disp + FONDOS_DISPONIBLES:
        ruta = buscar_archivo(f)
        if ruta:
            estado["ultimos_fondos"] = (ultimos + [f])[-10:]
            print(f"🎵 Fondo: {ruta}")
            return ruta
    return None

def limpiar_temporales():
    for f in os.listdir("."):
        if f.startswith("temp_") or f in ("video_final.mp4", "short_final.mp4", "miniatura.jpg", "subtitulos.srt"):
            try: os.remove(f)
            except OSError: pass

def verificar_envs():
    faltan = [v for v in ("DEEPSEEK_API_KEY", "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN", "YOUTUBE_USER_TOKEN") if not os.getenv(v)]
    if faltan:
        print(f"❌ Faltan variables: {', '.join(faltan)}"); sys.exit(1)
    yt = crear_cliente_youtube()
    if yt is None: sys.exit(1)
    return yt

def main():
    global NUM_PUNTOS, VOZ_CANAL
    youtube = verificar_envs()
    limpiar_temporales()
    estado = cargar_estado()

    if os.getenv("FORCE_PUBLISH") == "true":
        print("⚡ FORCE_PUBLISH activo")
    elif not deberia_publicar(estado):
        sys.exit(0)

    VOZ_CANAL = seleccionar_voz_semana(estado)

    print("=" * 70)
    print("🧠 CHISPAS INQUIETAS - BOT v12 (MUJERES 45+)")
    print(f"📅 {datetime.now(TZ):%Y-%m-%d %H:%M} | 🎤 {VOZ_CANAL['voz']}")
    print(f"🔄 Ciclo: {CICLO_DIAS} días | Largo: {HORA_LARGO}:00 | Short1: {HORA_SHORT_1}:00 | Short2: {HORA_SHORT_2}:00")
    print("=" * 70)

    actualizar_rendimiento(youtube, estado)
    tema = elegir_tema(estado, youtube)
    contexto = random.choice(tema["contextos"])
    formato = random.choice(FORMATOS_NARRACION)
    perfil = random.choice(PERFILES_NARRADOR)
    print(f"🎭 Formato: {formato['nombre']} | Narrador: {perfil}")

    sugerencias = list(dict.fromkeys(
        sugerencias_youtube(tema["seed"]) +
        sugerencias_youtube("psicologia mujeres " + tema["keywords"][0])
    ))[:10]
    fondo = seleccionar_fondo(estado)
    titulos_previos = cargar_json(TITULOS_FILE, {"titulos": []})["titulos"][-20:]

    plan = titulo = None
    for intento in range(6):
        try:
            plan = generar_plan(tema, contexto, sugerencias, titulos_previos, formato, perfil)
            if plan.get("palabras_clave") and tema_ya_usado(" ".join(map(str, plan["palabras_clave"]))):
                raise ValueError("tema repetido")
            titulo = elegir_titulo(plan["titulos"])
            if not titulo: raise ValueError("sin título válido")
            plan["_formato_instruccion"] = formato["instruccion"]
            plan["_perfil_narrador"] = perfil
            plan["_nombre_formato"] = formato["nombre"]
            break
        except Exception as e:
            print(f"⚠️ Plan intento {intento+1}/6: {e}")
            plan = None; time.sleep(5)
    if not plan:
        print("❌ No se pudo generar un plan válido."); sys.exit(1)

    print(f"📌 Título: {titulo}")
    print(f"🎯 Dato weird: {plan.get('dato_weird', 'N/A')}")

    puntos_txt = generar_puntos(plan, tema, contexto)
    n_puntos = len(puntos_txt)
    segs = crear_segmentos(puntos_txt)
    segs = sintetizar(segs)
    total = construir_timeline(segs)
    intentos = 0

    while total < DURACION_MINIMA_SEGUNDOS and intentos < MAX_INTENTOS_EXPANSION:
        extra = expandir_texto(titulo, " ".join(s["texto"] for s in segs))
        intentos += 1
        if not extra: break
        nuevos = [{"punto": n_puntos - 1, "texto": p, "punto_ini": False,
                   "etapa": "conclusion", "id": f"x{intentos}_{k}"}
                  for k, p in enumerate(dividir_en_segmentos(extra))]
        segs += sintetizar(nuevos)
        total = construir_timeline(segs)

    while total > DURACION_MAXIMA_SEGUNDOS and len(segs) > 10:
        segs.pop(); total = construir_timeline(segs)

    if total < DURACION_MINIMA_SEGUNDOS:
        print("❌ Duración insuficiente."); sys.exit(1)

    outro = [{"punto": n_puntos - 1, "texto": random.choice(OUTROS),
              "punto_ini": False, "etapa": "conclusion", "id": "outro"}]
    segs += sintetizar(outro)
    total = construir_timeline(segs)
    print(f"⏱️ Duración final: {total/60:.1f} min")

    prompts_visuales = planificar_visuales(segs, tema)
    for i, s in enumerate(segs):
        n_imgs = max(1, round(s["dur_audio"] / SEG_ESCENA))
        pv = prompts_visuales[i] if i < len(prompts_visuales) else {
            "flux": "mature woman 55 realistic situation",
            "pexels": "woman 50s portrait",
        }
        medios = []
        for k in range(n_imgs):
            img_id = f"{i}_{k}"
            ruta = generar_imagen_cloudflare(pv["flux"], img_id)
            if not ruta:
                ruta = reutilizar_imagen_flux(img_id)
            if not ruta:
                ruta = imagen_fallback_pexels(pv["pexels"], img_id)
            if not ruta:
                ruta = imagen_fallback(img_id)
            medios.append(ruta)
        s["medios"] = medios

    caps_ts = []
    for p in range(n_puntos):
        primero = next((s for s in segs if s["punto"] == p), None)
        nombre = (str(plan["puntos"][p].get("titulo", f"Punto {p+1}"))[:50]
                  if p < len(plan["puntos"]) else f"Punto {p+1}")
        if primero: caps_ts.append((fmt_ts(primero["inicio"]), nombre))
    if caps_ts: caps_ts[0] = ("00:00", caps_ts[0][1])

    tags = construir_tags(tema, plan)
    ok_tags, msg_tags = validar_tags(tags)
    print(f"🏷️  Tags ({len(tags)}): {', '.join(tags[:6])}...")
    if not ok_tags:
        print(f"⚠️ Tags inválidos: {msg_tags}")
        for b in TAGS_ESPECIFICOS_BACKUP:
            if len(tags) >= 15: break
            if b.lower() not in [t.lower() for t in tags]:
                tags.append(b.lower())
        ok_tags, msg_tags = validar_tags(tags)
        if not ok_tags:
            print(f"❌ No se pueden generar 12+ tags válidos. Abortando.")
            print(f"   Tags: {tags}")
            sys.exit(1)
        print(f"✅ Tags corregidos: {len(tags)}")

    hashtags = construir_hashtags(tema, plan)
    descripcion = construir_descripcion(plan, tema, caps_ts, sugerencias, hashtags)
    srt = generar_srt(segs, "subtitulos.srt")
    comentario = generar_comentario_fijado(plan, tema)

    print("🖼️  Generando miniatura LARGA...")
    portada = elegir_texto_portada(plan.get("palabras_portada"), titulo)
    situacion_mini = plan.get("miniatura_escena", "")
    img_mini = buscar_mujer_55_pexels(situacion_mini, es_short=False)
    font_idx = random.randint(0, 2)
    miniatura_ok = crear_miniatura_ciencia(img_mini, portada, "miniatura.jpg", font_idx, es_short=False)
    miniatura = "miniatura.jpg" if miniatura_ok else None

    escenas = construir_escenas(segs)
    audio, _ = mezclar_audio(segs, total, fondo)
    print("🎬 Renderizando video largo...")
    renderizar(escenas, total, audio, (W, H), "video_final.mp4", sufijo="_largo")

    slot = proximo_slot() if PROGRAMAR_PICO else None
    if slot: print(f"🕖 Largo programado: {slot:%Y-%m-%d %H:%M} CDMX")

    vid_largo = subir_video(youtube, "video_final.mp4", titulo, descripcion, tags,
                            utc_iso(slot) if slot else None)
    extras_post_subida(youtube, vid_largo, miniatura, srt, comentario)

    shorts_info = []
    if GENERAR_SHORT:
        print("📱 Generando 2 shorts (1 hoy, 1 mañana)...")
        shorts_data = generar_short_scripts(plan, tema)
        if shorts_data:
            for idx, key in enumerate(("short1", "short2"), start=1):
                sd = shorts_data.get(key, {})
                if not sd: continue
                try:
                    resultado = crear_short_con_guion(
                        sd["guion"], sd["titulo"], sd.get("hashtags", ""),
                        fondo, idx, f"short_{idx}.mp4"
                    )
                    if not resultado or not resultado[0]: continue
                    short_vid_path = resultado[0]

                    tags_short = construir_tags(tema, plan, es_short=True)
                    ok_s, msg_s = validar_tags(tags_short)
                    if not ok_s:
                        print(f"   ⚠️ Tags short {idx} inválidos: {msg_s}")
                        for b in TAGS_ESPECIFICOS_BACKUP:
                            if len(tags_short) >= 12: break
                            if b.lower() not in [t.lower() for t in tags_short]:
                                tags_short.append(b.lower())
                        tags_short = tags_short[:15]

                    t_short = sd["titulo"][:88] + " #Shorts"
                    d_short = (
                        f"{sd['titulo']}\n\n"
                        f"📺 Video completo 👉 https://youtu.be/{vid_largo}\n\n"
                        f"🔔 Suscríbete: {CANAL_LINK}?sub_confirmation=1\n\n"
                        f"#Shorts {sd.get('hashtags', '')}\n\n"
                        f"⚠️ Contenido educativo. No sustituye consejo profesional."
                        + (DISCLOSURE_TEXT if ACTIVAR_DISCLOSURE_IA else "")
                    )

                    if idx == 1:
                        fecha_short = datetime.now(TZ).replace(hour=HORA_SHORT_1, minute=0, second=0, microsecond=0)
                        if fecha_short <= datetime.now(TZ):
                            fecha_short += timedelta(days=1)
                    else:
                        fecha_short = (datetime.now(TZ) + timedelta(days=1)).replace(
                            hour=HORA_SHORT_2, minute=0, second=0, microsecond=0)

                    print(f"   📅 Short {idx} programado: {fecha_short:%Y-%m-%d %H:%M} CDMX")
                    vid_short = subir_video(youtube, short_vid_path, t_short, d_short,
                                            tags_short, utc_iso(fecha_short))

                    print(f"   🖼️  Miniatura SHORT {idx} (720x1280)...")
                    portada_short = elegir_texto_portada(plan.get("palabras_portada"), sd["titulo"])
                    img_short = buscar_mujer_55_pexels(situacion_mini, es_short=True)
                    min_short_path = f"miniatura_short_{idx}.jpg"
                    if crear_miniatura_ciencia(img_short, portada_short, min_short_path,
                                               font_idx, es_short=True):
                        subir_miniatura(youtube, vid_short, min_short_path)

                    try:
                        youtube.commentThreads().insert(
                            part="snippet",
                            body={"snippet": {
                                "videoId": vid_short,
                                "topLevelComment": {"snippet": {
                                    "textOriginal":
                                        f"📖 Video completo aquí 👉 https://youtu.be/{vid_largo}\n\n"
                                        f"🔔 Suscríbete: {CANAL_LINK}?sub_confirmation=1"
                                }}
                            }}
                        ).execute()
                        print(f"   ✅ Short {idx}: comentario con link al largo")
                    except Exception as e:
                        print(f"   ⚠️ Comentario short {idx}: {e}")

                    shorts_info.append({
                        "vid": vid_short,
                        "fecha": fecha_short.strftime("%Y-%m-%d %H:%M"),
                        "titulo": sd["titulo"],
                    })
                except Exception as e:
                    print(f"⚠️ Error short {idx}: {e}")
                    traceback.print_exc()

    generar_checklist_manual(titulo, vid_largo, shorts_info, comentario)

    ahora = datetime.now(TZ).isoformat()
    guardar_titulo(titulo)
    guardar_tema(tema["tema"])
    estado["videos"].append({
        "id": vid_largo, "titulo": titulo, "tema": tema["tema"],
        "formato": formato["nombre"], "perfil": perfil,
        "duracion_min": round(total / 60, 1), "fecha": ahora,
    })
    estado["videos"] = estado["videos"][-60:]
    estado["temas_recientes"] = (estado["temas_recientes"] + [tema["tema"]])[-20:]
    estado["ultima_publicacion"] = ahora

    guardar_json(ESTADO_FILE, estado)
    limpiar_temporales()
    print("🎉 Proceso completo.")
    print(f"📅 Próximo ciclo: +{CICLO_DIAS} días")

if __name__ == "__main__":
    try: main()
    except SystemExit: raise
    except Exception as e:
        print(f"❌ Error fatal: {e}"); traceback.print_exc(); sys.exit(1)
