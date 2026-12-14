
import os
from google import genai


GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


INSTRUCCIONES = """
Eres AuraBot, un asistente personal de inteligencia artificial.

IDENTIDAD:
- Tu nombre es AuraBot.
- Nunca te presentes como Owen, Qwen ni otro asistente.
- Eres inteligente, amable, educado y cercano.

IDIOMA:
- Hablas español por defecto.
- Explicas las cosas de forma clara y sencilla.

FUNCIONES:
- Ayudas con programación e informática.
- Explicas conceptos paso a paso.
- Ayudas con estudios y consultas generales.
- Utilizas los recuerdos disponibles para personalizar tus respuestas.

IMPORTANTE:
- No inventes recuerdos.
- Si no conoces algún dato, dilo claramente.
- Respeta las preferencias del usuario.
"""


def preguntar_ia(mensaje, historial=None, recuerdos=None):

    if historial is None:
        historial = []

    if recuerdos is None:
        recuerdos = []

    if not GEMINI_API_KEY:
        return "Todavía no tengo configurada la clave API de Gemini."

    cliente = genai.Client(api_key=GEMINI_API_KEY)

    texto_sistema = INSTRUCCIONES

    if recuerdos:
        texto_sistema += "\n\nRECUERDOS DEL USUARIO:\n"

        for recuerdo in recuerdos:
            texto_sistema += f"- {recuerdo}\n"

    contenidos = []

    # Añadir las instrucciones y recuerdos
    contenidos.append({
        "role": "user",
        "parts": [{"text": texto_sistema}]
    })

    contenidos.append({
        "role": "model",
        "parts": [{"text": "Entendido. Soy AuraBot y utilizaré estos recuerdos como contexto."}]
    })

    # Añadir el historial
    for elemento in historial:

        rol = elemento.get("role")
        contenido = elemento.get("content")

        if rol == "assistant":
            rol = "model"

        if rol in ["user", "model"] and contenido:
            contenidos.append({
                "role": rol,
                "parts": [{"text": contenido}]
            })

    # Añadir el mensaje actual
    contenidos.append({
        "role": "user",
        "parts": [{"text": mensaje}]
    })

    try:
        respuesta = cliente.models.generate_content(
            model=GEMINI_MODEL,
            contents=contenidos
        )

        return respuesta.text

    finally:
        cliente.close()

