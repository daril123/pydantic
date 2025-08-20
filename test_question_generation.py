#!/usr/bin/env python3
"""
Script de prueba para verificar la generación de preguntas dinámicas
"""

import asyncio
import sys
import os
from pathlib import Path

# Agregar el directorio actual al path
sys.path.append(str(Path(__file__).parent))

from config import CONFIG
from agents import QuestionGenerationAgent, GeminiClient
from models import ProyectoData, TipoSolucion, EntornoDespliegue

async def test_question_generation():
    """Prueba la generación de preguntas dinámicas"""
    print("🧪 PRUEBA DE GENERACIÓN DE PREGUNTAS DINÁMICAS")
    print("=" * 60)
    
    try:
        # Inicializar cliente Gemini
        gemini_client = GeminiClient(CONFIG.gemini_api_key)
        
        # Inicializar agente de preguntas
        question_agent = QuestionGenerationAgent(gemini_client, CONFIG)
        
        # Crear datos de prueba
        proyecto_test = ProyectoData(
            nombre_cliente="Empresa Test S.A.",
            nombre_proyecto="Sistema de Detección de Fallas",
            tipo_solucion=[TipoSolucion.VISION_ARTIFICIAL, TipoSolucion.ANALITICA_AVANZADA],
            entorno_despliegue=EntornoDespliegue.HIBRIDO,
            problematica_cliente="Necesitamos detectar fallas en la línea de producción automáticamente",
            solucion_general_propuesta="Implementar sistema de visión artificial para detección de defectos",
            objetivos_especificos=["Reducir tiempo de detección", "Aumentar precisión"],
            beneficios_clave=["Ahorro de costos", "Mejora de calidad"],
            entregables_clave=["Modelo de IA entrenado", "Dashboard de monitoreo"],
            plazo_ejecucion="12 semanas",
            numero_sprints=6
        )
        
        print(f"📋 Proyecto de prueba creado:")
        print(f"   • Cliente: {proyecto_test.nombre_cliente}")
        print(f"   • Proyecto: {proyecto_test.nombre_proyecto}")
        print(f"   • Tipo: {[t.value for t in proyecto_test.tipo_solucion]}")
        print(f"   • Entorno: {proyecto_test.entorno_despliegue.value}")
        print(f"   • Completitud: {proyecto_test.get_porcentaje_completitud():.1f}%")
        print()
        
        # Probar generación de preguntas
        print("🔄 Probando generación de preguntas dinámicas...")
        success, message, preguntas = await question_agent.test_question_generation(proyecto_test)
        
        if success and preguntas:
            print(f"✅ PRUEBA EXITOSA: {len(preguntas)} preguntas generadas")
            print()
            
            # Mostrar estadísticas
            categorias = {}
            prioridades = {1: 0, 2: 0, 3: 0}
            
            for pregunta in preguntas:
                cat = pregunta.categoria
                if cat not in categorias:
                    categorias[cat] = 0
                categorias[cat] += 1
                
                if pregunta.prioridad in prioridades:
                    prioridades[pregunta.prioridad] += 1
            
            print("📊 ESTADÍSTICAS:")
            print(f"   • Total preguntas: {len(preguntas)}")
            print(f"   • Categorías: {', '.join([f'{k}: {v}' for k, v in categorias.items()])}")
            print(f"   • Prioridades: 🔴{prioridades[1]} 🟡{prioridades[2]} 🟢{prioridades[3]}")
            print()
            
            # Mostrar ejemplos
            print("📝 EJEMPLOS DE PREGUNTAS GENERADAS:")
            for i, pregunta in enumerate(preguntas[:5], 1):
                prioridad_emoji = "🔴" if pregunta.prioridad == 1 else "🟡" if pregunta.prioridad == 2 else "🟢"
                print(f"   {i}. {prioridad_emoji} [{pregunta.categoria}] {pregunta.pregunta}")
                print(f"      Campo relacionado: {pregunta.campo_relacionado}")
                print()
            
            print("🎉 ¡PRUEBA COMPLETADA EXITOSAMENTE!")
            return True
            
        else:
            print(f"❌ PRUEBA FALLIDA: {message}")
            return False
            
    except Exception as e:
        print(f"❌ ERROR EN PRUEBA: {e}")
        return False

