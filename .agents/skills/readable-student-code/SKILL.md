---
name: readable-student-code
description: Escribe, modifica y revisa código claro para estudiantes de software, priorizando legibilidad y explicaciones defendibles sobre la concisión o el uso de técnicas avanzadas. Úsala al implementar, corregir, refactorizar o revisar código.
---

# Código claro para estudiantes

Prioriza que una persona que está aprendiendo software pueda leer, entender y explicar el código ante un tribunal. Si una forma más explícita es correcta y suficiente, elige esa antes que una expresión compacta o una abstracción innecesaria.

## Reglas al escribir o cambiar código

- Divide las transformaciones en pasos con nombres descriptivos cuando eso haga visible el flujo de datos.
- Prefiere control de flujo explícito y funciones pequeñas con una responsabilidad clara.
- Evita encadenamientos, ternarios anidados, comprensiones difíciles de leer, abstracciones o trucos de Python cuando hagan más difícil explicar qué ocurre.
- Sigue las convenciones existentes del proyecto; no cambies nombres, idioma o estilo sin motivo.
- No añadas complejidad solo para demostrar sofisticación ni para hacer el código más "pythonic".
- Conserva la corrección, el manejo de errores y las pruebas necesarias. La legibilidad no justifica ocultar errores ni debilitar el comportamiento.
- Añade comentarios solo cuando expliquen por qué existe una decisión que no resulte evidente al leer el código.

Los ejemplos están en Python. No copies los nombres literalmente: respeta el idioma y las convenciones del archivo que estés tocando.

## Ejemplos

### 1. Pasos con nombre en lugar de encadenamientos

❌ Evita:

```python
return procesar(obtener_datos().filtrar_activos())
```

✅ Prefiere:

```python
datos = obtener_datos()
productos_activos = datos.filtrar_activos()
return procesar(productos_activos)
```

### 2. Comprensiones difíciles de leer

❌ Evita:

```python
def resumir_productos(productos):
    return {
        p["nombre"]: {"precio": p["precio"], "unidades": p["stock"]}
        for p in productos
        if p.get("stock", 0) > 0 and p.get("precio") is not None
    }
```

✅ Prefiere:

```python
def resumir_productos(productos):
    resumen = {}
    for producto in productos:
        if producto.get("stock", 0) <= 0:
            continue
        if producto.get("precio") is None:
            continue

        resumen[producto["nombre"]] = {
            "precio": producto["precio"],
            "unidades": producto["stock"],
        }
    return resumen
```

### 3. Condiciones anidadas: salidas tempranas

❌ Evita:

```python
def calcular_descuento(pedido):
    if pedido is not None:
        if pedido["estado"] == "pagado":
            if pedido["total"] > 50:
                return pedido["total"] * 0.1
    return 0
```

✅ Prefiere:

```python
def calcular_descuento(pedido):
    if pedido is None:
        return 0
    if pedido["estado"] != "pagado":
        return 0
    if pedido["total"] <= 50:
        return 0
    return pedido["total"] * 0.1
```

Las salidas tempranas reducen el anidamiento y dejan cada caso a la vista.

### 4. Expresiones compactas

Ternarios anidados:

❌ Evita:

```python
nivel = "alto" if stock > 10 else "medio" if stock > 0 else "agotado"
```

✅ Prefiere:

```python
if stock > 10:
    nivel = "alto"
elif stock > 0:
    nivel = "medio"
else:
    nivel = "agotado"
```

`and` / `or` como control de flujo:

❌ Evita:

```python
usuario and guardar(usuario) or avisar("Sin usuario")
```

✅ Prefiere:

```python
if usuario:
    guardar(usuario)
else:
    avisar("Sin usuario")
```

Además de ser difícil de leer, el atajo con `and` / `or` falla si `guardar` devuelve un valor falsy.

### 5. Nombres y valores mágicos

❌ Evita:

```python
def calc(p, n):
    return p * n * 1.21
```

✅ Prefiere:

