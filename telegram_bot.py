# telegram_bot.py - Bot Actualizado para Gemini File API
import logging
import os
import asyncio
import re
import time  # ← NUEVO
from pathlib import Path
from typing import Dict, Optional, List
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, 
    MessageHandler, filters, ContextTypes
)
from telegram.error import BadRequest

# Importaciones de modelos (ACTUALIZAR para incluir los nuevos)
from models import (
    PropuestaState, ProyectoData, TipoSolucion, EntornoDespliegue, 
    EstadoProceso, ConfiguracionSistema, DocumentoSubido, EstadisticasProcesamiento,
    PreguntaValidacion,  # ← NUEVO
    ValidacionConversacional  # ← NUEVO
)
from agents import OrchestrationAgent, GeminiClient

# Configurar logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', 
    level=logging.INFO
)
logger = logging.getLogger(__name__)

class TelegramBot:
    def __init__(self, config: ConfiguracionSistema):
        self.config = config
        self.token = config.telegram_bot_token
        
        # Inicializar agentes
        self.orchestration_agent = OrchestrationAgent(config)
        self.gemini_client = GeminiClient(config.gemini_api_key)
        
        # Estados de usuarios
        self.user_states: Dict[int, PropuestaState] = {}
        
        # Formatos soportados actualizados
        self.compressed_formats = ['.zip', '.rar', '.7z']
        self.gemini_formats = [
            '.pdf', '.txt', '.md', '.csv', '.tsv',
            '.docx', '.xlsx', '.pptx',
            '.jpg', '.jpeg', '.png', '.gif', '.webp'
        ]
    
    def escape_markdown_v2(self, text: str) -> str:
        """Escapa caracteres especiales para MarkdownV2"""
        escape_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
        
        for char in escape_chars:
            text = text.replace(char, f'\\{char}')
        
        return text
    
    def clean_markdown_text(self, text: str) -> str:
        """Limpia texto de caracteres problemáticos para Markdown"""
        problematic_chars = {
            '*': '•',
            '_': '-',
            '`': "'",
            '[': '(',
            ']': ')',
            '|': '/',
            '#': 'No.',
            '\\': '/'
        }
        
        for char, replacement in problematic_chars.items():
            text = text.replace(char, replacement)
        
        return text
    
    def format_list_for_display(self, items: list, max_items: int = 5) -> str:
        """Formatea una lista para mostrar"""
        if not items:
            return "• (No definido)"
        
        display_items = items[:max_items]
        formatted = []
        
        for i, item in enumerate(display_items, 1):
            clean_item = self.clean_markdown_text(str(item))[:100]
            formatted.append(f"{i}. {clean_item}")
        
        if len(items) > max_items:
            formatted.append(f"... y {len(items) - max_items} elementos más")
        
        return '\n'.join(formatted)
    
    async def safe_send_message(self, update_or_chat, text: str, reply_markup=None, **kwargs):
        """Envía mensaje de forma segura"""
        try:
            if hasattr(update_or_chat, 'message'):
                return await update_or_chat.message.reply_text(
                    text, 
                    parse_mode='Markdown',
                    reply_markup=reply_markup,
                    **kwargs
                )
            else:
                return await update_or_chat.send_message(
                    text,
                    parse_mode='Markdown',
                    reply_markup=reply_markup,
                    **kwargs
                )
        except BadRequest as e:
            if "can't parse entities" in str(e).lower():
                logger.warning(f"Error de parsing Markdown: {e}")
                clean_text = self.clean_markdown_text(text)
                try:
                    if hasattr(update_or_chat, 'message'):
                        return await update_or_chat.message.reply_text(
                            clean_text,
                            reply_markup=reply_markup,
                            **kwargs
                        )
                    else:
                        return await update_or_chat.send_message(
                            clean_text,
                            reply_markup=reply_markup,
                            **kwargs
                        )
                except Exception as e2:
                    logger.error(f"Error enviando mensaje limpio: {e2}")
                    simple_message = "Error: No se pudo mostrar el mensaje."
                    if hasattr(update_or_chat, 'message'):
                        return await update_or_chat.message.reply_text(simple_message)
                    else:
                        return await update_or_chat.send_message(simple_message)
            else:
                raise e
    
    def _format_solution_types(self, tipos_solucion: List[TipoSolucion]) -> str:
        """Formatea tipos de solución"""
        if not tipos_solucion:
            return "No definido"
        
        if len(tipos_solucion) == 1:
            return self.clean_markdown_text(tipos_solucion[0].value.replace('_', ' ').title())
        else:
            tipos_texto = [tipo.value.replace('_', ' ').title() for tipo in tipos_solucion]
            return self.clean_markdown_text(', '.join(tipos_texto))

    def create_application(self):
        """Crea la aplicación del bot"""
        application = (
            Application.builder()
            .token(self.token)
            .concurrent_updates(True)
            .build()
        )
        
        # Comandos principales
        application.add_handler(CommandHandler("start", self.start))
        application.add_handler(CommandHandler("help", self.help_command))
        application.add_handler(CommandHandler("nueva_propuesta", self.nueva_propuesta))
        application.add_handler(CommandHandler("estado", self.estado))
        application.add_handler(CommandHandler("explorar", self.explorar))
        application.add_handler(CommandHandler("confirmar", self.confirmar))
        application.add_handler(CommandHandler("analizar_archivos", self.analizar_archivos))
        application.add_handler(CommandHandler("buscar", self.buscar))
        application.add_handler(CommandHandler("generar", self.generar))
        application.add_handler(CommandHandler("exportar", self.exportar))
        application.add_handler(CommandHandler("limpiar", self.limpiar))
        application.add_handler(CommandHandler("estadisticas", self.estadisticas))

        application.add_handler(CommandHandler("test_preguntas", self.test_preguntas))
        
        # Handlers para interacciones
        application.add_handler(CallbackQueryHandler(self.button_handler))
        application.add_handler(MessageHandler(filters.Document.ALL, self.handle_document))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
        
        # Manejo de errores
        application.add_error_handler(self.error_handler)
        
        return application

    
    async def test_preguntas(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Comando /test_preguntas - prueba la generación de preguntas sin afectar estado"""
        user_id = update.effective_user.id
        
        if user_id not in self.user_states:
            await self.safe_send_message(
                update,
                "❌ No hay propuesta activa. Usa `/nueva_propuesta` para comenzar."
            )
            return
        
        state = self.get_user_state(user_id)
        
        test_msg = await self.safe_send_message(
            update,
            "🧪 **Probando generación de preguntas...**\n\n"
            "🤖 Ejecutando prueba de generación dinámica...\n"
            "📊 Verificando conectividad con IA...\n"
            "⏱️ Esto puede tardar 30-60 segundos..."
        )
        
        try:
            # Probar generación de preguntas
            success, test_message, preguntas = await self.orchestration_agent.validation_agent.question_generator.test_question_generation(
                state.proyecto_data
            )
            
            if success and preguntas:
                # Mostrar resumen de la prueba
                preguntas_por_categoria = {}
                preguntas_por_prioridad = {1: 0, 2: 0, 3: 0}
                
                for pregunta in preguntas:
                    cat = pregunta.categoria
                    if cat not in preguntas_por_categoria:
                        preguntas_por_categoria[cat] = 0
                    preguntas_por_categoria[cat] += 1
                    
                    if pregunta.prioridad in preguntas_por_prioridad:
                        preguntas_por_prioridad[pregunta.prioridad] += 1
                
                categorias_texto = ', '.join([f"{cat}: {count}" for cat, count in preguntas_por_categoria.items()])
                prioridades_texto = f"🔴{preguntas_por_prioridad[1]} 🟡{preguntas_por_prioridad[2]} 🟢{preguntas_por_prioridad[3]}"
                
                # Mostrar algunas preguntas de ejemplo
                ejemplo_preguntas = []
                for i, pregunta in enumerate(preguntas[:3]):
                    prioridad_emoji = "🔴" if pregunta.prioridad == 1 else "🟡" if pregunta.prioridad == 2 else "🟢"
                    ejemplo_preguntas.append(f"{prioridad_emoji} {pregunta.pregunta}")
                
                ejemplo_texto = "\n".join(ejemplo_preguntas)
                
                await test_msg.edit_text(
                    f"✅ **Prueba de Generación Exitosa**\n\n"
                    f"🎯 **Resultado:** {len(preguntas)} preguntas generadas correctamente\n"
                    f"📊 **Distribución:** {categorias_texto}\n"
                    f"⚡ **Prioridades:** {prioridades_texto}\n"
                    f"🤖 **Adaptadas a:** {state.proyecto_data.nombre_proyecto}\n\n"
                    f"**Ejemplos de preguntas generadas:**\n{ejemplo_texto}\n\n"
                    f"💡 **El sistema está funcionando correctamente.**\n"
                    f"El sistema generará preguntas específicas basadas en tu proyecto."
                )
                
            else:
                await test_msg.edit_text(
                    "❌ **Prueba de Generación Fallida**\n\n"
                    f"**Error:** {test_message}\n\n"
                    "**Diagnóstico:**\n"
                    "• Verificar conectividad con Gemini API\n"
                    "• Comprobar que la información del proyecto es suficiente\n"
                    "• Revisar logs del sistema\n\n"
                    "**Sugerencias:**\n"
                    "• Completa más información del proyecto\n"
                    "• Verifica tu conexión a internet\n"
                    "• Intenta nuevamente en unos minutos"
                )
                
        except Exception as e:
            logger.error(f"Error en test_preguntas: {e}")
            await test_msg.edit_text(
                "❌ **Error en Prueba de Generación**\n\n"
                f"**Error:** {str(e)}\n\n"
                "**Posibles causas:**\n"
                "• Problema de conectividad\n"
                "• Error en la configuración de Gemini\n"
                "• Información del proyecto insuficiente\n\n"
                "**Sugerencias:**\n"
                "• Verifica tu conexión a internet\n"
                "• Completa más información del proyecto\n"
                "• Contacta soporte si el problema persiste"
            )
    
    async def error_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Maneja errores del bot"""
        logger.error(f"Error en bot: {context.error}")
        
        if update and update.effective_message:
            try:
                await self.safe_send_message(
                    update,
                    "❌ **Error interno del bot**\n\n"
                    "Se produjo un error inesperado. Por favor, intenta nuevamente.\n"
                    "Si el problema persiste, usa `/limpiar` para reiniciar."
                )
            except Exception as e:
                logger.error(f"Error enviando mensaje de error: {e}")
    
    def get_user_state(self, user_id: int) -> PropuestaState:
        """Obtiene o crea el estado de un usuario"""
        if user_id not in self.user_states:
            self.user_states[user_id] = PropuestaState(user_id=user_id)
        return self.user_states[user_id]
    
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Comando /start"""
        user_id = update.effective_user.id
        user_name = update.effective_user.first_name or "Usuario"
        
        welcome_message = f"""
🚀 **¡Hola {user_name}! Sistema de Propuestas Técnicas v8.0**

**✨ NUEVA VERSIÓN CON GEMINI FILE API:**
• Sube archivos directamente a Gemini para mejor análisis
• Procesamiento inteligente de RFPs y documentos técnicos
• Identificación automática de documentos principales vs contexto
• Análisis más preciso y contextual

**📁 FLUJO OPTIMIZADO:**
1. Sube archivo comprimido (ZIP, RAR, 7Z) con todos tus documentos
2. Los archivos se suben automáticamente a Gemini
3. IA identifica RFP principal y documentos de contexto
4. Extracción inteligente enfocada en el proyecto principal
5. Generación de propuesta usando contexto completo

**🔧 Comandos disponibles:**
• `/nueva_propuesta` - Iniciar nueva propuesta
• `/estado` - Ver progreso actual

• `/analizar_archivos` - 🆕 Ver análisis de archivos en Gemini
• `/explorar` - Ver información extraída completa
• `/confirmar` - Validar datos antes de generar
• `/buscar <consulta>` - Investigar información técnica
• `/generar` - Generar propuesta completa
• `/exportar` - Descargar documento Word
• `/estadisticas` - 🆕 Ver estadísticas de procesamiento
• `/limpiar` - Limpiar datos actuales
• `/help` - Ayuda detallada

**🎯 VENTAJAS DE LA NUEVA VERSIÓN:**
• Análisis más profundo de documentos PDF complejos
• Identificación automática de RFPs vs propuestas de referencia
• Mejor extracción de información técnica
• Contexto preservado durante todo el proceso
• Mayor precisión en la generación de propuestas

¡Comienza subiendo un archivo comprimido con tus documentos del proyecto!
        """
        
        await self.safe_send_message(update, welcome_message)
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """✅ ACTUALIZADO: Comando help para estrategia optimizada"""
        help_text = f"""
🚀 **Sistema de Propuestas Técnicas v8.0 MEJORADO**

✨ **NUEVAS FUNCIONALIDADES:**
• Comando /explorar - Ver TODA la información extraída
• Comando /confirmar - Validar datos antes de generar

• Comando /test_preguntas - Probar generación de preguntas
• Análisis priorizado de documentos principales
• Mejor mantenimiento del foco del proyecto

📋 **COMANDOS PRINCIPALES:**

🎯 **Gestión de Propuestas:**
• `/nueva_propuesta` - Iniciar nueva propuesta técnica
• `/explorar` - Ver información extraída detalladamente
• `/confirmar` - Validar datos antes de generar
• `/generar` - Crear propuesta técnica completa
• `/exportar` - Descargar documento Word

❓ **Validación y Preguntas:**

• `/test_preguntas` - Probar generación de preguntas (sin afectar estado)
• `/estado` - Ver estado actual del proyecto

🔍 **Investigación:**
• `/buscar [tema]` - Buscar información técnica específica
• `/estadisticas` - Ver estadísticas del proyecto

🛠️ **Utilidades:**
• `/limpiar` - Limpiar estado actual
• `/ayuda` - Mostrar esta ayuda

📁 **FLUJO RECOMENDADO:**
1. `/nueva_propuesta` - Iniciar proyecto
2. Subir archivo comprimido con documentos
3. `/explorar` - Revisar información extraída
4. `/confirmar` - Validar datos

6. `/generar` - Crear propuesta técnica
7. `/exportar` - Descargar documento Word

💡 **CONSEJOS:**
• Incluye siempre el RFP o especificación principal
• Nombra archivos descriptivamente
• Revisa con /explorar antes de generar
• Usa /test_preguntas para verificar el sistema
• El sistema es más preciso con documentos bien estructurados

🔧 **SOPORTE:**
Si tienes problemas:
• Usa /test_preguntas para diagnosticar
• Verifica tu conexión a internet
• Completa más información del proyecto
• Contacta soporte si el problema persiste

**Versión:** v8.0 MEJORADO
**Estado:** ✅ Sistema operativo
        """
            
        await self.safe_send_message(update, help_text)
    
    async def nueva_propuesta(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Comando /nueva_propuesta"""
        user_id = update.effective_user.id
        
        # Reinicializar estado del usuario
        self.user_states[user_id] = PropuestaState(user_id=user_id)
        
        keyboard = [
            [InlineKeyboardButton("📁 Subir Archivos", callback_data="upload_files")],
            [InlineKeyboardButton("🤖 Analizar Archivos", callback_data="analyze_files")],
            [InlineKeyboardButton("🔍 Explorar Datos", callback_data="explore_data")],
            [InlineKeyboardButton("📊 Ver Estado", callback_data="show_status")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        message = """
✅ **Nueva propuesta técnica iniciada (v8.0)**

**🚀 NUEVO FLUJO CON GEMINI FILE API:**

**📁 Paso 1 - Subir Documentos:**
• Comprime TODOS tus documentos en ZIP, RAR o 7Z
• Incluye el RFP/TDR PRINCIPAL del proyecto
• Agrega propuestas similares como CONTEXTO/REFERENCIA
• Sube el archivo comprimido aquí

**🤖 Procesamiento Automático:**
• Los archivos se suben directamente a Gemini
• IA identifica automáticamente el documento PRINCIPAL
• Otros documentos se clasifican como CONTEXTO
• Extracción inteligente enfocada en el proyecto real

**🔍 Comandos Nuevos:**
• `/analizar_archivos` - Ver qué identificó la IA
• `/explorar` - Información completa extraída
• `/confirmar` - Validar antes de generar

**💡 VENTAJA CLAVE:**
La IA ahora distingue entre tu RFP principal y las propuestas de referencia,
manteniendo el FOCO en tu proyecto específico.

¡Sube tu archivo comprimido para comenzar!
        """
        
        await self.safe_send_message(
            update,
            message,
            reply_markup=reply_markup
        )
    
    async def analizar_archivos(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """✅ ACTUALIZADO: Comando analizar archivos para nueva estrategia"""
        user_id = update.effective_user.id
        
        if user_id not in self.user_states:
            await self.safe_send_message(
                update,
                "❌ No hay propuesta activa. Usa `/nueva_propuesta` para comenzar."
            )
            return
        
        state = self.get_user_state(user_id)
        
        if not state.documentos_subidos:
            await self.safe_send_message(
                update,
                "❌ **No hay archivos para analizar**\n\n"
                "Sube un archivo comprimido con documentos del proyecto primero."
            )
            return
        
        analysis_text = f"""🤖 **ANÁLISIS OPTIMIZADO - Estrategia de Contexto Inteligente**

    ═════════════════════════════════════════

    📊 **NUEVA ESTRATEGIA IMPLEMENTADA:**
    • Archivos procesados SOLO para extracción de datos
    • Contexto liberado para generación detallada de propuestas
    • Información estructurada extraída y lista para uso
    • Archivos eliminados automáticamente de Gemini

    ═════════════════════════════════════════

    🔍 **PROCESAMIENTO COMPLETADO:**
    • Estado actual: {state.estado_proceso.value}
    • Archivos procesados: {len(state.documentos_subidos)}
    • Datos extraídos: ✅ Información estructurada disponible
    • Contexto optimizado: ✅ Listo para generación eficiente

    ═════════════════════════════════════════

    📋 **ARCHIVOS PROCESADOS Y EXTRAÍDOS:**
    """
        
        principales = [d for d in state.documentos_subidos if d.prioridad_documento == 1]
        contexto = [d for d in state.documentos_subidos if d.prioridad_documento == 2]
        soporte = [d for d in state.documentos_subidos if d.prioridad_documento == 3]
        
        if principales:
            analysis_text += f"\n🔴 **DOCUMENTOS PRINCIPALES ({len(principales)}):**\n"
            for doc in principales[:3]:
                analysis_text += f"• {self.clean_markdown_text(doc.nombre_archivo)} - ✅ Datos extraídos\n"
        
        if contexto:
            analysis_text += f"\n🟡 **DOCUMENTOS DE CONTEXTO ({len(contexto)}):**\n"
            for doc in contexto[:3]:
                analysis_text += f"• {self.clean_markdown_text(doc.nombre_archivo)} - ✅ Información complementaria\n"
        
        if soporte:
            analysis_text += f"\n🟢 **DOCUMENTOS DE SOPORTE ({len(soporte)}):**\n"
            for doc in soporte[:2]:
                analysis_text += f"• {self.clean_markdown_text(doc.nombre_archivo)} - ✅ Contexto adicional\n"
        
        analysis_text += f"""
    ═════════════════════════════════════════

    🚀 **VENTAJAS DE LA NUEVA ESTRATEGIA:**
    • 📈 Contexto completo disponible para generación
    • ⚡ Procesamiento más eficiente y rápido
    • 💰 Uso optimizado de recursos de IA
    • 🎯 Generación de propuestas más detalladas
    • 🧹 Limpieza automática de archivos temporales

    💡 **PRÓXIMOS PASOS OPTIMIZADOS:**
    • `/explorar` - Ver información estructurada extraída
    • `/confirmar` - Validar datos antes de generar
    • `/buscar <tema>` - Investigar aspectos específicos
    • `/generar` - Crear propuesta con contexto completo disponible

    🔍 **INFORMACIÓN DISPONIBLE:**
    • Todos los datos están estructurados y listos
    • No se requieren archivos adicionales para generación
    • El sistema tiene contexto completo para crear propuestas detalladas
    """
        
        await self.safe_send_message(update, analysis_text)
    
    async def explorar(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Comando /explorar mejorado - genera documento completo y activa modo revisión"""
        user_id = update.effective_user.id
        
        if user_id not in self.user_states:
            await self.safe_send_message(
                update,
                "❌ No hay propuesta activa. Usa `/nueva_propuesta` para comenzar."
            )
            return
        
        state = self.get_user_state(user_id)
        proyecto = state.proyecto_data
        
        # Mostrar mensaje de generación
        processing_msg = await self.safe_send_message(
            update,
            "📄 **Generando documento completo de exploración...**\n\n"
            "🔍 Compilando toda la información extraída...\n"
            "📊 Calculando estadísticas de completitud...\n"
            "⏱️ Un momento por favor..."
        )
        
        try:
            # Generar documento completo de exploración (método existente)
            documento_completo = await self._generate_complete_exploration_document(state)
            
            # Crear archivo temporal
            temp_dir = Path(self.config.carpeta_temp) / f"user_{user_id}"
            temp_dir.mkdir(exist_ok=True, parents=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"Exploracion_Completa_{proyecto.nombre_proyecto or 'Proyecto'}_{timestamp}.md"
            file_path = temp_dir / filename
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(documento_completo)
            
            # Enviar archivo
            with open(file_path, 'rb') as doc_file:
                await update.message.reply_document(
                    document=InputFile(doc_file, filename=filename),
                    caption=f"🔍 **Exploración Completa del Proyecto**\n\n"
                            f"📊 **Estado:** {proyecto.get_porcentaje_completitud():.1f}% completo\n"
                            f"👤 **Cliente:** {proyecto.nombre_cliente}\n"
                            f"🎯 **Proyecto:** {proyecto.nombre_proyecto}\n"
                            f"🔧 **Tipo:** {self._format_solution_types(proyecto.tipo_solucion)}\n\n"
                            f"📄 **Documento con información completa y detallada**"
                )
            
            # ✅ ACTIVAR MODO DE REVISIÓN POST-EXPLORACIÓN
            await self._activate_exploration_review_mode(state, processing_msg, filename)
            
            # Limpiar archivo temporal
            try:
                file_path.unlink()
            except:
                pass
            
        except Exception as e:
            logger.error(f"Error generando documento de exploración: {e}")
            await processing_msg.edit_text(
                f"❌ **Error generando documento**\n\n"
                f"No se pudo generar el documento completo: {str(e)}\n\n"
                f"**Alternativa:** Usa `/estado` para ver información resumida"
            )

    # ✅ NUEVO MÉTODO: Activar modo de revisión post-exploración
    async def _activate_exploration_review_mode(self, state: PropuestaState, processing_msg, filename: str):
        """Activa el modo de revisión después de enviar el documento de exploración"""
        try:
            # Actualizar estado para revisión
            state.actualizar_estado(EstadoProceso.REVISANDO_EXPLORACION)
            state.revision_exploracion_activa = True
            state.documento_exploracion_enviado = filename
            
            completitud = state.proyecto_data.get_porcentaje_completitud()
            
            await processing_msg.edit_text(
                f"✅ **Documento Enviado - Modo Revisión Activado**\n\n"
                f"📄 **Archivo:** {filename}\n"
                f"📊 **Completitud actual:** {completitud:.1f}%\n\n"
                f"🔍 **MODO REVISIÓN ACTIVO**\n"
                f"Ahora puedes revisar el documento y hacer modificaciones específicas.\n\n"
                f"**📝 Comandos de revisión disponibles:**\n"
                f"• `confirmar` - Confirmar información y continuar\n"
                f"• `modificar <instrucciones>` - Hacer cambios específicos\n"
                f"• `/confirmar` - Generar confirmación completa\n"
                f"• `/generar` - Proceder directamente a generar propuesta\n\n"
                f"• `/modificar` - despues del comando puedes añadir las partes que deseas modificar en lenguaje natural\n\n"
                f"**💡 Ejemplos de modificaciones:**\n"
                f"• `modificar agregar beneficio: Reducción de costos operativos`\n"
                f"• `modificar cambiar plazo_ejecucion: 3 meses`\n"
                f"• `modificar mejorar arquitectura con detalles de AWS`\n\n"
                f"**⏳ Esperando tu revisión...**"
            )
            
            logger.info(f"🔍 Modo revisión post-exploración activado para usuario {state.user_id}")
            
        except Exception as e:
            logger.error(f"Error activando modo revisión: {e}")
            await processing_msg.edit_text(
                f"✅ **Documento enviado correctamente**\n\n"
                f"📄 **Archivo:** {filename}\n\n"
                f"⚠️ No se pudo activar modo revisión automático.\n"
                f"**Puedes continuar con:**\n"
                f"• `/confirmar` - Validar información\n"
                f"• `/generar` - Crear propuesta técnica"
            )

    async def _generate_complete_exploration_document(self, state: PropuestaState) -> str:
        """✅ NUEVO: Genera documento completo de exploración"""
        proyecto = state.proyecto_data
        completitud = proyecto.get_completitud()
        porcentaje = proyecto.get_porcentaje_completitud()
        
        documento = f"""# EXPLORACIÓN COMPLETA DEL PROYECTO - Gemini IA v8.0

    **Cliente:** {proyecto.nombre_cliente or 'No definido'}  
    **Proyecto:** {proyecto.nombre_proyecto or 'No definido'}  
    **Fecha de análisis:** {datetime.now().strftime('%d/%m/%Y %H:%M')}  
    **Completitud general:** {porcentaje:.1f}%

    ═════════════════════════════════════════════════════════════════

    ## 📋 INFORMACIÓN BÁSICA COMPLETA

    ### 🏢 Datos del Cliente
    - **Nombre completo:** {proyecto.nombre_cliente or 'No definido'}
    - **Acrónimo:** {proyecto.acronimo_cliente or 'No definido'}

    ### 🎯 Datos del Proyecto
    - **Nombre del proyecto:** {proyecto.nombre_proyecto or 'No definido'}
    - **Código del proyecto:** {proyecto.codigo_proyecto or 'No definido'}
    - **Disciplina:** {proyecto.disciplina_proyecto}

    ═════════════════════════════════════════════════════════════════

    ## 🔧 CONFIGURACIÓN TÉCNICA DETALLADA

    ### 💡 Tipo de Solución
    **Estado:** {'✅ Completo' if proyecto.tipo_solucion else '❌ Faltante'}
    """
        
        if proyecto.tipo_solucion:
            documento += f"**Tipos definidos:** {len(proyecto.tipo_solucion)} tipo(s)\n"
            for i, tipo in enumerate(proyecto.tipo_solucion, 1):
                documento += f"{i}. {tipo.value.replace('_', ' ').title()}\n"
        else:
            documento += "**Tipos definidos:** Ninguno\n"
        
        documento += f"""
    ### 🌐 Entorno de Despliegue
    **Estado:** {'✅ Completo' if proyecto.entorno_despliegue else '❌ Faltante'}
    **Entorno:** {proyecto.entorno_despliegue.value if proyecto.entorno_despliegue else 'No definido'}

    ### 📅 Configuración de Proyecto
    - **Número de sprints:** {proyecto.numero_sprints if proyecto.numero_sprints > 0 else 'No definido'}
    - **Plazo de ejecución:** {proyecto.plazo_ejecucion or 'No definido'}
    - **Forma de pago:** {proyecto.forma_pago or 'No definida'}

    ═════════════════════════════════════════════════════════════════

    ## 📝 DESCRIPCIÓN COMPLETA DEL PROYECTO

    ### 🔴 Problemática del Cliente
    **Estado:** {'✅ Completa' if completitud['problematica'] else '❌ Faltante'}
    **Contenido:**
    {proyecto.problematica_cliente or 'No definida - Se requiere más información sobre el problema que enfrenta el cliente'}

    ### 💡 Solución General Propuesta
    **Estado:** {'✅ Completa' if completitud['solucion'] else '❌ Faltante'}
    **Contenido:**
    {proyecto.solucion_general_propuesta or 'No definida - Se requiere descripción de la solución propuesta'}

    ### 🏗️ Arquitectura de la Solución
    **Estado:** {'✅ Completa' if proyecto.arquitectura_solucion and len(proyecto.arquitectura_solucion.strip()) > 20 else '❌ Faltante'}
    **Contenido:**
    {proyecto.arquitectura_solucion or 'No definida - Se requiere descripción de la arquitectura técnica'}

    ═════════════════════════════════════════════════════════════════

    ## 📊 ANÁLISIS DETALLADO POR SECCIONES

    ### 🎯 Objetivos Específicos
    **Estado:** {'✅ Completos' if completitud['objetivos'] else '❌ Faltantes'}
    **Cantidad:** {len(proyecto.objetivos_especificos)} objetivos definidos

    """
        
        if proyecto.objetivos_especificos:
            for i, objetivo in enumerate(proyecto.objetivos_especificos, 1):
                documento += f"{i}. {objetivo}\n"
        else:
            documento += "No se han definido objetivos específicos\n"
        
        documento += f"""
    ### 🔧 Detalles Técnicos de Ejecución
    **Estado:** {'✅ Completos' if proyecto.detalle_tecnico_ejecucion else '❌ Faltantes'}
    **Cantidad:** {len(proyecto.detalle_tecnico_ejecucion)} detalles definidos

    """
        
        if proyecto.detalle_tecnico_ejecucion:
            for i, detalle in enumerate(proyecto.detalle_tecnico_ejecucion, 1):
                documento += f"{i}. {detalle}\n"
        else:
            documento += "No se han definido detalles técnicos de ejecución\n"
        
        documento += f"""
    ### ✨ Beneficios Clave
    **Estado:** {'✅ Completos' if proyecto.beneficios_clave else '❌ Faltantes'}
    **Cantidad:** {len(proyecto.beneficios_clave)} beneficios definidos

    """
        
        if proyecto.beneficios_clave:
            for i, beneficio in enumerate(proyecto.beneficios_clave, 1):
                documento += f"{i}. {beneficio}\n"
        else:
            documento += "No se han definido beneficios clave\n"
        
        documento += f"""
    ### 📦 Entregables Clave
    **Estado:** {'✅ Completos' if completitud['entregables'] else '❌ Faltantes'}
    **Cantidad:** {len(proyecto.entregables_clave)} entregables definidos

    """
        
        if proyecto.entregables_clave:
            for i, entregable in enumerate(proyecto.entregables_clave, 1):
                documento += f"{i}. {entregable}\n"
        else:
            documento += "No se han definido entregables clave\n"
        
        documento += f"""
    ### 📋 Requerimientos del Cliente
    **Estado:** {'✅ Completos' if proyecto.requerimientos_cliente else '❌ Faltantes'}
    **Cantidad:** {len(proyecto.requerimientos_cliente)} requerimientos definidos

    """
        
        if proyecto.requerimientos_cliente:
            for i, req in enumerate(proyecto.requerimientos_cliente, 1):
                documento += f"{i}. {req}\n"
        else:
            documento += "No se han definido requerimientos del cliente\n"
        
        # ✅ INFORMACIÓN DE VALIDACIÓN CONVERSACIONAL
        documento += f"""
    ═════════════════════════════════════════════════════════════════

    ## 🤖 ESTADO DE VALIDACIÓN CONVERSACIONAL

    ### 📊 Resumen de Validación
    - **Validación activa:** {'✅ Sí' if state.validacion_conversacional.activa else '❌ No'}
    - **Estado del proceso:** {state.estado_proceso.value}
    - **Documento de preguntas enviado:** {'✅ Sí' if state.validacion_conversacional.documento_preguntas_enviado else '❌ No'}
    - **Esperando respuesta:** {'✅ Sí' if state.validacion_conversacional.esperando_respuesta_usuario else '❌ No'}

    """
        
        if state.validacion_conversacional.preguntas_generadas:
            documento += f"### ❓ Preguntas Generadas ({len(state.validacion_conversacional.preguntas_generadas)})\n\n"
            
            for i, pregunta in enumerate(state.validacion_conversacional.preguntas_generadas, 1):
                estado_emoji = "✅" if pregunta.respondida else "❌"
                prioridad_emoji = "🔴" if pregunta.prioridad == 1 else "🟡" if pregunta.prioridad == 2 else "🟢"
                
                documento += f"{i}. {estado_emoji} {prioridad_emoji} **{pregunta.categoria.title()}**\n"
                documento += f"   Pregunta: {pregunta.pregunta}\n"
                documento += f"   Campo relacionado: {pregunta.campo_relacionado}\n"
                
                if pregunta.respondida and pregunta.respuesta:
                    documento += f"   Respuesta: {pregunta.respuesta[:100]}{'...' if len(pregunta.respuesta) > 100 else ''}\n"
                
                documento += "\n"
        
        documento += f"""
    ═════════════════════════════════════════════════════════════════

    ## 📈 ANÁLISIS DE COMPLETITUD FINAL

    ### 🎯 Estado por Sección
    """
        
        for campo, estado in completitud.items():
            emoji = "✅" if estado else "❌"
            documento += f"• {emoji} {campo.replace('_', ' ').title()}\n"
        
        documento += f"""
    ### 📊 Métricas Generales
    - **Completitud total:** {porcentaje:.1f}%
    - **Campos completos:** {sum(completitud.values())}/{len(completitud)}
    - **Búsquedas realizadas:** {len(state.busquedas_realizadas)}
    - **Archivos procesados:** {len(state.documentos_subidos)}

    ### 🤖 Información Gemini IA
    - **Archivos en contexto Gemini:** {len(state.contexto_archivos_gemini)}
    - **Contexto ID:** {state.gemini_context_id or 'No asignado'}
    - **Documento principal identificado:** {state.documento_principal_identificado or 'No identificado'}

    ═════════════════════════════════════════════════════════════════

    ## 🚀 PRÓXIMOS PASOS RECOMENDADOS

    """
        
        if porcentaje >= 95:
            documento += """### ✅ PROYECTO LISTO PARA GENERACIÓN
    - La información está suficientemente completa
    - Se puede proceder a generar la propuesta técnica
    - Usar comando `/generar` para crear el documento final

    """
        elif porcentaje >= 80:
            documento += """### 🟡 PROYECTO PARCIALMENTE COMPLETO
    - La información básica está disponible
    - Se recomienda completar campos faltantes antes de generar
    - Considerar usar validación conversacional si está disponible

    """
        else:
            documento += """### ❌ PROYECTO NECESITA MÁS INFORMACIÓN
    - Información insuficiente para generar propuesta de calidad
    - Se requiere completar campos críticos faltantes
    - Activar validación conversacional o proporcionar más datos

    """
        
        documento += f"""
    ### 💡 Comandos Útiles
    - `/confirmar` - Validar estado actual y ver recomendaciones
    - `/buscar <tema>` - Investigar información específica
    - `/generar` - Crear propuesta técnica (si completitud >= 80%)
    - `/limpiar` - Reiniciar proceso si es necesario

    ═════════════════════════════════════════════════════════════════

    ## ⏰ INFORMACIÓN TEMPORAL

    - **Proyecto creado:** {state.created_at.strftime('%d/%m/%Y %H:%M')}
    - **Última actualización:** {state.updated_at.strftime('%d/%m/%Y %H:%M')}
    - **Validación iniciada:** {state.validacion_conversacional.timestamp_inicio.strftime('%d/%m/%Y %H:%M') if state.validacion_conversacional.timestamp_inicio else 'No iniciada'}
    - **Última interacción:** {state.validacion_conversacional.timestamp_ultima_interaccion.strftime('%d/%m/%Y %H:%M') if state.validacion_conversacional.timestamp_ultima_interaccion else 'No registrada'}

    ═════════════════════════════════════════════════════════════════

    *Documento generado automáticamente por Sistema de Propuestas Técnicas Gemini IA v8.0*
    *Fecha de generación: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}*
    """
        
        return documento
    async def estadisticas(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """NUEVO COMANDO: Mostrar estadísticas de procesamiento"""
        user_id = update.effective_user.id
        
        if user_id not in self.user_states:
            await self.safe_send_message(
                update,
                "❌ No hay propuesta activa. Usa `/nueva_propuesta` para comenzar."
            )
            return
        
        state = self.get_user_state(user_id)
        proyecto = state.proyecto_data
        
        # Calcular estadísticas
        archivos_totales = len(state.documentos_subidos)
        archivos_gemini = len(state.contexto_archivos_gemini)
        archivos_principales = len([d for d in state.documentos_subidos if d.prioridad_documento == 1])
        archivos_contexto = len([d for d in state.documentos_subidos if d.prioridad_documento == 2])
        archivos_soporte = len([d for d in state.documentos_subidos if d.prioridad_documento == 3])
        
        tiempo_transcurrido = (state.updated_at - state.created_at).total_seconds()
        
        estadisticas_text = f"""📊 **ESTADÍSTICAS DE PROCESAMIENTO GEMINI IA**

═════════════════════════════════════════

⏱️ **TIEMPO Y RENDIMIENTO:**
• Tiempo transcurrido: {tiempo_transcurrido/60:.1f} minutos
• Creado: {state.created_at.strftime('%d/%m/%Y %H:%M')}
• Última actualización: {state.updated_at.strftime('%d/%m/%Y %H:%M')}
• Estado actual: {state.estado_proceso.value}

═════════════════════════════════════════

📁 **PROCESAMIENTO DE ARCHIVOS:**
• Total de archivos: {archivos_totales}
• Archivos en Gemini: {archivos_gemini}
• Contexto ID: {state.gemini_context_id or 'No asignado'}

🎯 **CLASIFICACIÓN POR PRIORIDAD:**
• 🔴 Alta prioridad: {archivos_principales} archivos
• 🟡 Media prioridad: {archivos_contexto} archivos  
• 🟢 Baja prioridad: {archivos_soporte} archivos

═════════════════════════════════════════

🧠 **INTELIGENCIA ARTIFICIAL:**
• Documento principal identificado: {'✅ Sí' if state.documento_principal_identificado else '❌ No'}
• Documentos de contexto: {len(state.documentos_contexto)}
• Tipos de solución identificados: {len(proyecto.tipo_solucion)}
• Completitud del proyecto: {proyecto.get_porcentaje_completitud():.1f}%

═════════════════════════════════════════

🔍 **INVESTIGACIÓN Y BÚSQUEDAS:**
• Búsquedas realizadas: {len(state.busquedas_realizadas)}
• Última búsqueda: {state.busquedas_realizadas[-1].timestamp.strftime('%d/%m %H:%M') if state.busquedas_realizadas else 'Ninguna'}

═════════════════════════════════════════

📋 **ANÁLISIS DE COMPLETITUD:**
"""
        
        completitud = proyecto.get_completitud()
        for campo, estado in completitud.items():
            emoji = "✅" if estado else "❌"
            campo_limpio = campo.replace('_', ' ').title()
            estadisticas_text += f"• {emoji} {campo_limpio}\n"
        
        estadisticas_text += f"""
═════════════════════════════════════════

🎯 **ELEMENTOS IDENTIFICADOS:**
• Objetivos específicos: {len(proyecto.objetivos_especificos)}
• Beneficios clave: {len(proyecto.beneficios_clave)}
• Entregables clave: {len(proyecto.entregables_clave)}
• Detalles técnicos: {len(proyecto.detalle_tecnico_ejecucion)}
• Requerimientos cliente: {len(proyecto.requerimientos_cliente)}

═════════════════════════════════════════

📈 **CALIDAD DEL ANÁLISIS:**
"""
        
        # Calcular puntuación de calidad
        calidad_score = 0
        if proyecto.nombre_cliente: calidad_score += 20
        if proyecto.nombre_proyecto: calidad_score += 20
        if proyecto.problematica_cliente: calidad_score += 20
        if proyecto.solucion_general_propuesta: calidad_score += 20
        if len(proyecto.objetivos_especificos) >= 3: calidad_score += 10
        if len(proyecto.entregables_clave) >= 3: calidad_score += 10
        
        if calidad_score >= 90:
            calidad_emoji = "🏆"
            calidad_texto = "Excelente"
        elif calidad_score >= 70:
            calidad_emoji = "🥈"
            calidad_texto = "Buena"
        elif calidad_score >= 50:
            calidad_emoji = "🥉"
            calidad_texto = "Aceptable"
        else:
            calidad_emoji = "⚠️"
            calidad_texto = "Necesita mejoras"
        
        estadisticas_text += f"• Puntuación de calidad: {calidad_score}/100 {calidad_emoji}\n"
        estadisticas_text += f"• Evaluación: {calidad_texto}\n"
        
        estadisticas_text += f"""
═════════════════════════════════════════

💡 **RECOMENDACIONES:**
"""
        
        if calidad_score < 70:
            estadisticas_text += "• Considera subir documentos más detallados\n"
            estadisticas_text += "• Usa `/buscar <tema>` para investigar información faltante\n"
        
        if not state.contenido_generado:
            estadisticas_text += "• Usa `/generar` para crear la propuesta técnica\n"
        else:
            estadisticas_text += "• ✅ Propuesta generada, usa `/exportar` para descargar\n"
        
        if len(state.busquedas_realizadas) == 0:
            estadisticas_text += "• Considera usar `/buscar` para investigar temas específicos\n"
        
        await self.safe_send_message(update, estadisticas_text)
    
    # El resto de métodos (confirmar, buscar, generar, exportar, etc.) mantienen la misma lógica
    # pero ahora trabajan con archivos en Gemini...
    
    async def confirmar(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """✅ ACTUALIZADO: Comando confirmar con documento completo"""
        user_id = update.effective_user.id
        
        if user_id not in self.user_states:
            await self.safe_send_message(
                update,
                "❌ No hay propuesta activa. Usa `/nueva_propuesta` para comenzar."
            )
            return
        
        state = self.get_user_state(user_id)
        
        # Mostrar mensaje de procesamiento
        processing_msg = await self.safe_send_message(
            update,
            "✅ **Generando confirmación completa...**\n\n"
            "📊 Calculando completitud actualizada...\n"
            "🔍 Analizando estado de validación conversacional...\n"
            "📄 Preparando documento de confirmación...\n"
            "⏱️ Un momento por favor..."
        )
        
        try:
            # ✅ GENERAR DOCUMENTO COMPLETO DE CONFIRMACIÓN
            documento_confirmacion = await self._generate_complete_confirmation_document(state)
            
            # Crear archivo temporal
            temp_dir = Path(self.config.carpeta_temp) / f"user_{user_id}"
            temp_dir.mkdir(exist_ok=True, parents=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"Confirmacion_Completa_{state.proyecto_data.nombre_proyecto or 'Proyecto'}_{timestamp}.md"
            file_path = temp_dir / filename
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(documento_confirmacion)
            
            porcentaje = state.proyecto_data.get_porcentaje_completitud()
            
            # Enviar archivo
            with open(file_path, 'rb') as doc_file:
                await update.message.reply_document(
                    document=InputFile(doc_file, filename=filename),
                    caption=f"✅ **Confirmación Completa del Proyecto**\n\n"
                            f"📊 **Completitud:** {porcentaje:.1f}%\n"
                            f"👤 **Cliente:** {state.proyecto_data.nombre_cliente}\n"
                            f"🎯 **Proyecto:** {state.proyecto_data.nombre_proyecto}\n"
                            f"🔄 **Estado:** {state.estado_proceso.value}\n\n"
                            f"📄 **Documento con análisis completo y recomendaciones**"
                )
            
            # ✅ MOSTRAR RECOMENDACIÓN BASADA EN COMPLETITUD ACTUALIZADA
            recomendacion = self._get_generation_recommendation_v8_optimized(state)
            
            await processing_msg.edit_text(
                f"✅ **Confirmación Generada - Estado Actualizado**\n\n"
                f"📄 **Documento:** {filename}\n"
                f"📊 **Completitud actual:** {porcentaje:.1f}%\n"
                f"🔄 **Estado del proceso:** {state.estado_proceso.value}\n"
                f"🤖 **Validación conversacional:** {'Activa' if state.validacion_conversacional.activa else 'Inactiva'}\n\n"
                f"💡 **RECOMENDACIÓN:**\n{recomendacion}\n\n"
                f"**📋 El documento incluye:**\n"
                f"• Estado actualizado de completitud\n"
                f"• Análisis de validación conversacional\n"
                f"• Recomendaciones específicas\n"
                f"• Próximos pasos sugeridos\n\n"
                f"**Comandos disponibles:**\n"
                f"• `/generar` - Crear propuesta técnica\n"
                f"• `/explorar` - Ver información completa\n"
                f"• `/buscar <tema>` - Investigar información específica"
            )
            
            # Limpiar archivo temporal
            try:
                file_path.unlink()
            except:
                pass
                
        except Exception as e:
            logger.error(f"Error generando confirmación: {e}")
            await processing_msg.edit_text(
                f"❌ **Error generando confirmación**\n\n"
                f"No se pudo generar el documento: {str(e)}\n\n"
                f"**Alternativa:** Usa `/estado` para información básica"
            )

    async def _generate_complete_confirmation_document(self, state: PropuestaState) -> str:
        """✅ NUEVO: Genera documento completo de confirmación"""
        proyecto = state.proyecto_data
        completitud = proyecto.get_completitud()
        porcentaje = proyecto.get_porcentaje_completitud()
        
        documento = f"""# CONFIRMACIÓN COMPLETA DEL PROYECTO - Estado Actualizado

    **Cliente:** {proyecto.nombre_cliente or 'No definido'}  
    **Proyecto:** {proyecto.nombre_proyecto or 'No definido'}  
    **Fecha de confirmación:** {datetime.now().strftime('%d/%m/%Y %H:%M')}  

    ═════════════════════════════════════════════════════════════════

    ## 📊 RESUMEN EJECUTIVO DE COMPLETITUD

    ### 🎯 Estado General
    - **Completitud total:** {porcentaje:.1f}%
    - **Estado del proceso:** {state.estado_proceso.value}
    - **Campos completos:** {sum(completitud.values())}/{len(completitud)}
    - **Validación conversacional:** {'✅ Activa' if state.validacion_conversacional.activa else '❌ Inactiva'}

    ### 🚦 Semáforo de Calidad
    """
        
        if porcentaje >= 95:
            documento += "🟢 **EXCELENTE** - Información completa y lista para generar propuesta de alta calidad\n"
        elif porcentaje >= 80:
            documento += "🟡 **BUENO** - Información suficiente para generar propuesta estándar\n"
        elif porcentaje >= 60:
            documento += "🟠 **REGULAR** - Información básica disponible, se recomienda completar más campos\n"
        else:
            documento += "🔴 **INSUFICIENTE** - Se necesita más información para generar una propuesta de calidad\n"
        
        documento += f"""
    ═════════════════════════════════════════════════════════════════

    ## ✅ ANÁLISIS DETALLADO DE COMPLETITUD

    ### 📋 Estado por Sección
    """
        
        sections_status = {
            "datos_basicos": "📋 Datos Básicos del Proyecto",
            "tipo_solucion": "🔧 Configuración Técnica", 
            "problematica": "🔴 Problemática del Cliente",
            "solucion": "💡 Solución Propuesta",
            "objetivos": "🎯 Objetivos Específicos",
            "entregables": "📦 Entregables Clave",
            "plazo": "⏰ Plazo de Ejecución"
        }
        
        for key, description in sections_status.items():
            status = completitud.get(key, False)
            emoji = "✅ COMPLETO" if status else "❌ FALTANTE"
            documento += f"• {description}: {emoji}\n"
        
        documento += f"""
    ### 🔍 Campos Específicos Analizados

    #### 📋 Información Básica
    - Cliente: {'✅' if proyecto.nombre_cliente else '❌'} {proyecto.nombre_cliente or 'No definido'}
    - Proyecto: {'✅' if proyecto.nombre_proyecto else '❌'} {proyecto.nombre_proyecto or 'No definido'}
    - Código: {'✅' if proyecto.codigo_proyecto else '❌'} {proyecto.codigo_proyecto or 'No definido'}
    - Acrónimo: {'✅' if proyecto.acronimo_cliente else '❌'} {proyecto.acronimo_cliente or 'No definido'}

    #### 🔧 Configuración Técnica
    - Tipo solución: {'✅' if proyecto.tipo_solucion else '❌'} {len(proyecto.tipo_solucion) if proyecto.tipo_solucion else 0} tipo(s) definido(s)
    - Entorno: {'✅' if proyecto.entorno_despliegue else '❌'} {proyecto.entorno_despliegue.value if proyecto.entorno_despliegue else 'No definido'}
    - Sprints: {'✅' if proyecto.numero_sprints > 0 else '❌'} {proyecto.numero_sprints if proyecto.numero_sprints > 0 else 'No definido'}

    #### 📝 Descripción del Proyecto
    - Problemática: {'✅' if proyecto.problematica_cliente and len(proyecto.problematica_cliente.strip()) > 20 else '❌'} {len(proyecto.problematica_cliente) if proyecto.problematica_cliente else 0} caracteres
    - Solución: {'✅' if proyecto.solucion_general_propuesta and len(proyecto.solucion_general_propuesta.strip()) > 20 else '❌'} {len(proyecto.solucion_general_propuesta) if proyecto.solucion_general_propuesta else 0} caracteres
    - Arquitectura: {'✅' if proyecto.arquitectura_solucion and len(proyecto.arquitectura_solucion.strip()) > 20 else '❌'} {len(proyecto.arquitectura_solucion) if proyecto.arquitectura_solucion else 0} caracteres

    #### 📊 Listas de Información
    - Objetivos: {'✅' if len(proyecto.objetivos_especificos) >= 2 else '❌'} {len(proyecto.objetivos_especificos)} definido(s)
    - Detalles técnicos: {'✅' if len(proyecto.detalle_tecnico_ejecucion) >= 2 else '❌'} {len(proyecto.detalle_tecnico_ejecucion)} definido(s)
    - Beneficios: {'✅' if len(proyecto.beneficios_clave) >= 2 else '❌'} {len(proyecto.beneficios_clave)} definido(s)
    - Entregables: {'✅' if len(proyecto.entregables_clave) >= 2 else '❌'} {len(proyecto.entregables_clave)} definido(s)
    - Requerimientos: {'✅' if len(proyecto.requerimientos_cliente) >= 1 else '❌'} {len(proyecto.requerimientos_cliente)} definido(s)

    #### ⏰ Información Temporal y Comercial
    - Plazo ejecución: {'✅' if proyecto.plazo_ejecucion else '❌'} {proyecto.plazo_ejecucion or 'No definido'}
    - Forma pago: {'✅' if proyecto.forma_pago else '❌'} {'Definida' if proyecto.forma_pago else 'No definida'}

    ═════════════════════════════════════════════════════════════════

    ## 🤖 ESTADO DE VALIDACIÓN CONVERSACIONAL

    ### 📊 Información General de Validación
    - **Validación activa:** {'✅ Sí' if state.validacion_conversacional.activa else '❌ No'}
    - **Documento de preguntas enviado:** {'✅ Sí' if state.validacion_conversacional.documento_preguntas_enviado else '❌ No'}
    - **Esperando respuesta del usuario:** {'✅ Sí' if state.validacion_conversacional.esperando_respuesta_usuario else '❌ No'}

    """
        
        if state.validacion_conversacional.preguntas_generadas:
            documento += f"### ❓ Análisis de Preguntas de Validación ({len(state.validacion_conversacional.preguntas_generadas)})\n\n"
            
            respondidas = sum(1 for p in state.validacion_conversacional.preguntas_generadas if p.respondida)
            pendientes = len(state.validacion_conversacional.preguntas_generadas) - respondidas
            
            documento += f"**Resumen:** {respondidas} respondidas, {pendientes} pendientes\n\n"
            
            # Preguntas por prioridad
            criticas = [p for p in state.validacion_conversacional.preguntas_generadas if p.prioridad == 1]
            importantes = [p for p in state.validacion_conversacional.preguntas_generadas if p.prioridad == 2]
            complementarias = [p for p in state.validacion_conversacional.preguntas_generadas if p.prioridad == 3]
            
            if criticas:
                documento += f"#### 🔴 Preguntas Críticas ({len(criticas)})\n"
                for pregunta in criticas:
                    estado = "✅ Respondida" if pregunta.respondida else "❌ Pendiente"
                    documento += f"• {estado}: {pregunta.pregunta[:100]}{'...' if len(pregunta.pregunta) > 100 else ''}\n"
                documento += "\n"
            
            if importantes:
                documento += f"#### 🟡 Preguntas Importantes ({len(importantes)})\n"
                for pregunta in importantes:
                    estado = "✅ Respondida" if pregunta.respondida else "❌ Pendiente"
                    documento += f"• {estado}: {pregunta.pregunta[:100]}{'...' if len(pregunta.pregunta) > 100 else ''}\n"
                documento += "\n"
        
        documento += f"""
    ### ⏰ Cronología de Validación
    - **Validación iniciada:** {state.validacion_conversacional.timestamp_inicio.strftime('%d/%m/%Y %H:%M') if state.validacion_conversacional.timestamp_inicio else 'No iniciada'}
    - **Última interacción:** {state.validacion_conversacional.timestamp_ultima_interaccion.strftime('%d/%m/%Y %H:%M') if state.validacion_conversacional.timestamp_ultima_interaccion else 'Sin interacciones'}

    ═════════════════════════════════════════════════════════════════

    ## 🎯 RECOMENDACIONES ESPECÍFICAS

    """
        
        # Generar recomendaciones específicas
        if porcentaje >= 95:
            documento += """### ✅ PROYECTO LISTO PARA GENERACIÓN

    **Recomendación principal:** PROCEDER A GENERAR PROPUESTA

    **Razones:**
    - Completitud excelente (≥95%)
    - Información suficiente para propuesta de alta calidad
    - Todos los campos críticos están completos

    **Próximos pasos:**
    1. Usar `/generar` para crear propuesta técnica completa
    2. Revisar el documento generado
    3. Usar `/exportar` para obtener archivo Word profesional

    """
        elif porcentaje >= 80:
            documento += """### 🟡 PROYECTO LISTO CON RESERVAS

    **Recomendación principal:** GENERAR PROPUESTA ESTÁNDAR

    **Razones:**
    - Completitud buena (80-94%)
    - Información suficiente para propuesta estándar
    - Algunos campos podrían mejorarse

    **Campos que podrían mejorarse:**
    """
            for campo, estado in completitud.items():
                if not estado:
                    documento += f"• {campo.replace('_', ' ').title()}\n"
            
            documento += """
    **Próximos pasos:**
    1. OPCIÓN A: Completar campos faltantes primero
    2. OPCIÓN B: Generar propuesta con información actual
    3. Se puede mejorar después si es necesario

    """
        else:
            documento += """### ❌ PROYECTO NECESITA MÁS INFORMACIÓN

    **Recomendación principal:** COMPLETAR INFORMACIÓN ANTES DE GENERAR

    **Razones:**
    - Completitud insuficiente (<80%)
    - Faltan campos críticos para propuesta de calidad
    - Riesgo de generar documento incompleto

    **Acciones requeridas:**
    """
            for campo, estado in completitud.items():
                if not estado:
                    documento += f"• ❌ Completar: {campo.replace('_', ' ').title()}\n"
            
            documento += """
    **Próximos pasos recomendados:**
    1. Activar validación conversacional si no está activa
    2. Responder preguntas pendientes si las hay
    3. Usar `/buscar <tema>` para investigar información específica
    4. Modificar campos manualmente si es necesario

    """
        
        documento += f"""
    ═════════════════════════════════════════════════════════════════

    ## 🚀 COMANDOS DISPONIBLES

    ### 📋 Gestión de Información
    - `/explorar` - Ver información completa extraída
    - `/buscar <tema>` - Investigar información específica
    - `Cambiar campo: valor` - Modificar información manualmente

    ### 🤖 Validación y Generación
    - `/generar` - Crear propuesta técnica (recomendado si ≥80%)
    - `/estadisticas` - Ver métricas detalladas de procesamiento

    ### 🧹 Utilidades
    - `/limpiar` - Reiniciar proceso completo
    - `/nueva_propuesta` - Comenzar nuevo proyecto

    ═════════════════════════════════════════════════════════════════

    ## ⏰ INFORMACIÓN TEMPORAL

    - **Proyecto creado:** {state.created_at.strftime('%d/%m/%Y %H:%M')}
    - **Última actualización:** {state.updated_at.strftime('%d/%m/%Y %H:%M')}
    - **Tiempo transcurrido:** {(state.updated_at - state.created_at).total_seconds() / 60:.1f} minutos
    - **Búsquedas realizadas:** {len(state.busquedas_realizadas)}
    - **Archivos procesados originalmente:** {len(state.documentos_subidos)}

    ═════════════════════════════════════════════════════════════════

    *Documento de confirmación generado automáticamente*  
    *Sistema de Propuestas Técnicas Gemini IA v8.0*  
    *Fecha: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}*
    """
        
        return documento
    
    def _get_generation_recommendation_v8_optimized(self, state: PropuestaState) -> str:
        """✅ NUEVO: Recomendación para estrategia optimizada"""
        porcentaje = state.proyecto_data.get_porcentaje_completitud()
        
        if not state.documentos_subidos:
            return "🔴 **FALTAN ARCHIVOS** - Sube documentos para procesar primero."
        
        if porcentaje >= 90:
            return "🟢 **EXCELENTE** - Contexto optimizado, datos muy completos. ¡Genera con máximo contexto disponible!"
        elif porcentaje >= 70:
            return "🟡 **BUENO** - Información estructurada lista, contexto optimizado. Puedes generar propuesta detallada."
        elif porcentaje >= 50:
            return "🟠 **PARCIAL** - Faltan datos importantes. Usa `/buscar` para complementar información."
        else:
            return "🔴 **INSUFICIENTE** - Muchos datos faltantes. Revisa la extracción o sube documentos más completos."
    async def _handle_validation_document(self, update: Update, document, state: PropuestaState):
        """Maneja documento con respuestas de validación"""
        try:
            filename = document.file_name or "respuestas_validacion"
            
            processing_msg = await self.safe_send_message(
                update,
                f"📄 **Procesando documento de respuestas:** {filename}\n\n"
                f"📥 Descargando archivo...\n"
                f"🔍 Extrayendo respuestas...\n"
                f"⏱️ Un momento por favor..."
            )
            
            # Descargar documento
            user_temp_dir = Path(self.config.carpeta_temp) / f"user_{state.user_id}"
            user_temp_dir.mkdir(parents=True, exist_ok=True)
            
            file_path = user_temp_dir / filename
            file = await context.bot.get_file(document.file_id)
            await file.download_to_drive(str(file_path))
            
            # Leer contenido del documento
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    document_content = f.read()
            except UnicodeDecodeError:
                with open(file_path, 'r', encoding='latin-1') as f:
                    document_content = f.read()
            
            # Procesar respuestas usando el agente de validación
            validation_complete, resumen, updated_validation = await self.orchestration_agent.validation_agent.process_user_responses(
                document_content, state.validacion_conversacional, state.proyecto_data
            )
            
            # Limpiar archivo temporal
            try:
                file_path.unlink()
            except:
                pass
            
            # Actualizar estado
            state.validacion_conversacional = updated_validation
            
            if validation_complete:
                # Validación completada
                completitud_final = state.proyecto_data.get_porcentaje_completitud()
                
                await processing_msg.edit_text(
                    f"✅ **Documento Procesado - Validación Completada**\n\n"
                    f"📄 **Archivo:** {filename}\n"
                    f"📊 **Resultado:** {resumen}\n\n"
                    f"🎯 **Completitud final:** {completitud_final:.1f}%\n"
                    f"✅ **Estado:** Información suficiente para propuesta técnica\n\n"
                    f"**Próximos pasos:**\n"
                    f"• `/confirmar` - Revisar información actualizada\n"
                    f"• `/generar` - Crear propuesta técnica completa"
                )
                
                # Actualizar estado del proceso
                state.actualizar_estado(EstadoProceso.VALIDACION_COMPLETADA)
                state.validacion_conversacional.activa = False
                state.validacion_conversacional.esperando_respuesta_usuario = False
                
            else:
                # Aún faltan respuestas
                preguntas_pendientes = [
                    p for p in state.validacion_conversacional.preguntas_generadas 
                    if not p.respondida
                ]
                
                await processing_msg.edit_text(
                    f"📄 **Documento Procesado Parcialmente**\n\n"
                    f"✅ **Información actualizada:** {resumen}\n\n"
                    f"❓ **Aún faltan {len(preguntas_pendientes)} respuestas**\n\n"
                    f"💬 Puedes:\n"
                    f"• Enviar información adicional\n"
                    f"• Escribir 'continuar' para proceder\n"
                    f"• Usar `/generar` con información actual"
                )
            
        except Exception as e:
            logger.error(f"Error procesando documento de validación: {e}")
            await processing_msg.edit_text(
                f"❌ **Error procesando documento**\n\n"
                f"No se pudo procesar {filename}: {str(e)}\n\n"
                f"**Sugerencias:**\n"
                f"• Verifica que el archivo sea de texto\n"
                f"• Responde directamente en el chat\n"
                f"• Usa `/generar` para continuar sin validación"
            )
    async def handle_document(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Maneja documentos enviados al bot (actualizado para incluir respuestas de validación)"""
        user_id = update.effective_user.id
        document = update.message.document
        
        if user_id not in self.user_states:
            await self.safe_send_message(
                update,
                "❌ **Primero inicia una propuesta**\n\n"
                "Usa `/nueva_propuesta` antes de subir archivos."
            )
            return
        
        state = self.get_user_state(user_id)
        
        # NUEVO: Verificar si está esperando documento de respuestas
        if (state.estado_proceso == EstadoProceso.ESPERANDO_RESPUESTAS and 
            state.validacion_conversacional.activa and 
            state.validacion_conversacional.esperando_respuesta_usuario):
            
            await self._handle_validation_document(update, document, state)
            return
        
        # Flujo normal de procesamiento de documentos (código existente)
        filename = document.file_name or "archivo_sin_nombre"
        file_size_mb = document.file_size / (1024 * 1024) if document.file_size else 0
        
        # Verificar tamaño
        if file_size_mb > self.config.max_file_size_mb:
            await self.safe_send_message(
                update,
                f"❌ **Archivo demasiado grande**\n\n"
                f"**Tamaño:** {file_size_mb:.1f} MB\n"
                f"**Límite:** {self.config.max_file_size_mb} MB"
            )
            return
        
        # Verificar tipo de archivo
        file_extension = Path(filename).suffix.lower()
        all_supported = self.compressed_formats + self.gemini_formats
        
        if file_extension not in all_supported:
            supported_formats = ", ".join(all_supported)
            await self.safe_send_message(
                update,
                f"❌ **Tipo de archivo no soportado**\n\n"
                f"**Archivo:** {filename}\n"
                f"**Formato:** {file_extension}\n\n"
                f"**Formatos soportados:**\n{supported_formats}"
            )
            return
        
        # Mensaje de procesamiento
        processing_msg = await self.safe_send_message(
            update,
            f"🤖 **Procesando con Gemini IA:** {filename}\n\n"
            f"📊 **Tamaño:** {file_size_mb:.1f} MB\n"
            f"🔄 Subiendo a Gemini...\n"
            f"⚡ Procesamiento inteligente activado..."
        )
        
        try:
            # Crear directorio temporal
            user_temp_dir = Path(self.config.carpeta_temp) / f"user_{user_id}"
            user_temp_dir.mkdir(parents=True, exist_ok=True)
            
            # Descargar archivo
            file_path = user_temp_dir / filename
            file = await context.bot.get_file(document.file_id)
            await file.download_to_drive(str(file_path))
            
            await processing_msg.edit_text(
                f"🤖 **Procesando con Gemini IA:** {filename}\n\n"
                f"📥 Archivo descargado\n"
                f"🚀 Iniciando procesamiento avanzado...\n"
                f"⏱️ Esto puede tardar 2-5 minutos..."
            )
            
            state = self.get_user_state(user_id)
            
            # Procesar según tipo de archivo con Gemini
            if file_extension in self.compressed_formats:
                # Procesamiento completo con Gemini File API
                await self._process_compressed_file_gemini(str(file_path), state, processing_msg)
            else:
                # Archivo individual a Gemini
                await self._process_single_file_gemini(str(file_path), state, processing_msg)
            
            # Limpiar archivo temporal
            try:
                file_path.unlink()
                if not any(user_temp_dir.iterdir()):
                    user_temp_dir.rmdir()
            except:
                pass
                
        except Exception as e:
            logger.error(f"Error procesando archivo {filename}: {e}")
            await processing_msg.edit_text(
                f"❌ **Error procesando:** {filename}\n\n"
                f"Error: {str(e)}\n\n"
                f"Intenta subir el archivo nuevamente."
            )
    
    async def _process_compressed_file_gemini(self, file_path: str, state: PropuestaState, progress_msg):
        """Procesa archivo comprimido con Gemini File API"""
        await progress_msg.edit_text(
            f"📦 **Procesamiento con Gemini IA activado**\n\n"
            f"🔄 Extrayendo documentos...\n"
            f"🤖 Subiendo archivos a Gemini...\n"
            f"🧠 Análisis inteligente en progreso...\n"
            f"⏱️ Esto puede tardar 3-7 minutos..."
        )
        
        try:
            # Usar el agente de orquestación con Gemini File API
            success, result_message = await self.orchestration_agent.process_compressed_file(file_path, state)
            
            if success:
                clean_message = self.clean_markdown_text(result_message)
                
                await progress_msg.edit_text(
                    f"{clean_message}\n\n"
                    f"🤖 **NUEVOS COMANDOS DISPONIBLES:**\n"
                    f"• `/analizar_archivos` - Ver clasificación inteligente\n"
                    f"• `/explorar` - Ver información extraída completa\n"
                    f"• `/confirmar` - Validar antes de generar\n"
                    f"• `/estadisticas` - Ver métricas de procesamiento\n"
                    f"• `/generar` - Crear propuesta con contexto Gemini\n\n"
                    f"✨ **La IA ha identificado automáticamente tu documento principal y documentos de contexto.**"
                )
                
                # NUEVA FUNCIONALIDAD: Activar validación conversacional después del éxito
                await self._activate_conversational_validation(state, progress_msg)
                
            else:
                clean_error_message = self.clean_markdown_text(result_message)
                await progress_msg.edit_text(
                    f"❌ **Error en procesamiento Gemini**\n\n{clean_error_message}\n\n"
                    f"**Sugerencias:**\n"
                    f"• Verifica que el archivo no esté dañado\n"
                    f"• Incluye el RFP/TDR principal en el comprimido\n"
                    f"• Intenta con archivos más pequeños si persiste"
                )
                
        except Exception as e:
            logger.error(f"Error procesando con Gemini: {e}")
            await progress_msg.edit_text(
                f"❌ **Error inesperado con Gemini IA**\n\n"
                f"No se pudo procesar: {str(e)}\n\n"
                f"Por favor, intenta nuevamente."
            )

    # NUEVO MÉTODO: Activar validación conversacional
    async def _activate_conversational_validation(self, state: PropuestaState, progress_msg):
        """Activa el agente de validación conversacional después del procesamiento"""
        try:
            logger.info("🔍 Activando validación conversacional...")
            
            # Enviar mensaje de validación iniciando
            validation_msg = await self.safe_send_message(
                progress_msg.chat,
                "🔍 **Iniciando validación conversacional...**\n\n"
                "🤖 Analizando completitud de la información extraída...\n"
                "📋 Verificando si se requiere información adicional...\n"
                "⏱️ Un momento por favor..."
            )
            
            # ✅ NUEVO: Obtener archivos subidos para validación
            uploaded_files = []
            if state.contexto_archivos_gemini:
                # Convertir URIs de Gemini a rutas de archivos locales si es necesario
                uploaded_files = state.contexto_archivos_gemini
                logger.info(f"📄 Usando {len(uploaded_files)} archivos de Gemini para validación")
            
            # Ejecutar validación de completitud con documentos
            is_complete, info_faltante, preguntas = await self.orchestration_agent.validation_agent.validate_project_completeness(
                state.proyecto_data, uploaded_files
            )
            
            if is_complete:
                # Información completa, continuar con el flujo normal
                await validation_msg.edit_text(
                    "✅ **Validación Completada**\n\n"
                    "🎯 **Resultado:** La información extraída está 100% completa y es suficiente para generar una propuesta técnica de alta calidad.\n\n"
                    "📊 **Estado:** Todos los campos críticos están completos y detallados\n"
                    "🚀 **Siguiente paso:** Puedes proceder a generar la propuesta\n\n"
                    "**Comandos disponibles:**\n"
                    "• `/confirmar` - Revisar información antes de generar\n"
                    "• `/generar` - Crear propuesta técnica completa\n"
                    "• `/explorar` - Ver toda la información extraída"
                )
                state.actualizar_estado(EstadoProceso.VALIDACION_COMPLETADA)
                
            else:
                # Información incompleta, activar modo conversacional
                await self._start_conversational_mode(state, validation_msg, info_faltante, preguntas)
                
        except Exception as e:
            logger.error(f"Error en validación conversacional: {e}")
            await validation_msg.edit_text(
                "⚠️ **Error en validación**\n\n"
                f"No se pudo completar la validación automática: {str(e)}\n\n"
                "**Puedes continuar manualmente:**\n"
                "• `/explorar` - Ver información extraída\n"
                "• `/confirmar` - Validar manualmente\n"
                "• `/generar` - Crear propuesta con información actual"
            )

    # NUEVO MÉTODO: Iniciar modo conversacional
    async def _start_conversational_mode(self, state: PropuestaState, message_obj, info_faltante: List[str], preguntas: List[PreguntaValidacion]):
        """Inicia el modo conversacional para completar información faltante"""
        try:
            # Actualizar estado
            state.actualizar_estado(EstadoProceso.VALIDACION_CONVERSACIONAL)
            state.validacion_conversacional.activa = True
            state.validacion_conversacional.preguntas_generadas = preguntas
            state.validacion_conversacional.preguntas_pendientes = [p.id for p in preguntas]
            state.validacion_conversacional.informacion_faltante = info_faltante
            
            # Generar documento de preguntas
            documento_preguntas = self.orchestration_agent.validation_agent.generate_questions_document(
                state.proyecto_data, preguntas
            )
            
            # Crear archivo temporal con preguntas
            temp_dir = Path(self.config.carpeta_temp) / f"user_{state.user_id}"
            temp_dir.mkdir(exist_ok=True, parents=True)
            
            preguntas_file = temp_dir / f"preguntas_validacion_{int(time.time())}.md"
            with open(preguntas_file, 'w', encoding='utf-8') as f:
                f.write(documento_preguntas)
            
            # Mostrar resumen y enviar documento
            completitud_actual = state.proyecto_data.get_porcentaje_completitud()
            
            await message_obj.edit_text(
                f"📋 **Validación Conversacional Activada**\n\n"
                f"🔍 **Análisis completado:**\n"
                f"• Completitud actual: {completitud_actual:.1f}%\n"
                f"• Información faltante: {len(info_faltante)} campos\n"
                f"• Preguntas generadas: {len(preguntas)}\n\n"
                f"⚠️ **El sistema requiere información adicional para generar una propuesta técnica completa y precisa.**\n\n"
                f"❓ **Campos que necesitan más detalle:**\n" +
                '\n'.join([f"• {info.replace('_', ' ').title()}" for info in info_faltante[:5]]) + "\n\n"
                f"📄 **Te envío un documento con preguntas específicas para completar la información.**\n\n"
                f"**Puedes responder:**\n"
                f"1️⃣ Completando el documento y enviándolo de vuelta\n"
                f"2️⃣ Respondiendo directamente aquí en el chat\n\n"
                f"💡 Una vez completada la información, continuaremos con la generación de la propuesta."
            )
            
            # Enviar documento de preguntas
            with open(preguntas_file, 'rb') as doc_file:
                await message_obj.chat.send_document(
                    document=InputFile(doc_file, filename=f"Preguntas_Validacion_{state.proyecto_data.nombre_proyecto or 'Proyecto'}.md"),
                    caption="📋 **Documento de Preguntas para Validación Técnica**\n\n"
                            "Completa las preguntas y envía el documento de vuelta, "
                            "o responde directamente en el chat."
                )
            
            # Limpiar archivo temporal
            try:
                preguntas_file.unlink()
            except:
                pass
            
            # Actualizar estado a esperando respuestas
            state.actualizar_estado(EstadoProceso.ESPERANDO_RESPUESTAS)
            state.validacion_conversacional.documento_preguntas_enviado = True
            state.validacion_conversacional.esperando_respuesta_usuario = True
            
        except Exception as e:
            logger.error(f"Error iniciando modo conversacional: {e}")
            await message_obj.edit_text(
                f"❌ **Error iniciando validación conversacional**\n\n"
                f"Error: {str(e)}\n\n"
                f"**Puedes continuar manualmente:**\n"
                f"• `/explorar` - Ver información actual\n"
                f"• `/confirmar` - Validar y continuar\n"
                f"• `/generar` - Crear propuesta con información disponible"
            )
    async def _process_single_file_gemini(self, file_path: str, state: PropuestaState, progress_msg):
        """Procesa archivo individual con Gemini"""
        filename = Path(file_path).name
        
        try:
            await progress_msg.edit_text(
                f"🤖 **Subiendo a Gemini:** {filename}\n\n"
                f"📤 Transferencia en progreso...\n"
                f"⚡ Análisis inteligente por iniciar..."
            )
            
            # Subir a Gemini
            uri = await self.gemini_client.file_manager.upload_file_to_gemini(
                file_path, filename
            )
            
            if uri:
                # Esperar procesamiento
                if await self.gemini_client.file_manager.wait_for_file_processing(uri):
                    # Agregar a contexto
                    state.contexto_archivos_gemini = [uri]
                    
                    # Crear documento
                    documento = DocumentoSubido(
                        nombre_archivo=filename,
                        tipo_archivo=Path(file_path).suffix,
                        tamaño_bytes=Path(file_path).stat().st_size,
                        ruta_temporal=uri,
                        procesado=True,
                        es_archivo_gemini=True,
                        gemini_uri=uri,
                        estado_procesamiento="ACTIVO"
                    )
                    
                    state.agregar_documento(documento)
                    state.actualizar_estado(EstadoProceso.ARCHIVOS_EN_GEMINI)
                    
                    await progress_msg.edit_text(
                        f"✅ **Archivo procesado con Gemini IA:** {filename}\n\n"
                        f"🤖 **Estado:** Activo en Gemini\n"
                        f"📊 **URI:** {uri[:50]}...\n\n"
                        f"**💡 Recomendación:**\n"
                        f"• Para mejores resultados, sube un archivo comprimido con múltiples documentos\n"
                        f"• Incluye RFP principal + documentos de contexto\n"
                        f"• Usa `/explorar` para ver información extraída\n"
                        f"• Usa `/generar` cuando tengas suficiente contexto"
                    )
                else:
                    await progress_msg.edit_text(
                        f"❌ **Error procesando en Gemini:** {filename}\n\n"
                        f"El archivo se subió pero no se pudo procesar.\n"
                        f"Intenta con un formato diferente o archivo más pequeño."
                    )
            else:
                await progress_msg.edit_text(
                    f"❌ **Error subiendo a Gemini:** {filename}\n\n"
                    f"No se pudo subir el archivo.\n"
                    f"Verifica la conexión e intenta nuevamente."
                )
                
        except Exception as e:
            logger.error(f"Error procesando archivo individual: {e}")
            await progress_msg.edit_text(
                f"❌ **Error procesando:** {filename}\n\n"
                f"Error: {str(e)}"
            )
    
    # Los métodos restantes (generar, exportar, buscar, etc.) se mantienen igual
    # pero ahora utilizan el contexto de archivos en Gemini...
    
    async def generar(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """✅ ACTUALIZADO: Comando generar para estrategia optimizada"""
        user_id = update.effective_user.id
        
        if user_id not in self.user_states:
            await self.safe_send_message(
                update,
                "❌ Primero inicia una propuesta con `/nueva_propuesta`"
            )
            return
        
        state = self.get_user_state(user_id)
        
        # Validaciones mejoradas
        if not state.proyecto_data.nombre_cliente and not state.proyecto_data.nombre_proyecto:
            await self.safe_send_message(
                update,
                "❌ **Faltan datos básicos**\n\n"
                "Necesitas al menos:\n"
                "• Nombre del cliente\n"
                "• Nombre del proyecto\n\n"
                "**Opciones:**\n"
                "• Sube archivos del proyecto\n"
                "• Usa `/analizar_archivos` para ver datos extraídos\n"
                "• Modifica manualmente: `Cambiar nombre_cliente: Tu Cliente`"
            )
            return
        
        # Mensaje de progreso optimizado
        progress_msg = await self.safe_send_message(
            update,
            "🚀 **Generando propuesta con contexto OPTIMIZADO...**\n\n"
            "📊 Usando información estructurada extraída por IA...\n"
            "🎯 Contexto completo disponible para generación detallada...\n"
            "⚡ Sin limitaciones de archivos en contexto...\n"
            "📝 Creando contenido profesional con máximo detalle...\n"
            "⏱️ Esto puede tardar 2-4 minutos..."
        )
        
        try:
            # ✅ CAMBIO CRÍTICO: NO pasar file_uris, usar estrategia optimizada
            success, result = await self.orchestration_agent.generate_complete_proposal(state)
            
            if not success:
                result_limpio = self.clean_markdown_text(result)
                await progress_msg.edit_text(
                    f"❌ **Error al generar propuesta**\n\n{result_limpio}\n\n"
                    f"**Sugerencias:**\n"
                    f"• Usa `/analizar_archivos` para verificar datos extraídos\n"
                    f"• Usa `/confirmar` para validar información\n"
                    f"• Verifica que los datos estén completos"
                )
                return
            
            # Información de éxito optimizada
            cliente_limpio = self.clean_markdown_text(str(state.proyecto_data.nombre_cliente or "No definido"))
            proyecto_limpio = self.clean_markdown_text(str(state.proyecto_data.nombre_proyecto or "No definido"))
            
            await progress_msg.edit_text(
                f"✅ **Propuesta generada con contexto OPTIMIZADO**\n\n"
                f"📄 **Estadísticas:**\n"
                f"• Longitud: {len(state.contenido_generado):,} caracteres\n"
                f"• Cliente: {cliente_limpio}\n"
                f"• Proyecto: {proyecto_limpio}\n"
                f"• Archivos procesados: {len(state.documentos_subidos)}\n"
                f"• Completitud: {state.proyecto_data.get_porcentaje_completitud():.1f}%\n\n"
                f"🚀 **OPTIMIZACIÓN APLICADA:**\n"
                f"• Contexto completo utilizado para generación\n"
                f"• Sin limitaciones de archivos en memoria\n"
                f"• Información estructurada + investigaciones\n"
                f"• Propuesta más detallada y completa\n\n"
                f"🔍 **Contexto utilizado:**\n"
                f"• Datos estructurados: ✅ Información completa\n"
                f"• Investigaciones: {len(state.busquedas_realizadas)}\n"
                f"• Estrategia: Contexto optimizado v8.0\n\n"
                f"📥 **Siguiente paso:**\n"
                f"Usa `/exportar` para obtener el documento Word profesional"
            )
            
        except Exception as e:
            logger.error(f"Error generando propuesta: {e}")
            error_limpio = self.clean_markdown_text(str(e))
            await progress_msg.edit_text(
                f"❌ **Error inesperado**\n\n"
                f"No se pudo generar: {error_limpio}\n\n"
                f"**Sugerencias:**\n"
                f"• Verifica conexión a Gemini\n"
                f"• Intenta nuevamente\n"
                f"• Usa `/estadisticas` para diagnóstico"
            )
    
    # Los métodos exportar, limpiar, etc. se mantienen similares...
    
    async def exportar(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Comando /exportar (sin cambios mayores)"""
        user_id = update.effective_user.id
        
        if user_id not in self.user_states:
            await self.safe_send_message(
                update,
                "❌ No hay propuesta activa. Usa `/nueva_propuesta`"
            )
            return
        
        state = self.get_user_state(user_id)
        
        if not state.contenido_generado:
            await self.safe_send_message(
                update,
                "❌ **No hay propuesta para exportar**\n\n"
                "Primero usa `/generar` para crear la propuesta técnica.\n\n"
                "**Flujo recomendado:**\n"
                "1. `/analizar_archivos` - Ver archivos en Gemini\n"
                "2. `/explorar` - Revisar datos extraídos\n"
                "3. `/confirmar` - Validar información\n"
                "4. `/generar` - Crear propuesta con contexto IA\n"
                "5. `/exportar` - Descargar documento"
            )
            return
        
        progress_msg = await self.safe_send_message(
            update,
            "📄 **Creando documento Word profesional...**\n\n"
            "🔄 Formateando contenido generado por IA...\n"
            "📝 Aplicando estilos profesionales..."
        )
        
        try:
            success, message, file_path = await self.orchestration_agent.export_proposal(state)
            
            if not success:
                clean_error_message = self.clean_markdown_text(message)
                await progress_msg.edit_text(
                    f"❌ **Error al exportar**\n\n{clean_error_message}"
                )
                return
            
            # Información del archivo
            file_size = Path(file_path).stat().st_size
            file_size_mb = file_size / (1024 * 1024)
            
            cliente_limpio = self.clean_markdown_text(str(state.proyecto_data.nombre_cliente or "No definido"))
            proyecto_limpio = self.clean_markdown_text(str(state.proyecto_data.nombre_proyecto or "No definido"))
            
            # Caption mejorado
            caption_text = f"""📎 **Propuesta Técnica Generada con IA**

📋 **Detalles:**
• Cliente: {cliente_limpio}
• Proyecto: {proyecto_limpio}  
• Generada con: Gemini IA v8.0
• Archivos procesados: {len(state.contexto_archivos_gemini)}
• Tamaño: {file_size_mb:.1f} MB
• Páginas estimadas: {len(state.contenido_generado) // 3000}

✅ Documento profesional listo para presentación"""
            
            # Enviar archivo
            with open(file_path, 'rb') as doc_file:
                await update.message.reply_document(
                    document=InputFile(doc_file, filename=Path(file_path).name),
                    caption=caption_text
                )
            
            await progress_msg.edit_text(
                "✅ **Documento enviado exitosamente**\n\n"
                "📄 Tu propuesta técnica generada con Gemini IA está lista.\n\n"
                "🤖 **Características:**\n"
                "• Contenido generado con contexto completo\n"
                "• Análisis inteligente de documentos\n"
                "• Formato profesional\n\n"
                "💡 **Puedes:**\n"
                "• Revisar y modificar el documento\n"
                "• Generar nueva versión con `/generar`\n"
                "• Iniciar `/nueva_propuesta` para otro proyecto"
            )
            
            # Limpiar archivo temporal
            if 'temp' in str(file_path):
                try:
                    os.remove(file_path)
                except:
                    pass
                    
        except Exception as e:
            logger.error(f"Error exportando: {e}")
            error_message = self.clean_markdown_text(str(e))
            await progress_msg.edit_text(
                f"❌ **Error al exportar documento**\n\n"
                f"No se pudo crear el archivo: {error_message}"
            )
    
    async def limpiar(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Comando /limpiar actualizado"""
        user_id = update.effective_user.id
        
        if user_id in self.user_states:
            state = self.user_states[user_id]
            
            # Limpiar archivos de Gemini si existen
            if hasattr(state, 'contexto_archivos_gemini') and state.contexto_archivos_gemini:
                try:
                    await self.gemini_client.file_manager.cleanup_old_files(max_age_hours=0)
                except Exception as e:
                    logger.warning(f"Error limpiando archivos Gemini: {e}")
            
            del self.user_states[user_id]
        
        await self.safe_send_message(
            update,
            "🧹 **Limpieza completa realizada**\n\n"
            "Se han eliminado:\n"
            "• Estado de la propuesta actual\n"
            "• Archivos subidos a Gemini\n"
            "• Contextos y búsquedas realizadas\n"
            "• Contenido generado\n\n"
            "🚀 Usa `/nueva_propuesta` para comenzar de nuevo con Gemini IA v8.0."
        )
    
    # Métodos restantes como button_handler, handle_message, etc. se mantienen similares
    # pero con referencias actualizadas a las nuevas funcionalidades...
    
    async def button_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Manejador de botones inline actualizado"""
        query = update.callback_query
        user_id = query.from_user.id
        
        await query.answer()
        
        if query.data == "upload_files":
            await query.edit_message_text(
                "📁 **Sistema de Archivos Gemini IA v8.0**\n\n"
                "**🤖 NUEVA TECNOLOGÍA:**\n"
                "• Los archivos se suben directamente a Gemini\n"
                "• IA identifica automáticamente documento principal\n"
                "• Procesamiento inteligente y contextual\n"
                "• Análisis más profundo y preciso\n\n"
                "**🗂️ Recomendación:**\n"
                "• Comprime TODOS tus documentos en ZIP, RAR o 7Z\n"
                "• Incluye el RFP/TDR PRINCIPAL del proyecto\n"
                "• Agrega propuestas similares como CONTEXTO\n"
                "• Sube el archivo comprimido\n\n"
                "**📄 Formatos soportados por Gemini:**\n"
                "• PDF, DOCX, XLSX, PPTX (documentos principales)\n"
                "• TXT, MD, CSV, TSV (datos y texto)\n"
                "• JPG, PNG, GIF, WEBP (imágenes)\n\n"
                "**⚡ Procesamiento automático:**\n"
                "• Subida a Gemini IA\n"
                "• Clasificación inteligente\n"
                "• Extracción contextual\n"
                "• Mantenimiento del foco del proyecto\n\n"
                "**🔍 Después de procesar:**\n"
                "• `/analizar_archivos` - Ver clasificación IA\n"
                "• `/explorar` - Ver información extraída\n"
                "• `/confirmar` - Validar antes de generar"
            )
        
        elif query.data == "analyze_files":
            await self.analizar_archivos(update, context)
        
        elif query.data == "explore_data":
            await self.explorar(update, context)
        
        elif query.data == "show_status":
            await self.estado(update, context)
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Manejador de mensajes actualizado para incluir modo de revisión post-exploración"""
        user_id = update.effective_user.id
        text = update.message.text
        
        if user_id not in self.user_states:
            await self.safe_send_message(
                update,
                "❌ **No hay propuesta activa**\n\n"
                "Usa `/nueva_propuesta` para comenzar con Gemini IA v8.0.\n\n"
                "💡 **Nueva versión incluye:**\n"
                "• Subida directa de archivos a Gemini\n"
                "• Identificación automática de documentos principales\n"
                "• Análisis contextual inteligente\n"
                "• Validación conversacional de completitud\n"
                "• Revisión post-exploración para pulir información"
            )
            return
        
        state = self.get_user_state(user_id)
        
        # ✅ NUEVO: Verificar si está en modo de revisión post-exploración
        if (state.estado_proceso == EstadoProceso.REVISANDO_EXPLORACION and 
            state.revision_exploracion_activa):
            
            await self._handle_exploration_review_commands(update, text, state)
            return
        
        # Verificar si está en modo conversacional (existente)
        if (state.estado_proceso == EstadoProceso.ESPERANDO_RESPUESTAS and 
            state.validacion_conversacional.activa and 
            state.validacion_conversacional.esperando_respuesta_usuario):
            
            await self._handle_conversational_response(update, text, state)
            return
        
        # Procesar comando de cambio (existente)
        if text.lower().startswith('cambiar '):
            await self._handle_field_change(update, text)
        else:
            # Respuesta general mejorada (existente)
            await self._handle_general_message(update, text)

    # ✅ NUEVO MÉTODO: Manejar comandos de revisión post-exploración
    async def _handle_exploration_review_commands(self, update: Update, text: str, state: PropuestaState):
        """Maneja comandos específicos del modo de revisión post-exploración"""
        try:
            text_lower = text.lower().strip()
            
            # Comando CONFIRMAR
            if text_lower == 'confirmar':
                await self._handle_exploration_confirmation(update, state)
                return
            
            # Comando MODIFICAR
            if text_lower.startswith('modificar '):
                modification_request = text[10:].strip()  # Remover "modificar "
                await self._handle_exploration_modification(update, modification_request, state)
                return
            
            # Comandos de salida del modo revisión
            if text_lower in ['salir', 'continuar', 'siguiente']:
                await self._exit_exploration_review_mode(update, state)
                return
            
            # Si no es un comando reconocido, tratar como solicitud de modificación general
            await self._handle_exploration_modification(update, text, state)
            
        except Exception as e:
            logger.error(f"Error manejando comando de revisión: {e}")
            await self.safe_send_message(
                update,
                f"❌ **Error procesando comando de revisión**\n\n"
                f"Error: {str(e)}\n\n"
                f"**Comandos disponibles:**\n"
                f"• `confirmar` - Confirmar y continuar\n"
                f"• `modificar <instrucciones>` - Hacer cambios\n"
                f"• `salir` - Salir del modo revisión"
            )

    # ✅ NUEVO MÉTODO: Manejar confirmación post-exploración
    async def _handle_exploration_confirmation(self, update: Update, state: PropuestaState):
        """Maneja la confirmación después de revisar la exploración"""
        try:
            # Salir del modo revisión
            state.revision_exploracion_activa = False
            state.actualizar_estado(EstadoProceso.VALIDACION_COMPLETADA)
            
            completitud = state.proyecto_data.get_porcentaje_completitud()
            
            await self.safe_send_message(
                update,
                f"✅ **Revisión Confirmada - Información Validada**\n\n"
                f"📊 **Estado final:** {completitud:.1f}% completo\n"
                f"🔍 **Revisión:** Completada y confirmada\n"
                f"📋 **Información:** Lista para generar propuesta\n\n"
                f"**🚀 Próximos pasos disponibles:**\n"
                f"• `/confirmar` - Ver confirmación completa con documento\n"
                f"• `/generar` - Crear propuesta técnica\n"
                f"• `/buscar <tema>` - Investigar información adicional\n\n"
                f"💡 **La información ha sido revisada y está lista para la generación de la propuesta técnica.**"
            )
            
            logger.info(f"✅ Revisión post-exploración confirmada para usuario {state.user_id}")
            
        except Exception as e:
            logger.error(f"Error en confirmación post-exploración: {e}")
            await self.safe_send_message(
                update,
                f"❌ **Error en confirmación**\n\n"
                f"No se pudo completar la confirmación: {str(e)}\n\n"
                f"**Alternativas:**\n"
                f"• `/confirmar` - Usar confirmación estándar\n"
                f"• `/generar` - Proceder a generar propuesta"
            )

    # ✅ NUEVO MÉTODO: Manejar modificaciones post-exploración
    async def _handle_exploration_modification(self, update: Update, modification_request: str, state: PropuestaState):
        """Maneja modificaciones específicas después de revisar la exploración"""
        try:
            processing_msg = await self.safe_send_message(
                update,
                f"🔄 **Procesando modificación post-exploración...**\n\n"
                f"📝 Solicitud: {modification_request[:100]}{'...' if len(modification_request) > 100 else ''}\n"
                f"🤖 Analizando cambios requeridos...\n"
                f"⏱️ Un momento por favor..."
            )
            
            # Usar el agente conversacional para procesar la modificación
            success, resumen, detalles = await self.orchestration_agent.validation_agent.handle_post_exploration_modifications(
                modification_request, state.proyecto_data
            )
            
            if success:
                # Actualizar timestamp
                state.updated_at = datetime.now()
                
                # Recalcular completitud
                nueva_completitud = state.proyecto_data.get_porcentaje_completitud()
                
                cambios_aplicados = detalles.get('cambios_aplicados', [])
                confirmacion_requerida = detalles.get('confirmacion_requerida', False)
                
                await processing_msg.edit_text(
                    f"✅ **Modificación Aplicada Exitosamente**\n\n"
                    f"📝 **Solicitud procesada:** {modification_request[:100]}{'...' if len(modification_request) > 100 else ''}\n\n"
                    f"🔄 **Cambios realizados:**\n" +
                    '\n'.join([f"• {cambio}" for cambio in cambios_aplicados[:5]]) + "\n\n" +
                    f"📊 **Completitud actualizada:** {nueva_completitud:.1f}%\n\n"
                    f"**Opciones disponibles:**\n"
                    f"• Hacer otra modificación escribiendo tu solicitud\n"
                    f"• `confirmar` - Confirmar cambios y continuar\n"
                    f"• `/confirmar` - Ver documento de confirmación completo\n"
                    f"• `/explorar` - Generar nuevo documento de exploración actualizado\n\n"
                    f"🔍 **Modo revisión sigue activo** - Puedes seguir haciendo cambios"
                )
                
            else:
                await processing_msg.edit_text(
                    f"❌ **Error Aplicando Modificación**\n\n"
                    f"No se pudo procesar: {resumen}\n\n"
                    f"**Sugerencias:**\n"
                    f"• Reformula tu solicitud de manera más específica\n"
                    f"• Usa el formato: `modificar campo: nuevo valor`\n"
                    f"• Ejemplo: `modificar agregar beneficio: Ahorro del 30%`\n\n"
                    f"**Alternativas:**\n"
                    f"• `confirmar` - Continuar sin esta modificación\n"
                    f"• `/confirmar` - Ver estado actual completo"
                )
            
        except Exception as e:
            logger.error(f"Error en modificación post-exploración: {e}")
            await processing_msg.edit_text(
                f"❌ **Error inesperado**\n\n"
                f"No se pudo procesar la modificación: {str(e)}\n\n"
                f"**Opciones:**\n"
                f"• Intenta reformular tu solicitud\n"
                f"• `confirmar` - Continuar sin modificaciones\n"
                f"• `/confirmar` - Ver estado actual"
            )

    # ✅ NUEVO MÉTODO: Salir del modo revisión
    async def _exit_exploration_review_mode(self, update: Update, state: PropuestaState):
        """Sale del modo de revisión post-exploración"""
        try:
            state.revision_exploracion_activa = False
            state.actualizar_estado(EstadoProceso.VALIDACION_COMPLETADA)
            
            await self.safe_send_message(
                update,
                f"🚪 **Saliendo del Modo Revisión**\n\n"
                f"📊 **Estado final:** {state.proyecto_data.get_porcentaje_completitud():.1f}% completo\n"
                f"🔄 **Proceso:** Continuando con flujo normal\n\n"
                f"**Comandos disponibles:**\n"
                f"• `/confirmar` - Ver confirmación completa\n"
                f"• `/generar` - Crear propuesta técnica\n"
                f"• `/explorar` - Ver exploración actualizada\n"
                f"• `/buscar <tema>` - Investigar información específica"
            )
            
            logger.info(f"🚪 Usuario {state.user_id} salió del modo revisión post-exploración")
            
        except Exception as e:
            logger.error(f"Error saliendo del modo revisión: {e}")
            await self.safe_send_message(
                update,
                "❌ Error saliendo del modo revisión. Usa comandos estándar para continuar."
            )
    # NUEVO MÉTODO: Manejar respuestas conversacionales
    async def _handle_conversational_response(self, update: Update, user_text: str, state: PropuestaState):
        """Maneja respuestas del usuario en modo conversacional"""
        try:
            processing_msg = await self.safe_send_message(
                update,
                "🔄 **Procesando tu respuesta...**\n\n"
                "🤖 Analizando información proporcionada...\n"
                "📋 Actualizando datos del proyecto...\n"
                "⏱️ Un momento por favor..."
            )
            
            # Procesar respuestas con el agente de validación
            validation_complete, resumen, updated_validation = await self.orchestration_agent.validation_agent.process_user_responses(
                user_text, state.validacion_conversacional, state.proyecto_data
            )
            
            # Actualizar estado
            state.validacion_conversacional = updated_validation
            
            if validation_complete:
                # Validación completada
                completitud_final = state.proyecto_data.get_porcentaje_completitud()
                
                await processing_msg.edit_text(
                    "✅ **Validación Conversacional Completada**\n\n"
                    f"📊 **Resultado del procesamiento:**\n{resumen}\n\n"
                    f"🎯 **Completitud final:** {completitud_final:.1f}%\n"
                    f"✅ **Estado:** Información suficiente para generar propuesta técnica\n\n"
                    f"**Próximos pasos:**\n"
                    f"• `/confirmar` - Revisar toda la información actualizada\n"
                    f"• `/generar` - Crear propuesta técnica completa\n"
                    f"• `/explorar` - Ver información detallada actualizada"
                )
                
                # Actualizar estado del proceso
                state.actualizar_estado(EstadoProceso.VALIDACION_COMPLETADA)
                state.validacion_conversacional.activa = False
                state.validacion_conversacional.esperando_respuesta_usuario = False
                
            else:
                # Aún faltan respuestas
                preguntas_pendientes = [
                    p for p in state.validacion_conversacional.preguntas_generadas 
                    if not p.respondida and p.prioridad <= 2  # Solo mostrar críticas y medias
                ]
                
                await processing_msg.edit_text(
                    f"📝 **Respuesta Procesada Parcialmente**\n\n"
                    f"✅ **Información actualizada:** {resumen}\n\n"
                    f"❓ **Aún faltan {len(preguntas_pendientes)} respuestas importantes:**\n\n" +
                    '\n'.join([f"• {p.pregunta}" for p in preguntas_pendientes[:3]]) +
                    (f"\n• ... y {len(preguntas_pendientes) - 3} más" if len(preguntas_pendientes) > 3 else "") + "\n\n"
                    f"💬 **Por favor, proporciona la información faltante o escribe 'continuar' para proceder con la información actual.**"
                )
        
        except Exception as e:
            logger.error(f"Error procesando respuesta conversacional: {e}")
            await processing_msg.edit_text(
                f"❌ **Error procesando respuesta**\n\n"
                f"No se pudo procesar tu respuesta: {str(e)}\n\n"
                f"**Opciones:**\n"
                f"• Intenta reformular tu respuesta\n"
                f"• Usa `/explorar` para ver información actual\n"
                f"• Usa `/generar` para continuar con información disponible"
            )
        
    

    async def estado(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Comando /estado actualizado para Gemini IA"""
        user_id = update.effective_user.id
        
        if user_id not in self.user_states:
            await self.safe_send_message(
                update,
                "❌ No hay propuesta activa. Usa `/nueva_propuesta` para comenzar."
            )
            return
        
        state = self.get_user_state(user_id)
        proyecto = state.proyecto_data
        completitud = proyecto.get_completitud()
        porcentaje = proyecto.get_porcentaje_completitud()
        
        # Barra de progreso visual
        progress_bar = "█" * int(porcentaje / 10) + "░" * (10 - int(porcentaje / 10))
        
        # Datos limpios
        cliente_limpio = self.clean_markdown_text(str(proyecto.nombre_cliente or "No definido"))
        proyecto_limpio = self.clean_markdown_text(str(proyecto.nombre_proyecto or "No definido"))
        codigo_limpio = self.clean_markdown_text(str(proyecto.codigo_proyecto or "No definido"))
        tipo_limpio = self._format_solution_types(proyecto.tipo_solucion)
        entorno_limpio = self.clean_markdown_text(str(proyecto.entorno_despliegue.value if proyecto.entorno_despliegue else "No definido"))
        estado_limpio = self.clean_markdown_text(str(state.estado_proceso.value))
        
        status_text = f"""📊 **Estado - Sistema Gemini IA v8.0**

🏢 **Información del Proyecto:**
• Cliente: {cliente_limpio}
• Proyecto: {proyecto_limpio}
• Código: {codigo_limpio}

🔧 **Configuración Técnica:**
• Tipo Solución: {tipo_limpio}
• Entorno: {entorno_limpio}

📈 **Progreso General:**
{progress_bar} {porcentaje:.1f}%

✅ **Estado de Campos:**
{'✅' if completitud["datos_basicos"] else '❌'} Datos básicos
{'✅' if completitud["tipo_solucion"] else '❌'} Tipo de solución
{'✅' if completitud["problematica"] else '❌'} Problemática definida
{'✅' if completitud["solucion"] else '❌'} Solución propuesta
{'✅' if completitud["objetivos"] else '❌'} Objetivos específicos
{'✅' if completitud["entregables"] else '❌'} Entregables definidos
{'✅' if completitud["plazo"] else '❌'} Plazo de ejecución

🤖 **Contexto Gemini IA:**
• Estado: {estado_limpio}
• Archivos en Gemini: {len(state.contexto_archivos_gemini)}
• Contexto ID: {state.gemini_context_id or 'No asignado'}
• Documento principal: {state.documento_principal_identificado or 'No identificado'}
• Documentos contexto: {len(state.documentos_contexto)}

📁 **Procesamiento:**
• Documentos locales: {len(state.documentos_subidos)}
• Búsquedas realizadas: {len(state.busquedas_realizadas)}
• Propuesta generada: {'✅ Sí' if state.contenido_generado else '❌ No'}

⏰ **Timestamps:**
• Creado: {state.created_at.strftime('%d/%m/%Y %H:%M')}
• Actualizado: {state.updated_at.strftime('%d/%m/%Y %H:%M')}

🎯 **Próximos pasos sugeridos:**
{self._get_next_steps_suggestions_v8(state)}

💡 **Comandos útiles v8.0:**
• `/analizar_archivos` - Ver clasificación IA de documentos
• `/explorar` - Ver información extraída completa
• `/confirmar` - Validar datos antes de generar
• `/estadisticas` - Ver métricas de procesamiento
        """
        
        await self.safe_send_message(update, status_text)
    
    def _get_next_steps_suggestions_v8(self, state: PropuestaState) -> str:
        """Genera sugerencias de próximos pasos para v8.0"""
        if state.estado_proceso == EstadoProceso.INICIADO:
            return "• Sube archivo comprimido con documentos del proyecto"
        elif state.estado_proceso == EstadoProceso.DOCUMENTOS_SUBIDOS:
            return "• Los documentos están siendo procesados con Gemini IA"
        elif state.estado_proceso == EstadoProceso.ARCHIVOS_EN_GEMINI:
            return "• Usa `/analizar_archivos` para ver clasificación IA\n• Usa `/explorar` para revisar información extraída"
        elif state.estado_proceso == EstadoProceso.DATOS_EXTRAIDOS:
            return "• Usa `/confirmar` para validar datos\n• Usa `/generar` para crear propuesta con contexto Gemini"
        elif state.estado_proceso == EstadoProceso.PROPUESTA_GENERADA:
            return "• Usa `/exportar` para descargar documento Word profesional"
        elif state.estado_proceso == EstadoProceso.DOCUMENTO_EXPORTADO:
            return "• ✅ Proceso completado con Gemini IA\n• Puedes generar nueva versión o iniciar nuevo proyecto"
        else:
            return "• Revisa el estado y continúa con el flujo"

    async def buscar(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Comando /buscar actualizado"""
        user_id = update.effective_user.id
        
        if user_id not in self.user_states:
            await self.safe_send_message(
                update,
                "❌ Primero inicia una propuesta con `/nueva_propuesta`"
            )
            return
        
        query = ' '.join(context.args)
        if not query:
            await self.safe_send_message(
                update,
                "❌ **Especifica qué buscar**\n\n"
                "**Ejemplos mejorados para v8.0:**\n"
                "• `/buscar visión artificial industrial 2024`\n"
                "• `/buscar metodologías ágiles scrum`\n"
                "• `/buscar arquitecturas cloud azure aws`\n"
                "• `/buscar ROI transformación digital`\n"
                "• `/buscar mejores prácticas devops`\n"
                "• `/buscar seguridad cibernética industria 4.0`\n\n"
                "**💡 La búsqueda se integra con el contexto de tus archivos en Gemini.**"
            )
            return
        
        state = self.get_user_state(user_id)
        query_limpio = self.clean_markdown_text(query)
        
        await self.safe_send_message(
            update,
            f"🔍 **Investigando con IA:** {query_limpio}\n\n"
            f"🤖 Analizando información técnica actualizada...\n"
            f"📊 Integrando con contexto de tus archivos Gemini...\n"
            f"⏱️ Esto puede tardar 30-60 segundos..."
        )
        
        try:
            # Crear contexto enriquecido con información de Gemini
            context_info = f"Proyecto: {state.proyecto_data.nombre_proyecto}, Cliente: {state.proyecto_data.nombre_cliente}"
            
            # Agregar contexto de documentos si están disponibles
            if state.documento_principal_identificado:
                context_info += f", Documento principal: {state.documento_principal_identificado}"
            
            if state.proyecto_data.tipo_solucion:
                tipos = [t.value for t in state.proyecto_data.tipo_solucion]
                context_info += f", Tipos de solución: {', '.join(tipos)}"
            
            if state.proyecto_data.entorno_despliegue:
                context_info += f", Entorno: {state.proyecto_data.entorno_despliegue.value}"
            
            # Realizar búsqueda contextual
            search_context = await self.gemini_client.search_and_analyze(query, context_info)
            
            # Guardar búsqueda en el estado
            state.agregar_busqueda(search_context)
            
            # Mostrar resultados (limitados para Telegram)
            resultado_preview = ""
            if search_context.resultados:
                resultado_preview = search_context.resultados[0][:1000] + "..."
            
            # Limpiar resultado
            resultado_preview = self.clean_markdown_text(resultado_preview)
            
            await self.safe_send_message(
                update,
                f"✅ **Investigación completada con IA**\n\n"
                f"🔍 **Consulta:** {query_limpio}\n\n"
                f"🤖 **Información encontrada:**\n{resultado_preview}\n\n"
                f"💡 **Estado:** Información integrada para la generación de propuesta\n"
                f"📈 **Total búsquedas:** {len(state.busquedas_realizadas)}\n"
                f"🔗 **Contexto Gemini:** Información combinada con tus archivos\n\n"
                f"**Próximos pasos:**\n"
                f"• Usa `/explorar` para ver cómo se integra esta información\n"
                f"• Usa `/generar` para crear propuesta con todo el contexto"
            )
            
        except Exception as e:
            logger.error(f"Error en búsqueda: {e}")
            error_limpio = self.clean_markdown_text(str(e))
            await self.safe_send_message(
                update,
                f"❌ **Error en la investigación**\n\n"
                f"No se pudo completar la búsqueda: {error_limpio}\n\n"
                f"**Sugerencias:**\n"
                f"• Intenta con una consulta más específica\n"
                f"• Verifica la conexión\n"
                f"• Usa términos técnicos relevantes a tu proyecto"
            )

    async def _handle_field_change(self, update: Update, text: str):
        """Maneja cambios de campos específicos - Versión actualizada"""
        user_id = update.effective_user.id
        state = self.get_user_state(user_id)
        
        try:
            # Parsear comando: "Cambiar campo: valor"
            parts = text[8:].split(':', 1)  # Remover "Cambiar "
            if len(parts) != 2:
                await self.safe_send_message(
                    update,
                    "❌ **Formato incorrecto**\n\n"
                    "**Uso correcto:**\n"
                    "`Cambiar campo: valor`\n\n"
                    "**Ejemplos:**\n"
                    "• `Cambiar nombre_cliente: Empresa ABC S.A.`\n"
                    "• `Cambiar tipo_solucion: VISION_ARTIFICIAL`\n"
                    "• `Cambiar entorno_despliegue: NUBE`\n\n"
                    "💡 Usa `/explorar` para ver todos los campos disponibles"
                )
                return
            
            field_name = parts[0].strip()
            new_value = parts[1].strip()
            
            # Validar que el campo existe
            if not hasattr(state.proyecto_data, field_name):
                available_fields = ', '.join(ProyectoData.__fields__.keys())
                available_fields_limpio = self.clean_markdown_text(available_fields)
                await self.safe_send_message(
                    update,
                    f"❌ **Campo '{field_name}' no existe**\n\n"
                    f"**Campos disponibles:**\n{available_fields_limpio}\n\n"
                    f"💡 Usa `/explorar` para ver el estado actual de todos los campos"
                )
                return
            
            # Procesar diferentes tipos de campos
            try:
                if field_name in ['objetivos_especificos', 'detalle_tecnico_ejecucion', 
                                'beneficios_clave', 'entregables_clave', 'requerimientos_cliente']:
                    # Campos de lista
                    new_value = [item.strip() for item in new_value.split(',') if item.strip()]
                elif field_name == 'numero_sprints':
                    # Campo numérico
                    new_value = int(new_value)
                elif field_name == 'tipo_solucion':
                    # Enum de tipo de solución como lista
                    if ',' in new_value:
                        # Múltiples tipos de solución
                        tipos_str = [t.strip().upper() for t in new_value.split(',')]
                        tipos_validos = []
                        for tipo_str in tipos_str:
                            if tipo_str in [e.value for e in TipoSolucion]:
                                tipos_validos.append(TipoSolucion(tipo_str))
                        
                        if not tipos_validos:
                            valid_options = [e.value for e in TipoSolucion]
                            valid_options_str = ', '.join(valid_options)
                            await self.safe_send_message(
                                update,
                                f"❌ **Valores inválidos para tipo_solucion**\n\n"
                                f"**Opciones válidas:** {valid_options_str}\n\n"
                                f"**Ejemplo:** `Cambiar tipo_solucion: DESARROLLO_SOFTWARE, VISION_ARTIFICIAL`"
                            )
                            return
                        
                        new_value = tipos_validos
                    else:
                        # Un solo tipo de solución
                        if new_value.upper() in [e.value for e in TipoSolucion]:
                            new_value = [TipoSolucion(new_value.upper())]
                        else:
                            valid_options = [e.value for e in TipoSolucion]
                            valid_options_str = ', '.join(valid_options)
                            await self.safe_send_message(
                                update,
                                f"❌ **Valor inválido para tipo_solucion**\n\n"
                                f"**Opciones válidas:** {valid_options_str}"
                            )
                            return
                elif field_name == 'entorno_despliegue':
                    # Enum de entorno de despliegue
                    if new_value.upper() in [e.value for e in EntornoDespliegue]:
                        new_value = EntornoDespliegue(new_value.upper())
                    else:
                        valid_options = [e.value for e in EntornoDespliegue]
                        valid_options_str = ', '.join(valid_options)
                        await self.safe_send_message(
                            update,
                            f"❌ **Valor inválido para entorno_despliegue**\n\n"
                            f"**Opciones válidas:** {valid_options_str}"
                        )
                        return
                
                # Actualizar el campo
                setattr(state.proyecto_data, field_name, new_value)
                state.updated_at = datetime.now()
                
                # Mostrar confirmación con preview del valor
                if field_name == 'tipo_solucion':
                    value_preview = self._format_solution_types(new_value)
                else:
                    value_preview = self.clean_markdown_text(str(new_value))
                    if len(value_preview) > 100:
                        value_preview = value_preview[:100] + "..."
                
                field_name_limpio = self.clean_markdown_text(field_name)
                
                await self.safe_send_message(
                    update,
                    f"✅ **Campo actualizado con Gemini IA v8.0**\n\n"
                    f"**Campo:** {field_name_limpio}\n"
                    f"**Nuevo valor:** {value_preview}\n\n"
                    f"🤖 **Contexto Gemini mantenido:** Los archivos en Gemini se mantienen activos\n\n"
                    f"**Próximos pasos:**\n"
                    f"• `/explorar` - Ver todos los datos actualizados\n"
                    f"• `/analizar_archivos` - Ver contexto Gemini\n"
                    f"• `/confirmar` - Validar antes de generar\n"
                    f"• `/generar` - Crear propuesta con contexto completo"
                )
                
            except ValueError as ve:
                ve_limpio = self.clean_markdown_text(str(ve))
                new_value_limpio = self.clean_markdown_text(str(new_value))
                field_name_limpio = self.clean_markdown_text(field_name)
                
                await self.safe_send_message(
                    update,
                    f"❌ **Error en el valor**\n\n"
                    f"No se pudo asignar '{new_value_limpio}' al campo '{field_name_limpio}'\n"
                    f"**Error:** {ve_limpio}\n\n"
                    f"**Sugerencias:**\n"
                    f"• Verifica el formato del valor\n"
                    f"• Usa `/explorar` para ver valores actuales\n"
                    f"• Consulta la ayuda con `/help`"
                )
                
        except Exception as e:
            logger.error(f"Error al cambiar campo: {e}")
            error_limpio = self.clean_markdown_text(str(e))
            await self.safe_send_message(
                update,
                f"❌ **Error inesperado**\n\n"
                f"No se pudo actualizar el campo: {error_limpio}\n\n"
                f"**Soluciones:**\n"
                f"• Intenta con el formato correcto\n"
                f"• Usa `/estado` para ver el estado actual\n"
                f"• Contacta soporte si persiste"
            )

    async def _handle_general_message(self, update: Update, text: str):
        """Maneja mensajes generales usando Gemini - Versión mejorada"""
        user_id = update.effective_user.id
        state = self.get_user_state(user_id)
        
        # Crear contexto enriquecido para Gemini
        context_prompt = f"""
        El usuario está trabajando en una propuesta técnica con el Sistema Gemini IA v8.0 y dice: "{text}"
        
        CONTEXTO ACTUAL DEL PROYECTO:
        - Cliente: {state.proyecto_data.nombre_cliente or 'No definido'}
        - Proyecto: {state.proyecto_data.nombre_proyecto or 'No definido'}
        - Tipo solución: {state.proyecto_data.tipo_solucion or 'No definido'}
        - Estado del proceso: {state.estado_proceso.value}
        - Archivos en Gemini: {len(state.contexto_archivos_gemini)}
        - Documento principal identificado: {state.documento_principal_identificado or 'No'}
        - Documentos de contexto: {len(state.documentos_contexto)}
        - Búsquedas realizadas: {len(state.busquedas_realizadas)}
        - Contexto Gemini activo: {'Sí' if state.gemini_context_id else 'No'}
        
        CARACTERÍSTICAS DEL SISTEMA v8.0:
        - Los archivos se procesan directamente en Gemini IA
        - Se identifica automáticamente el documento principal (RFP/TDR)
        - Se mantiene contexto completo durante la generación
        - Análisis inteligente y clasificación de documentos
        
        Como asistente experto en propuestas técnicas con Gemini IA, proporciona una respuesta útil, concisa y orientada a la acción.
        Si el usuario necesita ayuda técnica, proporciona orientación específica.
        Si requiere cambios en datos, explica cómo hacerlo.
        Si tiene dudas sobre el proceso, guíalo al siguiente paso apropiado.
        Menciona las ventajas de la nueva versión cuando sea relevante.
        
        Mantén la respuesta práctica y no más de 250 palabras.
        """
        
        try:
            response = await self.gemini_client.generate_content(context_prompt, temperature=0.6)
            
            # Agregar sugerencias de comandos relevantes para v8.0
            suggestions = "\n\n💡 **Comandos útiles v8.0:**"
            if state.estado_proceso == EstadoProceso.INICIADO:
                suggestions += "\n• Sube archivo comprimido con documentos"
            elif state.estado_proceso == EstadoProceso.ARCHIVOS_EN_GEMINI:
                suggestions += "\n• `/analizar_archivos` - Ver clasificación IA\n• `/explorar` - Ver información extraída"
            elif state.estado_proceso == EstadoProceso.DATOS_EXTRAIDOS:
                suggestions += "\n• `/confirmar` - Validar datos\n• `/generar` - Crear con contexto Gemini"
            elif not state.contenido_generado:
                suggestions += "\n• `/generar` - Crear propuesta con IA"
            else:
                suggestions += "\n• `/exportar` - Descargar documento\n• `/estadisticas` - Ver métricas"
            
            suggestions += "\n• `/help` - Guía completa v8.0"
            
            await self.safe_send_message(
                update,
                f"🤖 **Asistente Gemini IA v8.0**\n\n{response}{suggestions}"
            )
            
        except Exception as e:
            logger.error(f"Error en respuesta general: {e}")
            await self.safe_send_message(
                update,
                "🤖 **Asistente de Propuestas Técnicas - Gemini IA v8.0**\n\n"
                "Entiendo tu mensaje. ¿En qué puedo ayudarte específicamente?\n\n"
                "**Funcionalidades v8.0:**\n"
                "• `/analizar_archivos` - Ver clasificación inteligente de documentos\n"
                "• `/explorar` - Ver información extraída por IA\n"
                "• `/buscar <tema>` - Investigar con contexto Gemini\n"
                "• `Cambiar campo: valor` - Modificar datos extraídos\n"
                "• `/confirmar` - Validar antes de generar\n"
                "• `/generar` - Crear propuesta con contexto completo\n"
                "• `/estadisticas` - Ver métricas de procesamiento\n"
                "• `/help` - Guía completa del sistema\n\n"
                "✨ **Nueva versión con archivos directamente en Gemini para mejor análisis.**"
            )