async def test_fallback_generation():
    """Prueba la generación de preguntas de fallback"""
    print("\n🔄 PRUEBA DE GENERACIÓN DE FALLBACK")
    print("=" * 60)
    
    try:
        # Inicializar cliente Gemini
        gemini_client = GeminiClient(CONFIG.gemini_api_key)
        
        # Inicializar agente de preguntas
        question_agent = QuestionGenerationAgent(gemini_client, CONFIG)
        
        # Crear proyecto con información mínima
        proyecto_minimo = ProyectoData(
            nombre_cliente="Cliente Test",
            nombre_proyecto="Proyecto Test",
            tipo_solucion=[TipoSolucion.DESARROLLO_SOFTWARE],
            entorno_despliegue=EntornoDespliegue.NUBE
        )
        
        print(f"📋 Proyecto mínimo creado:")
        print(f"   • Cliente: {proyecto_minimo.nombre_cliente}")
        print(f"   • Proyecto: {proyecto_minimo.nombre_proyecto}")
        print(f"   • Completitud: {proyecto_minimo.get_porcentaje_completitud():.1f}%")
        print()
        
        # Probar generación de fallback
        preguntas_fallback = question_agent._generate_fallback_questions_data(proyecto_minimo)
        
        if preguntas_fallback:
            print(f"✅ FALLBACK EXITOSO: {len(preguntas_fallback)} preguntas generadas")
            print()
            
            print("📝 PREGUNTAS DE FALLBACK:")
            for i, pregunta_data in enumerate(preguntas_fallback[:3], 1):
                print(f"   {i}. [{pregunta_data['categoria']}] {pregunta_data['pregunta']}")
                print(f"      Campo: {pregunta_data['campo_relacionado']}, Prioridad: {pregunta_data['prioridad']}")
                print()
            
            print("🎉 ¡FALLBACK FUNCIONANDO CORRECTAMENTE!")
            return True
            
        else:
            print("❌ FALLBACK FALLIDO: No se generaron preguntas")
            return False
            
    except Exception as e:
        print(f"❌ ERROR EN FALLBACK: {e}")
        return False

async def main():
    """Función principal de pruebas"""
    print("🚀 INICIANDO PRUEBAS DE GENERACIÓN DE PREGUNTAS")
    print("=" * 60)
    
    # Verificar configuración
    if not CONFIG.gemini_api_key:
        print("❌ ERROR: GEMINI_API_KEY no configurada")
        print("   Configura la variable de entorno GEMINI_API_KEY")
        return False
    
    print(f"✅ Configuración verificada: Gemini API configurada")
    print()
    
    # Ejecutar pruebas
    test1_success = await test_question_generation()
    test2_success = await test_fallback_generation()
    
    print("\n" + "=" * 60)
    print("📊 RESUMEN DE PRUEBAS:")
    print(f"   • Generación dinámica: {'✅ EXITOSA' if test1_success else '❌ FALLIDA'}")
    print(f"   • Generación fallback: {'✅ EXITOSA' if test2_success else '❌ FALLIDA'}")
    
    if test1_success and test2_success:
        print("\n🎉 ¡TODAS LAS PRUEBAS EXITOSAS!")
        print("   El sistema de generación de preguntas está funcionando correctamente.")
        return True
    else:
        print("\n⚠️ ALGUNAS PRUEBAS FALLARON")
        print("   Revisa la configuración y conectividad.")
        return False

if __name__ == "__main__":
    try:
        result = asyncio.run(main())
        sys.exit(0 if result else 1)
    except KeyboardInterrupt:
        print("\n\n🛑 Pruebas interrumpidas por el usuario")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error crítico: {e}")
        sys.exit(1)
