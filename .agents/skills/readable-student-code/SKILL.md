---
name: readable-student-code
description: Escribe, modifica y revisa código claro para estudiantes de software, priorizando legibilidad y explicaciones defendibles sobre la concisión o el uso de técnicas avanzadas. Úsala al implementar, corregir, refactorizar o revisar código.
---

# Código claro para estudiantes

Prioriza que una persona que está aprendiendo software pueda leer, entender y explicar el código ante un tribunal. Si una forma más explícita es correcta y suficiente, elige esa antes que una expresión compacta o una abstracción innecesaria.

Al escribir o cambiar código:

- Divide las transformaciones en pasos con nombres descriptivos cuando eso haga visible el flujo de datos.
- Prefiere control de flujo explícito y funciones pequeñas con una responsabilidad clara.
- Evita encadenamientos, comprensiones, expresiones ternarias, abstracciones o trucos de Python cuando hagan más difícil explicar qué ocurre.
- Sigue las convenciones existentes del proyecto; no cambies nombres, idioma o estilo sin motivo.
- No añadas complejidad solo para demostrar sofisticación o para hacer el código más "pythonic".
- Conserva la corrección, el manejo de errores y las pruebas necesarias. La legibilidad no justifica ocultar errores ni debilitar el comportamiento.
- Añade comentarios solo cuando expliquen por qué existe una decisión que no resulte evidente al leer el código.

Ejemplo:

❌ Evita: `return procesar(obtenerDatos().filtrar())`
✅ Prefiero:
`datos = obtenerDatos()`
`filtrados = datos.filtrar()`
`return procesar(filtrados)`

Al terminar, comprueba que puedes describir el recorrido principal del código en pasos sencillos. Si una solución resulta difícil de explicar, busca una forma más directa antes de añadir más abstracciones.
