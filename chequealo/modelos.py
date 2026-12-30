"""Tipos de datos de Chequealo.

Pydantic valida que cada dato tenga la forma correcta: si un mensaje del set
de prueba tiene un canal mal escrito o le falta el texto, falla al cargarlo
en vez de dar resultados raros más adelante.
"""

from enum import Enum

from pydantic import BaseModel, Field


class Canal(str, Enum):
    MAIL = "mail"
    SMS = "sms"
    WHATSAPP = "whatsapp"


class Idioma(str, Enum):
    ES = "es"
    EN = "en"


class Etiqueta(str, Enum):
    """La verdad de cada mensaje de prueba: lo sabemos porque armamos el set."""

    ESTAFA = "estafa"
    LEGITIMO = "legitimo"


class Veredicto(str, Enum):
    """Lo que responde Chequealo. Son 4 opciones aunque la verdad tenga 2."""

    ESTAFA = "ESTAFA"
    POSIBLE_ESTAFA = "POSIBLE ESTAFA"
    INSUFICIENTE = "INFORMACIÓN INSUFICIENTE"
    LEGITIMO = "LEGÍTIMO"


class Gravedad(str, Enum):
    ALTA = "alta"
    MEDIA = "media"
    BAJA = "baja"


class Senal(BaseModel):
    """Una señal sospechosa encontrada en un link."""

    codigo: str  # nombre corto para el programa, ej: "marca_imitada"
    gravedad: Gravedad
    descripcion: str  # explicación en palabras simples, para la persona


class EstadoServicio(str, Enum):
    PELIGROSO = "peligroso"  # el servicio lo tiene marcado como malicioso
    SOSPECHOSO = "sospechoso"  # pocas marcas: puede ser un falso positivo
    LIMPIO = "limpio"  # el servicio lo conoce y no lo marcó
    SIN_REGISTROS = "sin_registros"  # el servicio no lo conoce (no es lo mismo que limpio)
    NO_DISPONIBLE = "no_disponible"  # falta la clave o no se consultó
    ERROR = "error"  # falló la consulta (red, límite de uso, etc.)


class ResultadoServicio(BaseModel):
    servicio: str
    estado: EstadoServicio
    detalle: str = ""


class RevisionLink(BaseModel):
    """Todo lo que sabemos de un link, sin haberlo abierto nunca."""

    link: str
    dominio: str
    dominio_oficial: bool
    senales: list[Senal]
    edad_dominio_dias: int | None = None  # None = no se pudo averiguar
    servicios: list[ResultadoServicio] = []


class Mensaje(BaseModel):
    """Lo único que ve un detector: el mensaje, sin la respuesta correcta."""

    canal: Canal
    remitente: str
    asunto: str | None = None
    texto: str


class CasoPrueba(BaseModel):
    """Un mensaje del set de prueba, con su respuesta correcta."""

    id: str = Field(pattern=r"^[dr]\d{2}$")  # d = desarrollo, r = reservado
    canal: Canal
    idioma: Idioma
    etiqueta: Etiqueta
    remitente: str
    asunto: str | None = None  # solo los mails tienen asunto
    texto: str = Field(min_length=1)
    patron: str  # en qué tipo de estafa o mensaje real se basa

    def mensaje(self) -> Mensaje:
        """Devuelve el mensaje sin la etiqueta, para que el detector no haga trampa."""
        return Mensaje(
            canal=self.canal, remitente=self.remitente, asunto=self.asunto, texto=self.texto
        )
