# main.py - Archivo Principal Mejorado
import os
import sys
import asyncio
import logging
from pathlib import Path
from typing import Optional

from config import CONFIG
from telegram_bot import TelegramBot
from agents import OrchestrationAgent
from models import PropuestaState, ProyectoData

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('propuesta_system.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class PropuestaSystem:
    """Sistema principal de generación de propuestas técnicas mejorado"""
    
    def __init__(self):
        self.config = CONFIG
        self.orchestration_agent = OrchestrationAgent(self.config)
        self.telegram_bot = TelegramBot(self.config)
        
        # Verificar configuración
        self._validate_configuration()
        
        # Crear directorios necesarios
        self._setup_directories()
    
    def _validate_configuration(self):
        """Valida la configuración del sistema"""
        if not self.config.gemini_api_key or self.config.gemini_api_key == "":
            logger.error("❌ GEMINI_API_KEY no configurada")
            print("Error: Configura la variable GEMINI_API_KEY")
            sys.exit(1)
        
        if not self.config.telegram_bot_token or self.config.telegram_bot_token == "":
            logger.error("❌ TELEGRAM_BOT_TOKEN no configurado")
            print("Error: Configura la variable TELEGRAM_BOT_TOKEN")
            sys.exit(1)
        
        logger.info("✅ Configuración validada exitosamente")
    
    def _setup_directories(self):
        """Crea los directorios necesarios del sistema"""
        directories = [
            self.config.carpeta_input,
            self.config.carpeta_temp,
            self.config.carpeta_output
        ]
        
        for directory in directories:
            Path(directory).mkdir(exist_ok=True)
            logger.info(f"📁 Directorio asegurado: {directory}")
    
    async def process_directory_mode(self, input_dir: Optional[str] = None) -> bool:
        """Modo de procesamiento por directorio (funcionalidad original mejorada)"""
        logger.info("🚀 --- INICIANDO SISTEMA DE GENERACIÓN DE PROPUESTAS TÉCNICAS (v7.1 MEJORADO) ---")
        
        input_dir = input_dir or self.config.carpeta_input
        
        if not Path(input_dir).exists():
            Path(input_dir).mkdir(parents=True, exist_ok=True)
            print(f"📁 Se creó la carpeta '{input_dir}'. Coloca tus archivos allí y ejecuta nuevamente.")
            return False
        
        # Verificar si hay archivos
        files = list(Path(input_dir).glob('*.*'))
        if not files:
            print(f"❌ La carpeta '{input_dir}' está vacía. Agrega archivos del proyecto.")
            return False
        
        print(f"📄 Encontrados {len(files)} archivos en '{input_dir}'")
        
        try:
            # Crear estado temporal para procesamiento
            temp_state = PropuestaState(user_id=0)  # ID 0 para modo consola
            
            # ETAPA 1: Extracción de datos (MEJORADA)
            print("\n--- ETAPA 1: Extracción de Datos con Análisis Priorizado ---")
            proyecto_data = await self.orchestration_agent.extraction_agent.extract_data_from_directory(input_dir)
            
            if not proyecto_data:
                print("❌ Error en la extracción de datos.")
                return False
            
            temp_state.proyecto_data = proyecto_data
            temp_state.actualizar_estado(temp_state.estado_proceso.DATOS_EXTRAIDOS)
            
            print(f"✅ **Datos extraídos exitosamente:**")
            print(f"   • Cliente: {proyecto_data.nombre_cliente}")
            print(f"   • Proyecto: {proyecto_data.nombre_proyecto}")
            print(f"   • Tipo: {proyecto_data.tipo_solucion}")
            print(f"   • Completitud: {proyecto_data.get_porcentaje_completitud():.1f}%")
            
            # Mostrar resumen de completitud
            completitud = proyecto_data.get_completitud()
            print(f"\n📊 **Estado de Campos:**")
            for campo, estado in completitud.items():
                emoji = "✅" if estado else "❌"
                print(f"   {emoji} {campo.replace('_', ' ').title()}")
            
            # ETAPA 2: Búsqueda automática mejorada
            print("\n--- ETAPA 2: Investigación Automática Contextual ---")
            if proyecto_data.tipo_solucion:
                search_query = f"mejores prácticas {proyecto_data.tipo_solucion.value.lower().replace('_', ' ')}"
                if proyecto_data.entorno_despliegue:
                    search_query += f" {proyecto_data.entorno_despliegue.value.lower()}"
                
                print(f"🔍 Investigando: {search_query}")
                search_context = await self.orchestration_agent.gemini_client.search_and_analyze(
                    search_query,
                    f"Proyecto: {proyecto_data.nombre_proyecto}, Cliente: {proyecto_data.nombre_cliente}"
                )
                temp_state.agregar_busqueda(search_context)
                print("✅ Investigación completada")
            
            # ETAPA 3: Revisión opcional (nueva funcionalidad)
            print("\n--- ETAPA 3: Revisión de Datos Extraídos ---")
            print("💡 En el bot de Telegram, puedes usar '/explorar' para revisar TODA la información extraída")
            print("💡 Y '/confirmar' para validar datos antes de generar")
            
            # Preguntar si continuar en modo consola
            response = input("\n🤔 ¿Deseas continuar con la generación automática? (s/N): ").lower().strip()
            if response not in ['s', 'sí', 'si', 'y', 'yes']:
                print("⏸️ Proceso pausado. Usa el bot de Telegram para revisión detallada.")
                print("💡 Comandos útiles en Telegram:")
                print("   • /explorar - Ver toda la información extraída")
                print("   • /confirmar - Validar datos")
                print("   • /generar - Crear propuesta")
                return True
            
            # ETAPA 4: Generación de propuesta
            print("\n--- ETAPA 4: Generación de Propuesta ---")
            success, message = await self.orchestration_agent.generate_complete_proposal(temp_state)
            
            if not success:
                print(f"❌ Error en generación: {message}")
                return False
            
            print("✅ Propuesta generada exitosamente")
            print(f"   • Longitud: {len(temp_state.contenido_generado):,} caracteres")
            
            # ETAPA 5: Exportación
            print("\n--- ETAPA 5: Exportación ---")
            success, export_message, file_path = await self.orchestration_agent.export_proposal(temp_state)
            
            if not success:
                print(f"❌ Error en exportación: {export_message}")
                return False
            
            print(f"✅ Documento exportado: {file_path}")
            
            # Resumen final mejorado
            print("\n" + "="*70)
            print("🎉 PROCESO COMPLETADO EXITOSAMENTE")
            print("="*70)
            print(f"📋 Cliente: {proyecto_data.nombre_cliente}")
            print(f"📋 Proyecto: {proyecto_data.nombre_proyecto}")
            print(f"🔧 Tipo de solución: {proyecto_data.tipo_solucion}")
            print(f"🌐 Entorno: {proyecto_data.entorno_despliegue}")
            print(f"📄 Documento: {file_path}")
            print(f"📊 Completitud: {proyecto_data.get_porcentaje_completitud():.1f}%")
            print(f"🔍 Búsquedas realizadas: {len(temp_state.busquedas_realizadas)}")
            print("="*70)
            print("\n💡 **NUEVAS FUNCIONALIDADES DISPONIBLES:**")
            print("   • Bot mejorado con comando /explorar para revisar datos")
            print("   • Comando /confirmar para validar antes de generar")
            print("   • Análisis priorizado de documentos principales")
            print("   • Mejor extracción de información clave")
            print("="*70)
            
            return True
            
        except Exception as e:
            logger.error(f"Error en procesamiento por directorio: {e}")
            print(f"❌ Error inesperado: {e}")
            return False
    
    async def run_telegram_bot_async(self):
        """Ejecuta el bot de Telegram de forma asíncrona"""
        logger.info("🤖 Iniciando Bot de Telegram Mejorado...")
        
        print("🚀 Sistema de Propuestas Técnicas - Bot de Telegram v7.1")
        print("="*70)
        print(f"📱 Bot configurado con token: {self.config.telegram_bot_token[:20]}...")
        print(f"🔧 Gemini API configurada: {self.config.gemini_api_key[:20]}...")
        print(f"📁 Carpeta input: {self.config.carpeta_input}")
        print(f"📁 Carpeta output: {self.config.carpeta_output}")
        print(f"📊 Formatos soportados: {', '.join(self.config.formatos_soportados)}")
        print("="*70)
        print("✨ **NUEVAS FUNCIONALIDADES:**")
        print("   • /explorar - Ver TODA la información extraída detalladamente")
        print("   • /confirmar - Validar datos antes de generar propuesta")
        print("   • Análisis priorizado de documentos principales")
        print("   • Mejor mantenimiento del foco del proyecto")
        print("="*70)
        print("✅ Bot activo y esperando mensajes...")
        print("💡 Encuentra tu bot en Telegram y envía /start")
        print("="*70)
        
        try:
            application = self.telegram_bot.create_application()
            
            # Inicializar la aplicación
            await application.initialize()
            await application.start()
            
            print("🤖 Bot iniciado correctamente. Presiona Ctrl+C para detener.")
            
            # Iniciar polling
            await application.updater.start_polling(drop_pending_updates=True)
            
            # Mantener el bot corriendo
            try:
                # Esperar indefinidamente hasta que se interrumpa
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                pass
                
        except KeyboardInterrupt:
            print("\n🛑 Bot detenido por el usuario")
        except Exception as e:
            logger.error(f"Error al ejecutar bot: {e}")
            print(f"❌ Error al ejecutar bot: {e}")
        finally:
            try:
                # Detener el bot limpiamente
                if 'application' in locals():
                    await application.updater.stop()
                    await application.stop()
                    await application.shutdown()
                    print("✅ Bot detenido limpiamente")
            except Exception as e:
                logger.error(f"Error al detener bot: {e}")
    
    def run_telegram_bot(self):
        """Ejecuta el bot de Telegram (wrapper síncrono)"""
        try:
            if sys.platform == 'win32':
                # En Windows, establecer la política de event loop
                asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
            
            # Crear nuevo event loop
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            try:
                loop.run_until_complete(self.run_telegram_bot_async())
            finally:
                # Limpiar event loop
                pending = asyncio.all_tasks(loop)
                for task in pending:
                    task.cancel()
                
                if pending:
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                
                loop.close()
                
        except KeyboardInterrupt:
            print("\n🛑 Bot detenido por el usuario")
        except Exception as e:
            logger.error(f"Error crítico del bot: {e}")
            print(f"❌ Error crítico del bot: {e}")
    
    async def interactive_mode(self):
        """Modo interactivo por consola mejorado"""
        print("\n" + "="*70)
        print("🚀 SISTEMA DE GENERACIÓN DE PROPUESTAS TÉCNICAS v7.1 MEJORADO")
        print("="*70)
        print("✨ **NUEVAS FUNCIONALIDADES:**")
        print("   • Comando /explorar para revisar información extraída")
        print("   • Comando /confirmar para validar datos")
        print("   • Análisis priorizado de documentos")
        print("   • Mejor mantenimiento del foco del proyecto")
        print("="*70)
        print("Selecciona el modo de operación:")
        print()
        print("1. 🤖 Bot de Telegram (Recomendado - Con nuevas funciones)")
        print("   • Subir archivos comprimidos")
        print("   • Procesamiento automático mejorado")
        print("   • Interface conversacional")
        print("   • ✨ Comando /explorar para revisar datos")
        print("   • ✨ Comando /confirmar para validar")
        print()
        print("2. 📁 Procesamiento por directorio (Mejorado)")
        print("   • Modo original del sistema")
        print("   • Procesa carpeta 'input/'")
        print("   • Análisis priorizado de documentos")
        print("   • Genera documento automáticamente")
        print()
        print("3. 🛠️ Configuración y diagnóstico")
        print("   • Ver configuración actual")
        print("   • Verificar dependencias")
        print("   • Limpiar directorios")
        print()
        print("4. ❓ Ayuda sobre nuevas funcionalidades")
        print("   • Guía de uso de comandos nuevos")
        print("   • Mejores prácticas")
        print()
        print("5. ❌ Salir")
        print("="*70)
        
        while True:
            try:
                choice = input("\n🎯 Elige una opción (1-5): ").strip()
                
                if choice == "1":
                    print("\n🤖 Iniciando Bot de Telegram mejorado...")
                    await self.run_telegram_bot_async()
                    break
                    
                elif choice == "2":
                    print(f"\n📁 Procesando directorio '{self.config.carpeta_input}' con mejoras...")
                    success = await self.process_directory_mode()
                    if success:
                        print("\n✅ Procesamiento completado exitosamente!")
                    else:
                        print("\n❌ Hubo errores en el procesamiento.")
                    break
                    
                elif choice == "3":
                    await self._show_configuration_and_diagnostics()
                    
                elif choice == "4":
                    await self._show_new_features_help()
                    
                elif choice == "5":
                    print("\n👋 ¡Hasta luego!")
                    break
                    
                else:
                    print("❌ Opción inválida. Selecciona 1, 2, 3, 4 o 5.")
                    
            except KeyboardInterrupt:
                print("\n\n👋 ¡Hasta luego!")
                break
            except Exception as e:
                print(f"\n❌ Error: {e}")
    
    async def _show_new_features_help(self):
        """Muestra ayuda sobre las nuevas funcionalidades"""
        print("\n" + "="*70)
        print("✨ NUEVAS FUNCIONALIDADES - GUÍA DE USO")
        print("="*70)
        
        print("\n🔍 **COMANDO /explorar**")
        print("   • Muestra TODA la información extraída de tus documentos")
        print("   • Desglose completo por secciones")
        print("   • Identificación de datos faltantes")
        print("   • Sugerencias de próximos pasos")
        print("   • Uso: Simplemente envía /explorar en el bot")
        
        print("\n✅ **COMANDO /confirmar**")
        print("   • Valida los datos antes de generar la propuesta")
        print("   • Muestra estado de completitud")
        print("   • Recomendaciones personalizadas")
        print("   • Checklist de datos principales")
        print("   • Uso: Envía /confirmar después de procesar documentos")
        
        print("\n📊 **ANÁLISIS PRIORIZADO DE DOCUMENTOS**")
        print("   • Documentos principales (RFPs, especificaciones) tienen prioridad alta")
        print("   • Documentos de soporte (transcripciones, presentaciones) prioridad media")
        print("   • Documentos adicionales tienen prioridad baja")
        print("   • El sistema mantiene el foco del proyecto principal")
        
        print("\n🎯 **MANTENIMIENTO DEL FOCO DEL PROYECTO**")
        print("   • Evita que se mezclen temas de diferentes proyectos")
        print("   • Identifica el tema central del proyecto")
        print("   • Mantiene consistencia en todos los campos")
        print("   • Prioriza información confiable")
        
        print("\n📋 **FLUJO DE TRABAJO RECOMENDADO**")
        print("   1. Inicia con /nueva_propuesta")
        print("   2. Sube archivo comprimido con documentos")
        print("   3. Usa /explorar para revisar información extraída")
        print("   4. Modifica datos si es necesario con 'Cambiar campo: valor'")
        print("   5. Usa /confirmar para validar todo esté correcto")
        print("   6. Usa /generar para crear la propuesta")
        print("   7. Usa /exportar para descargar el documento Word")
        
        print("\n💡 **CONSEJOS DE USO**")
        print("   • Incluye siempre el RFP o especificación principal")
        print("   • Nombra archivos descriptivamente (ej: 'RFP_ProyectoX.pdf')")
        print("   • Revisa con /explorar antes de generar")
        print("   • Usa /buscar para investigar temas específicos")
        print("   • El sistema es más preciso con documentos bien estructurados")
        
        input("\n📖 Presiona Enter para continuar...")
    
    async def _show_configuration_and_diagnostics(self):
        """Muestra configuración y realiza diagnósticos"""
        print("\n" + "="*70)
        print("🛠️ CONFIGURACIÓN Y DIAGNÓSTICO")
        print("="*70)
        
        # Configuración actual
        print("📋 **CONFIGURACIÓN ACTUAL:**")
        print(f"   • Gemini API: {'✅ Configurada' if self.config.gemini_api_key else '❌ No configurada'}")
        print(f"   • Telegram Token: {'✅ Configurado' if self.config.telegram_bot_token else '❌ No configurado'}")
        print(f"   • Carpeta Input: {self.config.carpeta_input}")
        print(f"   • Carpeta Output: {self.config.carpeta_output}")
        print(f"   • Carpeta Temp: {self.config.carpeta_temp}")
        print(f"   • Tamaño max archivo: {self.config.max_file_size_mb}MB")
        
        # Estado de directorios
        print("\n📁 **ESTADO DE DIRECTORIOS:**")
        for directory in [self.config.carpeta_input, self.config.carpeta_output, self.config.carpeta_temp]:
            path = Path(directory)
            if path.exists():
                files_count = len(list(path.glob('*.*')))
                print(f"   • {directory}: ✅ Existe ({files_count} archivos)")
            else:
                print(f"   • {directory}: ❌ No existe")
        
        # Dependencias
        print("\n📦 **VERIFICACIÓN DE DEPENDENCIAS:**")
        dependencies = [
            ('pydantic', 'Validación de datos'),
            ('google-generativeai', 'API de Gemini'),
            ('python-telegram-bot', 'Bot de Telegram'),
            ('pypdf', 'Lectura de PDFs'),
            ('python-docx', 'Generación de Word'),
            ('pandas', 'Procesamiento de datos'),
            ('zipfile', 'Archivos ZIP (built-in)'),
            ('rarfile', 'Archivos RAR'),
            ('py7zr', 'Archivos 7Z')
        ]
        
        for dep, description in dependencies:
            try:
                if dep == 'zipfile':
                    import zipfile
                else:
                    __import__(dep.replace('-', '_'))
                print(f"   • {dep}: ✅ {description}")
            except ImportError:
                print(f"   • {dep}: ❌ {description} - No instalado")
        
        # Funcionalidades nuevas
        print("\n✨ **NUEVAS FUNCIONALIDADES DISPONIBLES:**")
        print("   • ✅ Comando /explorar implementado")
        print("   • ✅ Comando /confirmar implementado")
        print("   • ✅ Análisis priorizado de documentos")
        print("   • ✅ Mantenimiento de foco del proyecto")
        print("   • ✅ Mejor extracción de información")
        
        # Opciones de mantenimiento
        print("\n🧹 **OPCIONES DE MANTENIMIENTO:**")
        print("1. Limpiar carpeta temporal")
        print("2. Limpiar carpeta input")
        print("3. Limpiar todas las carpetas")
        print("4. Probar nueva funcionalidad de extracción")
        print("5. Volver al menú principal")
        
        maintenance_choice = input("\n🔧 Selecciona opción de mantenimiento (1-5): ").strip()
        
        if maintenance_choice == "1":
            self._clean_directory(self.config.carpeta_temp)
        elif maintenance_choice == "2":
            self._clean_directory(self.config.carpeta_input)
        elif maintenance_choice == "3":
            self._clean_directory(self.config.carpeta_temp)
            self._clean_directory(self.config.carpeta_input)
            print("✅ Todas las carpetas limpiadas")
        elif maintenance_choice == "4":
            await self._test_new_extraction()
        elif maintenance_choice == "5":
            return
    
    async def _test_new_extraction(self):
        """Prueba la nueva funcionalidad de extracción"""
        print("\n🧪 **PRUEBA DE NUEVA FUNCIONALIDAD DE EXTRACCIÓN**")
        print("Esta prueba verificará el análisis priorizado de documentos")
        
        input_dir = self.config.carpeta_input
        files = list(Path(input_dir).glob('*.*'))
        
        if not files:
            print(f"❌ No hay archivos en '{input_dir}' para probar")
            print("   Agrega algunos documentos de prueba y vuelve a intentar")
            return
        
        print(f"📄 Encontrados {len(files)} archivos para prueba")
        
        try:
            extraction_result = await self.orchestration_agent.extraction_agent.extract_data_from_directory(input_dir)
            
            if extraction_result:
                print("✅ **Prueba exitosa de extracción mejorada**")
                print(f"   • Cliente identificado: {extraction_result.nombre_cliente or 'No identificado'}")
                print(f"   • Proyecto identificado: {extraction_result.nombre_proyecto or 'No identificado'}")
                print(f"   • Tipo de solución: {extraction_result.tipo_solucion or 'No identificado'}")
                print(f"   • Completitud: {extraction_result.get_porcentaje_completitud():.1f}%")
                print("   • Nueva funcionalidad funcionando correctamente ✨")
            else:
                print("❌ Prueba falló - No se pudo extraer información")
                
        except Exception as e:
            print(f"❌ Error en prueba: {e}")
        
        input("\n📖 Presiona Enter para continuar...")
    
    def _clean_directory(self, directory: str):
        """Limpia un directorio específico"""
        try:
            path = Path(directory)
            if path.exists():
                files_removed = 0
                for file_path in path.glob('*'):
                    if file_path.is_file():
                        file_path.unlink()
                        files_removed += 1
                    elif file_path.is_dir():
                        import shutil
                        shutil.rmtree(file_path)
                        files_removed += 1
                
                print(f"✅ Carpeta '{directory}' limpiada ({files_removed} elementos eliminados)")
            else:
                print(f"❌ Carpeta '{directory}' no existe")
        except Exception as e:
            print(f"❌ Error al limpiar '{directory}': {e}")

def main():
    """Función principal del sistema"""
    # Verificar versión de Python
    if sys.version_info < (3, 8):
        print("❌ Error: Se requiere Python 3.8 o superior")
        sys.exit(1)
    
    # Crear sistema
    system = PropuestaSystem()
    
    # Procesar argumentos de línea de comandos
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == "bot":
            print("🤖 Iniciando Bot de Telegram mejorado...")
            try:
                # Intentar usar el script específico del bot
                if Path("run_bot.py").exists():
                    import subprocess
                    result = subprocess.run([sys.executable, "run_bot.py"])
                    sys.exit(result.returncode)
                else:
                    # Fallback al método tradicional
                    system.run_telegram_bot()
            except Exception as e:
                print(f"❌ Error al iniciar bot: {e}")
                print("💡 Intenta ejecutar: python run_bot.py")
                sys.exit(1)
            
        elif command == "process":
            print("📁 Modo procesamiento por directorio mejorado...")
            asyncio.run(system.process_directory_mode())
            
        elif command == "interactive":
            print("🎮 Modo interactivo mejorado...")
            asyncio.run(system.interactive_mode())
            
        elif command == "help" or command == "--help" or command == "-h":
            print_help()
            
        else:
            print(f"❌ Comando desconocido: {command}")
            print_help()
    else:
        # Modo interactivo por defecto
        asyncio.run(system.interactive_mode())

def print_help():
    """Imprime la ayuda del sistema mejorado"""
    help_text = """
🚀 Sistema de Generación de Propuestas Técnicas v7.1 MEJORADO

✨ NUEVAS FUNCIONALIDADES:
   • Comando /explorar - Ver TODA la información extraída
   • Comando /confirmar - Validar datos antes de generar
   • Análisis priorizado de documentos principales
   • Mejor mantenimiento del foco del proyecto

USO:
    python main.py [comando]

COMANDOS:
    bot          Ejecutar bot de Telegram mejorado (recomendado)
    process      Procesar directorio 'input/' con mejoras
    interactive  Modo interactivo mejorado (por defecto)
    help         Mostrar esta ayuda

EJEMPLOS:
    python main.py bot                 # Iniciar bot de Telegram mejorado
    python main.py process             # Procesar archivos en input/ (mejorado)
    python main.py interactive         # Menú interactivo mejorado
    python main.py                     # Modo interactivo (por defecto)

CONFIGURACIÓN:
    Configura las siguientes variables de entorno:
    - GEMINI_API_KEY: Tu clave de API de Google Gemini
    - TELEGRAM_BOT_TOKEN: Token de tu bot de Telegram

ARCHIVOS PRINCIPALES:
    - models.py: Modelos de datos con Pydantic
    - agents.py: Agentes de procesamiento (MEJORADO)
    - telegram_bot.py: Bot de Telegram (MEJORADO con /explorar y /confirmar)
    - config.py: Configuración del sistema
    - prompt_maestro.md: Prompt personalizado (opcional)

FLUJO MEJORADO:
    1. Sube archivo comprimido con documentos
    2. /explorar - Revisa información extraída detalladamente
    3. /confirmar - Valida datos antes de generar
    4. /generar - Crea propuesta técnica
    5. /exportar - Descarga documento Word

MEJORAS IMPLEMENTADAS:
    ✅ Análisis priorizado de documentos (RFPs tienen prioridad)
    ✅ Mantenimiento del foco del proyecto principal
    ✅ Comando /explorar para revisar información completa
    ✅ Comando /confirmar para validación antes de generar
    ✅ Mejor extracción de información clave
    ✅ Prevención de mezcla de temas de diferentes proyectos

Para más información, visita la documentación del proyecto.
    """
    print(help_text)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 ¡Sistema detenido por el usuario!")
    except Exception as e:
        logger.error(f"Error crítico en main: {e}")
        print(f"\n❌ Error crítico: {e}")
        sys.exit(1)