```python
FACTOR_IVA = 1.21


def calcular_precio_con_iva(precio_base, cantidad):
    subtotal = precio_base * cantidad
    return subtotal * FACTOR_IVA
```

Un nombre como `FACTOR_IVA` explica qué es `1.21` sin necesidad de un comentario.

### 6. Errores explícitos

❌ Evita:

```python
try:
    total = calcular_total(cesta, catalogo)
except Exception:
    total = 0
```

✅ Prefiere:

```python
try:
    total = calcular_total(cesta, catalogo)
except KeyError as error:
    raise ValueError(f"Producto desconocido en la cesta: {error}") from error
```

Captura solo los errores que sabes manejar. No conviertas un fallo en un valor por defecto silencioso.

### 7. Comentarios que explican el porqué

❌ Evita:

```python
# Incrementa el contador en uno
contador += 1
```

✅ Prefiere:

```python
# La API devuelve 0 cuando el producto no existe; lo tratamos como agotado.
if stock == 0:
    estado = "agotado"
```

### 8. Una función, una responsabilidad

❌ Evita mezclar cálculo y presentación:

```python
def generar_informe(cesta, catalogo):
    total = 0
    for linea in cesta:
        if linea["cantidad"] <= 0:
            continue
        producto = catalogo[linea["id"]]
        total += producto["precio"] * linea["cantidad"]

    print(f"Productos en la cesta: {len(cesta)}")
    print(f"Total: {total} €")
```

✅ Prefiere separar el cálculo del informe:

```python
def calcular_total(cesta, catalogo):
    total = 0
    for linea in cesta:
        if linea["cantidad"] <= 0:
            continue
        producto = catalogo[linea["id"]]
        total += producto["precio"] * linea["cantidad"]
    return total


def generar_informe(cesta, catalogo):
    total = calcular_total(cesta, catalogo)
    print(f"Productos en la cesta: {len(cesta)}")
    print(f"Total: {total} €")
```

### 9. Pruebas legibles

❌ Evita:

```python
def test_total():
    cesta = [{"id": "leche", "cantidad": 2}]
    catalogo = {"leche": {"precio": 2}}

    assert calcular_total(cesta, catalogo) == 4
```

✅ Prefiere:

```python
def test_calcular_total_ignora_cantidades_no_positivas():
    cesta = [
        {"id": "leche", "cantidad": 2},
        {"id": "pan", "cantidad": 0},
    ]
    catalogo = {
        "leche": {"precio": 2},
        "pan": {"precio": 1},
    }

    total = calcular_total(cesta, catalogo)

    assert total == 4
```

El nombre de la prueba describe el comportamiento y el cuerpo separa preparación, acción y comprobación.

## La claridad no es escribir más líneas

- `total = sum(precios)` es claro; no lo reemplaces por un bucle con acumulador solo para que parezca más explícito.
- Una comprensión simple puede ser la forma más clara: `activos = [producto for producto in productos if producto.activo]`.
- No crees variables que solo repiten el nombre de la función: `resultado = calcular(...)` seguido de `return resultado` no aporta nada.
- No dividas una función en muchas funciones de dos líneas si con eso desaparece el recorrido principal.

## Al revisar código existente

1. Lee el recorrido principal de principio a fin y descríbelo en pasos.
2. Si un paso no se puede explicar sin mirar varias líneas a la vez, divídelo o renómbralo.
3. Cambia solo lo que puedas justificar; no reescribas el archivo entero si no hace falta.
4. Ejecuta las pruebas y, si el proyecto los usa, el formateador y el linter después de cada cambio.

## Antes de terminar

- [ ] ¿Puedo describir el recorrido principal en pasos sencillos?
- [ ] ¿Los nombres dicen qué contiene cada variable?
- [ ] ¿Hay condiciones o errores ocultos dentro de una sola línea?
- [ ] ¿Los números y textos "mágicos" tienen nombre?
- [ ] ¿Siguen pasando las pruebas?
