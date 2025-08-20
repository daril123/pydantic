# setup.py - Script de Instalación Completo del Sistema de Propuestas Técnicas
import os
import sys
import subprocess
import platform
import shutil
from pathlib import Path
import json

def print_banner():
    """Imprime el banner del sistema"""
    banner = """
    ╔═══════════════════════════════════════════════════════════════╗
    ║                                                               ║
    ║       🚀 Sistema de Generación de Propuestas Técnicas        ║
    ║                            v7.0                              ║
    ║                        con Pydantic                          ║
    ║                                                               ║
    ║              Script de Instalación Automática                ║
    ║                                                               ║
    ╚═══════════════════════════════════════════════════════════════╝
    """
    print(banner)

def print_step(step_number, title, description=""):
    """Imprime un paso de instalación"""
    print(f"\n{'='*60}")
    print(f"📋 PASO {step_number}: {title}")
    if description:
        print(f"   {description}")
    print('='*60)

def check_system_requirements():
    """Verifica los requerimientos del sistema"""
    print_step(1, "VERIFICACIÓN DEL SISTEMA")
    
    # Verificar Python
    print("🐍 Verificando versión de Python...")
    python_version = sys.version_info
    if python_version < (3, 8):
        print(f"❌ Error: Se requiere Python 3.8 o superior")
        print(f"   Versión actual: {sys.version}")
        return False
    print(f"✅ Python {python_version.major}.{python_version.minor}.{python_version.micro} - Compatible")
    
    # Verificar sistema operativo
    system = platform.system()
    print(f"💻 Sistema operativo: {system} {platform.release()}")
    
    # Verificar pip
    try:
        import pip
        print(f"📦 pip versión: {pip.__version__}")
    except ImportError:
        print("❌ Error: pip no está instalado")
        return False
    
    # Verificar git (opcional)
    try:
        result = subprocess.run(['git', '--version'], 
                              capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            print(f"🔧 Git disponible: {result.stdout.strip()}")
        else:
            print("⚠️  Git no disponible (opcional)")
    except:
        print("⚠️  Git no disponible (opcional)")
    
    return True

def check_and_install_system_dependencies():
    """Verifica e instala dependencias del sistema"""
    print_step(2, "DEPENDENCIAS DEL SISTEMA")
    
    system = platform.system().lower()
    
    if system == "linux":
        print("🐧 Sistema Linux detectado")
        # Verificar unrar para archivos RAR
        if not shutil.which('unrar'):
            print("⚠️  'unrar' no encontrado. Algunos archivos RAR podrían no procesarse.")
            print("   Para instalar en Ubuntu/Debian: sudo apt-get install unrar")
        else:
            print("✅ unrar disponible")
    
    elif system == "darwin":  # macOS
        print("🍎 Sistema macOS detectado")
        if not shutil.which('unrar'):
            print("⚠️  'unrar' no encontrado. Algunos archivos RAR podrían no procesarse.")
            print("   Para instalar con Homebrew: brew install unrar")
        else:
            print("✅ unrar disponible")
    
    elif system == "windows":
        print("🪟 Sistema Windows detectado")
        print("ℹ️  En Windows, rarfile usará la librería interna")
    
    return True

def create_project_structure():
    """Crea la estructura de directorios del proyecto"""
    print_step(3, "ESTRUCTURA DEL PROYECTO")
    
    directories = {
        'input': 'Documentos de entrada (RFPs, especificaciones)',
        'output': 'Propuestas generadas (documentos Word)',
        'temp': 'Archivos temporales del sistema',
        'logs': 'Archivos de log del sistema'
    }
    
    created_dirs = []
    existing_dirs = []
    
    for directory, description in directories.items():
        path = Path(directory)
        if not path.exists():
            path.mkdir(exist_ok=True)
            created_dirs.append(f"{directory}/ - {description}")
        else:
            files_count = len(list(path.glob('*.*')))
            existing_dirs.append(f"{directory}/ - {files_count} archivos")
    
    if created_dirs:
        print("📁 Directorios creados:")
        for dir_info in created_dirs:
            print(f"   ✅ {dir_info}")
    
    if existing_dirs:
        print("📁 Directorios existentes:")
        for dir_info in existing_dirs:
            print(f"   ℹ️  {dir_info}")
    
    return True

def install_python_dependencies():
    """Instala las dependencias de Python"""
    print_step(4, "DEPENDENCIAS DE PYTHON")
    
    if not Path('requirements.txt').exists():
        print("❌ Error: No se encontró requirements.txt")
        print("   Asegúrate de estar en el directorio correcto del proyecto")
        return False
    
    print("📦 Instalando dependencias desde requirements.txt...")
    print("   Esto puede tardar unos minutos...")
    
    try:
        # Actualizar pip primero
        print("🔄 Actualizando pip...")
        subprocess.check_call([
            sys.executable, '-m', 'pip', 'install', '--upgrade', 'pip'
        ], stdout=subprocess.DEVNULL)
        
        # Instalar dependencias
        print("📥 Instalando paquetes...")
        result = subprocess.run([
            sys.executable, '-m', 'pip', 'install', '-r', 'requirements.txt'
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            print("✅ Dependencias instaladas exitosamente")
            return True
        else:
            print("❌ Error al instalar dependencias:")
            print(result.stderr)
            return False
            
    except subprocess.CalledProcessError as e:
        print(f"❌ Error durante la instalación: {e}")
        return False

def setup_configuration():
    """Configura los archivos de configuración"""
    print_step(5, "CONFIGURACIÓN DEL SISTEMA")
    
    # Configurar archivo .env
    env_configured = False
    if Path('.env').exists():
        print("ℹ️  El archivo .env ya existe")
        response = input("¿Quieres reconfigurarlo? (s/N): ").lower().strip()
        if response in ['s', 'sí', 'si', 'y', 'yes']:
            env_configured = True
    else:
        env_configured = True
    
    if env_configured:
        if Path('.env.example').exists():
            # Copiar .env.example a .env
            with open('.env.example', 'r', encoding='utf-8') as source:
                content = source.read()
            
            with open('.env', 'w', encoding='utf-8') as target:
                target.write(content)
            print("✅ Archivo .env creado desde .env.example")
        else:
            # Crear .env básico
            env_content = """# Configuración del Sistema de Propuestas Técnicas

# OBLIGATORIO: Configura estas claves de API
GEMINI_API_KEY=tu_clave_de_gemini_api_aqui
TELEGRAM_BOT_TOKEN=tu_token_de_telegram_bot_aqui

# Configuración del sistema
INPUT_FOLDER=input
OUTPUT_FOLDER=output
TEMP_FOLDER=temp
MAX_FILE_SIZE_MB=50
EXTRACTION_TEMPERATURE=0.2
GENERATION_TEMPERATURE=0.4
LOG_LEVEL=INFO
"""
            with open('.env', 'w', encoding='utf-8') as f:
                f.write(env_content)
            print("✅ Archivo .env básico creado")
        
        print("⚠️  IMPORTANTE: Debes configurar las claves de API en .env")
    
    # Verificar prompt_maestro.md
    if not Path('prompt_maestro.md').exists():
        print("⚠️  prompt_maestro.md no encontrado")
        print("   El sistema usará un prompt por defecto")
    else:
        print("✅ prompt_maestro.md encontrado")
    
    return True

def verify_installation():
    """Verifica que la instalación sea correcta"""
    print_step(6, "VERIFICACIÓN DE LA INSTALACIÓN")
    
    # Verificar archivos principales
    required_files = [
        ('main.py', 'Archivo principal del sistema'),
        ('models.py', 'Modelos Pydantic'),
        ('agents.py', 'Agentes de procesamiento'),
        ('telegram_bot.py', 'Bot de Telegram'),
        ('config.py', 'Configuración del sistema'),
        ('requirements.txt', 'Dependencias del proyecto')
    ]
    
    missing_files = []
    for file, description in required_files:
        if not Path(file).exists():
            missing_files.append(f"{file} - {description}")
        else:
            print(f"   ✅ {file}")
    
    if missing_files:
        print("❌ Archivos faltantes:")
        for file_info in missing_files:
            print(f"   ❌ {file_info}")
        return False
    
    # Verificar importaciones básicas
    print("\n🔍 Verificando dependencias...")
    critical_imports = [
        ('pydantic', 'Validación de datos'),
        ('google.generativeai', 'API de Gemini'),
        ('telegram', 'Bot de Telegram'),
        ('pypdf', 'Lectura de PDFs'),
        ('docx', 'Generación de Word')
    ]
    
    failed_imports = []
    for module, description in critical_imports:
        try:
            __import__(module)
            print(f"   ✅ {module} - {description}")
        except ImportError:
            failed_imports.append(f"{module} - {description}")
    
    if failed_imports:
        print("❌ Dependencias faltantes:")
        for import_info in failed_imports:
            print(f"   ❌ {import_info}")
        return False
    
    # Verificar configuración
    print("\n🔧 Verificando configuración...")
    try:
        from config import CONFIG
        print("   ✅ Configuración cargada correctamente")
        
        # Verificar claves de API (sin mostrar valores)
        if CONFIG.gemini_api_key and len(CONFIG.gemini_api_key) > 10:
            print("   ✅ GEMINI_API_KEY configurada")
        else:
            print("   ⚠️  GEMINI_API_KEY no configurada o inválida")
        
        if CONFIG.telegram_bot_token and len(CONFIG.telegram_bot_token) > 10:
            print("   ✅ TELEGRAM_BOT_TOKEN configurado")
        else:
            print("   ⚠️  TELEGRAM_BOT_TOKEN no configurado o inválido")
            
    except Exception as e:
        print(f"   ❌ Error en configuración: {e}")
        return False
    
    return True

def run_system_test():
    """Ejecuta una prueba básica del sistema"""
    print_step(7, "PRUEBA DEL SISTEMA", "Prueba básica de funcionamiento")
    
    try:
        print("🧪 Ejecutando prueba básica...")
        
        # Importar componentes principales
        from models import ProyectoData, TipoSolucion, EntornoDespliegue
        from config import CONFIG
        
        # Crear modelo de prueba
        test_data = ProyectoData(
            nombre_cliente="Cliente de Prueba",
            nombre_proyecto="Proyecto de Prueba",
            tipo_solucion=TipoSolucion.DESARROLLO_SOFTWARE,
            entorno_despliegue=EntornoDespliegue.NUBE
        )
        
        print("   ✅ Modelos Pydantic funcionando")
        print("   ✅ Configuración accesible")
        print("   ✅ Validación de datos operativa")
        
        completitud = test_data.get_porcentaje_completitud()
        print(f"   ✅ Cálculo de completitud: {completitud:.1f}%")
        
        return True
        
    except Exception as e:
        print(f"   ❌ Error en prueba del sistema: {e}")
        return False

def create_desktop_shortcuts():
    """Crea accesos directos en el escritorio (opcional)"""
    system = platform.system().lower()
    
    if system == "windows":
        print("\n🔗 ¿Crear accesos directos en el escritorio?")
        response = input("   (s/N): ").lower().strip()
        
        if response in ['s', 'sí', 'si', 'y', 'yes']:
            try:
                import winshell
                from win32com.client import Dispatch
                
                desktop = winshell.desktop()
                path = os.path.join(desktop, "Propuestas Técnicas Bot.lnk")
                target = sys.executable
                wdir = os.getcwd()
                arguments = f'"{os.path.join(wdir, "main.py")}" bot'
                
                shell = Dispatch('WScript.Shell')
                shortcut = shell.CreateShortCut(path)
                shortcut.Targetpath = target
                shortcut.Arguments = arguments
                shortcut.WorkingDirectory = wdir
                shortcut.save()
                
                print("   ✅ Acceso directo creado en el escritorio")
                
            except ImportError:
                print("   ⚠️  No se pudo crear acceso directo (winshell no disponible)")
            except Exception as e:
                print(f"   ⚠️  Error al crear acceso directo: {e}")

def show_final_summary():
    """Muestra el resumen final y próximos pasos"""
    print("\n" + "="*60)
    print("🎉 ¡INSTALACIÓN COMPLETADA EXITOSAMENTE!")
    print("="*60)
    
    print("\n📊 RESUMEN DE LA INSTALACIÓN:")
    print("   ✅ Sistema operativo compatible")
    print("   ✅ Dependencias de Python instaladas")
    print("   ✅ Estructura de directorios creada")
    print("   ✅ Archivos de configuración preparados")
    print("   ✅ Verificación del sistema completada")
    
    print("\n🔑 CONFIGURACIÓN REQUERIDA:")
    print("   1. Edita el archivo .env:")
    print("      • GEMINI_API_KEY=tu_clave_de_gemini")
    print("      • TELEGRAM_BOT_TOKEN=tu_token_de_telegram")
    
    print("\n🚀 FORMAS DE EJECUTAR EL SISTEMA:")
    print("   1. Bot de Telegram (Recomendado):")
    print("      python main.py bot")
    print()
    print("   2. Modo interactivo:")
    print("      python main.py")
    print()
    print("   3. Procesamiento por directorio:")
    print("      python main.py process")
    
    print("\n📱 USO DEL BOT DE TELEGRAM:")
    print("   1. Inicia el bot: python main.py bot")
    print("   2. En Telegram, envía /start a tu bot")
    print("   3. Usa /nueva_propuesta para comenzar")
    print("   4. Sube archivos comprimidos (ZIP, RAR, 7Z)")
    print("   5. Usa /generar para crear la propuesta")
    print("   6. Usa /exportar para descargar el documento")
    
    print("\n📚 DOCUMENTACIÓN:")
    print("   • README.md - Guía completa del sistema")
    print("   • prompt_maestro.md - Personalizar generación")
    print("   • .env - Configuración del sistema")
    
    print("\n🆘 OBTENER AYUDA:")
    print("   • python main.py help - Ayuda del sistema")
    print("   • python main.py interactive - Menú interactivo")
    
    print("\n" + "="*60)
    print("💡 ¡Listo para generar propuestas técnicas profesionales!")
    print("="*60)

def main():
    """Función principal del script de instalación"""
    try:
        print_banner()
        
        # Paso 1: Verificar requerimientos del sistema
        if not check_system_requirements():
            print("\n❌ Los requerimientos del sistema no se cumplen")
            return False
        
        # Paso 2: Verificar dependencias del sistema
        if not check_and_install_system_dependencies():
            print("\n❌ Error con dependencias del sistema")
            return False
        
        # Paso 3: Crear estructura del proyecto
        if not create_project_structure():
            print("\n❌ Error al crear estructura del proyecto")
            return False
        
        # Paso 4: Instalar dependencias de Python
        if not install_python_dependencies():
            print("\n❌ Error al instalar dependencias de Python")
            return False
        
        # Paso 5: Configurar el sistema
        if not setup_configuration():
            print("\n❌ Error en configuración del sistema")
            return False
        
        # Paso 6: Verificar instalación
        if not verify_installation():
            print("\n❌ La verificación de la instalación falló")
            return False
        
        # Paso 7: Prueba básica del sistema
        if not run_system_test():
            print("\n⚠️  Advertencia: La prueba del sistema falló")
            print("   El sistema podría funcionar, pero revisa la configuración")
        
        # Crear accesos directos (opcional)
        create_desktop_shortcuts()
        
        # Mostrar resumen final
        show_final_summary()
        
        return True
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Instalación cancelada por el usuario")
        return False
    except Exception as e:
        print(f"\n❌ Error inesperado durante la instalación: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)