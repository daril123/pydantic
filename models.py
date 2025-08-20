# models.py - Modelos Pydantic Actualizados para Gemini File API
import time
from datetime import datetime
from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel, Field, validator
from enum import Enum

class TipoSolucion(str, Enum):
    VISION_ARTIFICIAL = "VISION_ARTIFICIAL"
    ANALITICA_AVANZADA = "ANALITICA_AVANZADA"
    DESARROLLO_SOFTWARE = "DESARROLLO_SOFTWARE"
    CONSULTORIA = "CONSULTORIA"

class EntornoDespliegue(str, Enum):
    NUBE = "NUBE"
    BORDE = "BORDE"
    HIBRIDO = "HIBRIDO"

class EstadoProceso(str, Enum):
    INICIADO = "INICIADO"
    DOCUMENTOS_SUBIDOS = "DOCUMENTOS_SUBIDOS"
    ARCHIVOS_EN_GEMINI = "ARCHIVOS_EN_GEMINI"
    DATOS_EXTRAIDOS = "DATOS_EXTRAIDOS"
    VALIDACION_CONVERSACIONAL = "VALIDACION_CONVERSACIONAL"
    ESPERANDO_RESPUESTAS = "ESPERANDO_RESPUESTAS"
    PROCESANDO_RESPUESTAS = "PROCESANDO_RESPUESTAS"
    VALIDACION_COMPLETADA = "VALIDACION_COMPLETADA"
    # NUEVO ESTADO PARA REVISIÓN POST-EXPLORACIÓN
    REVISANDO_EXPLORACION = "REVISANDO_EXPLORACION"
    ESPERANDO_CONFIRMACION_EXPLORACION = "ESPERANDO_CONFIRMACION_EXPLORACION"
    # Estados existentes
    PROPUESTA_GENERADA = "PROPUESTA_GENERADA"
    DOCUMENTO_EXPORTADO = "DOCUMENTO_EXPORTADO"
class PreguntaValidacion(BaseModel):
    id: str = Field(..., description="ID único de la pregunta")
    categoria: str = Field(..., description="Categoría de la pregunta")
    pregunta: str = Field(..., description="Texto de la pregunta")
    campo_relacionado: str = Field(..., description="Campo del proyecto relacionado")
    respondida: bool = Field(False, description="Si la pregunta fue respondida")
    respuesta: str = Field("", description="Respuesta proporcionada")
    prioridad: int = Field(1, description="Prioridad de la pregunta (1=alta, 2=media, 3=baja)")
class ValidacionConversacional(BaseModel):
    activa: bool = Field(False, description="Si la validación está activa")
    preguntas_generadas: List[PreguntaValidacion] = Field(default_factory=list, description="Preguntas generadas")
    preguntas_pendientes: List[str] = Field(default_factory=list, description="IDs de preguntas pendientes")
    informacion_faltante: List[str] = Field(default_factory=list, description="Lista de información faltante identificada")
    documento_preguntas_enviado: bool = Field(False, description="Si se envió documento de preguntas")
    esperando_respuesta_usuario: bool = Field(False, description="Si está esperando respuesta del usuario")
    timestamp_inicio: datetime = Field(default_factory=datetime.now, description="Inicio de validación")
    timestamp_ultima_interaccion: datetime = Field(default_factory=datetime.now, description="Última interacción")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
