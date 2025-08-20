# run_bot.py - Script específico para ejecutar el bot de Telegram
import sys
import asyncio
import logging
import signal
from pathlib import Path

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Importar componentes del sistema
try:
    from config import CONFIG
    from telegram_bot import TelegramBot
except ImportError as e:
    print(f"❌ Error al importar componentes: {e}")
    print("Asegúrate de estar en el directorio correcto del proyecto")
    sys.exit(1)

class BotRunner:
    """Ejecutor del bot de Telegram con manejo correcto del event loop"""
    
    def __init__(self):
        self.config = CONFIG
        self.telegram_bot = TelegramBot(self.config)
        self.application = None
        self.running = False
    
    def setup_signal_handlers(self):
        """Configura manejadores de señales para shutdown limpio"""
        def signal_handler(signum, frame):
            logger.info(f"Señal {signum} recibida, deteniendo bot...")
            self.running = False
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    async def start_bot(self):
        """Inicia el bot de Telegram"""
        try:
            print("🚀 Iniciando Sistema de Propuestas Técnicas - Bot de Telegram")
            print("="*70)
            print(f"📱 Token configurado: {self.config.telegram_bot_token[:20]}...")
            print(f"🤖 API Gemini configurada: {self.config.gemini_api_key[:20]}...")
            print(f"📁 Carpeta input: {self.config.carpeta_input}")
            print(f"📁 Carpeta output: {self.config.carpeta_output}")
            print(f"📊 Límite de archivos: {self.config.max_file_size_mb}MB")
            print("="*70)
            
            # Crear aplicación
            self.application = self.telegram_bot.create_application()
            
            # Inicializar
            logger.info("Inicializando aplicación...")
            await self.application.initialize()
            
            # Iniciar
            logger.info("Iniciando aplicación...")
            await self.application.start()
            
            print("✅ Bot iniciado correctamente")
            print("💡 Busca tu bot en Telegram y envía /start")
            print("🛑 Presiona Ctrl+C para detener el bot")
            print("="*70)
            
            # Iniciar polling
            logger.info("Iniciando polling...")
            await self.application.updater.start_polling(
                drop_pending_updates=True,
                allowed_updates=['message', 'callback_query', 'inline_query']
            )
            
            self.running = True
            
            # Mantener corriendo hasta que se detenga
            while self.running:
                await asyncio.sleep(1)
                
        except Exception as e:
            logger.error(f"Error al iniciar bot: {e}")
            raise
    
    async def stop_bot(self):
        """Detiene el bot limpiamente"""
        if self.application:
            try:
                logger.info("Deteniendo updater...")
                await self.application.updater.stop()
                
                logger.info("Deteniendo aplicación...")
                await self.application.stop()
                
                logger.info("Cerrando aplicación...")
                await self.application.shutdown()
                
                print("✅ Bot detenido limpiamente")
                
            except Exception as e:
                logger.error(f"Error al detener bot: {e}")
    
    async def run_forever(self):
        """Ejecuta el bot indefinidamente"""
        try:
            await self.start_bot()
        except KeyboardInterrupt:
            print("\n🛑 Deteniendo bot...")
        except Exception as e:
            logger.error(f"Error crítico: {e}")
            print(f"❌ Error crítico: {e}")
        finally:
            await self.stop_bot()

def validate_configuration():
    """Valida la configuración antes de iniciar"""
    errors = []
    
    if not CONFIG.telegram_bot_token or len(CONFIG.telegram_bot_token) < 20:
        errors.append("TELEGRAM_BOT_TOKEN no configurado o inválido")
    
    if not CONFIG.gemini_api_key or len(CONFIG.gemini_api_key) < 20:
        errors.append("GEMINI_API_KEY no configurado o inválido")
    
    # Verificar directorios
    for folder in [CONFIG.carpeta_input, CONFIG.carpeta_output, CONFIG.carpeta_temp]:
        Path(folder).mkdir(exist_ok=True)
    
    if errors:
        print("❌ Errores de configuración:")
        for error in errors:
            print(f"   • {error}")
        print("\n💡 Edita el archivo .env con las claves correctas")
        return False
    
    return True

def main():
    """Función principal"""
    print("🤖 Bot de Telegram - Sistema de Propuestas Técnicas v7.0\n")
    
    # Validar configuración
    if not validate_configuration():
        sys.exit(1)
    
    # Configurar event loop para Windows
    if sys.platform == 'win32':
        # Usar ProactorEventLoop en Windows para mejor compatibilidad
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    
    # Crear runner
    runner = BotRunner()
    runner.setup_signal_handlers()
    
    # Ejecutar bot
    try:
        asyncio.run(runner.run_forever())
    except KeyboardInterrupt:
        print("\n👋 ¡Bot detenido por el usuario!")
    except Exception as e:
        logger.error(f"Error fatal: {e}")
        print(f"❌ Error fatal: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()