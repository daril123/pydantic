# config.py - Configuración Completa del Sistema Gemini IA v8.0
import os
import logging
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime
from models import ConfiguracionSistema

def load_env_file() -> bool:
    """Carga variables de entorno desde archivo .env si existe"""
    env_file = Path('.env')
    
    if not env_file.exists():
        print("⚠️  Archivo .env no encontrado")
        return False
    
    try:
        # Intentar usar python-dotenv si está disponible
        try:
            from dotenv import load_dotenv
            load_dotenv()
            print("✅ Variables de entorno cargadas desde .env")
            return True
        except ImportError:
            # Cargar manualmente si python-dotenv no está disponible
            with open(env_file, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    # Ignorar líneas vacías y comentarios
                    if not line or line.startswith('#'):
                        continue
                    
                    if '=' not in line:
                        continue
                    
                    try:
                        key, value = line.split('=', 1)
                        key = key.strip()
                        value = value.strip()
                        
                        # Remover comillas si las hay
                        if value.startswith('"') and value.endswith('"'):
                            value = value[1:-1]
                        elif value.startswith("'") and value.endswith("'"):
                            value = value[1:-1]
                        
                        os.environ[key] = value
                    except Exception as e:
                        print(f"⚠️  Error procesando línea {line_num} en .env: {e}")
                        continue
            
            print("✅ Variables de entorno cargadas manualmente desde .env")
            return True
            
    except Exception as e:
        print(f"❌ Error cargando archivo .env: {e}")
        return False

def get_bool_env(key: str, default: bool = False) -> bool:
    """Convierte variable de entorno a booleano"""
    value = os.getenv(key, '').lower()
    return value in ['true', '1', 'yes', 'on', 'enabled']

def get_int_env(key: str, default: int) -> int:
    """Convierte variable de entorno a entero con valor por defecto"""
    try:
        return int(os.getenv(key, str(default)))
    except ValueError:
        return default

def get_float_env(key: str, default: float) -> float:
    """Convierte variable de entorno a float con valor por defecto"""
    try:
        return float(os.getenv(key, str(default)))
    except ValueError:
        return default

def setup_directories() -> None:
    """Crea los directorios necesarios del sistema"""
    directories = [
        os.getenv('INPUT_FOLDER', 'input'),
        os.getenv('OUTPUT_FOLDER', 'output'),
        os.getenv('TEMP_FOLDER', 'temp'),
        'logs'  # Directorio adicional para logs
    ]
    
    for directory in directories:
        try:
            Path(directory).mkdir(parents=True, exist_ok=True)
        except Exception as e:
            print(f"⚠️  No se pudo crear directorio {directory}: {e}")

def setup_logging() -> None:
    """Configura el sistema de logging"""
    log_level = os.getenv('LOG_LEVEL', 'INFO').upper()
    debug_mode = get_bool_env('DEBUG_MODE', False)
    
    # Ajustar nivel si está en modo debug
    if debug_mode:
        log_level = 'DEBUG'
    
    # Mapear string a nivel de logging
    level_map = {
        'DEBUG': logging.DEBUG,
        'INFO': logging.INFO,
        'WARNING': logging.WARNING,
        'ERROR': logging.ERROR,
        'CRITICAL': logging.CRITICAL
    }
    
    log_level_int = level_map.get(log_level, logging.INFO)
    
    # Crear directorio de logs
    Path('logs').mkdir(exist_ok=True)
    
    # Configurar formato de logging
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    date_format = '%Y-%m-%d %H:%M:%S'
    
    # Configurar handlers
    handlers = [
        logging.StreamHandler(),  # Consola
        logging.FileHandler(
            f'logs/sistema_{datetime.now().strftime("%Y%m%d")}.log',
            encoding='utf-8'
        )
    ]
    
    # Configurar logging básico
    logging.basicConfig(
        level=log_level_int,
        format=log_format,
        datefmt=date_format,
        handlers=handlers,
        force=True
    )
    
    # Log inicial
    logger = logging.getLogger(__name__)
    logger.info(f"Sistema de logging configurado - Nivel: {log_level}")
    if debug_mode:
        logger.debug("Modo DEBUG activado")

def load_configuration() -> ConfiguracionSistema:
    """Carga la configuración completa del sistema"""
    
    # Cargar variables de entorno
    load_env_file()
    
    # Configurar directorios
    setup_directories()
    
    # Configurar logging
    setup_logging()
    
    logger = logging.getLogger(__name__)
    logger.info("Inicializando configuración del sistema Gemini IA v8.0")
    
    # Cargar configuración principal
    try:
        config = ConfiguracionSistema(
            # APIs principales
            gemini_api_key=os.getenv('GEMINI_API_KEY', ''),
            telegram_bot_token=os.getenv('TELEGRAM_BOT_TOKEN', ''),
            
            # Directorios del sistema
            carpeta_input=os.getenv('INPUT_FOLDER', 'input'),
            carpeta_temp=os.getenv('TEMP_FOLDER', 'temp'),
            carpeta_output=os.getenv('OUTPUT_FOLDER', 'output'),
            
            # Límites de archivos
            max_file_size_mb=get_int_env('MAX_FILE_SIZE_MB', 50),
            max_files_per_context=get_int_env('MAX_FILES_PER_CONTEXT', 20),
            
            # Formatos soportados (actualizados para Gemini File API)
            formatos_soportados=[
                # Documentos principales
                '.pdf', '.docx', '.xlsx', '.pptx',
                # Texto plano
                '.txt', '.md', '.csv', '.tsv',
                # Imágenes
                '.jpg', '.jpeg', '.png', '.gif', '.webp',
                # Archivos comprimidos
                '.zip', '.rar', '.7z'
            ],
            
            # Configuración de IA
            temperatura_extraccion=get_float_env('EXTRACTION_TEMPERATURE', 0.2),
            temperatura_generacion=get_float_env('GENERATION_TEMPERATURE', 0.4),
            gemini_model_name=os.getenv('GEMINI_MODEL_NAME', 'gemini-2.5-pro'),
            max_tokens_generation=get_int_env('MAX_TOKENS_GENERATION', 100000),
            
            # Configuración de limpieza
            file_cleanup_hours=get_int_env('FILE_CLEANUP_HOURS', 24)
        )
        
        logger.info("✅ Configuración base cargada exitosamente")
        return config
        
    except Exception as e:
        logger.error(f"❌ Error al cargar configuración: {e}")
        raise

def get_advanced_config() -> Dict[str, Any]:
    """Retorna configuración avanzada desde variables de entorno"""
    return {
        # Configuración de IA y timeouts
        'ai_timeout': get_int_env('AI_TIMEOUT', 300),
        'max_retries': get_int_env('MAX_RETRIES', 3),
        'search_cache_ttl': get_int_env('SEARCH_CACHE_TTL', 3600),
        
        # Configuración de archivos
        'output_prefix': os.getenv('OUTPUT_PREFIX', 'Propuesta_Tecnica'),
        'date_format': os.getenv('DATE_FORMAT', '%Y%m%d_%H%M%S'),
        
        # Configuración regional
        'default_language': os.getenv('DEFAULT_LANGUAGE', 'es'),
        
        # Configuración de desarrollo
        'debug_mode': get_bool_env('DEBUG_MODE', False),
        'dev_port': get_int_env('DEV_PORT', 8000),
        'webhook_url': os.getenv('WEBHOOK_URL', ''),
        
        # Configuración de logging
        'log_level': os.getenv('LOG_LEVEL', 'INFO'),
    }

def validate_configuration(config: ConfiguracionSistema) -> tuple[bool, list[str]]:
    """Valida que la configuración sea correcta y completa"""
    errors = []
    warnings = []
    
    logger = logging.getLogger(__name__)
    logger.info("Validando configuración del sistema...")
    
    # Validar claves de API críticas
    if not config.gemini_api_key:
        errors.append("GEMINI_API_KEY no configurada")
    elif len(config.gemini_api_key) < 20:
        errors.append("GEMINI_API_KEY parece inválida (muy corta)")
    elif not config.gemini_api_key.startswith('AIzaSy'):
        warnings.append("GEMINI_API_KEY no tiene el formato esperado")
    
    if not config.telegram_bot_token:
        errors.append("TELEGRAM_BOT_TOKEN no configurado")
    elif len(config.telegram_bot_token) < 20:
        errors.append("TELEGRAM_BOT_TOKEN parece inválido (muy corto)")
    elif ':' not in config.telegram_bot_token:
        warnings.append("TELEGRAM_BOT_TOKEN no tiene el formato esperado")
    
    # Validar directorios
    for directory in [config.carpeta_input, config.carpeta_temp, config.carpeta_output]:
        dir_path = Path(directory)
        try:
            dir_path.mkdir(parents=True, exist_ok=True)
            if not dir_path.is_dir():
                errors.append(f"No se puede usar {directory} como directorio")
        except Exception as e:
            errors.append(f"Error con directorio {directory}: {e}")
    
    # Validar límites numéricos
    if config.max_file_size_mb < 1 or config.max_file_size_mb > 200:
        errors.append("max_file_size_mb debe estar entre 1 y 200")
    
    if hasattr(config, 'max_files_per_context'):
        if config.max_files_per_context < 1 or config.max_files_per_context > 50:
            errors.append("max_files_per_context debe estar entre 1 y 50")
    
    # Validar temperaturas de IA
    if not (0.0 <= config.temperatura_extraccion <= 1.0):
        errors.append("temperatura_extraccion debe estar entre 0.0 y 1.0")
    
    if not (0.0 <= config.temperatura_generacion <= 1.0):
        errors.append("temperatura_generacion debe estar entre 0.0 y 1.0")
    
    # Validar modelo de Gemini
    valid_models = ['gemini-2.5-pro', 'gemini-2.5-flash']
    if hasattr(config, 'gemini_model_name'):
        if config.gemini_model_name not in valid_models:
            warnings.append(f"Modelo {config.gemini_model_name} no reconocido. Modelos válidos: {valid_models}")
    
    # Log de resultados
    if errors:
        logger.error(f"❌ Errores de configuración encontrados: {len(errors)}")
        for error in errors:
            logger.error(f"   • {error}")
    
    if warnings:
        logger.warning(f"⚠️  Advertencias de configuración: {len(warnings)}")
        for warning in warnings:
            logger.warning(f"   • {warning}")
    
    if not errors and not warnings:
        logger.info("✅ Configuración validada exitosamente")
    
    return len(errors) == 0, errors + warnings

def print_configuration_summary(config: ConfiguracionSistema, advanced_config: Dict[str, Any]):
    """Imprime un resumen completo de la configuración"""
    print("\n" + "="*70)
    print("📋 CONFIGURACIÓN DEL SISTEMA GEMINI IA v8.0")
    print("="*70)
    
    print("🔑 **APIs y Autenticación:**")
    print(f"   • Gemini API: {'✅ Configurada' if config.gemini_api_key else '❌ No configurada'}")
    print(f"   • Telegram Bot: {'✅ Configurado' if config.telegram_bot_token else '❌ No configurado'}")
    if hasattr(config, 'gemini_model_name'):
        print(f"   • Modelo Gemini: {config.gemini_model_name}")
    
    print("\n📁 **Directorios del Sistema:**")
    print(f"   • Input: {config.carpeta_input}")
    print(f"   • Output: {config.carpeta_output}")
    print(f"   • Temp: {config.carpeta_temp}")
    print(f"   • Logs: logs/")
    
    print("\n📊 **Límites y Restricciones:**")
    print(f"   • Tamaño máximo archivo: {config.max_file_size_mb}MB")
    if hasattr(config, 'max_files_per_context'):
        print(f"   • Archivos por contexto: {config.max_files_per_context}")
    if hasattr(config, 'file_cleanup_hours'):
        print(f"   • Limpieza automática: {config.file_cleanup_hours} horas")
    
    print("\n🤖 **Configuración de IA:**")
    print(f"   • Temperatura extracción: {config.temperatura_extraccion}")
    print(f"   • Temperatura generación: {config.temperatura_generacion}")
    if hasattr(config, 'max_tokens_generation'):
        print(f"   • Tokens máximos: {config.max_tokens_generation:,}")
    
    print("\n⚙️ **Configuración Avanzada:**")
    print(f"   • Timeout IA: {advanced_config['ai_timeout']}s")
    print(f"   • Reintentos máximos: {advanced_config['max_retries']}")
    print(f"   • Cache búsquedas: {advanced_config['search_cache_ttl']}s")
    print(f"   • Idioma por defecto: {advanced_config['default_language']}")
    print(f"   • Modo debug: {'✅ Activo' if advanced_config['debug_mode'] else '❌ Inactivo'}")
    
    print("\n📄 **Formatos Soportados:**")
    print("   • Documentos: PDF, DOCX, XLSX, PPTX")
    print("   • Texto: TXT, MD, CSV, TSV")
    print("   • Imágenes: JPG, PNG, GIF, WEBP")
    print("   • Comprimidos: ZIP, RAR, 7Z")
    
    print("\n✨ **Características v8.0:**")
    print("   • ✅ Integración directa con Gemini File API")
    print("   • ✅ Identificación automática de documentos principales")
    print("   • ✅ Análisis contextual inteligente")
    print("   • ✅ Estadísticas detalladas de procesamiento")
    print("   • ✅ Limpieza automática de archivos temporales")
    print("   • ✅ Mantenimiento del foco del proyecto")
    
    print("="*70)

def get_database_config() -> Optional[Dict[str, str]]:
    """Configuración de base de datos (futuro uso)"""
    if os.getenv('DATABASE_URL'):
        return {
            'url': os.getenv('DATABASE_URL'),
            'type': os.getenv('DATABASE_TYPE', 'sqlite'),
            'name': os.getenv('DATABASE_NAME', 'propuestas.db')
        }
    return None

def get_webhook_config() -> Optional[Dict[str, str]]:
    """Configuración de webhook (futuro uso)"""
    webhook_url = os.getenv('WEBHOOK_URL')
    if webhook_url:
        return {
            'url': webhook_url,
            'port': get_int_env('DEV_PORT', 8000),
            'ssl_cert': os.getenv('SSL_CERT_PATH', ''),
            'ssl_key': os.getenv('SSL_KEY_PATH', '')
        }
    return None

def create_default_env_file():
    """Crea un archivo .env por defecto si no existe"""
    env_file = Path('.env')
    if env_file.exists():
        return False
    
    env_content = """# .env - Configuración del Sistema de Propuestas Técnicas Gemini IA v8.0
# ⚠️ IMPORTANTE: No compartir este archivo - contiene claves sensibles

# ================================
# CONFIGURACIÓN OBLIGATORIA
# ================================

# Google Gemini API Key (obtener en https://makersuite.google.com/app/apikey)
GEMINI_API_KEY=tu_clave_de_gemini_api_aqui

# Telegram Bot Token (obtener de @BotFather)
TELEGRAM_BOT_TOKEN=tu_token_de_telegram_bot_aqui

# ================================
# CONFIGURACIÓN DEL SISTEMA v8.0
# ================================

# Carpetas del sistema
INPUT_FOLDER=input
OUTPUT_FOLDER=output
TEMP_FOLDER=temp

# Límites de archivo para Gemini File API
MAX_FILE_SIZE_MB=50
MAX_FILES_PER_CONTEXT=20

# Configuración de IA v8.0
EXTRACTION_TEMPERATURE=0.1
GENERATION_TEMPERATURE=0.4
GEMINI_MODEL_NAME=gemini-1.5-pro
MAX_TOKENS_GENERATION=100000

# Configuración de limpieza automática
FILE_CLEANUP_HOURS=24

# ================================
# CONFIGURACIÓN DE LOGGING
# ================================

# Nivel de logging (DEBUG, INFO, WARNING, ERROR)
LOG_LEVEL=INFO

# ================================
# CONFIGURACIÓN AVANZADA
# ================================

# Timeout para operaciones de IA (segundos)
AI_TIMEOUT=300

# Máximo número de reintentos para APIs
MAX_RETRIES=3

# Tiempo de cache para búsquedas (segundos)
SEARCH_CACHE_TTL=3600

# ================================
# CONFIGURACIÓN OPCIONAL
# ================================

# Prefijo para archivos generados
OUTPUT_PREFIX=Propuesta_Tecnica

# Formato de fecha para archivos
DATE_FORMAT=%Y%m%d_%H%M%S

# Idioma por defecto (es, en)
DEFAULT_LANGUAGE=es

# ================================
# CONFIGURACIÓN DE DESARROLLO
# ================================

# Modo debug (true/false)
DEBUG_MODE=false

# Puerto para desarrollo web (futuro)
DEV_PORT=8000

# Base URL para webhooks (futuro)
WEBHOOK_URL=

# ================================
# INSTRUCCIONES DE CONFIGURACIÓN
# ================================

# 1. Obtener clave de Gemini:
#    - Ve a https://makersuite.google.com/app/apikey
#    - Crea una nueva clave de API
#    - Cópiala y reemplaza "tu_clave_de_gemini_api_aqui"

# 2. Obtener token de Telegram:
#    - Habla con @BotFather en Telegram
#    - Crea un nuevo bot con /newbot
#    - Copia el token y reemplaza "tu_token_de_telegram_bot_aqui"

# 3. Configuración opcional:
#    - Ajusta los límites según tus necesidades
#    - Modifica temperaturas para cambiar creatividad vs precisión
#    - Cambia directorios si necesitas otra estructura
"""
    
    try:
        with open(env_file, 'w', encoding='utf-8') as f:
            f.write(env_content)
        print("✅ Archivo .env por defecto creado")
        return True
    except Exception as e:
        print(f"❌ Error creando .env: {e}")
        return False

# Cargar configuración al importar el módulo
logger = logging.getLogger(__name__)

try:
    # Cargar configuración principal
    CONFIG = load_configuration()
    
    # Cargar configuración avanzada
    ADVANCED_CONFIG = get_advanced_config()
    
    # Validar configuración
    is_valid, issues = validate_configuration(CONFIG)
    
    if not is_valid:
        logger.error("❌ Configuración inválida encontrada")
        for issue in issues:
            logger.error(f"   • {issue}")
        print("\n❌ ERRORES DE CONFIGURACIÓN DETECTADOS")
        print("Revisa tu archivo .env y corrige los errores listados arriba")
    else:
        logger.info("✅ Sistema configurado correctamente para Gemini IA v8.0")
    
except Exception as e:
    logger.error(f"❌ Error crítico cargando configuración: {e}")
    print(f"\n❌ ERROR CRÍTICO: {e}")
    print("No se puede inicializar el sistema")

def main():
    """Función principal para testing y diagnóstico de configuración"""
    print_configuration_summary(CONFIG, ADVANCED_CONFIG)
    
    is_valid, issues = validate_configuration(CONFIG)
    
    print(f"\n{'='*70}")
    if is_valid:
        print("✅ CONFIGURACIÓN VÁLIDA - Sistema listo para Gemini IA v8.0")
    else:
        print("❌ CONFIGURACIÓN INVÁLIDA - Se requieren correcciones")
        print("\nProblemas encontrados:")
        for issue in issues:
            print(f"   • {issue}")
    
    print(f"{'='*70}")
    
    return is_valid

if __name__ == "__main__":
    main()