class ProyectoData(BaseModel):
    nombre_cliente: str = Field("", description="Nombre completo del cliente")
    acronimo_cliente: str = Field("", description="Acrónimo o siglas del cliente")  # ✅ CORREGIDO: Default ""
    nombre_proyecto: str = Field("", description="Nombre del proyecto")
    codigo_proyecto: str = Field("", description="Código identificador del proyecto")
    disciplina_proyecto: str = Field("INDUSTRIA 4.0 Y TRANSFORMACION DIGITAL", description="Disciplina del proyecto")
    
    # Lista de tipos de solución
    tipo_solucion: List[TipoSolucion] = Field(default_factory=list, description="Tipos de solución a implementar")
    
    entorno_despliegue: Optional[EntornoDespliegue] = Field(None, description="Entorno de despliegue")
    problematica_cliente: str = Field("", description="Descripción del problema del cliente")
    solucion_general_propuesta: str = Field("", description="Descripción general de la solución propuesta")
    objetivos_especificos: List[str] = Field(default_factory=list, description="Lista de objetivos específicos")
    arquitectura_solucion: str = Field("", description="Descripción de la arquitectura de la solución")
    detalle_tecnico_ejecucion: List[str] = Field(default_factory=list, description="Detalles técnicos de ejecución")
    beneficios_clave: List[str] = Field(default_factory=list, description="Beneficios clave de la solución")
    entregables_clave: List[str] = Field(default_factory=list, description="Entregables principales")
    plazo_ejecucion: str = Field("", description="Plazo estimado de ejecución")
    requerimientos_cliente: List[str] = Field(default_factory=list, description="Requerimientos del cliente")
    forma_pago: str = Field("", description="Modalidad de pago acordada")
    numero_sprints: int = Field(0, description="Número de sprints planificados")

    # ✅ NUEVO: Validador para convertir None a string vacío
    @validator('nombre_cliente', 'acronimo_cliente', 'nombre_proyecto', 'codigo_proyecto', 
              'problematica_cliente', 'solucion_general_propuesta', 'arquitectura_solucion', 
              'plazo_ejecucion', 'forma_pago', pre=True)
    def convert_none_to_empty_string(cls, v):
        """Convierte None a string vacío para evitar errores de validación"""
        return "" if v is None else v

    @validator('numero_sprints', pre=True)
    def validate_sprints(cls, v):
        if v is None:
            return 0
        if isinstance(v, str):
            try:
                v = int(v)
            except ValueError:
                return 0
        if v < 0:
            return 0
        return v

    @validator('tipo_solucion', pre=True)
    def validate_tipo_solucion(cls, v):
        if v is None:
            return []
        if isinstance(v, str):
            # Si es un string, intentar convertir a lista
            if v.strip():
                return [v.strip()]
            else:
                return []
        elif isinstance(v, list):
            valid_values = [e.value for e in TipoSolucion]
            validated = []
            for item in v:
                if isinstance(item, str) and item in valid_values:
                    validated.append(item)
                elif hasattr(item, 'value') and item.value in valid_values:
                    validated.append(item.value)
            return validated
        return []

    # ✅ NUEVO: Validador para listas que podrían ser None
    @validator('objetivos_especificos', 'detalle_tecnico_ejecucion', 'beneficios_clave', 
              'entregables_clave', 'requerimientos_cliente', pre=True)
    def convert_none_to_empty_list(cls, v):
        """Convierte None a lista vacía"""
        if v is None:
            return []
        if isinstance(v, str):
            # Si es un string, dividir por comas o saltos de línea
            if v.strip():
                # Intentar dividir por diferentes separadores
                if ',' in v:
                    return [item.strip() for item in v.split(',') if item.strip()]
                elif '\n' in v:
                    return [item.strip() for item in v.split('\n') if item.strip()]
                else:
                    return [v.strip()]
            return []
        return v if isinstance(v, list) else []

    def get_completitud(self) -> Dict[str, bool]:
        """Retorna el estado de completitud de los campos principales"""
        return {
            "datos_basicos": bool(self.nombre_cliente and self.nombre_proyecto),
            "tipo_solucion": bool(self.tipo_solucion),
            "problematica": bool(self.problematica_cliente),
            "solucion": bool(self.solucion_general_propuesta),
            "objetivos": bool(self.objetivos_especificos),
            "entregables": bool(self.entregables_clave),
            "plazo": bool(self.plazo_ejecucion)
        }

    def get_porcentaje_completitud(self) -> float:
        """Retorna el porcentaje de completitud del proyecto"""
        completitud = self.get_completitud()
        total_campos = len(completitud)
        campos_completos = sum(completitud.values())
        return (campos_completos / total_campos) * 100

class BusquedaContext(BaseModel):
    query: str = Field(..., description="Consulta de búsqueda")
    resultados: List[str] = Field(default_factory=list, description="Resultados de búsqueda")
    contexto_adicional: str = Field("", description="Contexto adicional obtenido")
    timestamp: datetime = Field(default_factory=datetime.now, description="Timestamp de la búsqueda")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class DocumentoSubido(BaseModel):
    nombre_archivo: str = Field(..., description="Nombre del archivo")
    tipo_archivo: str = Field(..., description="Extensión del archivo")
    tamaño_bytes: int = Field(..., description="Tamaño del archivo en bytes")
    ruta_temporal: str = Field(..., description="Ruta temporal del archivo o URI de Gemini")
    procesado: bool = Field(False, description="Si el archivo fue procesado")
    contenido_extraido: str = Field("", description="Contenido extraído del archivo")
    
    # NUEVOS CAMPOS para Gemini File API
    es_archivo_gemini: bool = Field(False, description="Si el archivo está en Gemini")
    gemini_uri: Optional[str] = Field(None, description="URI del archivo en Gemini")
    gemini_file_id: Optional[str] = Field(None, description="ID del archivo en Gemini")
    estado_procesamiento: str = Field("PENDIENTE", description="Estado del procesamiento en Gemini")
    clasificacion_documento: str = Field("general", description="Clasificación del documento (principal, contexto, soporte)")
    prioridad_documento: int = Field(2, description="Prioridad del documento (1=alta, 2=media, 3=baja)")

