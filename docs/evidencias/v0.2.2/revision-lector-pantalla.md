# Revisión con lector de pantalla virtual (9 de diciembre de 2026, versión 0.2.1 → 0.2.2)

Herramienta: Guidepup Virtual Screen Reader 0.32.1 inyectado en Chromium (Playwright), sobre la compilación de producción servida localmente.
Recorridos: puntos de referencia, títulos, tabulación por los controles y lectura secuencial en las seis pantallas, y registro de los anuncios de las regiones vivas durante una ejecución simulada de 80 llamadas.

Limitación: un lector virtual reproduce lo que el árbol de accesibilidad y las reglas ARIA indican que se anunciaría; no sustituye a NVDA, JAWS o VoiceOver con usuarios reales.

| Hallazgo (v0.2.1) | Evidencia en el registro | Corrección (v0.2.2) |
|---|---|---|
| Ninguna pantalla tenía título de nivel 1. | Los títulos empezaban en «heading, Extractor de facturas, level 2». | h1 por pantalla (oculto visualmente) con el paso y el proyecto. |
| La región de progreso anunciaba cada cambio: unas 160 frases para 80 llamadas. | «polite: 1», «polite: 0,0001 USD», «polite: mock: F08, repetición 1»… | Se anuncia solo cada 25 % y al aparecer errores: 4 frases para 80 llamadas. |
| Los encabezados de las métricas incluían su definición completa en el nombre, que se repetía al leer cada celda. | «columnheader, JSON válido Proporción de ejecuciones cuya salida…» | La definición se oculta con hidden mientras está cerrada y sigue asociada con aria-describedby. |
| Los recuentos de la comparación por pares se anunciaban como números sueltos. | «polite: 15», «polite: 5». | La región viva cubre solo el veredicto y su explicación. |
| Los contadores de los pasos se leían sin unidad. | «link, 1 Prompt y versiones(2) …» | Texto oculto «, 2 versiones», «, 30 casos»… |
| Las celdas de la tira repetían su texto como descripción. | «caso F08: 9 de 10 campos correctos de media, Media: 9 de 10 campos». | Se elimina el atributo title. |
| Varios botones «Editar» sin indicar qué tarifa editan. | «button, Editar» repetido cinco veces. | Nombre accesible «Editar la tarifa de gpt-6-luna»… |

Comprobado como artefacto de la herramienta, no de la aplicación: el lector virtual leía el atributo value (un identificador) de los desplegables de versión; el árbol de accesibilidad de Chromium expone el texto de la opción («Versión 1»).

Registros: lector-virtual-prompt-antes.json (proyectos y editor, v0.2.1) y lector-virtual-despues.json (casos, ejecución, comparación y ajustes, v0.2.2).
