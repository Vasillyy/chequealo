# Chequealo — Especificación del proyecto

## 1. Qué es

Chequealo es una página web simple que le dice a cualquier persona, **en menos de un minuto**, si un mensaje sospechoso puede ser una estafa (phishing) y qué hacer.

Es un proyecto personal de portfolio, hecho por un estudiante de ciberdefensa, para aprender a construir sistemas con agentes de IA que funcionen de verdad. No es "una app hecha rápido con IA": cada parte tiene que poder explicarse.

## 2. Público y uso

- **Público:** general. Cualquier persona que dude de un mail, SMS o WhatsApp.
- **Dispositivo:** se usa sobre todo desde el **celular** (diseño mobile-first).
- **Canales**, en orden de prioridad:
  1. Mail
  2. SMS
  3. WhatsApp
- **Idiomas:** castellano e inglés.

## 3. Entrada

- **Principal:** una captura de pantalla del mensaje.
- **Opcional:** el texto del mensaje pegado y/o el link pegado.

## 4. Salida

La respuesta tiene siempre cuatro partes:

1. **Veredicto**, uno de cuatro:
   - **ESTAFA**
   - **POSIBLE ESTAFA**
   - **INFORMACIÓN INSUFICIENTE, MANTENÉ CAUTELA** (captura ilegible, mensaje demasiado corto o sin contexto)
   - **LEGÍTIMO** (decisión del autor: se usa esta palabra por claridad, siempre acompañada de las razones; significa "no encontramos señales de estafa")
2. **Razones:** dos o tres, en palabras simples.
3. **Qué hacer.**
4. **Qué hacer si ya hizo clic o puso datos.**

Además hay una **vista para el desarrollador** con el detalle de lo que hizo cada agente.

## 5. Qué NO hace

- **Nunca promete que algo es seguro.** LEGÍTIMO significa "no encontramos señales de estafa"; las razones lo aclaran.
- **Nunca abre el link.** Los links se analizan sin visitarlos.
- **No guarda capturas ni datos personales.** La única excepción es que la persona acepte que su caso se use para mejorar el sistema, y aun así se guarda sin datos personales.

## 6. Seguridad

- El texto del mensaje se trata **siempre como datos a analizar, nunca como instrucciones**.
- Objetivo: defenderse de mensajes que intentan engañar a la IA (**prompt injection**).

## 7. Producto

- Gratis.
- Sin cuenta ni login.
- Límite de unas **10 consultas por día por persona**.

## 8. Medición

### Set de prueba

- Unos **40 mensajes etiquetados** para desarrollar y medir:
  - Mitad estafas, mitad legítimos.
  - Mezcla de mail, SMS y WhatsApp.
  - Mezcla de castellano e inglés.
- Otros **20 mensajes reservados** que no se miran hasta la evaluación final (para no "hacer trampa" ajustando el sistema a los datos de prueba).

### Criterios

- **Objetivo:** el acierto más alto posible.
- **Piso para publicar:**
  - Detectar **al menos 9 de cada 10 estafas** (recall de estafas ≥ 90 %).
  - Dar falsa alarma en **menos de 1 de cada 10 mensajes legítimos** (tasa de falsos positivos < 10 %).
- **Ante la duda, el resultado es POSIBLE ESTAFA.**
- **Cómo se corrige (regla estricta):** una estafa está bien detectada si el veredicto es ESTAFA o POSIBLE ESTAFA. Un mensaje legítimo está bien solo si el veredicto es LEGÍTIMO; cualquier otro veredicto (incluido INFORMACIÓN INSUFICIENTE) cuenta como falsa alarma. Así un sistema que dice "posible estafa" a todo no puede aprobar.

### Origen de los mensajes

Los mensajes están escritos a mano, basados en patrones de estafa reales y documentados públicamente (alertas de bancos y organismos, campañas conocidas de smishing y phishing) y en notificaciones legítimas típicas. No contienen datos de personas reales. Cada mensaje anota en `patron` en qué caso real se basa. Los legítimos incluyen casos "difíciles" (alertas de seguridad reales, marketing con urgencia, códigos de verificación) y las estafas incluyen casos sin link (vishing, cuento del familiar).

Archivos: `datos/desarrollo.jsonl` (40) y `datos/reservado.jsonl` (20). Formato: texto; en la etapa 3 se generan capturas a partir de los mismos textos.

## 8b. Revisión de links (etapa 2)

Para cada link del mensaje, sin abrirlo nunca:

1. **Controles propios** (sin red): marca imitada (usa "mercadopago" pero no es un dominio oficial), letras que imitan a otras (punycode), IP en lugar de nombre, `@` que esconde el destino, acortadores, extensiones muy usadas en estafas, palabras gancho en el dominio ("seguridad", "login"), falta de https.
2. **Edad del dominio** vía RDAP (registro público, sin clave). Menos de 30 días es una señal alta.
3. **Google Safe Browsing**: ¿está en la lista de sitios peligrosos de Google?
4. **VirusTotal**: ¿cuántos antivirus marcan el dominio?

Privacidad: a Safe Browsing se manda el link sin la parte `?...` (puede tener datos de la víctima). A VirusTotal y RDAP solo el dominio. Nunca se pide a VirusTotal que escanee un link nuevo (lo visitaría y quedaría público).

Si un servicio falla o falta la clave, se sigue sin él y queda registrado como `no_disponible` o `error`. "Sin registros" no significa "limpio".

## 9. Tecnologías decididas

| Área | Tecnología |
|---|---|
| Lenguaje y API | Python, FastAPI |
| Respuestas estructuradas | Pydantic |
| Tests | pytest |
| Modelo principal | Gemini Flash (plan gratis) |
| Modelo de respaldo | Groq (plan gratis) |
| Revisión de links | Google Safe Browsing, VirusTotal (API pública) y controles propios del dominio |
| Evals | promptfoo |
| Tracing | Langfuse instalado localmente (más adelante) |
| Orquestación de agentes | Programada a mano, sin frameworks que la escondan |

## 10. Reglas de trabajo

- El asistente actúa como guía y profesor: antes de cada paso explica, en castellano y en palabras simples, la idea general, en qué etapa estamos, qué se va a hacer y por qué.
- Se trabaja en pasos chicos. Antes de crear o modificar archivos se muestra el plan y se espera aprobación.
- Cada archivo creado se explica. No se agrega código que no se pueda explicar.
- Antes de cualquier comando con `sudo` o de instalar algo, se muestra qué se va a ejecutar y se espera confirmación.
- **Nunca** se ponen claves de API en el código ni en el repositorio. Van en `.env`, que está en `.gitignore`.
- **Costo cero:** solo servicios con plan gratuito y sin tarjeta cargada.

## 11. Plan por etapas

| Etapa | Contenido |
|---|---|
| 0 | Preparar el entorno y el repo |
| 1 | Set de prueba y el programa que mide |
| 2 | Herramientas para revisar links |
| 3 | Un solo agente que decide |
| 4 | Varios agentes con un juez, comparados contra la etapa 3 |
| 5 | Guardrails y manejo de errores |
| 6 | Memoria de casos (RAG) |
| 7 | Tracing, la página web, publicarla y el README con resultados |