class GeminiFileContext(BaseModel):
    """Modelo para contextos de archivos en Gemini"""
    context_id: str = Field(..., description="ID único del contexto")
    project_id: str = Field(..., description="ID del proyecto")
    file_uris: List[str] = Field(default_factory=list, description="URIs de archivos en Gemini")
    file_names: List[str] = Field(default_factory=list, description="Nombres de archivos")
    created_at: datetime = Field(default_factory=datetime.now, description="Fecha de creación")
    active: bool = Field(True, description="Si el contexto está activo")
    extraction_completed: bool = Field(False, description="Si se completó la extracción")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class PropuestaState(BaseModel):
    user_id: int = Field(..., description="ID del usuario de Telegram")
    proyecto_data: ProyectoData = Field(default_factory=ProyectoData)
    estado_proceso: EstadoProceso = Field(EstadoProceso.INICIADO)
    documentos_subidos: List[DocumentoSubido] = Field(default_factory=list)
    busquedas_realizadas: List[BusquedaContext] = Field(default_factory=list)
    contenido_generado: str = Field("", description="Contenido de propuesta generado")
    en_revision: bool = Field(False, description="Si está en proceso de revisión")
    comentarios_revision: List[str] = Field(default_factory=list, description="Comentarios de revisión")
    created_at: datetime = Field(default_factory=datetime.now, description="Fecha de creación")
    updated_at: datetime = Field(default_factory=datetime.now, description="Última actualización")
    
    # Campos existentes para Gemini File API
    contexto_archivos_gemini: List[str] = Field(default_factory=list, description="URIs de archivos en Gemini")
    gemini_context_id: Optional[str] = Field(None, description="ID del contexto de archivos en Gemini")
    documento_principal_identificado: Optional[str] = Field(None, description="Nombre del documento principal identificado")
    documentos_contexto: List[str] = Field(default_factory=list, description="Nombres de documentos de contexto")
    
    # Campo existente para validación conversacional
    validacion_conversacional: ValidacionConversacional = Field(default_factory=ValidacionConversacional, description="Contexto de validación conversacional")
    
    # NUEVO CAMPO PARA REVISIÓN POST-EXPLORACIÓN
    revision_exploracion_activa: bool = Field(False, description="Si está en modo de revisión post-exploración")
    documento_exploracion_enviado: Optional[str] = Field(None, description="Nombre del documento de exploración enviado")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

    def actualizar_estado(self, nuevo_estado: EstadoProceso):
        """Actualiza el estado del proceso"""
        self.estado_proceso = nuevo_estado
        self.updated_at = datetime.now()

    def agregar_documento(self, documento: DocumentoSubido):
        """Agrega un documento a la lista"""
        self.documentos_subidos.append(documento)
        self.updated_at = datetime.now()

    def limpiar_documentos(self):
        """Limpia todos los documentos subidos"""
        self.documentos_subidos.clear()
        self.contexto_archivos_gemini.clear()
        self.gemini_context_id = None
        self.documento_principal_identificado = None
        self.documentos_contexto.clear()
        self.updated_at = datetime.now()

    def agregar_busqueda(self, busqueda: BusquedaContext):
        """Agrega una búsqueda realizada"""
        self.busquedas_realizadas.append(busqueda)
        self.updated_at = datetime.now()

    def agregar_contexto_gemini(self, file_uris: List[str], context_id: str):
        """Agrega contexto de archivos de Gemini"""
        self.contexto_archivos_gemini = file_uris
        self.gemini_context_id = context_id
        self.updated_at = datetime.now()

    def identificar_documento_principal(self, documento_principal: str, documentos_contexto: List[str] = None):
        """Identifica el documento principal y los de contexto"""
        self.documento_principal_identificado = documento_principal
        if documentos_contexto:
            self.documentos_contexto = documentos_contexto
        self.updated_at = datetime.now()

    def get_resumen_estado(self) -> str:
        """Retorna un resumen del estado actual"""
        completitud = self.proyecto_data.get_porcentaje_completitud()
        
        archivos_info = ""
        if self.contexto_archivos_gemini:
            archivos_info = f"📁 **Archivos en Gemini:** {len(self.contexto_archivos_gemini)} archivos\n"
            if self.documento_principal_identificado:
                archivos_info += f"🔴 **Documento Principal:** {self.documento_principal_identificado}\n"
            if self.documentos_contexto:
                archivos_info += f"🟡 **Documentos de Contexto:** {len(self.documentos_contexto)} archivos\n"
        else:
            archivos_info = f"📁 **Documentos:** {len(self.documentos_subidos)} archivos\n"
        
        return f"""
**Estado del Proceso:** {self.estado_proceso.value}
**Completitud:** {completitud:.1f}%
{archivos_info}**Búsquedas:** {len(self.busquedas_realizadas)} realizadas
**Propuesta:** {'✅ Generada' if self.contenido_generado else '❌ Pendiente'}
**Contexto Gemini:** {'✅ Activo' if self.gemini_context_id else '❌ No disponible'}
**Última actualización:** {self.updated_at.strftime('%d/%m/%Y %H:%M')}
"""

