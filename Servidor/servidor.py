
import os
import jwt

from pathlib import Path
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import FileResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from Servidor.proveedor_ia import preguntar_ia
from Servidor.usuarios import (
    verificar_usuario,
    crear_usuario,
    obtener_id_usuario,
    iniciar_base_datos as iniciar_usuarios
)
from Servidor import memoria_web

JWT_SECRET = os.getenv("AURABOT_JWT_SECRET")

esquema_seguridad = HTTPBearer()
RUTA_WEB = Path(__file__).resolve().parent.parent / "Web"

iniciar_usuarios()
memoria_web.iniciar_base_datos()

app = FastAPI(
    title="AuraBot API",
    description="Servidor oficial de AuraBot Beta",
    version="0.7.0"
)


class InicioSesion(BaseModel):
    nombre: str
    contraseña: str


class RegistroUsuario(BaseModel):
    nombre: str = Field(min_length=3, max_length=30)
    contraseña: str = Field(min_length=8, max_length=128)


class Mensaje(BaseModel):
    texto: str = Field(min_length=1, max_length=4000)
    conversacion_id: int | None = None


@app.get("/web")
def pagina_web():
    archivo = RUTA_WEB / "index.html"

    if not archivo.is_file():
        raise HTTPException(
            status_code=404,
            detail="No se encuentra la página web"
        )

    return FileResponse(archivo)


@app.get("/")
def inicio():
    return {
        "nombre": "AuraBot",
        "version": "0.7.0",
        "estado": "Servidor funcionando"
    }


@app.get("/estado")
def estado():
    return {
        "online": True,
        "mensaje": "AuraBot está funcionando correctamente"
    }


@app.post("/registro")
def registrar_usuario(datos: RegistroUsuario):
    nombre = datos.nombre.strip()

    if not nombre:
        raise HTTPException(
            status_code=400,
            detail="Nombre no válido"
        )

    try:
        creado = crear_usuario(nombre, datos.contraseña)
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="No se ha podido crear el usuario"
        )

    if not creado:
        raise HTTPException(
            status_code=409,
            detail="Ese nombre de usuario ya existe"
        )

    return {
        "registrado": True,
        "mensaje": "Usuario creado correctamente"
    }


@app.post("/login")
def iniciar_sesion(datos: InicioSesion):
    if not JWT_SECRET:
        raise HTTPException(
            status_code=500,
            detail="Servidor sin configurar"
        )

    if not verificar_usuario(datos.nombre, datos.contraseña):
        raise HTTPException(
            status_code=401,
            detail="Usuario o contraseña incorrectos"
        )

    usuario_id = obtener_id_usuario(datos.nombre)

    if usuario_id is None:
        raise HTTPException(
            status_code=401,
            detail="Usuario no encontrado"
        )

    token = jwt.encode(
        {
            "sub": datos.nombre,
            "exp": datetime.now(timezone.utc) + timedelta(hours=12)
        },
        JWT_SECRET,
        algorithm="HS256"
    )

    return {
        "access_token": token,
        "token_type": "bearer"
    }


def verificar_token(
    credenciales: HTTPAuthorizationCredentials = Depends(esquema_seguridad)
):
    if not JWT_SECRET:
        raise HTTPException(
            status_code=500,
            detail="Servidor sin configurar"
        )

    try:
        datos = jwt.decode(
            credenciales.credentials,
            JWT_SECRET,
            algorithms=["HS256"]
        )

        nombre = datos["sub"]
        usuario_id = obtener_id_usuario(nombre)

        if usuario_id is None:
            raise HTTPException(
                status_code=401,
                detail="Usuario no válido"
            )

        return {
            "nombre": nombre,
            "id": usuario_id
        }

    except (jwt.InvalidTokenError, KeyError):
        raise HTTPException(
            status_code=401,
            detail="Sesión inválida o caducada"
        )


@app.get("/conversaciones")
def listar_conversaciones(
    usuario: dict = Depends(verificar_token)
):
    return {
        "conversaciones": memoria_web.obtener_conversaciones(
            usuario["id"]
        )
    }


@app.get("/conversaciones/{conversacion_id}")
def recuperar_conversacion(
    conversacion_id: int,
    usuario: dict = Depends(verificar_token)
):
    mensajes = memoria_web.obtener_mensajes(
        usuario["id"],
        conversacion_id
    )

    if mensajes is None:
        raise HTTPException(
            status_code=404,
            detail="Conversación no encontrada"
        )

    return {
        "conversacion_id": conversacion_id,
        "mensajes": mensajes
    }


@app.delete("/conversaciones/{conversacion_id}")
def borrar_conversacion(
    conversacion_id: int,
    usuario: dict = Depends(verificar_token)
):
    eliminado = memoria_web.eliminar_conversacion(
        usuario["id"],
        conversacion_id
    )

    if not eliminado:
        raise HTTPException(
            status_code=404,
            detail="Conversación no encontrada"
        )

    return {"eliminada": True}


@app.post("/mensaje")
def recibir_mensaje(
    mensaje: Mensaje,
    usuario: dict = Depends(verificar_token)
):
    try:
        usuario_id = usuario["id"]
        conversacion_id = mensaje.conversacion_id

        if conversacion_id is None:
            conversacion_id = memoria_web.crear_conversacion(
                usuario_id,
                mensaje.texto[:50]
            )

        historial_guardado = memoria_web.obtener_mensajes(
            usuario_id,
            conversacion_id
        )

        if historial_guardado is None:
            raise HTTPException(
                status_code=404,
                detail="Conversación no encontrada"
            )

        historial = [
            {
                "role": elemento["rol"],
                "content": elemento["contenido"]
            }
            for elemento in historial_guardado
        ]

        # =====================================
        # GUARDAR RECUERDOS DEL USUARIO
        # =====================================

        texto = mensaje.texto.strip()

        prefijos_recuerdo = (
            "recuerda que ",
            "recuerda: ",
            "acuérdate de que ",
            "acuérdate que "
        )

        for prefijo in prefijos_recuerdo:

            if texto.casefold().startswith(prefijo):

                contenido = texto[len(prefijo):].strip()
                contenido = contenido.strip(" .,;:!?¿¡")

                if contenido:
                    memoria_web.guardar_recuerdo(
                        usuario_id,
                        contenido
                    )

                break

        # =====================================
        # RECUPERAR RECUERDOS DEL USUARIO
        # =====================================

        recuerdos = memoria_web.obtener_recuerdos(usuario_id)

        respuesta = preguntar_ia(
            mensaje.texto,
            historial,
            recuerdos
        )

        if not respuesta:
            raise HTTPException(
                status_code=502,
                detail="AuraBot no ha recibido una respuesta válida"
            )

        memoria_web.guardar_mensaje(
            usuario_id,
            conversacion_id,
            "user",
            mensaje.texto
        )

        memoria_web.guardar_mensaje(
            usuario_id,
            conversacion_id,
            "assistant",
            respuesta
        )

        return {
            "recibido": True,
            "usuario": usuario["nombre"],
            "conversacion_id": conversacion_id,
            "mensaje": mensaje.texto,
            "respuesta": respuesta
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Ha ocurrido un error al consultar AuraBot"
        )
