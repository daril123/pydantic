# agents.py - Versión Actualizada con Gemini File API
from __future__ import annotations  # ← ESTA LÍNEA DEBE IR PRIMERO

import os
import re
import json
import time
import asyncio
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime
import google.generativeai as genai

# Importaciones para archivos comprimidos
import zipfile
import rarfile
import py7zr

# Importaciones para documentos Word
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from models import (
    ProyectoData, TipoSolucion, EntornoDespliegue, BusquedaContext,
    PropuestaState, DocumentoSubido, ConfiguracionSistema, ErrorProcesamiento,
    EstadoProceso, PreguntaValidacion, ValidacionConversacional
)


# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
class QuestionGenerationAgent:
    """Agente especializado en generar preguntas dinámicas específicas por proyecto"""
    
    def __init__(self, gemini_client: GeminiClient, config: ConfiguracionSistema):
        self.gemini = gemini_client
        self.config = config
    
    async def generate_dynamic_questions_for_project(self, proyecto_data: ProyectoData) -> List[PreguntaValidacion]:
        """Genera preguntas dinámicas específicas para el proyecto actual"""
        try:
            logger.info("🎯 Generando preguntas dinámicas específicas para el proyecto...")
            
            # Analizar el proyecto actual
            project_analysis = await self._analyze_project_context(proyecto_data)
            
            # Generar preguntas específicas usando IA
            questions = await self._generate_contextual_questions(proyecto_data, project_analysis)
            
            # Validar y filtrar preguntas
            validated_questions = self._validate_and_prioritize_questions(questions, proyecto_data)
            
            logger.info(f"✅ Generadas {len(validated_questions)} preguntas dinámicas para el proyecto")
            return validated_questions
            
        except Exception as e:
            logger.error(f"Error generando preguntas dinámicas: {e}")
            return []
    
    async def _analyze_project_context(self, proyecto_data: ProyectoData) -> Dict[str, Any]:
        """Analiza el contexto del proyecto para generar preguntas inteligentes"""
        try:
            # Prompt para análisis contextual del proyecto
            analysis_prompt = f"""
            Analiza este proyecto técnico y proporciona un análisis contextual para generar preguntas específicas.

            INFORMACIÓN DEL PROYECTO:
            - Cliente: {proyecto_data.nombre_cliente or 'No definido'}
            - Proyecto: {proyecto_data.nombre_proyecto or 'No definido'}
            - Tipo de solución: {[t.value for t in proyecto_data.tipo_solucion] if proyecto_data.tipo_solucion else 'No definido'}
            - Entorno: {proyecto_data.entorno_despliegue.value if proyecto_data.entorno_despliegue else 'No definido'}
            - Problemática: {proyecto_data.problematica_cliente or 'No definida'}
            - Solución propuesta: {proyecto_data.solucion_general_propuesta or 'No definida'}
            - Completitud actual: {proyecto_data.get_porcentaje_completitud():.1f}%

            INFORMACIÓN EXISTENTE:
            - Objetivos: {len(proyecto_data.objetivos_especificos)} definidos
            - Beneficios: {len(proyecto_data.beneficios_clave)} definidos  
            - Entregables: {len(proyecto_data.entregables_clave)} definidos
            - Detalles técnicos: {len(proyecto_data.detalle_tecnico_ejecucion)} definidos
            - Requerimientos: {len(proyecto_data.requerimientos_cliente)} definidos
            - Arquitectura: {'Definida' if proyecto_data.arquitectura_solucion else 'No definida'}
            - Plazo: {'Definido' if proyecto_data.plazo_ejecucion else 'No definido'}

            Analiza y responde en JSON:
            {{
                "industria_detectada": "industria_o_sector_del_cliente",
                "complejidad_tecnica": "baja|media|alta",
                "areas_criticas_faltantes": ["area1", "area2"],
                "tecnologias_probables": ["tech1", "tech2"],
                "stakeholders_involucrados": ["rol1", "rol2"],
                "riesgos_potenciales": ["riesgo1", "riesgo2"],
                "integraciones_necesarias": ["sistema1", "sistema2"],
                "metricas_relevantes": ["metrica1", "metrica2"],
                "preguntas_criticas_sugeridas": [
                    "pregunta_especifica_1",
                    "pregunta_especifica_2"
                ]
            }}
            """
            
            response = await self.gemini.generate_content(analysis_prompt, temperature=0.3)
            
            # Parsear respuesta
            json_response = re.sub(r'^```json\s*', '', response.strip())
            json_response = re.sub(r'```\s*$', '', json_response.strip())
            
            analysis = json.loads(json_response)
            logger.info(f"✅ Análisis contextual completado - Industria: {analysis.get('industria_detectada', 'No detectada')}")
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error en análisis contextual: {e}")
            return {"complejidad_tecnica": "media", "areas_criticas_faltantes": ["detalles_tecnicos"]}
    
    async def _generate_contextual_questions(self, proyecto_data: ProyectoData, analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Genera preguntas específicas y detalladas basadas en el análisis contextual"""
        try:
            # Determinar nivel de detalle según completitud
            completitud = proyecto_data.get_porcentaje_completitud()
            
            if completitud < 50:
                depth_level = "exhaustiva"
            elif completitud < 80:
                depth_level = "detallada"
            else:
                depth_level = "específica"
            
            # ✅ MEJORADO: Prompt mucho más detallado y específico
            questions_prompt = f"""
            ERES UN EXPERTO EN ANÁLISIS DE PROPUESTAS TÉCNICAS CON 15+ AÑOS DE EXPERIENCIA.
            
            TAREA: Genera preguntas {depth_level}s, específicas y detalladas para completar la información de este proyecto técnico.
            
            CONTEXTO DEL PROYECTO:
            - Cliente: {proyecto_data.nombre_cliente}
            - Proyecto: {proyecto_data.nombre_proyecto}
            - Tipo solución: {proyecto_data.tipo_solucion}
            - Industria detectada: {analysis.get('industria_detectada', 'General')}
            - Complejidad técnica: {analysis.get('complejidad_tecnica', 'Media')}
            - Completitud actual: {completitud:.1f}%
            
            ANÁLISIS CONTEXTUAL:
            - Áreas críticas faltantes: {analysis.get('areas_criticas_faltantes', [])}
            - Tecnologías probables: {analysis.get('tecnologias_probables', [])}
            - Integraciones necesarias: {analysis.get('integraciones_necesarias', [])}
            - Riesgos potenciales: {analysis.get('riesgos_potenciales', [])}
            - Entorno de despliegue: {proyecto_data.entorno_despliegue.value if proyecto_data.entorno_despliegue else 'No definido'}

            INFORMACIÓN YA DISPONIBLE:
            - Problemática: {'Definida' if proyecto_data.problematica_cliente else 'Faltante'}
            - Solución: {'Definida' if proyecto_data.solucion_general_propuesta else 'Faltante'}
            - Arquitectura: {'Definida' if proyecto_data.arquitectura_solucion else 'Faltante'}
            - Objetivos: {len(proyecto_data.objetivos_especificos)} definidos
            - Beneficios: {len(proyecto_data.beneficios_clave)} definidos
            - Entregables: {len(proyecto_data.entregables_clave)} definidos
            - Detalles técnicos: {len(proyecto_data.detalle_tecnico_ejecucion)} definidos

            INSTRUCCIONES CRÍTICAS PARA GENERAR PREGUNTAS DETALLADAS:
            
            1. **ARQUITECTURA Y TECNOLOGÍAS** (Prioridad Máxima):
               - Pregunta por tecnologías específicas, versiones, frameworks
               - Solicita detalles de arquitectura: microservicios, monolito, híbrido
               - Pregunta por integraciones con sistemas existentes
               - Solicita información sobre escalabilidad y rendimiento
               - Pregunta por patrones de diseño y mejores prácticas
            
            2. **REQUERIMIENTOS TÉCNICOS DETALLADOS**:
               - Especificaciones de hardware y software
               - Requerimientos de seguridad y compliance
               - Necesidades de integración con APIs externas
               - Requerimientos de backup y disaster recovery
               - Especificaciones de monitoreo y logging
            
            3. **ASPECTOS DE NEGOCIO Y ROI**:
               - Métricas de éxito específicas y medibles
               - KPIs de rendimiento y negocio
               - Análisis de costos detallado
               - Beneficios cuantificables
               - Impacto en procesos de negocio
            
            4. **CRONOGRAMA Y RECURSOS**:
               - Fases específicas del proyecto
               - Recursos humanos necesarios (roles, experiencia)
               - Dependencias críticas del proyecto
               - Riesgos y mitigaciones
               - Criterios de aceptación por fase
            
            5. **CALIDAD Y TESTING**:
               - Estrategias de testing (unit, integration, e2e)
               - Criterios de calidad y performance
               - Proceso de deployment y CI/CD
               - Estrategia de rollback
               - Monitoreo post-producción
            
            6. **MANTENIMIENTO Y SOPORTE**:
               - SLA específicos de soporte
               - Estrategia de mantenimiento
               - Plan de capacitación de usuarios
               - Documentación requerida
               - Proceso de actualizaciones

            REGLAS ESPECÍFICAS DE GENERACIÓN:
            
            - **EVITA preguntas genéricas**: No hagas preguntas como "¿Cuál es el objetivo?" sino "¿Cuáles son los 3-5 KPIs específicos que medirán el éxito de este proyecto de {proyecto_data.tipo_solucion}?"
            
            - **SÉ ESPECÍFICO**: En lugar de "¿Qué tecnologías usarás?" pregunta "¿Qué versión específica de la tecnología relevante planeas usar y por qué?"
            
            - **PREGUNTA POR DETALLES CUANTITATIVOS**: "¿Cuántos usuarios concurrentes debe soportar el sistema?" en lugar de "¿Cuántos usuarios tendrás?"
            
            - **INCLUYE CONTEXTO TÉCNICO**: "Considerando que es un proyecto de {proyecto_data.tipo_solucion}, ¿qué estrategia de caching implementarás para optimizar el rendimiento?"
            
            - **PREGUNTA POR RESTRICCIONES ESPECÍFICAS**: "¿Hay restricciones de compliance específicas (GDPR, HIPAA, SOX) que debamos considerar?"
            
            - **SOLICITA MÉTRICAS CONCRETAS**: "¿Qué tiempo de respuesta máximo aceptable tiene definido para las operaciones críticas?"

            FORMATO DE RESPUESTA - SOLO JSON:
            {{
                "preguntas": [
                    {{
                        "pregunta": "Pregunta específica y detallada con contexto técnico",
                        "categoria": "arquitectura|tecnologias|negocio|restricciones|metricas|recursos|calidad|mantenimiento",
                        "campo_relacionado": "nombre_campo_especifico",
                        "prioridad": 1|2|3,
                        "tipo_audiencia": "cliente|equipo_tecnico|stakeholders|arquitecto",
                        "justificacion": "Por qué es crítica esta pregunta para el proyecto",
                        "contexto_tecnico": "Contexto técnico específico relacionado"
                    }}
                ]
            }}

            CATEGORÍAS DETALLADAS:
            - "arquitectura": Preguntas sobre diseño de sistema, patrones, escalabilidad
            - "tecnologias": Preguntas sobre stack tecnológico, versiones, frameworks
            - "negocio": Preguntas sobre ROI, KPIs, objetivos de negocio, métricas
            - "restricciones": Preguntas sobre presupuesto, plazos, normativas, limitaciones
            - "metricas": Preguntas sobre medición de éxito, indicadores, monitoreo
            - "recursos": Preguntas sobre equipo, roles, experiencia, dependencias
            - "calidad": Preguntas sobre testing, performance, CI/CD, deployment
            - "mantenimiento": Preguntas sobre soporte, SLA, actualizaciones, documentación

            CAMPOS RELACIONADOS ESPECÍFICOS:
            - "problematica_cliente": Para profundizar en el problema y su impacto
            - "objetivos_especificos": Para clarificar objetivos medibles
            - "arquitectura_solucion": Para detalles técnicos de diseño
            - "plazo_ejecucion": Para cronograma detallado por fases
            - "requerimientos_cliente": Para necesidades técnicas específicas
            - "beneficios_clave": Para valor de negocio cuantificable
            - "detalle_tecnico_ejecucion": Para implementación específica
            - "entregables_clave": Para entregables detallados por fase

            PRIORIDADES DETALLADAS:
            - 1: Crítica (imprescindible para la propuesta técnica)
            - 2: Importante (necesaria para completitud y calidad)
            - 3: Complementaria (mejora la robustez de la propuesta)

            TIPOS DE AUDIENCIA:
            - "cliente": Preguntas para stakeholders de negocio
            - "equipo_tecnico": Preguntas para desarrolladores, DevOps
            - "stakeholders": Preguntas para gerentes, usuarios finales
            - "arquitecto": Preguntas para arquitectos de solución

            GENERA Las Preguntas necesarios PREGUNTAS ESPECÍFICAS, DETALLADAS Y TÉCNICAS EN FORMATO JSON:
            """
            
            response = await self.gemini.generate_content(questions_prompt, temperature=0.4)
            
            # Parsear respuesta JSON
            json_response = re.sub(r'^```json\s*', '', response.strip())
            json_response = re.sub(r'```\s*$', '', json_response.strip())
            
            try:
                questions_data = json.loads(json_response)
                questions = questions_data.get('preguntas', [])
                
                logger.info(f"✅ Generadas {len(questions)} preguntas contextuales por IA")
                return questions
                
            except json.JSONDecodeError as e:
                logger.error(f"Error parseando JSON de preguntas: {e}")
                logger.error(f"Respuesta recibida: {response[:500]}")
                # Fallback: generar preguntas básicas
                return self._generate_fallback_questions_data(proyecto_data)
            
        except Exception as e:
            logger.error(f"Error generando preguntas contextuales: {e}")
            return self._generate_fallback_questions_data(proyecto_data)
    
    def _generate_fallback_questions_data(self, proyecto_data: ProyectoData) -> List[Dict[str, Any]]:
        """Genera preguntas detalladas de fallback cuando falla la IA"""
        try:
            base_questions = []
            
            # ✅ MEJORADO: Preguntas detalladas según tipo de solución
            if proyecto_data.tipo_solucion:
                for tipo in proyecto_data.tipo_solucion:
                    if tipo.value == "VISION_ARTIFICIAL":
                        base_questions.extend([
                            {
                                "pregunta": "¿Cuál es el volumen específico de imágenes/videos que se procesarán diariamente y en qué formato están?",
                                "categoria": "tecnologias",
                                "campo_relacionado": "detalle_tecnico_ejecucion",
                                "prioridad": 1,
                                "tipo_audiencia": "equipo_tecnico",
                                "justificacion": "Necesario para dimensionar la infraestructura y capacidad de procesamiento",
                                "contexto_tecnico": "Procesamiento de imágenes/videos con IA"
                            },
                            {
                                "pregunta": "¿Qué condiciones específicas de iluminación, ángulos y calidad de imagen debe manejar el sistema de visión artificial?",
                                "categoria": "arquitectura",
                                "campo_relacionado": "detalle_tecnico_ejecucion",
                                "prioridad": 1,
                                "tipo_audiencia": "cliente",
                                "justificacion": "Crítico para el diseño del algoritmo y la precisión del sistema",
                                "contexto_tecnico": "Sistema de visión artificial"
                            },
                            {
                                "pregunta": "¿Qué nivel de precisión mínima requiere el sistema de detección y cuáles son los casos edge que debe manejar?",
                                "categoria": "metricas",
                                "campo_relacionado": "objetivos_especificos",
                                "prioridad": 1,
                                "tipo_audiencia": "cliente",
                                "justificacion": "Define los criterios de aceptación del proyecto",
                                "contexto_tecnico": "Métricas de precisión de IA"
                            },
                            {
                                "pregunta": "¿Qué estrategia de procesamiento en tiempo real vs batch se requiere y cuáles son los SLAs de respuesta?",
                                "categoria": "arquitectura",
                                "campo_relacionado": "arquitectura_solucion",
                                "prioridad": 2,
                                "tipo_audiencia": "arquitecto",
                                "justificacion": "Determina la arquitectura de procesamiento y escalabilidad",
                                "contexto_tecnico": "Arquitectura de procesamiento de IA"
                            },
                            {
                                "pregunta": "¿Qué integraciones específicas se requieren con sistemas existentes (ERP, CRM, bases de datos) para el procesamiento de imágenes?",
                                "categoria": "tecnologias",
                                "campo_relacionado": "detalle_tecnico_ejecucion",
                                "prioridad": 2,
                                "tipo_audiencia": "equipo_tecnico",
                                "justificacion": "Necesario para el diseño de APIs y flujos de datos",
                                "contexto_tecnico": "Integración de sistemas"
                            }
                        ])
                    elif tipo.value == "ANALITICA_AVANZADA":
                        base_questions.extend([
                            {
                                "pregunta": "¿Cuáles son las fuentes de datos específicas disponibles (bases de datos, APIs, archivos) y cuál es su estructura actual?",
                                "categoria": "tecnologias",
                                "campo_relacionado": "detalle_tecnico_ejecucion",
                                "prioridad": 1,
                                "tipo_audiencia": "equipo_tecnico",
                                "justificacion": "Fundamental para el diseño del pipeline de datos",
                                "contexto_tecnico": "Ingeniería de datos y ETL"
                            },
                            {
                                "pregunta": "¿Qué frecuencia específica de actualización de datos se requiere y cuáles son los volúmenes de datos que se procesarán?",
                                "categoria": "arquitectura",
                                "campo_relacionado": "detalle_tecnico_ejecucion",
                                "prioridad": 1,
                                "tipo_audiencia": "cliente",
                                "justificacion": "Determina la arquitectura de procesamiento y almacenamiento",
                                "contexto_tecnico": "Procesamiento de datos en tiempo real"
                            },
                            {
                                "pregunta": "¿Qué tipos específicos de análisis predictivo se requieren y cuáles son los KPIs de negocio que se deben optimizar?",
                                "categoria": "negocio",
                                "campo_relacionado": "objetivos_especificos",
                                "prioridad": 1,
                                "tipo_audiencia": "cliente",
                                "justificacion": "Define el valor de negocio y ROI del proyecto",
                                "contexto_tecnico": "Análisis predictivo y machine learning"
                            },
                            {
                                "pregunta": "¿Qué nivel de precisión mínima requieren los modelos predictivos y cuáles son las métricas de evaluación específicas?",
                                "categoria": "metricas",
                                "campo_relacionado": "objetivos_especificos",
                                "prioridad": 2,
                                "tipo_audiencia": "stakeholders",
                                "justificacion": "Define los criterios de éxito del proyecto",
                                "contexto_tecnico": "Métricas de machine learning"
                            },
                            {
                                "pregunta": "¿Qué estrategia de deployment de modelos se requiere (batch, streaming, API) y cuáles son los SLAs de inferencia?",
                                "categoria": "calidad",
                                "campo_relacionado": "arquitectura_solucion",
                                "prioridad": 2,
                                "tipo_audiencia": "arquitecto",
                                "justificacion": "Determina la arquitectura de deployment y monitoreo",
                                "contexto_tecnico": "MLOps y deployment de modelos"
                            }
                        ])
                    elif tipo.value == "DESARROLLO_SOFTWARE":
                        base_questions.extend([
                            {
                                "pregunta": "¿Cuál es el perfil específico de usuarios finales (roles, experiencia técnica, dispositivos) y cuántos usuarios concurrentes debe soportar el sistema?",
                                "categoria": "negocio",
                                "campo_relacionado": "requerimientos_cliente",
                                "prioridad": 1,
                                "tipo_audiencia": "cliente",
                                "justificacion": "Fundamental para el diseño de UX y arquitectura de escalabilidad",
                                "contexto_tecnico": "Diseño de experiencia de usuario"
                            },
                            {
                                "pregunta": "¿Qué integraciones específicas se requieren con sistemas existentes (APIs, bases de datos, servicios externos) y cuáles son los formatos de datos?",
                                "categoria": "tecnologias",
                                "campo_relacionado": "detalle_tecnico_ejecucion",
                                "prioridad": 1,
                                "tipo_audiencia": "equipo_tecnico",
                                "justificacion": "Necesario para el diseño de arquitectura y APIs",
                                "contexto_tecnico": "Integración de sistemas y APIs"
                            },
                            {
                                "pregunta": "¿Qué stack tecnológico específico se requiere (lenguajes, frameworks, bases de datos) y cuáles son las restricciones de tecnología?",
                                "categoria": "tecnologias",
                                "campo_relacionado": "arquitectura_solucion",
                                "prioridad": 1,
                                "tipo_audiencia": "equipo_tecnico",
                                "justificacion": "Define las tecnologías a utilizar en el desarrollo",
                                "contexto_tecnico": "Stack tecnológico y arquitectura"
                            },
                            {
                                "pregunta": "¿Qué funcionalidades específicas debe tener la plataforma y cuál es la priorización de features según valor de negocio?",
                                "categoria": "negocio",
                                "campo_relacionado": "requerimientos_cliente",
                                "prioridad": 2,
                                "tipo_audiencia": "cliente",
                                "justificacion": "Define el alcance y roadmap del proyecto",
                                "contexto_tecnico": "Gestión de requerimientos"
                            },
                            {
                                "pregunta": "¿Qué estrategia de deployment y CI/CD se requiere (on-premise, cloud, híbrido) y cuáles son los ambientes necesarios?",
                                "categoria": "calidad",
                                "campo_relacionado": "detalle_tecnico_ejecucion",
                                "prioridad": 2,
                                "tipo_audiencia": "equipo_tecnico",
                                "justificacion": "Determina la infraestructura y procesos de desarrollo",
                                "contexto_tecnico": "DevOps y CI/CD"
                            }
                        ])
                    elif tipo.value == "AUTOMATIZACION":
                        base_questions.extend([
                            {
                                "pregunta": "¿Qué procesos específicos se requieren automatizar y cuál es el volumen de transacciones diarias que se procesan?",
                                "categoria": "negocio",
                                "campo_relacionado": "problematica_cliente",
                                "prioridad": 1,
                                "tipo_audiencia": "cliente",
                                "justificacion": "Define el alcance y complejidad de la automatización",
                                "contexto_tecnico": "Automatización de procesos de negocio"
                            },
                            {
                                "pregunta": "¿Qué sistemas legacy deben integrarse con la automatización y cuáles son sus APIs o interfaces disponibles?",
                                "categoria": "tecnologias",
                                "campo_relacionado": "detalle_tecnico_ejecucion",
                                "prioridad": 1,
                                "tipo_audiencia": "equipo_tecnico",
                                "justificacion": "Necesario para el diseño de integraciones",
                                "contexto_tecnico": "Integración de sistemas legacy"
                            },
                            {
                                "pregunta": "¿Qué reglas de negocio específicas debe implementar la automatización y cómo se manejan las excepciones?",
                                "categoria": "negocio",
                                "campo_relacionado": "requerimientos_cliente",
                                "prioridad": 2,
                                "tipo_audiencia": "cliente",
                                "justificacion": "Define la lógica de negocio a implementar",
                                "contexto_tecnico": "Reglas de negocio y workflow"
                            }
                        ])
                    elif tipo.value == "CONSULTORIA_TECNICA":
                        base_questions.extend([
                            {
                                "pregunta": "¿Cuál es el problema técnico específico que requiere consultoría y cuál es el impacto actual en el negocio?",
                                "categoria": "negocio",
                                "campo_relacionado": "problematica_cliente",
                                "prioridad": 1,
                                "tipo_audiencia": "cliente",
                                "justificacion": "Define el alcance de la consultoría",
                                "contexto_tecnico": "Análisis de problemas técnicos"
                            },
                            {
                                "pregunta": "¿Qué tecnologías y sistemas están involucrados en el problema y cuál es el stack tecnológico actual?",
                                "categoria": "tecnologias",
                                "campo_relacionado": "detalle_tecnico_ejecucion",
                                "prioridad": 1,
                                "tipo_audiencia": "equipo_tecnico",
                                "justificacion": "Necesario para el análisis técnico",
                                "contexto_tecnico": "Arquitectura y stack tecnológico"
                            },
                            {
                                "pregunta": "¿Qué restricciones específicas existen (presupuesto, plazos, tecnologías) que limiten las soluciones posibles?",
                                "categoria": "restricciones",
                                "campo_relacionado": "forma_pago",
                                "prioridad": 2,
                                "tipo_audiencia": "cliente",
                                "justificacion": "Define las limitaciones del proyecto",
                                "contexto_tecnico": "Gestión de restricciones"
                            }
                        ])
            
            # ✅ MEJORADO: Preguntas generales detalladas si no hay tipo específico
            if not base_questions:
                base_questions = [
                    {
                        "pregunta": "¿Cuál es el presupuesto específico disponible para este proyecto y cómo se distribuirá por fases?",
                        "categoria": "restricciones",
                        "campo_relacionado": "forma_pago",
                        "prioridad": 1,
                        "tipo_audiencia": "cliente",
                        "justificacion": "Fundamental para la viabilidad del proyecto",
                        "contexto_tecnico": "Gestión de presupuesto y costos"
                    },
                    {
                        "pregunta": "¿Cuál es el cronograma detallado requerido y cuáles son las fechas críticas del proyecto?",
                        "categoria": "restricciones",
                        "campo_relacionado": "plazo_ejecucion",
                        "prioridad": 1,
                        "tipo_audiencia": "cliente",
                        "justificacion": "Define la planificación y recursos necesarios",
                        "contexto_tecnico": "Gestión de proyectos y cronograma"
                    },
                    {
                        "pregunta": "¿Cuáles son los KPIs específicos que medirán el éxito de este proyecto y cómo se monitorearán?",
                        "categoria": "metricas",
                        "campo_relacionado": "objetivos_especificos",
                        "prioridad": 1,
                        "tipo_audiencia": "cliente",
                        "justificacion": "Define los criterios de aceptación y éxito",
                        "contexto_tecnico": "Métricas de negocio y performance"
                    },
                    {
                        "pregunta": "¿Qué tecnologías específicas se requieren o están prohibidas para este proyecto?",
                        "categoria": "tecnologias",
                        "campo_relacionado": "arquitectura_solucion",
                        "prioridad": 2,
                        "tipo_audiencia": "equipo_tecnico",
                        "justificacion": "Define las opciones tecnológicas disponibles",
                        "contexto_tecnico": "Stack tecnológico y arquitectura"
                    },
                    {
                        "pregunta": "¿Qué integraciones específicas se requieren con sistemas existentes y cuáles son los formatos de datos?",
                        "categoria": "tecnologias",
                        "campo_relacionado": "detalle_tecnico_ejecucion",
                        "prioridad": 2,
                        "tipo_audiencia": "equipo_tecnico",
                        "justificacion": "Necesario para el diseño de arquitectura",
                        "contexto_tecnico": "Integración de sistemas"
                    },
                    {
                        "pregunta": "¿Qué requerimientos específicos de seguridad y compliance se aplican a este proyecto?",
                        "categoria": "restricciones",
                        "campo_relacionado": "requerimientos_cliente",
                        "prioridad": 2,
                        "tipo_audiencia": "stakeholders",
                        "justificacion": "Define las restricciones de seguridad",
                        "contexto_tecnico": "Seguridad y compliance"
                    }
                ]
            
            return base_questions
            
        except Exception as e:
            logger.error(f"Error generando preguntas de fallback: {e}")
            return []
    
    def _validate_and_prioritize_questions(self, questions: List[Dict[str, Any]], proyecto_data: ProyectoData) -> List[PreguntaValidacion]:
        """Valida y prioriza las preguntas generadas"""
        try:
            validated_questions = []
            base_time = int(time.time())
            
            for i, q_data in enumerate(questions):
                # Validar que la pregunta tenga contenido
                pregunta_text = q_data.get('pregunta', '').strip()
                if not pregunta_text or len(pregunta_text) < 10:
                    continue
                
                # Crear objeto PreguntaValidacion
                question = PreguntaValidacion(
                    id=f"dynamic_{base_time}_{i:03d}",
                    categoria=q_data.get('categoria', 'general'),
                    pregunta=pregunta_text,
                    campo_relacionado=q_data.get('campo_relacionado', 'general'),
                    prioridad=q_data.get('prioridad', 2)
                )
                
                # Validar que la pregunta sea relevante para el proyecto
                if self._is_question_relevant(question, proyecto_data):
                    validated_questions.append(question)
            
            # Ordenar por prioridad
            validated_questions.sort(key=lambda x: x.prioridad)
            
            logger.info(f"✅ Validadas {len(validated_questions)} preguntas específicas para el proyecto")
            return validated_questions
            
        except Exception as e:
            logger.error(f"Error validando preguntas: {e}")
            return []
    
    def _is_question_relevant(self, question: PreguntaValidacion, proyecto_data: ProyectoData) -> bool:
        """Valida si una pregunta es relevante para el proyecto específico"""
        try:
            # Verificar que la pregunta mencione contexto del proyecto
            proyecto_terms = []
            if proyecto_data.nombre_cliente:
                proyecto_terms.extend(proyecto_data.nombre_cliente.lower().split())
            if proyecto_data.nombre_proyecto:
                proyecto_terms.extend(proyecto_data.nombre_proyecto.lower().split())
            if proyecto_data.tipo_solucion:
                for tipo in proyecto_data.tipo_solucion:
                    proyecto_terms.extend(tipo.value.lower().split('_'))
            
            # La pregunta es relevante si menciona términos del proyecto o es suficientemente específica
            question_lower = question.pregunta.lower()
            
            # Términos que indican especificidad técnica
            specific_terms = [
                'cuánto', 'cuándo', 'quién', 'dónde', 'cómo específicamente',
                'qué tipo de', 'qué versión', 'qué modelo', 'qué cantidad',
                'presupuesto', 'fecha', 'plazo', 'métrica', 'kpi', 'rendimiento'
            ]
            
            # Verificar relevancia
            has_project_context = any(term in question_lower for term in proyecto_terms if len(term) > 3)
            is_specific = any(term in question_lower for term in specific_terms)
            is_not_generic = len(question.pregunta) > 20
            
            return has_project_context or (is_specific and is_not_generic)
            
        except Exception as e:
            logger.error(f"Error validando relevancia de pregunta: {e}")
            return True  # En caso de error, incluir la pregunta

    async def test_question_generation(self, proyecto_data: ProyectoData) -> Tuple[bool, str, List[PreguntaValidacion]]:
        """✅ NUEVO: Método de prueba para verificar generación de preguntas"""
        try:
            logger.info("🧪 Probando generación de preguntas dinámicas...")
            
            # Probar análisis contextual
            analysis = await self._analyze_project_context(proyecto_data)
            logger.info(f"✅ Análisis contextual completado: {analysis.get('industria_detectada', 'No detectada')}")
            
            # Probar generación de preguntas
            questions_data = await self._generate_contextual_questions(proyecto_data, analysis)
            logger.info(f"✅ Generación de preguntas completada: {len(questions_data)} preguntas generadas")
            
            # Probar validación y priorización
            validated_questions = self._validate_and_prioritize_questions(questions_data, proyecto_data)
            logger.info(f"✅ Validación completada: {len(validated_questions)} preguntas validadas")
            
            if validated_questions:
                return True, f"✅ Prueba exitosa: {len(validated_questions)} preguntas generadas", validated_questions
            else:
                return False, "❌ No se generaron preguntas válidas", []
                
        except Exception as e:
            error_msg = f"❌ Error en prueba de generación: {e}"
            logger.error(error_msg)
            return False, error_msg, []

    async def generate_dynamic_questions_with_documents(self, proyecto_data: ProyectoData, uploaded_files: List[str], exploration_analysis: str = None) -> List[PreguntaValidacion]:
        """✅ MEJORADO: Genera preguntas dinámicas usando documentos subidos y análisis de exploración"""
        try:
            logger.info(f"🎯 Generando preguntas dinámicas con {len(uploaded_files)} documentos...")
            
            # Analizar el proyecto actual
            project_analysis = await self._analyze_project_context(proyecto_data)
            
            # Generar preguntas específicas usando documentos y análisis de exploración
            questions = await self._generate_contextual_questions_with_documents(proyecto_data, project_analysis, uploaded_files, exploration_analysis)
            
            # Validar y filtrar preguntas
            validated_questions = self._validate_and_prioritize_questions(questions, proyecto_data)
            
            logger.info(f"✅ Generadas {len(validated_questions)} preguntas dinámicas con documentos")
            return validated_questions
            
        except Exception as e:
            logger.error(f"Error generando preguntas dinámicas con documentos: {e}")
            # Fallback a preguntas básicas si falla
            return await self.generate_dynamic_questions_for_project(proyecto_data)

    async def _generate_contextual_questions_with_documents(self, proyecto_data: ProyectoData, analysis: Dict[str, Any], uploaded_files: List[str], exploration_analysis: str = None) -> List[Dict[str, Any]]:
        """✅ MEJORADO: Genera preguntas específicas basadas en documentos y análisis contextual"""
        try:
            # Determinar número de preguntas según completitud
            completitud = proyecto_data.get_porcentaje_completitud()
            
            if completitud < 50:
                depth_level = "exhaustiva"
            elif completitud < 80:
                depth_level = "detallada"
            else:
                depth_level = "específica"
            
            # ✅ NUEVO: Clasificar documentos por importancia
            documentos_principales = []
            documentos_contexto = []
            
            for file_path in uploaded_files:
                filename = Path(file_path).name.lower()
                
                # Documentos principales (RFP, TDR, especificaciones)
                if any(keyword in filename for keyword in [
                    'rfp', 'request for proposal', 'tdr', 'terminos de referencia', 
                    'especificacion', 'specification', 'requerimientos', 'requirements',
                    'sow', 'statement of work', 'proyecto', 'project', '9000005174'
                ]):
                    documentos_principales.append(file_path)
                else:
                    documentos_contexto.append(file_path)
            
            # Crear lista de documentos para el prompt
            documents_info = []
            if documentos_principales:
                documents_info.append("📋 DOCUMENTOS PRINCIPALES (RFP/TDR):")
                for i, file_path in enumerate(documentos_principales, 1):
                    filename = Path(file_path).name
                    documents_info.append(f"  {i}. {filename}")
            
            if documentos_contexto:
                documents_info.append("\n📄 DOCUMENTOS DE CONTEXTO:")
                for i, file_path in enumerate(documentos_contexto, 1):
                    filename = Path(file_path).name
                    documents_info.append(f"  {i}. {filename}")
            
            documents_text = "\n".join(documents_info)
            
            # ✅ NUEVO: Agregar análisis de exploración si está disponible
            exploration_context = ""
            if exploration_analysis:
                logger.info("📊 Incluyendo análisis de exploración en el prompt de preguntas")
                exploration_context = f"""
                
            📊 ANÁLISIS DE EXPLORACIÓN COMPLETA:
            {exploration_analysis}
            
            INSTRUCCIONES ESPECÍFICAS PARA USAR EL ANÁLISIS DE EXPLORACIÓN:
            - Usa la información del análisis de exploración para identificar campos faltantes específicos
            - Enfócate en las secciones marcadas como "❌ Faltantes" o "🟡 Débiles"
            - Genera preguntas específicas para completar la información identificada como incompleta
            - Considera las métricas de completitud por sección para priorizar preguntas
            - Usa los "PRÓXIMOS PASOS RECOMENDADOS" del análisis como guía
            """
            else:
                logger.info("⚠️ No hay análisis de exploración disponible")
            
            # ✅ MEJORADO: Prompt mucho más específico y detallado
            questions_prompt = f"""
            ERES UN EXPERTO EN ANÁLISIS DE PROPUESTAS TÉCNICAS CON 15+ AÑOS DE EXPERIENCIA.
            
            TAREA CRÍTICA: Analiza los documentos proporcionados (especialmente RFP/TDR) y el análisis de exploración para generar preguntas {depth_level}s y ESPECÍFICAS que completen TODA la información faltante del proyecto.
            
            CONTEXTO DEL PROYECTO:
            - Cliente: {proyecto_data.nombre_cliente}
            - Proyecto: {proyecto_data.nombre_proyecto}
            - Tipo solución: {proyecto_data.tipo_solucion}
            - Industria detectada: {analysis.get('industria_detectada', 'General')}
            - Complejidad: {analysis.get('complejidad_tecnica', 'Media')}
            - Completitud actual: {completitud:.1f}%
            
            DOCUMENTOS DISPONIBLES:
            {documents_text}
            
            INSTRUCCIONES CRÍTICAS PARA ANÁLISIS DE DOCUMENTOS:
            
            1. **ANALIZA EL CONTENIDO ESPECÍFICO** de los documentos RFP/TDR:
               - Identifica requerimientos técnicos específicos mencionados
               - Extrae restricciones y limitaciones detalladas
               - Identifica métricas de éxito específicas
               - Encuentra detalles de implementación mencionados
               - Identifica integraciones específicas requeridas
            
            2. **GENERA PREGUNTAS BASADAS EN VACÍOS IDENTIFICADOS**:
               - Si el RFP menciona "procesamiento de PDFs" pero no especifica volumen → pregunta por volumen específico, frecuencia, tipos de PDF
               - Si menciona "integración con SAP" pero no especifica APIs → pregunta por APIs específicas, formatos de datos, mapeo de campos
               - Si menciona "certificados de calidad" pero no especifica formato → pregunta por formato específico, estructura de datos, campos requeridos
               - Si menciona "automatización" pero no especifica procesos → pregunta por procesos específicos, workflows, reglas de negocio
               - Si menciona "IA" o "machine learning" → pregunta por algoritmos específicos, entrenamiento, precisión requerida
               - Si menciona "particionamiento" → pregunta por criterios específicos, lógica de agrupación, validaciones
               - Si menciona "carga a SAP" → pregunta por interfaz específica, mapeo de datos, validaciones de SAP
            
            3. **ENFÓCATE EN DETALLES TÉCNICOS ESPECÍFICOS**:
               - Tecnologías específicas mencionadas en el RFP
               - Arquitectura requerida
               - Integraciones específicas
               - Requerimientos de performance
               - Requerimientos de seguridad
            
            4. **IDENTIFICA INFORMACIÓN DE NEGOCIO FALTANTE**:
               - Métricas de ROI específicas
               - KPIs de negocio
               - Beneficios cuantificables
               - Impacto en procesos actuales
            
            5. **PREGUNTA POR RESTRICCIONES ESPECÍFICAS**:
               - Presupuesto detallado por fases
               - Plazos específicos por entregable
               - Restricciones tecnológicas
               - Requerimientos de compliance
               - Limitaciones de infraestructura
               - Restricciones de seguridad
               - Requerimientos de auditoría
               
            6. **ANALIZA CADA ASPECTO DEL PROYECTO**:
               - **Procesamiento de PDFs**: Volumen, frecuencia, tipos, calidad, estructura
               - **Extracción de datos**: Campos específicos, validaciones, precisión requerida
               - **Agrupación por Material/Colada**: Lógica de agrupación, criterios, validaciones
               - **Integración con SAP**: APIs, formatos, mapeo, validaciones
               - **Arquitectura del sistema**: Componentes, escalabilidad, performance
               - **Interfaz de usuario**: Roles, funcionalidades, workflows
               - **Testing y validación**: Estrategias, criterios, ambientes
               - **Deployment y mantenimiento**: Infraestructura, monitoreo, soporte
            
            REGLAS ESPECÍFICAS DE GENERACIÓN:
            
            - **USA INFORMACIÓN DEL RFP**: Si el RFP menciona "certificados MTC", pregunta específicamente sobre "certificados MTC", su estructura, campos, validaciones
            - **SÉ ESPECÍFICO**: En lugar de "¿Qué tecnologías usarás?" pregunta "¿Qué versión específica de Python/Java/Node.js planeas usar para el procesamiento de PDFs mencionado en el RFP?"
            - **REFERENCIA EL DOCUMENTO**: "Según el RFP, se requiere procesamiento de PDFs. ¿Cuál es el volumen específico de PDFs que se procesarán diariamente?"
            - **PREGUNTA POR DETALLES CUANTITATIVOS**: "¿Cuántos certificados MTC se procesan actualmente por mes y cuál es el tiempo promedio de procesamiento manual?"
            - **INCLUYE CONTEXTO TÉCNICO**: "Considerando que es un proyecto de {proyecto_data.tipo_solucion}, ¿qué estrategia de OCR específica implementarás para extraer datos de los certificados MTC?"
            - **PREGUNTA POR RESTRICCIONES ESPECÍFICAS**: "¿Hay restricciones específicas de SAP que debamos considerar para la integración mencionada en el RFP?"
            - **SOLICITA MÉTRICAS CONCRETAS**: "¿Qué tiempo de respuesta máximo aceptable tiene definido para el procesamiento de certificados según los requerimientos del RFP?"
            - **GENERA MÚLTIPLES PREGUNTAS POR CONCEPTO**: Para cada concepto del RFP (PDFs, SAP, IA, etc.) genera 3-5 preguntas específicas
            - **PREGUNTA POR PROCESOS COMPLETOS**: Desde la recepción de PDFs hasta la carga en SAP, pregunta por cada paso del proceso
            - **INCLUYE PREGUNTAS DE VALIDACIÓN**: ¿Cómo se validará la calidad de los datos extraídos? ¿Qué criterios de aceptación se aplicarán?
            - **PREGUNTA POR ESCALABILIDAD**: ¿Cómo se manejará el crecimiento en volumen de PDFs? ¿Qué estrategias de performance se implementarán?
            - **SOLICITA INFORMACIÓN DE ERRORES**: ¿Cómo se manejarán los PDFs que no se puedan procesar? ¿Qué proceso de recuperación se implementará?

            FORMATO DE RESPUESTA - SOLO JSON:
            {{
                "preguntas": [
                    {{
                        "pregunta": "Pregunta específica basada en el contenido del RFP/TDR",
                        "categoria": "arquitectura|tecnologias|negocio|restricciones|metricas|recursos|calidad|mantenimiento",
                        "campo_relacionado": "nombre_campo_especifico",
                        "prioridad": 1|2|3,
                        "tipo_audiencia": "cliente|equipo_tecnico|stakeholders|arquitecto",
                        "justificacion": "Por qué es crítica esta pregunta basada en el RFP/TDR",
                        "contexto_tecnico": "Contexto técnico específico del RFP/TDR"
                    }}
                ]
            }}
            
            CATEGORÍAS DETALLADAS:
            - "arquitectura": Preguntas sobre diseño de sistema, patrones, escalabilidad
            - "tecnologias": Preguntas sobre stack tecnológico, versiones, frameworks
            - "negocio": Preguntas sobre ROI, KPIs, objetivos de negocio, métricas
            - "restricciones": Preguntas sobre presupuesto, plazos, normativas, limitaciones
            - "metricas": Preguntas sobre medición de éxito, indicadores, monitoreo
            - "recursos": Preguntas sobre equipo, roles, experiencia, dependencias
            - "calidad": Preguntas sobre testing, performance, CI/CD, deployment
            - "mantenimiento": Preguntas sobre soporte, SLA, actualizaciones, documentación

            CAMPOS RELACIONADOS ESPECÍFICOS:
            - "problematica_cliente": Para profundizar en el problema y su impacto
            - "objetivos_especificos": Para clarificar objetivos medibles
            - "arquitectura_solucion": Para detalles técnicos de diseño
            - "plazo_ejecucion": Para cronograma detallado por fases
            - "requerimientos_cliente": Para necesidades técnicas específicas
            - "beneficios_clave": Para valor de negocio cuantificable
            - "detalle_tecnico_ejecucion": Para implementación específica
            - "entregables_clave": Para entregables detallados por fase

            PRIORIDADES DETALLADAS:
            - 1: Crítica (imprescindible para la propuesta técnica)
            - 2: Importante (necesaria para completitud y calidad)
            - 3: Complementaria (mejora la robustez de la propuesta)

            TIPOS DE AUDIENCIA:
            - "cliente": Preguntas para stakeholders de negocio
            - "equipo_tecnico": Preguntas para desarrolladores, DevOps
            - "stakeholders": Preguntas para gerentes, usuarios finales
            - "arquitecto": Preguntas para arquitectos de solución

            INSTRUCCIONES FINALES:
            
            - **GENERA MÚLTIPLES PREGUNTAS POR ÁREA**: Genera 4-5 preguntas específicas por cada área técnica identificada en el RFP. NO te limites a una pregunta por categoría.
            
            - **ANALIZA CADA PÁRRAFO DEL RFP**: Extrae cada requerimiento específico y genera preguntas para clarificar los detalles faltantes.
            
            - **PREGUNTA POR DETALLES CUANTITATIVOS**: Siempre pregunta por números, volúmenes, tiempos, métricas específicas.
            
            - **INCLUYE PREGUNTAS TÉCNICAS ESPECÍFICAS**: Arquitectura, tecnologías, integraciones, performance, seguridad.
            
            - **PREGUNTA POR PROCESOS DE NEGOCIO**: Workflows, roles, responsabilidades, flujos de datos.
            
            - **SOLICITA INFORMACIÓN DE IMPLEMENTACIÓN**: Cronograma, recursos, ambientes, testing, deployment.
            
            - **PREGUNTA POR RESTRICCIONES Y LIMITACIONES**: Presupuesto, plazos, tecnologías prohibidas, compliance.
            
            - **INCLUYE PREGUNTAS DE MANTENIMIENTO**: Soporte, actualizaciones, monitoreo, SLA.
            
            - **LIBRE CRITERIO EN CANTIDAD**: No te limites a . Genera tantas preguntas como sean necesarias para cubrir TODOS los aspectos del proyecto. Si necesitas 50 preguntas para ser exhaustivo, genera 50.
            
            - **DISTRIBUCIÓN POR ÁREAS**: Para cada área técnica (PDFs, SAP, IA, etc.) genera al menos 4-5 preguntas específicas.
            
            GENERA TANTAS PREGUNTAS COMO SEAN NECESARIAS PARA CUBRIR COMPLETAMENTE TODOS LOS ASPECTOS DEL PROYECTO IDENTIFICADOS EN EL RFP/TDR:
            **IMPORTANTE** Generar las preguntas en español. y que puedes generar preguntas por areas, osea que las pgreguntas tienen que ser 4-5 por area para solventar todas las dudas
            {exploration_context}
            """
            
            # ✅ NUEVO: Usar documentos principales primero, luego contexto
            all_files = documentos_principales + documentos_contexto
            
            if all_files:
                response = await self.gemini.generate_content_with_files(
                    questions_prompt,
                    all_files,
                    temperature=0.3
                )
            else:
                response = await self.gemini.generate_content(questions_prompt, temperature=0.3)
            
            # Limpiar y parsear respuesta
            json_response = re.sub(r'^```json\s*', '', response.strip())
            json_response = re.sub(r'```\s*$', '', json_response.strip())
            
            try:
                questions_data = json.loads(json_response)
                return questions_data.get('preguntas', [])
                
            except json.JSONDecodeError as e:
                logger.error(f"Error parseando JSON de preguntas: {e}")
                logger.error(f"Respuesta recibida: {response[:500]}")
                return self._generate_fallback_questions_data(proyecto_data)
                
        except Exception as e:
            logger.error(f"Error generando preguntas con documentos: {e}")
            return self._generate_fallback_questions_data(proyecto_data)


class ConversationalValidationAgent:
    """Agente de validación conversacional para completitud de información"""
    
    def __init__(self, gemini_client: GeminiClient, config: ConfiguracionSistema):
        self.gemini = gemini_client
        self.config = config
        # ✅ AÑADIR: Inicializar el agente generador de preguntas
        self.question_generator = QuestionGenerationAgent(gemini_client, config)
    
    async def validate_project_completeness(self, proyecto_data: ProyectoData, uploaded_files: List[str] = None) -> Tuple[bool, List[str], List[PreguntaValidacion]]:
        """Valida completitud del proyecto y genera preguntas si es necesario"""
        try:
            logger.info("🔍 Iniciando validación conversacional de completitud...")
            
            # Obtener estado de completitud actual
            completitud = proyecto_data.get_completitud()
            porcentaje = proyecto_data.get_porcentaje_completitud()
            
            logger.info(f"Completitud actual: {porcentaje:.1f}%")
            
            # ✅ CAMBIO CRÍTICO: Ser más riguroso - solo 100% es completo
            if porcentaje >= 100.0:
                logger.info("✅ Información completamente completa (100%), no se requiere validación conversacional")
                return True, [], []
            
            # ✅ CAMBIO: Si no está al 100%, SIEMPRE hacer validación conversacional
            logger.info(f"⚠️ Información incompleta ({porcentaje:.1f}%), activando validación conversacional")
            
            # ✅ NUEVO: Análisis más riguroso de campos débiles
            informacion_faltante = []
            
            # 1. Verificar campos oficialmente faltantes
            for campo, completo in completitud.items():
                if not completo:
                    informacion_faltante.append(campo)
            
            # 2. ✅ NUEVO: Análisis más riguroso de campos con contenido débil
            campos_debiles = self._identify_weak_fields(proyecto_data)
            informacion_faltante.extend(campos_debiles)
            
            # 3. ✅ NUEVO: Verificar campos críticos específicamente
            campos_criticos = [
                'problematica_cliente', 'solucion_general_propuesta', 
                'objetivos_especificos', 'entregables_clave'
            ]
            
            for campo in campos_criticos:
                valor = getattr(proyecto_data, campo, None)
                if not valor or (isinstance(valor, list) and len(valor) == 0) or (isinstance(valor, str) and len(valor.strip()) < 10):
                    if campo not in informacion_faltante:
                        informacion_faltante.append(campo)
            
            # Remover duplicados
            informacion_faltante = list(set(informacion_faltante))
            
            if not informacion_faltante:
                # Si técnicamente no falta nada pero no está al 100%, crear preguntas generales
                informacion_faltante = ["detalles_adicionales"]
            
            logger.info(f"📋 Información faltante o débil identificada: {informacion_faltante}")
            
            # ✅ NUEVO: Generar análisis de exploración completo
            exploration_analysis = self._generate_exploration_analysis(proyecto_data, uploaded_files)
            logger.info(f"📊 Análisis de exploración generado ({len(exploration_analysis)} caracteres)")
            
            # ✅ MEJORADO: Usar el agente dinámico con documentos y análisis de exploración
            if uploaded_files:
                logger.info(f"📄 Usando {len(uploaded_files)} documentos + análisis de exploración para generar preguntas contextuales")
                preguntas = await self.question_generator.generate_dynamic_questions_with_documents(proyecto_data, uploaded_files, exploration_analysis)
            else:
                logger.info("📄 No hay documentos disponibles, generando preguntas básicas")
                preguntas = await self.question_generator.generate_dynamic_questions_for_project(proyecto_data)
            
            if not preguntas:
                logger.warning("⚠️ No se generaron preguntas dinámicas")
                preguntas = await self._generate_fallback_questions(proyecto_data, informacion_faltante)
            
            logger.info(f"❓ Generadas {len(preguntas)} preguntas de validación")
            
            # ✅ CAMBIO: Siempre retornar False si no está al 100%
            return False, informacion_faltante, preguntas
            
        except Exception as e:
            logger.error(f"Error en validación de completitud: {e}")
            return True, [], []  # En caso de error, continuar sin validación
    
    def _generate_exploration_analysis(self, proyecto_data: ProyectoData, uploaded_files: List[str] = None) -> str:
        """✅ NUEVO: Genera análisis de exploración completo para usar como contexto"""
        try:
            # Calcular completitud
            completitud = proyecto_data.get_porcentaje_completitud()
            
            # Identificar campos débiles
            campos_debiles = self._identify_weak_fields(proyecto_data)
            
            # Generar análisis detallado
            analysis = f"""
# EXPLORACIÓN COMPLETA DEL PROYECTO - Gemini IA v8.0

**Cliente:** {proyecto_data.nombre_cliente}  
**Proyecto:** {proyecto_data.nombre_proyecto}  
**Fecha de análisis:** {datetime.now().strftime('%d/%m/%Y %H:%M')}  
**Completitud general:** {completitud:.1f}%

═════════════════════════════════════════════════════════════════════

## 📋 INFORMACIÓN BÁSICA COMPLETA

### 🏢 Datos del Cliente
- **Nombre completo:** {proyecto_data.nombre_cliente}
- **Acrónimo:** {proyecto_data.acronimo_cliente or 'No definido'}

### 🎯 Datos del Proyecto
- **Nombre del proyecto:** {proyecto_data.nombre_proyecto}
- **Código del proyecto:** {proyecto_data.codigo_proyecto or 'No definido'}
- **Disciplina:** {proyecto_data.disciplina_proyecto or 'No definida'}

═════════════════════════════════════════════════════════════════════

## 🔧 CONFIGURACIÓN TÉCNICA DETALLADA

### 💡 Tipo de Solución
**Estado:** {'✅ Completo' if proyecto_data.tipo_solucion else '❌ Faltante'}
**Tipos definidos:** {len(proyecto_data.tipo_solucion)} tipo(s)
{chr(10).join([f"{i+1}. {tipo.value}" for i, tipo in enumerate(proyecto_data.tipo_solucion)]) if proyecto_data.tipo_solucion else 'No definidos'}

### 🌐 Entorno de Despliegue
**Estado:** {'✅ Completo' if proyecto_data.entorno_despliegue else '❌ Faltante'}
**Entorno:** {proyecto_data.entorno_despliegue.value if proyecto_data.entorno_despliegue else 'No definido'}

### 📅 Configuración de Proyecto
- **Número de sprints:** {proyecto_data.numero_sprints or 'No definido'}
- **Plazo de ejecución:** {proyecto_data.plazo_ejecucion or 'No definido'}
- **Forma de pago:** {proyecto_data.forma_pago or 'No definida'}

═════════════════════════════════════════════════════════════════════

## 📝 DESCRIPCIÓN COMPLETA DEL PROYECTO

### 🔴 Problemática del Cliente
**Estado:** {'✅ Completa' if proyecto_data.problematica_cliente else '❌ Faltante'}
**Contenido:**
{proyecto_data.problematica_cliente or 'No definida'}

### 💡 Solución General Propuesta
**Estado:** {'✅ Completa' if proyecto_data.solucion_general_propuesta else '❌ Faltante'}
**Contenido:**
{proyecto_data.solucion_general_propuesta or 'No definida'}

### 🏗️ Arquitectura de la Solución
**Estado:** {'✅ Completa' if proyecto_data.arquitectura_solucion else '❌ Faltante'}
**Contenido:**
{proyecto_data.arquitectura_solucion or 'No definida - Se requiere descripción de la arquitectura técnica'}

═════════════════════════════════════════════════════════════════════

## 📊 ANÁLISIS DETALLADO POR SECCIONES

### 🎯 Objetivos Específicos
**Estado:** {'✅ Completos' if proyecto_data.objetivos_especificos else '❌ Faltantes'}
**Cantidad:** {len(proyecto_data.objetivos_especificos)} objetivos definidos

{chr(10).join([f"{i+1}. {objetivo}" for i, objetivo in enumerate(proyecto_data.objetivos_especificos)]) if proyecto_data.objetivos_especificos else 'No se han definido objetivos específicos'}

### 🔧 Detalles Técnicos de Ejecución
**Estado:** {'✅ Completos' if proyecto_data.detalle_tecnico_ejecucion else '❌ Faltantes'}
**Cantidad:** {len(proyecto_data.detalle_tecnico_ejecucion)} detalles definidos

{chr(10).join([f"{i+1}. {detalle}" for i, detalle in enumerate(proyecto_data.detalle_tecnico_ejecucion)]) if proyecto_data.detalle_tecnico_ejecucion else 'No se han definido detalles técnicos de ejecución'}

### ✨ Beneficios Clave
**Estado:** {'✅ Completos' if proyecto_data.beneficios_clave else '❌ Faltantes'}
**Cantidad:** {len(proyecto_data.beneficios_clave)} beneficios definidos

{chr(10).join([f"{i+1}. {beneficio}" for i, beneficio in enumerate(proyecto_data.beneficios_clave)]) if proyecto_data.beneficios_clave else 'No se han definido beneficios clave'}

### 📦 Entregables Clave
**Estado:** {'✅ Completos' if proyecto_data.entregables_clave else '❌ Faltantes'}
**Cantidad:** {len(proyecto_data.entregables_clave)} entregables definidos

{chr(10).join([f"{i+1}. {entregable}" for i, entregable in enumerate(proyecto_data.entregables_clave)]) if proyecto_data.entregables_clave else 'No se han definido entregables clave'}

### 📋 Requerimientos del Cliente
**Estado:** {'✅ Completos' if proyecto_data.requerimientos_cliente else '❌ Faltantes'}
**Cantidad:** {len(proyecto_data.requerimientos_cliente)} requerimientos definidos

{chr(10).join([f"{i+1}. {requerimiento}" for i, requerimiento in enumerate(proyecto_data.requerimientos_cliente)]) if proyecto_data.requerimientos_cliente else 'No se han definido requerimientos del cliente'}

═════════════════════════════════════════════════════════════════════

## 📈 ANÁLISIS DE COMPLETITUD FINAL

### 🎯 Estado por Sección
{chr(10).join([f"• {'✅' if getattr(proyecto_data, campo, None) else '❌'} {campo.replace('_', ' ').title()}" for campo in ['nombre_cliente', 'nombre_proyecto', 'tipo_solucion', 'problematica_cliente', 'solucion_general_propuesta', 'objetivos_especificos', 'plazo_ejecucion']])}

### 📊 Métricas Generales
- **Completitud total:** {completitud:.1f}%
- **Campos completos:** {sum(1 for campo in ['nombre_cliente', 'nombre_proyecto', 'tipo_solucion', 'problematica_cliente', 'solucion_general_propuesta', 'objetivos_especificos', 'plazo_ejecucion'] if getattr(proyecto_data, campo, None))}/7
- **Archivos procesados:** {len(uploaded_files) if uploaded_files else 0}

### 🚨 CAMPOS CRÍTICOS FALTANTES
{chr(10).join([f"- ❌ {campo.replace('_', ' ').title()}" for campo in campos_debiles[:5]])}

═════════════════════════════════════════════════════════════════════

## 🚀 PRÓXIMOS PASOS RECOMENDADOS

### {'🟡' if completitud >= 80 else '🔴'} PROYECTO {'PARCIALMENTE COMPLETO' if completitud >= 80 else 'INCOMPLETO'}
- La información básica está {'disponible' if completitud >= 50 else 'faltante'}
- Se recomienda completar campos faltantes antes de generar
- Considerar usar validación conversacional si está disponible

═════════════════════════════════════════════════════════════════════

*Documento generado automáticamente por Sistema de Propuestas Técnicas Gemini IA v8.0*
*Fecha de generación: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}*
"""
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error generando análisis de exploración: {e}")
            return "Error generando análisis de exploración"
    async def _generate_fallback_questions(self, proyecto_data: ProyectoData, campos_faltantes: List[str]) -> List[PreguntaValidacion]:
        """✅ MEJORADO - Fallback simple usando IA con formato correcto"""
        try:
            fallback_prompt = f"""
            Genera 8-10 preguntas básicas específicas para completar este proyecto.
            
            CONTEXTO:
            - Cliente: {proyecto_data.nombre_cliente}
            - Proyecto: {proyecto_data.nombre_proyecto}
            - Tipo: {proyecto_data.tipo_solucion}
            - Campos faltantes: {campos_faltantes}
            
            FORMATO DE RESPUESTA - SOLO JSON:
            {{
                "preguntas": [
                    {{
                        "pregunta": "Texto de la pregunta",
                        "categoria": "negocio|tecnico|restricciones|metricas",
                        "campo_relacionado": "nombre_campo",
                        "prioridad": 1,
                        "tipo_audiencia": "cliente"
                    }}
                ]
            }}
            
            GENERA PREGUNTAS BÁSICAS EN FORMATO JSON:
            """
            
            response = await self.gemini.generate_content(fallback_prompt, temperature=0.3)
            
            # Limpiar y parsear respuesta
            json_response = re.sub(r'^```json\s*', '', response.strip())
            json_response = re.sub(r'```\s*$', '', json_response.strip())
            
            try:
                questions_data = json.loads(json_response)
                preguntas = []
                
                for i, q_data in enumerate(questions_data.get('preguntas', [])):
                    pregunta = PreguntaValidacion(
                        id=f"fallback_{int(time.time())}_{i}",
                        categoria=q_data.get('categoria', 'general'),
                        pregunta=q_data.get('pregunta', ''),
                        campo_relacionado=q_data.get('campo_relacionado', 'general'),
                        prioridad=q_data.get('prioridad', 2)
                    )
                    preguntas.append(pregunta)
                
                return preguntas
                
            except json.JSONDecodeError as e:
                logger.error(f"Error parseando fallback JSON: {e}")
                # Fallback manual si falla el parsing
                return self._generate_manual_fallback_questions(proyecto_data, campos_faltantes)
            
        except Exception as e:
            logger.error(f"Error en fallback: {e}")
            return self._generate_manual_fallback_questions(proyecto_data, campos_faltantes)
    
    def _generate_manual_fallback_questions(self, proyecto_data: ProyectoData, campos_faltantes: List[str]) -> List[PreguntaValidacion]:
        """Genera preguntas manuales de fallback cuando todo falla"""
        try:
            preguntas = []
            base_time = int(time.time())
            
            # Preguntas básicas según campos faltantes
            for i, campo in enumerate(campos_faltantes[:5]):  # Máximo 5 preguntas
                if campo == "problematica_cliente":
                    pregunta = PreguntaValidacion(
                        id=f"manual_{base_time}_{i}",
                        categoria="negocio",
                        pregunta="¿Cuál es el problema principal que necesita resolver este proyecto?",
                        campo_relacionado="problematica_cliente",
                        prioridad=1
                    )
                elif campo == "objetivos_especificos":
                    pregunta = PreguntaValidacion(
                        id=f"manual_{base_time}_{i}",
                        categoria="metricas",
                        pregunta="¿Cuáles son los objetivos específicos que se quieren lograr?",
                        campo_relacionado="objetivos_especificos",
                        prioridad=1
                    )
                elif campo == "plazo_ejecucion":
                    pregunta = PreguntaValidacion(
                        id=f"manual_{base_time}_{i}",
                        categoria="restricciones",
                        pregunta="¿Cuál es el plazo de ejecución requerido para este proyecto?",
                        campo_relacionado="plazo_ejecucion",
                        prioridad=1
                    )
                elif campo == "arquitectura_solucion":
                    pregunta = PreguntaValidacion(
                        id=f"manual_{base_time}_{i}",
                        categoria="tecnico",
                        pregunta="¿Qué tipo de arquitectura técnica se requiere para la solución?",
                        campo_relacionado="arquitectura_solucion",
                        prioridad=2
                    )
                else:
                    pregunta = PreguntaValidacion(
                        id=f"manual_{base_time}_{i}",
                        categoria="general",
                        pregunta=f"¿Puede proporcionar más detalles sobre {campo.replace('_', ' ')}?",
                        campo_relacionado=campo,
                        prioridad=2
                    )
                
                preguntas.append(pregunta)
            
            # Si no hay campos faltantes específicos, agregar preguntas generales
            if not preguntas:
                preguntas = [
                    PreguntaValidacion(
                        id=f"manual_{base_time}_1",
                        categoria="restricciones",
                        pregunta="¿Cuál es el presupuesto disponible para este proyecto?",
                        campo_relacionado="forma_pago",
                        prioridad=1
                    ),
                    PreguntaValidacion(
                        id=f"manual_{base_time}_2",
                        categoria="metricas",
                        pregunta="¿Cómo se medirá el éxito de este proyecto?",
                        campo_relacionado="objetivos_especificos",
                        prioridad=2
                    )
                ]
            
            return preguntas
            
        except Exception as e:
            logger.error(f"Error generando preguntas manuales: {e}")
            return []
    def _identify_weak_fields(self, proyecto_data: ProyectoData) -> List[str]:
        """✅ MEJORADO: Identifica campos con contenido débil o genérico"""
        weak_fields = []
        
        # ✅ NUEVO: Análisis más riguroso de campos críticos
        critical_fields = {
            'problematica_cliente': {
                'min_length': 50,
                'keywords': ['problema', 'necesidad', 'desafío', 'obstáculo'],
                'description': 'Descripción detallada del problema del cliente'
            },
            'solucion_general_propuesta': {
                'min_length': 80,
                'keywords': ['solución', 'propuesta', 'implementación', 'tecnología'],
                'description': 'Solución técnica general propuesta'
            },
            'objetivos_especificos': {
                'min_items': 3,
                'min_length_per_item': 20,
                'description': 'Objetivos específicos del proyecto'
            },
            'entregables_clave': {
                'min_items': 2,
                'min_length_per_item': 15,
                'description': 'Entregables clave del proyecto'
            },
            'detalle_tecnico_ejecucion': {
                'min_items': 2,
                'min_length_per_item': 30,
                'description': 'Detalles técnicos de ejecución'
            },
            'beneficios_clave': {
                'min_items': 2,
                'min_length_per_item': 20,
                'description': 'Beneficios clave del proyecto'
            },
            'requerimientos_cliente': {
                'min_items': 1,
                'min_length_per_item': 15,
                'description': 'Requerimientos específicos del cliente'
            }
        }
        
        for field_name, criteria in critical_fields.items():
            field_value = getattr(proyecto_data, field_name, None)
            
            if not field_value:
                weak_fields.append(field_name)
                continue
                
            # Verificar longitud mínima para strings
            if isinstance(field_value, str):
                if len(field_value.strip()) < criteria.get('min_length', 10):
                    weak_fields.append(field_name)
                    continue
                    
                # ✅ NUEVO: Verificar contenido genérico
                text_lower = field_value.lower()
                generic_phrases = [
                    'por definir', 'a determinar', 'se especificará', 
                    'pendiente', 'por completar', 'información requerida',
                    'dato faltante', 'por analizar', 'a revisar'
                ]
                
                if any(phrase in text_lower for phrase in generic_phrases):
                    weak_fields.append(field_name)
                    continue
                    
                # ✅ NUEVO: Verificar si contiene palabras clave esperadas
                if 'keywords' in criteria:
                    if not any(keyword in text_lower for keyword in criteria['keywords']):
                        weak_fields.append(field_name)
                        continue
            
            # Verificar listas
            elif isinstance(field_value, list):
                if len(field_value) < criteria.get('min_items', 1):
                    weak_fields.append(field_name)
                    continue
                    
                # ✅ NUEVO: Verificar longitud de cada elemento
                min_length_per_item = criteria.get('min_length_per_item', 10)
                for item in field_value:
                    if isinstance(item, str) and len(item.strip()) < min_length_per_item:
                        weak_fields.append(field_name)
                        break
                        
                    # ✅ NUEVO: Verificar contenido genérico en listas
                    if isinstance(item, str):
                        item_lower = item.lower()
                        generic_phrases = [
                            'por definir', 'a determinar', 'se especificará',
                            'pendiente', 'por completar', 'información requerida'
                        ]
                        if any(phrase in item_lower for phrase in generic_phrases):
                            weak_fields.append(field_name)
                            break
        
        # ✅ NUEVO: Verificar campos adicionales específicos
        additional_checks = {
            'nombre_cliente': lambda x: len(x.strip()) < 3,
            'nombre_proyecto': lambda x: len(x.strip()) < 5,
            'disciplina_proyecto': lambda x: len(x.strip()) < 10,
            'tipo_solucion': lambda x: len(x) < 1,
            'entorno_despliegue': lambda x: len(x.strip()) < 5,
            'plazo_ejecucion': lambda x: len(x.strip()) < 5,
            'forma_pago': lambda x: len(x.strip()) < 5
        }
        
        for field_name, check_func in additional_checks.items():
            field_value = getattr(proyecto_data, field_name, None)
            if field_value and check_func(field_value):
                if field_name not in weak_fields:
                    weak_fields.append(field_name)
        
        logger.info(f"🔍 Campos débiles identificados: {weak_fields}")
        return weak_fields
    async def handle_post_exploration_modifications(self, user_input: str, proyecto_data: ProyectoData) -> Tuple[bool, str, Dict[str, Any]]:
        """Maneja modificaciones específicas después de la exploración"""
        try:
            logger.info("🔄 Procesando modificaciones post-exploración...")
            
            # Prompt especializado para modificaciones post-revisión
            modification_prompt = f"""
            El usuario ha revisado el documento completo de exploración de su proyecto y quiere hacer modificaciones específicas.

            PROYECTO ACTUAL:
            - Cliente: {proyecto_data.nombre_cliente}
            - Proyecto: {proyecto_data.nombre_proyecto}
            - Tipo solución: {[t.value for t in proyecto_data.tipo_solucion] if proyecto_data.tipo_solucion else 'No definido'}
            - Completitud: {proyecto_data.get_porcentaje_completitud():.1f}%

            SOLICITUD DEL USUARIO:
            {user_input}

            INSTRUCCIONES:
            1. Identifica QUÉ quiere modificar específicamente el usuario
            2. Si menciona correcciones, errores, o cambios específicos, extrae la información
            3. Si solicita agregar información, identifica qué agregar y dónde
            4. Si solicita eliminar o cambiar algo existente, identifica qué cambiar
            5. Proporciona sugerencias técnicas mejoradas si es apropiado

            RESPONDE EN JSON ESTRICTO:
            {{
                "tipo_modificacion": "correccion|adicion|eliminacion|mejora",
                "campos_a_modificar": {{
                    "nombre_campo": "nuevo_valor_o_instruccion"
                }},
                "acciones_especificas": [
                    "accion_1_detallada",
                    "accion_2_detallada"
                ],
                "sugerencias_mejoradas": {{
                    "arquitectura": "arquitectura_mejorada_si_aplica",
                    "detalles_tecnicos": ["detalle_1", "detalle_2"],
                    "beneficios": ["beneficio_1", "beneficio_2"]
                }},
                "confirmacion_requerida": true_o_false,
                "resumen_cambios": "resumen_de_lo_que_se_va_a_cambiar"
            }}
            """
            
            response = await self.gemini.generate_content(modification_prompt, temperature=0.3)
            
            # Limpiar y parsear respuesta
            json_response = re.sub(r'^```json\s*', '', response.strip())
            json_response = re.sub(r'```\s*$', '', json_response.strip())
            
            try:
                result_data = json.loads(json_response)
            except json.JSONDecodeError as e:
                logger.error(f"Error parseando modificaciones: {e}")
                return False, f"No se pudo procesar la solicitud de modificación: {e}", {}
            
            # Aplicar modificaciones al proyecto
            campos_modificados = result_data.get('campos_a_modificar', {})
            sugerencias = result_data.get('sugerencias_mejoradas', {})
            
            # Aplicar cambios
            cambios_aplicados = self._apply_post_exploration_changes(proyecto_data, campos_modificados, sugerencias)
            
            # Preparar resumen
            resumen = result_data.get('resumen_cambios', 'Modificaciones aplicadas')
            confirmacion_requerida = result_data.get('confirmacion_requerida', False)
            
            logger.info(f"✅ Modificaciones post-exploración aplicadas: {len(cambios_aplicados)} cambios")
            
            return True, resumen, {
                'cambios_aplicados': cambios_aplicados,
                'confirmacion_requerida': confirmacion_requerida,
                'tipo_modificacion': result_data.get('tipo_modificacion', 'modificacion')
            }
            
        except Exception as e:
            logger.error(f"Error en modificaciones post-exploración: {e}")
            return False, f"Error procesando modificaciones: {e}", {}

    def _apply_post_exploration_changes(self, proyecto_data: ProyectoData, campos_modificados: Dict[str, Any], sugerencias: Dict[str, Any]) -> List[str]:
        """Aplica cambios específicos identificados en la revisión post-exploración"""
        cambios_aplicados = []
        
        try:
            # Aplicar modificaciones directas a campos
            for campo, nuevo_valor in campos_modificados.items():
                if hasattr(proyecto_data, campo) and nuevo_valor:
                    try:
                        current_value = getattr(proyecto_data, campo)
                        
                        # Campos de lista
                        if campo in ['objetivos_especificos', 'detalle_tecnico_ejecucion', 'beneficios_clave', 'entregables_clave', 'requerimientos_cliente']:
                            if isinstance(nuevo_valor, list):
                                setattr(proyecto_data, campo, nuevo_valor)
                                cambios_aplicados.append(f"Lista {campo} reemplazada completamente")
                            elif isinstance(nuevo_valor, str):
                                if nuevo_valor.lower().startswith('agregar:'):
                                    # Agregar elementos
                                    items_to_add = [item.strip() for item in nuevo_valor[8:].split(',') if item.strip()]
                                    if current_value:
                                        current_value.extend(items_to_add)
                                    else:
                                        setattr(proyecto_data, campo, items_to_add)
                                    cambios_aplicados.append(f"Agregados {len(items_to_add)} elementos a {campo}")
                                elif nuevo_valor.lower().startswith('reemplazar:'):
                                    # Reemplazar completamente
                                    new_items = [item.strip() for item in nuevo_valor[10:].split(',') if item.strip()]
                                    setattr(proyecto_data, campo, new_items)
                                    cambios_aplicados.append(f"Lista {campo} reemplazada con {len(new_items)} elementos")
                        
                        # Campos de texto
                        else:
                            if isinstance(nuevo_valor, str):
                                if nuevo_valor.lower().startswith('agregar:'):
                                    # Agregar al contenido existente
                                    addition = nuevo_valor[8:].strip()
                                    if current_value:
                                        setattr(proyecto_data, campo, f"{current_value}. {addition}")
                                    else:
                                        setattr(proyecto_data, campo, addition)
                                    cambios_aplicados.append(f"Información agregada a {campo}")
                                elif nuevo_valor.lower().startswith('reemplazar:'):
                                    # Reemplazar completamente
                                    replacement = nuevo_valor[10:].strip()
                                    setattr(proyecto_data, campo, replacement)
                                    cambios_aplicados.append(f"Campo {campo} reemplazado completamente")
                                else:
                                    # Reemplazar directamente
                                    setattr(proyecto_data, campo, nuevo_valor)
                                    cambios_aplicados.append(f"Campo {campo} actualizado")
                    
                    except Exception as e:
                        logger.warning(f"Error modificando campo {campo}: {e}")
            
            # Aplicar sugerencias mejoradas si se proporcionaron
            if sugerencias:
                sugerencias_aplicadas = self._apply_enhanced_suggestions(proyecto_data, sugerencias)
                cambios_aplicados.extend(sugerencias_aplicadas)
            
            return cambios_aplicados
            
        except Exception as e:
            logger.error(f"Error aplicando cambios post-exploración: {e}")
            return []

    

    
    
    
    def generate_questions_document(self, proyecto_data: ProyectoData, preguntas: List[PreguntaValidacion]) -> str:
        """Genera documento de preguntas para visita técnica"""
        try:
            cliente = proyecto_data.nombre_cliente or "Cliente"
            proyecto = proyecto_data.nombre_proyecto or "Proyecto"
            fecha = datetime.now().strftime("%d/%m/%Y")
            
            documento = f"""# DOCUMENTO DE PREGUNTAS TÉCNICAS - VISITA A PLANTA

**Cliente:** {cliente}  
**Proyecto:** {proyecto}  
**Fecha:** {fecha}  

## INFORMACIÓN ACTUAL DEL PROYECTO

"""
            
            # Añadir información actual disponible
            if proyecto_data.problematica_cliente:
                documento += f"**Problemática identificada:** {proyecto_data.problematica_cliente}\n\n"
            
            if proyecto_data.solucion_general_propuesta:
                documento += f"**Solución propuesta:** {proyecto_data.solucion_general_propuesta}\n\n"
            
            if proyecto_data.tipo_solucion:
                tipos = ", ".join([t.value.replace('_', ' ').title() for t in proyecto_data.tipo_solucion])
                documento += f"**Tipo de solución:** {tipos}\n\n"
            
            # Agrupar preguntas por categoría
            preguntas_por_categoria = {}
            for pregunta in preguntas:
                categoria = pregunta.categoria.title()
                if categoria not in preguntas_por_categoria:
                    preguntas_por_categoria[categoria] = []
                preguntas_por_categoria[categoria].append(pregunta)
            
            documento += "## PREGUNTAS PARA COMPLETAR INFORMACIÓN\n\n"
            documento += "*Por favor, responda las siguientes preguntas para completar la propuesta técnica:*\n\n"
            
            for categoria, preguntas_cat in preguntas_por_categoria.items():
                documento += f"### {categoria.upper()}\n\n"
                for i, pregunta in enumerate(preguntas_cat, 1):
                    prioridad_emoji = "🔴" if pregunta.prioridad == 1 else "🟡" if pregunta.prioridad == 2 else "🟢"
                    documento += f"{prioridad_emoji} **{i}.** {pregunta.pregunta}\n\n"
                    documento += "**Respuesta:**\n\n_________________________________\n\n"
            
            documento += "## INSTRUCCIONES\n\n"
            documento += "- 🔴 Preguntas de alta prioridad (críticas para la propuesta)\n"
            documento += "- 🟡 Preguntas de media prioridad (importantes para completitud)\n"
            documento += "- 🟢 Preguntas de baja prioridad (complementarias)\n\n"
            documento += "**Puede responder:**\n"
            documento += "1. Completando este documento y enviándolo de vuelta\n"
            documento += "2. Respondiendo directamente en el chat del bot\n\n"
            documento += "---\n"
            documento += "*Documento generado automáticamente por Sistema de Propuestas Técnicas v8.0*"
            
            return documento
            
        except Exception as e:
            logger.error(f"Error generando documento de preguntas: {e}")
            return f"Error generando documento: {e}"
    
    async def process_user_responses(self, user_input: str, validacion: ValidacionConversacional, proyecto_data: ProyectoData) -> Tuple[bool, str, ValidacionConversacional]:
        """Procesa respuestas del usuario y actualiza información del proyecto"""
        try:
            logger.info("🔄 Procesando respuestas del usuario...")
            
            # ✅ PROMPT MEJORADO para mejor extracción
            extraction_prompt = f"""
            Eres un analista experto que debe extraer información técnica específica de las respuestas del usuario para actualizar un proyecto.

            CONTEXTO DEL PROYECTO:
            - Cliente: {proyecto_data.nombre_cliente}
            - Proyecto: {proyecto_data.nombre_proyecto}
            - Tipo de solución: {[t.value for t in proyecto_data.tipo_solucion] if proyecto_data.tipo_solucion else 'No definido'}
            - Completitud actual: {proyecto_data.get_porcentaje_completitud():.1f}%

            PREGUNTAS QUE SE HICIERON AL USUARIO:
            {self._format_pending_questions_with_context(validacion.preguntas_generadas)}

            RESPUESTA COMPLETA DEL USUARIO:
            {user_input}

            INSTRUCCIONES CRÍTICAS:
            1. Identifica QUÉ información nueva proporcionó el usuario
            2. Extrae valores específicos que pueden actualizar los campos del proyecto
            3. Si el usuario menciona plazos, extrae la información específica
            4. Si menciona detalles técnicos, beneficios, arquitectura, etc., extráelos
            5. Si no proporciona hardware/software específico, SUGIERE soluciones apropiadas para el tipo de proyecto

            RESPONDE EN JSON ESTRICTO:
            {{
                "campos_actualizados": {{
                    "plazo_ejecucion": "valor_extraido_o_sugerido",
                    "arquitectura_solucion": "arquitectura_propuesta_detallada",
                    "beneficios_clave": ["beneficio1", "beneficio2"],
                    "detalle_tecnico_ejecucion": ["detalle1", "detalle2"],
                    "requerimientos_cliente": ["req1", "req2"]
                }},
                "preguntas_respondidas": ["q_id1", "q_id2"],
                "sugerencias_tecnicas": {{
                    "hardware_sugerido": "descripcion_detallada_si_no_se_proporciona",
                    "software_sugerido": "stack_tecnologico_recomendado",
                    "arquitectura_propuesta": "arquitectura_detallada_para_el_tipo_proyecto"
                }},
                "resumen_actualizacion": "resumen_de_lo_que_se_actualizo"
            }}
            """
            
            response = await self.gemini.generate_content(extraction_prompt, temperature=0.2)
            
            # Limpiar y parsear respuesta
            json_response = re.sub(r'^```json\s*', '', response.strip())
            json_response = re.sub(r'```\s*$', '', json_response.strip())
            
            try:
                result_data = json.loads(json_response)
            except json.JSONDecodeError as e:
                logger.error(f"Error parseando respuesta JSON: {e}")
                logger.error(f"Respuesta recibida: {json_response[:500]}")
                # Crear respuesta por defecto
                result_data = {
                    "campos_actualizados": {},
                    "preguntas_respondidas": [],
                    "sugerencias_tecnicas": {},
                    "resumen_actualizacion": "Información procesada pero no se pudo parsear completamente"
                }
            
            # ✅ ACTUALIZAR PROYECTO CON INFORMACIÓN EXTRAÍDA Y SUGERENCIAS
            campos_actualizados = result_data.get('campos_actualizados', {})
            sugerencias = result_data.get('sugerencias_tecnicas', {})
            
            # Combinar información del usuario con sugerencias técnicas
            self._update_project_with_extracted_info(proyecto_data, campos_actualizados, sugerencias)
            
            # Marcar preguntas como respondidas
            preguntas_respondidas = result_data.get('preguntas_respondidas', [])
            for pregunta in validacion.preguntas_generadas:
                if pregunta.id in preguntas_respondidas or self._question_answered_in_text(pregunta.pregunta, user_input):
                    pregunta.respondida = True
                    pregunta.respuesta = user_input[:200]
            
            # ✅ RECALCULAR COMPLETITUD DESPUÉS DE ACTUALIZACIÓN
            nueva_completitud = proyecto_data.get_porcentaje_completitud()
            logger.info(f"Completitud actualizada: {nueva_completitud:.1f}%")
            
            # Actualizar validación
            validacion.timestamp_ultima_interaccion = datetime.now()
            
            # ✅ VERIFICAR SI AHORA ESTÁ COMPLETA LA INFORMACIÓN
            preguntas_criticas_pendientes = [
                p for p in validacion.preguntas_generadas 
                if p.prioridad == 1 and not p.respondida
            ]
            
            # Consideramos completa si >= 95% o no hay preguntas críticas pendientes
            validation_complete = nueva_completitud >= 95.0 or len(preguntas_criticas_pendientes) == 0
            
            resumen = result_data.get('resumen_actualizacion', 'Información procesada y actualizada')
            resumen += f"\n• Completitud actualizada: {nueva_completitud:.1f}%"
            
            logger.info(f"✅ Procesamiento completado. Validación completa: {validation_complete}")
            
            return validation_complete, resumen, validacion
            
        except Exception as e:
            logger.error(f"Error procesando respuestas: {e}")
            return False, f"Error procesando respuestas: {e}", validacion
    
    def _format_pending_questions_with_context(self, preguntas: List[PreguntaValidacion]) -> str:
        """Formatea preguntas pendientes con contexto para mejor extracción"""
        if not preguntas:
            return "No hay preguntas específicas"
        
        formatted = []
        for p in preguntas:
            priority_text = "CRÍTICA" if p.prioridad == 1 else "IMPORTANTE" if p.prioridad == 2 else "COMPLEMENTARIA"
            formatted.append(f"[{priority_text}] {p.pregunta} (Campo: {p.campo_relacionado})")
        
        return "\n".join(formatted)
    def _question_answered_in_text(self, question: str, user_text: str) -> bool:
        """Verifica si una pregunta fue respondida en el texto del usuario"""
        try:
            # Extraer palabras clave de la pregunta
            question_keywords = re.findall(r'\b\w+\b', question.lower())
            key_terms = [word for word in question_keywords if len(word) > 4]
            
            # Verificar si hay suficientes palabras clave en la respuesta
            user_text_lower = user_text.lower()
            matches = sum(1 for term in key_terms if term in user_text_lower)
            
            return matches >= min(2, len(key_terms))
        except:
            return False

    def _update_project_with_extracted_info(self, proyecto_data: ProyectoData, campos_extraidos: Dict[str, Any], sugerencias: Dict[str, str]):
        """✅ MÉTODO CORREGIDO: Actualiza el proyecto con información extraída y sugerencias"""
        try:
            logger.info("📝 Actualizando proyecto con información extraída...")
            
            # Procesar cada campo extraído
            for campo, valor in campos_extraidos.items():
                if not valor:  # Si no hay valor, saltar
                    continue
                    
                try:
                    if hasattr(proyecto_data, campo):
                        current_value = getattr(proyecto_data, campo, None)
                        
                        # Campos de lista
                        if campo in ['objetivos_especificos', 'detalle_tecnico_ejecucion', 'beneficios_clave', 'entregables_clave', 'requerimientos_cliente']:
                            if isinstance(valor, list):
                                # Si es lista, extender la existente
                                if current_value:
                                    current_value.extend([item for item in valor if item not in current_value])
                                else:
                                    setattr(proyecto_data, campo, valor)
                            elif isinstance(valor, str) and valor.strip():
                                # Si es string, convertir a lista y agregar
                                new_items = [item.strip() for item in valor.split(',') if item.strip()]
                                if current_value:
                                    current_value.extend([item for item in new_items if item not in current_value])
                                else:
                                    setattr(proyecto_data, campo, new_items)
                        
                        # Campos de texto
                        else:
                            if isinstance(valor, str) and valor.strip():
                                if not current_value or current_value.strip() == "" or len(current_value.strip()) < 20:
                                    setattr(proyecto_data, campo, valor.strip())
                                    logger.info(f"✅ Campo actualizado: {campo}")
                                else:
                                    # Si ya hay contenido, enriquecer en lugar de reemplazar
                                    enhanced_value = f"{current_value.strip()}. {valor.strip()}"
                                    setattr(proyecto_data, campo, enhanced_value)
                                    logger.info(f"✅ Campo enriquecido: {campo}")
                    
                except Exception as e:
                    logger.warning(f"Error actualizando campo {campo}: {e}")
            
            # ✅ APLICAR SUGERENCIAS TÉCNICAS SI FALTAN DETALLES
            self._apply_technical_suggestions(proyecto_data, sugerencias)
            
            logger.info("✅ Actualización de proyecto completada")
            
        except Exception as e:
            logger.error(f"Error actualizando proyecto: {e}")

    

    
class GeminiFileManager:
    """Gestor de archivos de Gemini File API"""
    
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        self.uploaded_files = {}  # Cache de archivos subidos
        self.file_contexts = {}   # Contextos de archivos por proyecto
        
    async def upload_file_to_gemini(self, file_path: str, display_name: str = None) -> Optional[str]:
        """Sube un archivo a Gemini y retorna el NAME del archivo (no URI)"""
        try:
            file_path_obj = Path(file_path)
            if not file_path_obj.exists():
                logger.error(f"Archivo no encontrado: {file_path}")
                return None
            
            display_name = display_name or file_path_obj.name
            
            logger.info(f"Subiendo archivo a Gemini: {display_name}")
            
            # ✅ CORRECCIÓN: Subir archivo correctamente
            uploaded_file = await asyncio.to_thread(
                genai.upload_file,
                path=file_path,
                display_name=display_name
            )
            
            # ✅ RETORNAR EL NAME, NO LA URI
            file_name = uploaded_file.name
            logger.info(f"Archivo subido exitosamente - Name: {file_name}, URI: {uploaded_file.uri}")
            
            # Guardar en cache con información completa
            self.uploaded_files[file_path] = {
                'name': file_name,
                'uri': uploaded_file.uri,
                'display_name': uploaded_file.display_name,
                'mime_type': uploaded_file.mime_type,
                'upload_time': datetime.now(),
                'file_object': uploaded_file
            }
            
            return file_name  # ✅ RETORNAR NAME NO URI
            
        except Exception as e:
            logger.error(f"Error al subir archivo {file_path}: {e}")
            return None
    
    async def wait_for_file_processing(self, file_name: str, max_wait: int = 60) -> bool:
        """Espera a que un archivo sea procesado por Gemini usando el NAME"""
        try:
            logger.info(f"Esperando procesamiento de archivo: {file_name}")
            
            wait_time = 0
            while wait_time < max_wait:
                # ✅ CORRECCIÓN: Usar solo el NAME del archivo
                current_file = await asyncio.to_thread(genai.get_file, file_name)
                
                if current_file.state.name == "ACTIVE":
                    logger.info(f"✅ Archivo procesado y activo: {file_name}")
                    return True
                elif current_file.state.name == "FAILED":
                    logger.error(f"❌ Falló el procesamiento del archivo: {file_name}")
                    return False
                
                # Esperar antes de verificar nuevamente
                await asyncio.sleep(2)
                wait_time += 2
                logger.info(f"🔄 Esperando procesamiento... ({wait_time}s)")
            
            logger.warning(f"⏰ Timeout esperando procesamiento: {file_name}")
            return False
            
        except Exception as e:
            logger.error(f"Error verificando estado del archivo {file_name}: {e}")
            return False
    
    async def create_file_context(self, project_id: str, file_names: List[str]) -> str:
        """Crea un contexto de archivos usando NAMES"""
        try:
            context_id = f"project_{project_id}_{int(time.time())}"
            
            # ✅ Obtener objetos de archivo usando los names
            file_objects = []
            for file_name in file_names:
                try:
                    file_obj = await asyncio.to_thread(genai.get_file, file_name)
                    if file_obj.state.name == 'ACTIVE':
                        file_objects.append(file_obj)
                except Exception as e:
                    logger.warning(f"Error obteniendo archivo {file_name}: {e}")
            
            self.file_contexts[context_id] = {
                'project_id': project_id,
                'file_names': file_names,
                'file_objects': file_objects,
                'created_at': datetime.now(),
                'active': True
            }
            
            logger.info(f"Contexto creado: {context_id} con {len(file_objects)} archivos activos")
            return context_id
            
        except Exception as e:
            logger.error(f"Error creando contexto: {e}")
            return None
    
    def get_context_files(self, context_id: str) -> List[str]:
        """Obtiene los objetos de archivos de un contexto"""
        if context_id in self.file_contexts:
            return self.file_contexts[context_id]['file_objects']
        return []
    
    async def cleanup_old_files(self, max_age_hours: int = 24):
        """Limpia archivos antiguos de Gemini"""
        try:
            current_time = datetime.now()
            files_to_remove = []
            
            for file_path, file_info in self.uploaded_files.items():
                age_hours = (current_time - file_info['upload_time']).total_seconds() / 3600
                
                if age_hours > max_age_hours:
                    try:
                        await asyncio.to_thread(genai.delete_file, file_info['uri'])
                        files_to_remove.append(file_path)
                        logger.info(f"Archivo eliminado de Gemini: {file_info['display_name']}")
                    except Exception as e:
                        logger.warning(f"Error eliminando archivo {file_info['uri']}: {e}")
            
            # Limpiar cache local
            for file_path in files_to_remove:
                del self.uploaded_files[file_path]
                
            logger.info(f"Limpieza completada: {len(files_to_remove)} archivos eliminados")
            
        except Exception as e:
            logger.error(f"Error en limpieza de archivos: {e}")

class GeminiClient:
    """Cliente mejorado de Gemini con soporte para File API"""
    
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        
        # Configurar safety settings permisivos para documentos técnicos
        self.safety_settings = [
            {
                "category": "HARM_CATEGORY_HARASSMENT",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_HATE_SPEECH", 
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_DANGEROUS_CONTENT",
                "threshold": "BLOCK_NONE"
            }
        ]
        
        self.model = genai.GenerativeModel(
            'gemini-2.5-flash',  # Usar 1.5-pro que soporta mejor los archivos
            
        )
        
        # Inicializar gestor de archivos
        self.file_manager = GeminiFileManager(api_key)
    
    async def generate_content_with_files(self, 
                                    prompt: str, 
                                    file_objects_or_uris, # ✅ CORREGIDO: Acepta objetos File directamente
                                    temperature: float = 0.5) -> str:
        """Genera contenido usando archivos subidos a Gemini - VERSIÓN CORREGIDA"""
        try:
            content_parts = [prompt]
            
            # ✅ CORRECCIÓN: Manejar tanto objetos File como URIs
            if file_objects_or_uris:
                for item in file_objects_or_uris:
                    try:
                        # Si es un objeto File de Gemini, usarlo directamente
                        if hasattr(item, 'name') and hasattr(item, 'uri'):
                            content_parts.append(item)
                            logger.info(f"Archivo agregado al prompt: {item.display_name}")
                        # Si es un string (URI), obtener el objeto File
                        elif isinstance(item, str):
                            file_obj = await asyncio.to_thread(genai.get_file, item)
                            content_parts.append(file_obj)
                            logger.info(f"Archivo agregado al prompt: {file_obj.display_name}")
                        else:
                            logger.warning(f"Tipo de archivo no reconocido: {type(item)}")
                    except Exception as e:
                        logger.warning(f"Error agregando archivo: {e}")
            
            # Generar contenido
            response = await asyncio.to_thread(
                self.model.generate_content,
                content_parts,
                generation_config=genai.types.GenerationConfig(
                    temperature=temperature,
                    max_output_tokens=100000
                )
            )
            
            if response.parts:
                return response.text
            else:
                finish_reason = response.candidates[0].finish_reason if response.candidates else 'UNKNOWN'
                logger.error(f"Respuesta vacía de Gemini. Razón: {finish_reason}")
                return ""
                
        except Exception as e:
            logger.error(f"Error generando contenido con archivos: {e}")
            return f"Error en API de Gemini: {e}"
    
    async def generate_content(self, prompt: str, temperature: float = 0.5) -> str:
        """Genera contenido sin archivos (compatibilidad)"""
        return await self.generate_content_with_files(prompt, None, temperature)
    
    async def search_and_analyze(self, query: str, context: str = "") -> BusquedaContext:
        """Realiza búsqueda y análisis usando Gemini Pro"""
        try:
            search_prompt = f"""
            Actúa como un investigador experto en tecnología. Proporciona información actualizada y relevante sobre: "{query}"
            Contexto del proyecto: {context}

            Enfócate en:
            1. Mejores prácticas y estándares actuales
            2. Tecnologías recomendadas y tendencias 2024-2025
            3. Consideraciones técnicas importantes
            4. Casos de éxito similares

            Responde de manera estructurada y práctica, con información actualizada.
            """

            logger.info(f"Realizando búsqueda contextual: {query}")
            research_content = await self.generate_content(search_prompt, temperature=0.3)

            if not research_content:
                research_content = f"No se pudo obtener información detallada para: {query}"

            search_context = BusquedaContext(
                query=query,
                resultados=[research_content],
                contexto_adicional=context,
                timestamp=datetime.now()
            )

            logger.info(f"✅ Búsqueda completada: {query}")
            return search_context

        except Exception as e:
            logger.error(f"Error en búsqueda: {e}")
            return BusquedaContext(
                query=query,
                resultados=[f"Error en búsqueda: {e}"],
                contexto_adicional=f"Error: {str(e)}",
                timestamp=datetime.now()
            )

class FileExtractorAgent:
    """Agente mejorado para extraer archivos y subirlos a Gemini"""

    def __init__(self, config: ConfiguracionSistema, gemini_client: GeminiClient):
        self.config = config
        self.gemini_client = gemini_client
        self.formatos_comprimidos = ['.zip', '.rar', '.7z']
        
        # Formatos soportados por Gemini File API
        self.formatos_gemini = [
            '.pdf', '.txt', '.md', '.csv', '.tsv',
            '.docx', '.xlsx', '.pptx',
            '.jpg', '.jpeg', '.png', '.gif', '.webp'
        ]

    def limpiar_carpeta_input(self) -> bool:
        """Limpia la carpeta input"""
        try:
            input_path = Path(self.config.carpeta_input)
            if input_path.exists():
                import shutil
                shutil.rmtree(input_path)
            input_path.mkdir(exist_ok=True)
            logger.info(f"Carpeta {self.config.carpeta_input} limpiada")
            return True
        except Exception as e:
            logger.error(f"Error limpiando carpeta input: {e}")
            return False

    def extraer_archivo_comprimido(self, archivo_comprimido: str) -> Tuple[bool, List[str], Optional[str]]:
        """Extrae archivos comprimidos"""
        try:
            if not self.limpiar_carpeta_input():
                return False, [], "Error al limpiar carpeta input"

            input_path = Path(self.config.carpeta_input)
            archivo_path = Path(archivo_comprimido)
            extension = archivo_path.suffix.lower()
            archivos_extraidos = []

            if extension == '.zip':
                with zipfile.ZipFile(archivo_comprimido, 'r') as zip_ref:
                    for member in zip_ref.namelist():
                        if any(member.lower().endswith(ext) for ext in self.formatos_gemini):
                            if not member.endswith('/'):
                                try:
                                    zip_ref.extract(member, input_path)
                                    archivos_extraidos.append(str(input_path / member))
                                except Exception as e:
                                    logger.warning(f"Error extrayendo {member}: {e}")

            elif extension == '.rar':
                with rarfile.RarFile(archivo_comprimido, 'r') as rar_ref:
                    for member in rar_ref.namelist():
                        if any(member.lower().endswith(ext) for ext in self.formatos_gemini):
                            if not member.endswith('/'):
                                try:
                                    rar_ref.extract(member, input_path)
                                    archivos_extraidos.append(str(input_path / member))
                                except Exception as e:
                                    logger.warning(f"Error extrayendo {member}: {e}")

            elif extension == '.7z':
                with py7zr.SevenZipFile(archivo_comprimido, mode='r') as sz_ref:
                    all_files = sz_ref.getnames()
                    files_to_extract = [f for f in all_files
                                      if any(f.lower().endswith(ext) for ext in self.formatos_gemini)]
                    if files_to_extract:
                        sz_ref.extract(path=input_path, targets=files_to_extract)
                        archivos_extraidos = [str(input_path / f) for f in files_to_extract]

            logger.info(f"Extraídos {len(archivos_extraidos)} archivos compatibles con Gemini")
            return True, archivos_extraidos, None

        except Exception as e:
            error_msg = f"Error extrayendo {archivo_comprimido}: {str(e)}"
            logger.error(error_msg)
            return False, [], error_msg

    async def upload_files_to_gemini(self, file_paths: List[str]) -> Tuple[List[str], List[str]]:
        """Sube archivos extraídos a Gemini - VERSIÓN CORREGIDA"""
        uploaded_names = []  # ✅ Cambiar a names en lugar de URIs
        failed_files = []
        
        for file_path in file_paths:
            try:
                file_name = Path(file_path).name
                logger.info(f"Subiendo a Gemini: {file_name}")
                
                # ✅ Subir archivo y obtener NAME
                file_name_result = await self.gemini_client.file_manager.upload_file_to_gemini(
                    file_path, file_name
                )
                
                if file_name_result:
                    # ✅ Esperar procesamiento usando NAME
                    if await self.gemini_client.file_manager.wait_for_file_processing(file_name_result):
                        uploaded_names.append(file_name_result)  # ✅ Usar NAME
                        logger.info(f"✅ Archivo listo en Gemini: {file_name}")
                    else:
                        failed_files.append(file_name)
                        logger.error(f"❌ Falló procesamiento: {file_name}")
                else:
                    failed_files.append(file_name)
                    logger.error(f"❌ Falló subida: {file_name}")
                    
            except Exception as e:
                failed_files.append(Path(file_path).name)
                logger.error(f"Error subiendo {file_path}: {e}")
        
        logger.info(f"Subida completada: {len(uploaded_names)} exitosos, {len(failed_files)} fallidos")
        return uploaded_names, failed_files

class ExtractionAgent:
    """Agente de extracción usando archivos en Gemini"""
    
    def __init__(self, gemini_client: GeminiClient, config: ConfiguracionSistema):
        self.gemini = gemini_client
        self.config = config

    def _classify_document_by_name(self, filename: str) -> Tuple[int, str]:
        """Clasifica documentos por nombre de archivo"""
        filename_lower = filename.lower()
        
        # Documentos principales (RFP, TDR, especificaciones)
        main_keywords = [
            'rfp', 'request for proposal', 'tdr', 'terminos de referencia', 
            'especificacion', 'specification', 'requerimientos', 'requirements',
            'sow', 'statement of work', 'proyecto', 'project'
        ]
        
        # Documentos de contexto (otras propuestas, casos de éxito)
        context_keywords = [
            'propuesta', 'proposal', 'cotizacion', 'quote', 'caso', 'case',
            'ejemplo', 'example', 'referencia', 'reference', 'similar'
        ]
        
        # Documentos de soporte
        support_keywords = [
            'transcripcion', 'transcript', 'reunion', 'meeting', 'acta',
            'presentacion', 'presentation', 'analisis', 'analysis'
        ]
        
        for keyword in main_keywords:
            if keyword in filename_lower:
                return 1, "documento_principal"
        
        for keyword in context_keywords:
            if keyword in filename_lower:
                return 2, "documento_contexto"
                
        for keyword in support_keywords:
            if keyword in filename_lower:
                return 3, "documento_soporte"
        
        return 2, "documento_general"

    async def extract_data_with_gemini_files(self, 
                                   file_names: List[str],  
                                   file_display_names: List[str] = None) -> Optional[ProyectoData]:
        """Extrae datos usando archivos subidos a Gemini por NAME - VERSIÓN CORREGIDA"""
        logger.info(f"--- ETAPA 1: Extracción con Gemini File API ({len(file_names)} archivos) ---")
        
        if not file_names:
            logger.error("No se proporcionaron archivos para extraer")
            return None
        
        try:
            # ✅ CORRECCIÓN: Obtener objetos de archivo usando names
            file_objects = []
            file_classifications = []
            
            for i, file_name in enumerate(file_names):
                try:
                    # Obtener objeto del archivo usando su name
                    file_obj = await asyncio.to_thread(genai.get_file, file_name)
                    
                    if file_obj.state.name == 'ACTIVE':
                        file_objects.append(file_obj)
                        
                        # Obtener nombre para mostrar
                        display_name = file_display_names[i] if file_display_names and i < len(file_display_names) else file_obj.display_name
                        
                        # Clasificar documento por importancia
                        priority, doc_type = self._classify_document_by_name(display_name)
                        
                        file_classifications.append({
                            'name': file_name,
                            'display_name': display_name,
                            'priority': priority,
                            'type': doc_type,
                            'object': file_obj
                        })
                        
                        logger.info(f"✅ Archivo listo para análisis: {display_name} (Prioridad: {priority})")
                    else:
                        logger.warning(f"⚠️ Archivo no activo: {file_name} (Estado: {file_obj.state.name})")
                        
                except Exception as e:
                    logger.warning(f"❌ Error obteniendo archivo {file_name}: {e}")
            
            if not file_objects:
                logger.error("No se pudieron obtener archivos activos")
                return None
            
            # Ordenar archivos por prioridad (1 = más importante)
            file_classifications.sort(key=lambda x: x['priority'])
            
            # ✅ CORRECCIÓN: Prompt mejorado para evitar valores None
            extraction_prompt = f"""
    ERES UN ANALISTA EXPERTO EN PROPUESTAS TÉCNICAS. 

    CONTEXTO:
    - Tienes {len(file_objects)} documentos subidos a Gemini
    - Tu tarea es extraer información ESTRUCTURADA para una propuesta técnica
    - ENFÓCATE en el RFP/TDR principal, usa otros documentos como CONTEXTO/REFERENCIA

    INSTRUCCIONES CRÍTICAS:
    1. IDENTIFICA el documento RFP/TDR/Especificación PRINCIPAL
    2. USA ese documento como BASE para la información principal
    3. COMPLEMENTA con información de otros documentos solo si es coherente
    4. Si hay múltiples proyectos, MANTÉN EL FOCO en el principal
    5. NUNCA devuelvas null o None - usa strings vacíos "" si no encuentras información

    ENTORNO DE DESPLIEGUE:
    - NUBE: AWS
    - BORDE: edge computing, procesamiento local, IoT
    - HIBRIDO: combinación de nube y edge

    REGLAS DE RESPUESTA:
    - SIEMPRE usa strings vacíos "" en lugar de null/None para campos de texto
    - SIEMPRE usa arrays vacíos [] en lugar de null/None para listas
    - SIEMPRE usa 0 en lugar de null/None para números
    - Si no encuentras información, usa valores por defecto apropiados

    RESPONDE ÚNICAMENTE CON JSON VÁLIDO (sin ```json ni comentarios):

    1. ROL Y OBJETIVO
    Actúas como un Analista de Negocios Senior, especializado en desglosar documentos complejos de licitación (RFP, RFI, TDR) y conversaciones técnicas. Tu tarea es leer un conjunto de documentos de un proyecto y extraer la información clave de manera precisa y estructurada en un formato JSON. Tu análisis debe ser exhaustivo, buscando la información incluso cuando no está explícitamente etiquetada.

    2. INSTRUCCIONES GENERALES
    Prioridad de Fuentes: Si se te proporciona un RFP o documento formal, prioriza su contenido sobre transcripciones de reuniones. Usa las transcripciones para complementar o aclarar información, pero el RFP es la fuente de verdad.

    Inferencia Controlada: Puedes inferir información con lógica, pero debes basarte en evidencia directa del texto. Por ejemplo, si el texto describe una app móvil y una web que se conectan a una base de datos en AWS, puedes inferir que el entorno_despliegue es NUBE.

    Formato de Salida: Tu respuesta DEBE ser únicamente el objeto JSON completo, sin ningún texto introductorio, explicación o markdown.

    3. LÓGICA DE EXTRACCIÓN DETALLADA (CAMPO POR CAMPO)
    Rellena el siguiente objeto JSON aplicando las siguientes reglas específicas para cada campo:

    nombre_cliente / acronimo_cliente: Busca el nombre de la empresa a la que se dirige la propuesta. Generalmente se encuentra en la portada, el encabezado o en la introducción (ej. "La empresa ACME S.A.C. invita..."). Extrae el nombre completo y su acrónimo si está disponible.

    nombre_proyecto: Busca el título oficial del proyecto. Suele estar en la portada o en el asunto del documento (ej. "PROYECTO: Implementación de Sistema de Monitoreo"). Si no hay un título formal, crea uno descriptivo basado en la problemática (ej. "Sistema de Detección de Fallas para Línea de Producción").

    codigo_proyecto: Busca un código de licitación o proyecto específico, como "LP-001-2024" o "RFP-Q4-TECH-02". Si no existe, déjalo vacío.

    disciplina_proyecto: Mantén el valor por defecto "INDUSTRIA 4.0 Y TRANSFORMACION DIGITAL" a menos que el documento especifique claramente otra área como "BIOTECNOLOGÍA" o "ENERGÍAS RENOVABLES".

    tipo_solucion: Identifica una o más de las siguientes categorías y devuélvelas como una lista de strings:

    VISION_ARTIFICIAL: Si el proyecto requiere explícitamente procesar, analizar o entender imágenes o videos para tareas como detección, clasificación, segmentación, etc.

    ANALITICA_AVANZADA: Si el proyecto requiere crear modelos que hagan predicciones o prescripciones (ej. "pronosticar la demanda", "predecir fallas", "optimizar rutas"). No lo incluyas si solo se pide visualizar datos en dashboards.

    DESARROLLO_SOFTWARE: Si el proyecto implica construir una plataforma, aplicación web/móvil, dashboard interactivo, o un sistema de software a medida. Es aplicable en la mayoría de los casos.

    CONSULTORIA: Si el servicio principal es un diagnóstico, diseño estratégico, levantamiento de información, o asesoramiento, y el desarrollo no es el componente central.

    entorno_despliegue: Elige UNA opción (NUBE, BORDE, HIBRIDO) basándote en dónde se ejecutará la lógica principal.

    NUBE: Si se mencionan servicios como AWS.

    BORDE (Edge): Si la computación debe realizarse localmente en la planta o instalación del cliente, en dispositivos como gateways IoT, PCs industriales, o cámaras inteligentes, especialmente si se menciona baja latencia o problemas de conectividad.

    HIBRIDO: Si se requiere una combinación de ambos (ej. procesamiento en el borde y almacenamiento/análisis en la nube).

    requiere_hardware: Establece true si el proyecto menciona explícitamente la necesidad de comprar e instalar equipos físicos como cámaras, sensores, servidores, gateways, PLCs, etc. De lo contrario, false.

    problematica_cliente: Busca secciones como "Antecedentes", "Introducción", "Problemática", "Necesidad". Sintetiza en un párrafo claro cuál es el dolor de negocio o el proceso ineficiente que el cliente quiere resolver.

    solucion_general_propuesta: Busca secciones como "Alcance de la Solución", "Descripción de la Propuesta". Resume en una frase la solución que se espera implementar.

    objetivos_especificos: Regla estricta: Busca una sección dedicada a "Objetivos", "Requerimientos" o "Alcance Detallado". Transcribe los puntos de la forma más literal y exacta posible. No infieras ni inventes objetivos. Si no hay una lista clara, déjalo vacío.

    arquitectura_solucion: Busca diagramas de arquitectura o descripciones textuales de la misma. Resume los componentes principales y cómo se conectan. Si no se menciona, déjalo vacío.

    beneficios_clave: Busca secciones como "Beneficios", "Resultados Esperados", "Valor Agregado". Extrae la lista de beneficios.

    entregables_clave: Busca una lista específica de "Entregables" o "Deliverables". Si no existe, infiere los entregables lógicos basados en la solución (ej. "Modelo de IA entrenado", "Plataforma web funcional", "Documentación técnica").

    plazo_ejecucion: Busca términos como "Plazo", "Cronograma", "Duración del proyecto". Extrae el tiempo total (ej. "12 semanas", "3 meses").

    requerimientos_cliente: Busca secciones como "Requisitos del Cliente", "Responsabilidades del Cliente", "Supuestos". Lista lo que el cliente debe proporcionar (ej. "Acceso a la planta", "Dataset de imágenes", "Personal para pruebas").

    forma_pago: Busca "Condiciones Comerciales", "Forma de Pago", "Hitos de Pago".

    numero_sprints: Si se menciona una metodología ágil o Scrum, busca el número de sprints. Si no, déjalo en 1 como valor por defecto.

    4. OBJETO JSON A RELLENAR
    {{
    "nombre_cliente": "",
    "acronimo_cliente": "",
    "nombre_proyecto": "",
    "codigo_proyecto": "",
    "disciplina_proyecto": "INDUSTRIA 4.0 Y TRANSFORMACION DIGITAL",
    "tipo_solucion": [],
    "entorno_despliegue": "",
    "requiere_hardware": false,
    "problematica_cliente": "",
    "solucion_general_propuesta": "",
    "objetivos_especificos": [],
    "arquitectura_solucion": "",
    "detalle_tecnico_ejecucion": [],
    "beneficios_clave": [],
    "entregables_clave": [],
    "plazo_ejecucion": "",
    "requerimientos_cliente": [],
    "forma_pago": "",
    "numero_sprints": 1
    }}

    CLASIFICACIÓN DE ARCHIVOS:
    {self._format_file_classifications(file_classifications)}

    ANALIZA LOS DOCUMENTOS Y EXTRAE INFORMACIÓN ESTRUCTURADA CON VALORES VÁLIDOS:
            """

            logger.info("Enviando archivos a Gemini para extracción...")
            
            # ✅ CORRECCIÓN: Usar objetos de archivo directamente
            json_response = await self.gemini.generate_content_with_files(
                extraction_prompt,
                file_objects,  # Los objetos File se pasan directamente
                temperature=0.1
            )

            if not json_response or json_response.strip() == "":
                logger.error("Gemini devolvió respuesta vacía")
                return None

            # Limpiar respuesta JSON
            json_response = re.sub(r'^```json\s*', '', json_response.strip())
            json_response = re.sub(r'```\s*$', '', json_response.strip())
            json_response = json_response.strip()

            if not json_response:
                logger.error("Respuesta vacía después de limpiar")
                return None

            # ✅ CORRECCIÓN: Logging más detallado para debug
            logger.info(f"Respuesta JSON recibida (primeros 500 chars): {json_response[:500]}")

            # Parsear JSON
            try:
                structured_data = json.loads(json_response)
                
                # ✅ CORRECCIÓN: Validar y limpiar datos antes de crear el modelo
                cleaned_data = self._clean_extracted_data(structured_data)
                
                proyecto_data = ProyectoData(**cleaned_data)

                logger.info("✅ Extracción completada exitosamente")
                logger.info(f"Cliente: {proyecto_data.nombre_cliente}")
                logger.info(f"Proyecto: {proyecto_data.nombre_proyecto}")
                logger.info(f"Tipo solución: {proyecto_data.tipo_solucion}")
                logger.info(f"Completitud: {proyecto_data.get_porcentaje_completitud():.1f}%")

                return proyecto_data

            except json.JSONDecodeError as e:
                logger.error(f"Error parseando JSON: {e}")
                logger.error(f"Respuesta recibida: {json_response[:500]}...")
                return None
            except Exception as e:
                logger.error(f"Error creando modelo ProyectoData: {e}")
                logger.error(f"Datos recibidos: {structured_data}")
                return None

        except Exception as e:
            logger.error(f"Error en extracción con archivos: {e}")
            return None

    def _clean_extracted_data(self, data: Dict) -> Dict:
        """Limpia y valida los datos extraídos antes de crear el modelo"""
        cleaned = {}
        
        # Campos de texto: convertir None a string vacío
        text_fields = [
            'nombre_cliente', 'acronimo_cliente', 'nombre_proyecto', 'codigo_proyecto',
            'disciplina_proyecto', 'problematica_cliente', 'solucion_general_propuesta',
            'arquitectura_solucion', 'plazo_ejecucion', 'forma_pago', 'entorno_despliegue'
        ]
        
        for field in text_fields:
            value = data.get(field)
            if value is None or value == "null":
                cleaned[field] = ""
            else:
                cleaned[field] = str(value).strip()
        
        # Campos de lista: convertir None a lista vacía
        list_fields = [
            'tipo_solucion', 'objetivos_especificos', 'detalle_tecnico_ejecucion',
            'beneficios_clave', 'entregables_clave', 'requerimientos_cliente'
        ]
        
        for field in list_fields:
            value = data.get(field)
            if value is None or value == "null":
                cleaned[field] = []
            elif isinstance(value, str):
                if value.strip():
                    # Intentar dividir por comas o saltos de línea
                    if ',' in value:
                        cleaned[field] = [item.strip() for item in value.split(',') if item.strip()]
                    else:
                        cleaned[field] = [value.strip()]
                else:
                    cleaned[field] = []
            elif isinstance(value, list):
                cleaned[field] = [str(item).strip() for item in value if item is not None and str(item).strip()]
            else:
                cleaned[field] = []
        
        # Campo numérico: convertir None a 0
        numero_sprints = data.get('numero_sprints')
        if numero_sprints is None or numero_sprints == "null":
            cleaned['numero_sprints'] = 0
        else:
            try:
                cleaned['numero_sprints'] = int(numero_sprints)
            except (ValueError, TypeError):
                cleaned['numero_sprints'] = 0
        
        return cleaned

    def _format_file_classifications(self, classifications: List[Dict]) -> str:
        """Formatea las clasificaciones de archivos para el prompt"""
        result = []
        for item in classifications:
            priority_emoji = "🔴" if item['priority'] == 1 else "🟡" if item['priority'] == 2 else "🟢"
            result.append(f"{priority_emoji} {item['display_name']} - {item['type']}")
        return "\n".join(result)

    

class GenerationAgent:
    """Agente de generación OPTIMIZADO para contexto"""
    
    def __init__(self, gemini_client: GeminiClient, config: ConfiguracionSistema):
        self.gemini = gemini_client
        self.config = config
        self.master_prompt = self._load_master_prompt()
    def _load_master_prompt(self) -> str:
        """Carga el prompt maestro"""
        try:
            with open("prompt_maestro.md", "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            logger.warning("prompt_maestro.md no encontrado, usando prompt por defecto")
            return self._get_default_prompt()
    async def generate_proposal_with_context(self,
                                           proyecto_data: ProyectoData,
                                           file_uris: List[str] = None,  # ✅ CAMBIO: Ya no se usan archivos
                                           search_contexts: Optional[List[BusquedaContext]] = None) -> str:
        """
        ✅ NUEVA ESTRATEGIA: Genera propuesta SIN usar archivos directos
        Solo usa datos estructurados + investigaciones contextuales
        """
        logger.info("\n--- ETAPA 2: Generación OPTIMIZADA (Sin archivos directos) ---")

        # ✅ CAMBIO: Crear contexto enriquecido de los datos extraídos
        enriched_context = self._create_enriched_context(proyecto_data, search_contexts)
        
        # ✅ CAMBIO: Usar solo datos estructurados + prompt optimizado
        generation_prompt = f"""
{self.master_prompt}

=== DATOS COMPLETOS DEL PROYECTO (Extraídos con IA de documentos) ===

{enriched_context}

=== INSTRUCCIONES DE GENERACIÓN ===

IMPORTANTE: Toda la información necesaria ya fue extraída de los documentos por IA.
NO necesitas más contexto - genera una propuesta técnica completa y profesional 
basándote únicamente en la información estructurada proporcionada arriba.

{self._get_generation_adaptations(proyecto_data)}

GENERA UNA PROPUESTA TÉCNICA COMPLETA EN FORMATO MARKDOWN.
        """

        logger.info("🚀 Generando propuesta con contexto optimizado (sin archivos directos)...")

        try:
            # ✅ CAMBIO CRÍTICO: NO pasar archivos, solo el prompt enriquecido
            proposal_text = await self.gemini.generate_content(
                generation_prompt,
                temperature=self.config.temperatura_generacion
            )

            if not proposal_text or len(proposal_text.strip()) < 500:
                raise Exception("La propuesta generada es demasiado corta o vacía")

            logger.info("✅ Propuesta técnica generada con contexto optimizado")
            logger.info(f"Longitud: {len(proposal_text)} caracteres")
            logger.info(f"Contexto usado: Solo datos estructurados + investigaciones")

            return proposal_text

        except Exception as e:
            logger.error(f"Error generando propuesta optimizada: {e}")
            return f"Error al generar la propuesta: {str(e)}"
    
    def _create_enriched_context(self, proyecto_data: ProyectoData, 
                               search_contexts: Optional[List[BusquedaContext]] = None) -> str:
        """✅ NUEVO: Crea contexto enriquecido de datos estructurados"""
        
        context_sections = []
        
        # Información básica del proyecto
        context_sections.append(f"""
📋 INFORMACIÓN BÁSICA DEL PROYECTO:
• Cliente: {proyecto_data.nombre_cliente or 'No definido'}
• Acrónimo: {proyecto_data.acronimo_cliente or 'No definido'}
• Proyecto: {proyecto_data.nombre_proyecto or 'No definido'}
• Código: {proyecto_data.codigo_proyecto or 'No definido'}
• Disciplina: {proyecto_data.disciplina_proyecto}
        """)
        
        # Configuración técnica
        tipos_solucion = ", ".join([t.value.replace('_', ' ').title() for t in proyecto_data.tipo_solucion]) if proyecto_data.tipo_solucion else "No definido"
        entorno = proyecto_data.entorno_despliegue.value if proyecto_data.entorno_despliegue else "No definido"
        
        context_sections.append(f"""
🔧 CONFIGURACIÓN TÉCNICA:
• Tipos de Solución: {tipos_solucion}
• Entorno de Despliegue: {entorno}
• Número de Sprints: {proyecto_data.numero_sprints}
• Plazo de Ejecución: {proyecto_data.plazo_ejecucion or 'No definido'}
• Forma de Pago: {proyecto_data.forma_pago or 'No definida'}
        """)
        
        # Problemática y solución
        context_sections.append(f"""
🎯 PROBLEMÁTICA Y SOLUCIÓN:
• Problemática del Cliente:
{proyecto_data.problematica_cliente or 'No definida en documentos fuente'}

• Solución General Propuesta:
{proyecto_data.solucion_general_propuesta or 'No definida en documentos fuente'}

• Arquitectura de la Solución:
{proyecto_data.arquitectura_solucion or 'No definida en documentos fuente'}
        """)
        
        # Objetivos específicos
        if proyecto_data.objetivos_especificos:
            objectives_text = "\n".join([f"  - {obj}" for obj in proyecto_data.objetivos_especificos])
            context_sections.append(f"""
🎯 OBJETIVOS ESPECÍFICOS:
{objectives_text}
            """)
        
        # Detalles técnicos de ejecución
        if proyecto_data.detalle_tecnico_ejecucion:
            technical_details = "\n".join([f"  - {detail}" for detail in proyecto_data.detalle_tecnico_ejecucion])
            context_sections.append(f"""
⚙️ DETALLES TÉCNICOS DE EJECUCIÓN:
{technical_details}
            """)
        
        # Beneficios clave
        if proyecto_data.beneficios_clave:
            benefits_text = "\n".join([f"  - {benefit}" for benefit in proyecto_data.beneficios_clave])
            context_sections.append(f"""
✨ BENEFICIOS CLAVE:
{benefits_text}
            """)
        
        # Entregables clave
        if proyecto_data.entregables_clave:
            deliverables_text = "\n".join([f"  - {deliverable}" for deliverable in proyecto_data.entregables_clave])
            context_sections.append(f"""
📦 ENTREGABLES CLAVE:
{deliverables_text}
            """)
        
        # Requerimientos del cliente
        if proyecto_data.requerimientos_cliente:
            requirements_text = "\n".join([f"  - {req}" for req in proyecto_data.requerimientos_cliente])
            context_sections.append(f"""
📋 REQUERIMIENTOS DEL CLIENTE:
{requirements_text}
            """)
        
        # Información de investigación contextual
        if search_contexts and len(search_contexts) > 0:
            research_section = "🔍 INVESTIGACIÓN CONTEXTUAL REALIZADA:\n"
            for i, search_context in enumerate(search_contexts[-3:], 1):  # Solo las últimas 3 búsquedas
                research_section += f"""
  Búsqueda {i}: {search_context.query}
  Información obtenida: {search_context.resultados[0][:500] if search_context.resultados else 'Sin resultados'}...
                """
            context_sections.append(research_section)
        
        return "\n".join(context_sections)
    
    def _get_generation_adaptations(self, proyecto_data: ProyectoData) -> str:
        """✅ NUEVO: Genera adaptaciones específicas según tipo de solución"""
        adaptations = []
        
        if proyecto_data.tipo_solucion:
            adaptations.append("ADAPTACIONES SEGÚN TIPOS DE SOLUCIÓN:")
            
            for tipo in proyecto_data.tipo_solucion:
                if tipo == TipoSolucion.VISION_ARTIFICIAL:
                    adaptations.append("• VISIÓN ARTIFICIAL: Enfócate en cámaras, algoritmos de ML, procesamiento de imágenes, modelos de detección/reconocimiento")
                elif tipo == TipoSolucion.ANALITICA_AVANZADA:
                    adaptations.append("• ANALÍTICA AVANZADA: Destaca modelos predictivos, modelos prescriptivos, análisis de datos. No aplica si solo es BI, dashboard o plataforma, requiere si o si un modelo predictivo")
                elif tipo == TipoSolucion.DESARROLLO_SOFTWARE:
                    adaptations.append("• DESARROLLO SOFTWARE: BI, dashboards interactivos, plataforma, KPIs, Metodologías ágiles, arquitectura moderna, tecnologías actuales, APIs, microservicios")
                elif tipo == TipoSolucion.CONSULTORIA:
                    adaptations.append("• CONSULTORÍA: Metodología, transferencia de conocimiento, capacitación integral, mejores prácticas")
        
        if proyecto_data.entorno_despliegue:
            adaptations.append(f"\nADAPTACIONES SEGÚN ENTORNO ({proyecto_data.entorno_despliegue.value}):")
            if proyecto_data.entorno_despliegue == EntornoDespliegue.NUBE:
                adaptations.append("• Menciona escalabilidad, servicios cloud (AWS/Azure/GCP), seguridad en la nube, alta disponibilidad")
            elif proyecto_data.entorno_despliegue == EntornoDespliegue.BORDE:
                adaptations.append("• Destaca procesamiento local, latencia baja, robustez, conectividad intermitente, edge computing")
            elif proyecto_data.entorno_despliegue == EntornoDespliegue.HIBRIDO:
                adaptations.append("• Combina beneficios de nube y edge, sincronización de datos, arquitectura distribuida")
        
        return "\n".join(adaptations) if adaptations else ""

# La clase DocumentFormatterAgent permanece igual...
class DocumentFormatterAgent:
    """
    Agente mejorado para convertir texto Markdown a un archivo .docx.

    Este agente combina una estructura robusta con un análisis de Markdown avanzado,
    soportando:
    - Encabezados multinivel (H1-H5)
    - Negritas (**) y cursivas (*)
    - Listas anidadas (con viñetas y numeradas)
    - Tablas
    - Reglas horizontales (---)
    - Formato de párrafo avanzado (justificado, interlineado doble)
    - Limpieza automática de contenido y espaciado.
    """

    def __init__(self, config: ConfiguracionSistema):
        """Inicializa el agente con la configuración del sistema."""
        self.config = config

    def _set_document_styles(self, doc: Document):
        """
        Establece los estilos base para el documento, incluyendo párrafos
        normales, encabezados y listas.
        """
        # --- Estilo para párrafos normales (Normal) ---
        style = doc.styles['Normal']
        font = style.font
        font.name = 'Arial'
        font.size = Pt(12)
        font.color.rgb = RGBColor(0, 0, 0)

        p_format = style.paragraph_format
        p_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_format.line_spacing = 1.5  # Interlineado 1.5 es más estándar que doble
        p_format.first_line_indent = Pt(0)
        p_format.space_before = Pt(0)
        p_format.space_after = Pt(8) # Añade un pequeño espacio después de cada párrafo

        # --- Estilos para encabezados (Heading 1-5) ---
        for i in range(1, 6):
            heading_style = doc.styles[f'Heading {i}']
            heading_font = heading_style.font
            heading_font.name = 'Arial'
            heading_font.size = Pt(14 - i) # Tamaños decrecientes para jerarquía visual
            heading_font.bold = True
            heading_font.color.rgb = RGBColor(0, 0, 0)
            
            p_format_heading = heading_style.paragraph_format
            p_format_heading.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p_format_heading.space_after = Pt(6) 
            p_format_heading.space_before = Pt(12)

    def _add_formatted_run(self, paragraph, text: str):
        """
        Añade texto a un párrafo, procesando la sintaxis de negrita (**) y cursiva (*).
        """
        # Divide el texto por los marcadores de formato, manteniéndolos
        parts = re.split(r'(\*\*.*?\*\*|\*.*?\*)', text)
        for part in filter(None, parts): # Filtra strings vacíos
            if part.startswith('**') and part.endswith('**'):
                run = paragraph.add_run(part[2:-2])
                run.bold = True
            elif part.startswith('*') and part.endswith('*'):
                run = paragraph.add_run(part[1:-1])
                run.italic = True
            else:
                paragraph.add_run(part)

    def _add_horizontal_rule(self, doc: Document):
        """Añade una regla horizontal al documento."""
        p = doc.add_paragraph()
        p_pr = p._p.get_or_add_pPr()
        p_bdr = OxmlElement('w:pBdr')
        p_pr.append(p_bdr)
        bottom_bdr = OxmlElement('w:bottom')
        bottom_bdr.set(qn('w:val'), 'single')
        bottom_bdr.set(qn('w:sz'), '6')      # Grosor del borde
        bottom_bdr.set(qn('w:space'), '1')   # Espacio
        bottom_bdr.set(qn('w:color'), 'auto')
        p_bdr.append(bottom_bdr)

    def _preprocess_content(self, content: str) -> str:
        """Limpia y prepara el contenido Markdown antes de procesarlo."""
        # 1. Elimina cualquier texto basura antes del primer título principal
        match = re.search(r'^#\s.*', content, re.MULTILINE)
        if match:
            content = content[match.start():]
        else:
            logger.warning("No se encontró un título principal ('# ...'). Se procesará el texto completo.")
        
        # 2. Asegura que haya un salto de línea entre elementos de bloque (títulos, listas, etc.)
        # para que el split posterior funcione correctamente.
        content = re.sub(r'(?<=\S)\n(#{1,6}\s|\s*[\*\-]\s|\s*\d+\.\s)', r'\n\n\1', content)
        
        return content.strip()

    def format_to_docx(self, content: str, filename: Optional[str] = None) -> Tuple[bool, str]:
        """
        Convierte contenido Markdown a un archivo .docx, aplicando estilos y formato.
        Retorna una tupla (éxito, ruta_del_archivo_o_mensaje_de_error).
        """
        logger.info("Iniciando formateo de documento a .docx...")
        
        # --- Configuración del archivo de salida ---
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"Propuesta_Tecnica_{timestamp}.docx"

        output_dir = Path(self.config.carpeta_output)
        output_dir.mkdir(parents=True, exist_ok=True)
        full_path = output_dir / filename

        try:
            # --- Preprocesamiento del contenido ---
            processed_content = self._preprocess_content(content)
            if not processed_content:
                error_msg = "El contenido para generar el DOCX está vacío después de la limpieza."
                logger.error(error_msg)
                return False, error_msg

            # --- Creación y estilización del documento ---
            doc = Document()
            self._set_document_styles(doc)

            # --- Procesamiento por bloques ---
            blocks = re.split(r'\n\s*\n', processed_content)

            for block in blocks:
                block = block.strip()
                if not block:
                    continue
                
                # --- Detección y procesamiento de Tablas ---
                if block.startswith('|') and block.endswith('|'):
                    lines = [line.strip() for line in block.split('\n') if line.strip()]
                    if len(lines) < 2 or not re.match(r'\|.*[-|:]{3,}.*\|', lines[1]):
                        # No es una tabla válida, tratar como párrafo normal
                        p = doc.add_paragraph()
                        self._add_formatted_run(p, block)
                        continue

                    headers = [h.strip() for h in lines[0].split('|')][1:-1]
                    table = doc.add_table(rows=1, cols=len(headers))
                    table.style = 'Table Grid'
                    hdr_cells = table.rows[0].cells
                    for i, header_text in enumerate(headers):
                        p = hdr_cells[i].paragraphs[0]
                        self._add_formatted_run(p, header_text)
                        p.runs[0].bold = True
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    
                    for row_line in lines[2:]:
                        row_cells = table.add_row().cells
                        cell_data = [d.strip() for d in row_line.split('|')][1:-1]
                        for i, cell_text in enumerate(cell_data):
                             # Asegurarse de no escribir fuera de los límites de la tabla
                            if i < len(row_cells):
                                p = row_cells[i].paragraphs[0]
                                self._add_formatted_run(p, cell_text)

                # --- Detección de Títulos ---
                elif (match := re.match(r'^(#{1,5})\s(.*)', block)):
                    level = len(match.group(1))
                    text = match.group(2).strip()
                    heading = doc.add_heading(level=level)
                    self._add_formatted_run(heading, text)
                
                # --- Detección de Reglas Horizontales ---
                elif block.strip() in ['---', '***', '___']:
                    self._add_horizontal_rule(doc)

                # --- Detección de Listas ---
                elif re.match(r'^\s*([\*\-]\s|\d+\.\s)', block):
                    items = block.split('\n')
                    for item in items:
                        item = item.strip()
                        if not item: continue
                        
                        # Determina el nivel de sangría (2 o 4 espacios son comunes)
                        indentation = len(re.match(r'^\s*', item).group(0))
                        indent_level = indentation // 4 # Asume 4 espacios por nivel

                        style_name = 'List Bullet'
                        if re.match(r'^\d+\.\s', item.lstrip()):
                            style_name = 'List Number'
                        
                        text_to_format = re.sub(r'^([\*\-]\s|\d+\.\s)', '', item.lstrip())
                        
                        p = doc.add_paragraph(style=style_name)
                        p.paragraph_format.left_indent = Pt(36 * indent_level)
                        self._add_formatted_run(p, text_to_format)

                # --- Párrafos Normales ---
                else:
                    p = doc.add_paragraph()
                    self._add_formatted_run(p, block)

            # --- Guardado del documento ---
            doc.save(str(full_path))
            success_msg = f"✅ Documento guardado exitosamente en: {full_path}"
            logger.info(success_msg)
            return True, str(full_path)

        except Exception as e:
            error_msg = f"❌ Error crítico al formatear el documento: {e}"
            logger.exception(error_msg) # logger.exception incluye el traceback
            return False, error_msg

class OrchestrationAgent:
    """Agente orquestador actualizado para usar Gemini File API"""

    def __init__(self, config: ConfiguracionSistema):
        self.config = config
        self.gemini_client = GeminiClient(config.gemini_api_key)
        self.file_extractor = FileExtractorAgent(config, self.gemini_client)
        self.extraction_agent = ExtractionAgent(self.gemini_client, config)
        self.generation_agent = GenerationAgent(self.gemini_client, config)
        self.formatter_agent = DocumentFormatterAgent(config)
        # Agente de validación (ya existía)
        self.validation_agent = ConversationalValidationAgent(self.gemini_client, config)
        # ✅ NUEVO: El agente de preguntas ya está incluido en validation_agent

    async def process_compressed_file(self,
                                compressed_file_path: str,
                                user_state: PropuestaState) -> Tuple[bool, str]:
        """Procesa archivo comprimido y extrae datos usando Gemini File API"""
        logger.info("--- INICIANDO PROCESAMIENTO DE ARCHIVO COMPRIMIDO ---")

        try:
            # 1. Extraer archivos (sin cambios)
            success, extracted_files, error = self.file_extractor.extraer_archivo_comprimido(compressed_file_path)
            
            if not success:
                return False, f"Error en extracción: {error}"

            logger.info(f"✅ Extraídos {len(extracted_files)} archivos")

            # 2. Subir archivos a Gemini (sin cambios)
            uploaded_names, failed_files = await self.file_extractor.upload_files_to_gemini(extracted_files)
            
            if not uploaded_names:
                return False, "No se pudo subir ningún archivo a Gemini"

            # 3. ✅ CAMBIO: Usar archivos SOLO para extracción, no guardar para generación
            logger.info("📊 Extrayendo datos con Gemini File API (archivos NO se guardan para generación)...")
            proyecto_data = await self.extraction_agent.extract_data_with_gemini_files(
                uploaded_names, [Path(f).name for f in extracted_files if Path(f).name not in failed_files]
            )

            if not proyecto_data:
                return False, "Error al extraer datos de los archivos"

            # 4. ✅ CAMBIO CRÍTICO: Guardar URIs de archivos para validación conversacional
            user_state.proyecto_data = proyecto_data
            user_state.actualizar_estado(user_state.estado_proceso.DATOS_EXTRAIDOS)
            
            # ✅ NUEVO: Clasificar archivos por importancia y mantener los importantes
            archivos_importantes = []
            archivos_normales = []
            file_names = [Path(f).name for f in extracted_files if Path(f).name not in failed_files]
            
            for i, file_name in enumerate(uploaded_names):
                original_name = file_names[i] if i < len(file_names) else f"archivo_{i}"
                filename_lower = original_name.lower()
                
                # Clasificar por importancia
                if any(keyword in filename_lower for keyword in [
                    'rfp', 'request for proposal', 'tdr', 'terminos de referencia', 
                    'especificacion', 'specification', 'requerimientos', 'requirements',
                    'sow', 'statement of work', 'proyecto', 'project'
                ]):
                    archivos_importantes.append(file_name)
                else:
                    archivos_normales.append(file_name)
            
            # ✅ NUEVO: Guardar solo archivos importantes para validación conversacional
            if archivos_importantes:
                user_state.contexto_archivos_gemini = archivos_importantes
                logger.info(f"📄 Guardados {len(archivos_importantes)} archivos importantes para validación")
                
                # Crear documentos para el estado
                for i, file_name in enumerate(archivos_importantes):
                    original_name = file_names[i] if i < len(file_names) else f"archivo_{i}"
                    
                    documento = DocumentoSubido(
                        nombre_archivo=original_name,
                        tipo_archivo=".gemini",
                        tamaño_bytes=0,
                        ruta_temporal=file_name,  # ✅ GUARDAR NAME para validación
                        procesado=True,
                        es_archivo_gemini=True,
                        gemini_uri=file_name,  # ✅ GUARDAR NAME para validación
                        estado_procesamiento="PROCESADO_Y_DISPONIBLE_PARA_VALIDACION",
                        clasificacion_documento="principal",
                        prioridad_documento=1
                    )
                    user_state.agregar_documento(documento)
            
            # 5. ✅ IMPORTANTE: Limpiar solo archivos no importantes después de extracción
            logger.info("🧹 Limpiando archivos no importantes de Gemini después de extracción...")
            try:
                # Limpiar archivos normales, mantener importantes
                for file_name in archivos_normales:
                    try:
                        await asyncio.to_thread(genai.delete_file, file_name)
                        logger.info(f"🗑️ Eliminado archivo normal: {file_name}")
                    except Exception as e:
                        logger.warning(f"Advertencia al eliminar archivo {file_name}: {e}")
            except Exception as e:
                logger.warning(f"Advertencia al limpiar archivos Gemini: {e}")

            return True, f"✅ Procesamiento completado exitosamente\n📊 Datos extraídos: {len(proyecto_data.get_completitud())} campos\n📄 Archivos importantes guardados: {len(archivos_importantes)}"

        except Exception as e:
            logger.error(f"Error en procesamiento: {e}")
            return False, f"Error en procesamiento: {str(e)}"

    async def generate_complete_proposal(self, user_state: PropuestaState) -> Tuple[bool, str]:
        """Genera propuesta usando contexto de archivos en Gemini"""
        try:
            # Obtener URIs de archivos si están disponibles
            file_uris = getattr(user_state, 'contexto_archivos_gemini', [])
            
            # Generar propuesta con contexto de archivos
            proposal_content = await self.generation_agent.generate_proposal_with_context(
                user_state.proyecto_data,
                file_uris,
                user_state.busquedas_realizadas
            )

            if not proposal_content or "Error" in proposal_content:
                return False, "Error al generar el contenido de la propuesta"

            # Actualizar estado
            user_state.contenido_generado = proposal_content
            user_state.actualizar_estado(user_state.estado_proceso.PROPUESTA_GENERADA)

            return True, "Propuesta generada exitosamente usando contexto de archivos"

        except Exception as e:
            return False, f"Error al generar propuesta: {str(e)}"

    async def export_proposal(self, user_state: PropuestaState, custom_filename: Optional[str] = None) -> Tuple[bool, str, str]:
        """Exporta propuesta a Word (sin cambios)"""
        try:
            if not user_state.contenido_generado:
                return False, "No hay contenido generado para exportar", ""

            if not custom_filename:
                proyecto_name = user_state.proyecto_data.nombre_proyecto or "Propuesta"
                proyecto_name = re.sub(r'[^\w\s-]', '', proyecto_name)[:30]
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                custom_filename = f"Propuesta_{proyecto_name}_{timestamp}.docx"

            success, result_path = self.formatter_agent.format_to_docx(
                user_state.contenido_generado,
                custom_filename
            )

            if success:
                user_state.actualizar_estado(user_state.estado_proceso.DOCUMENTO_EXPORTADO)
                return True, "Documento exportado exitosamente", result_path
            else:
                return False, f"Error al exportar: {result_path}", ""

        except Exception as e:
            return False, f"Error durante exportación: {str(e)}", ""