class ConfiguracionSistema(BaseModel):
    """Configuración general del sistema"""
    gemini_api_key: str = Field(..., description="Clave de API de Gemini")
    telegram_bot_token: str = Field(..., description="Token del bot de Telegram")
    carpeta_input: str = Field("input", description="Carpeta donde se extraen los documentos")
    carpeta_temp: str = Field("temp", description="Carpeta temporal para archivos")
    carpeta_output: str = Field("output", description="Carpeta de salida para documentos generados")
    max_file_size_mb: int = Field(50, description="Tamaño máximo de archivo en MB")
    
    # ACTUALIZADO: Formatos soportados por Gemini File API
    formatos_soportados: List[str] = Field(
        default_factory=lambda: [
            # Formatos que Gemini puede procesar directamente
            '.pdf', '.txt', '.md', '.csv', '.tsv',
            '.docx', '.xlsx', '.pptx',
            '.jpg', '.jpeg', '.png', '.gif', '.webp',
            # Formatos comprimidos (se extraen primero)
            '.zip', '.rar', '.7z'
        ],
        description="Formatos de archivo soportados"
    )
    
    temperatura_extraccion: float = Field(0.1, description="Temperatura para extracción de datos (más baja para mayor precisión)")
    temperatura_generacion: float = Field(0.4, description="Temperatura para generación de propuestas")
    
    # NUEVOS CAMPOS para Gemini File API
    max_files_per_context: int = Field(20, description="Máximo de archivos por contexto en Gemini")
    file_cleanup_hours: int = Field(24, description="Horas antes de limpiar archivos de Gemini")
    gemini_model_name: str = Field("gemini-2.5-pro", description="Modelo de Gemini a usar")
    max_tokens_generation: int = Field(100000, description="Máximo de tokens para generación")

    @validator('max_file_size_mb')
    def validate_file_size(cls, v):
        if v <= 0 or v > 200:
            raise ValueError('El tamaño máximo debe estar entre 1 y 200 MB')
        return v

    @validator('max_files_per_context')
    def validate_max_files(cls, v):
        if v <= 0 or v > 50:
            raise ValueError('El máximo de archivos por contexto debe estar entre 1 y 50')
        return v

class ErrorProcesamiento(BaseModel):
    """Modelo para errores de procesamiento"""
    tipo_error: str = Field(..., description="Tipo de error")
    mensaje: str = Field(..., description="Mensaje de error")
    archivo_afectado: Optional[str] = Field(None, description="Archivo que causó el error")
    timestamp: datetime = Field(default_factory=datetime.now, description="Timestamp del error")
    detalles_adicionales: Dict[str, Any] = Field(default_factory=dict, description="Detalles adicionales del error")
    
    # NUEVO CAMPO para errores de Gemini
    gemini_uri: Optional[str] = Field(None, description="URI de Gemini relacionado con el error")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# NUEVO MODELO para estadísticas de procesamiento
class EstadisticasProcesamiento(BaseModel):
    """Estadísticas del procesamiento con Gemini File API"""
    archivos_procesados: int = Field(0, description="Número de archivos procesados")
    archivos_exitosos: int = Field(0, description="Archivos procesados exitosamente")
    archivos_fallidos: int = Field(0, description="Archivos que fallaron")
    tiempo_procesamiento_segundos: float = Field(0.0, description="Tiempo total de procesamiento")
    documento_principal_identificado: bool = Field(False, description="Si se identificó el documento principal")
    tipos_solucion_identificados: List[str] = Field(default_factory=list, description="Tipos de solución identificados")
    completitud_final: float = Field(0.0, description="Completitud final del proyecto")
    timestamp: datetime = Field(default_factory=datetime.now, description="Timestamp de las estadísticas")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }