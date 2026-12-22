# Microsoft FoxPro 2.6a para Windows: lenguaje, arquitectura de ejecución e ingeniería de migración

**LEGACY.FOXPRO — Publicación 001 — Edición 0.1.0 — 22 de diciembre de 2026**

Facundo Barú (FBSistemas), proyecto e investigación con asistencia de IA.

[English edition](../en/001-language-runtime-and-migration.md) · [Índice](README.md)

## Resumen

Migrar un sistema FoxPro no consiste en traducir cada instrucción a otro lenguaje. Consiste en identificar las reglas de negocio ocultas en el código, los datos, los índices, los estados de ejecución y los procedimientos humanos, preservando aquello que no se conoce todavía. Este texto propone un método reproducible y ofrece una introducción técnica a FoxPro 2.6a para Windows. No es un manual oficial ni una referencia exhaustiva del lenguaje.

**Evidencia:** D = documentado en fuentes históricas; P = propuesta de ingeniería; V = verificación pendiente; T = prueba sintética ejecutada. Los ejemplos FoxPro de este artículo son nuevos y didácticos; no fueron ejecutados con el runtime original. Las antiguas notas de Microsoft se consultaron a través de archivos públicos; no se reproducen sus ejemplos. Las referencias a 2.6 y 2.5 se distinguen de las de 2.6a. Todos los ejemplos y datos de esta publicación son sintéticos.

## 1. Contexto histórico y modelo de ejecución

FoxPro 2.6a para Windows pertenece a la familia xBase anterior a Visual FoxPro. La enumeración de versiones y el parche 2.6a están documentados en [1–2]. No debe presuponerse que un comando, propiedad, tipo de datos o modelo de objetos de Visual FoxPro 9 existía en 2.6a.

El estado de una aplicación puede representarse conceptualmente (P) así:

- área de trabajo activa y áreas abiertas;
- alias de tablas, posición de cada cursor, orden y filtros;
- relaciones entre áreas;
- variables de memoria, procedimientos y pila de ejecución;
- opciones SET, directorio, rutas, estado de lectura de pantalla;
- archivos, impresoras y procesos externos.

La misma instrucción puede producir efectos distintos según ese estado. La base del análisis es registrar el contexto antes de cada operación, no sólo el nombre del comando. Microsoft documentó una diferencia de contexto de área en BROWSE entre 2.6 y 2.6a [5].

## 2. Introducción al lenguaje

| Familia | Ejemplos | Pregunta para la migración |
|---|---|---|
| Flujo | IF/ELSE/ENDIF, DO WHILE/ENDDO, FOR/ENDFOR, DO CASE/ENDCASE, SCAN/ENDSCAN | ¿Qué caminos alcanzan una modificación? |
| Trabajo con tablas | SELECT, USE, GO TOP, SKIP, SEEK, LOCATE | ¿Sobre qué área y orden se opera? |
| Estado | SET ORDER, SET FILTER, SET RELATION, SET EXACT, SET DELETED | ¿Qué condiciones cambian el resultado? |
| Registros | APPEND BLANK, REPLACE, SCATTER, GATHER, DELETE, RECALL | ¿Se modifica un búfer, un registro o una tabla? |
| Procedimientos | DO, PROCEDURE, FUNCTION, RETURN, PRIVATE, PUBLIC | ¿Qué valores y áreas cambian al llamar? |
| Interfaz | @ ... SAY, @ ... GET, READ, VALID, WHEN | ¿En qué interacción se valida o guarda? |
| Salida | REPORT FORM, COPY TO, RUN | ¿Es consulta, exportación o un efecto externo? |

Los nombres son un mapa de estudio, no una gramática completa ni una declaración de equivalencia a un lenguaje nuevo. Las líneas comentadas, cadenas, continuaciones, macros y directivas de generación requieren tratamiento léxico, no sólo expresiones regulares. Por ejemplo, una palabra REPLACE dentro de una cadena no es por sí misma una escritura. La sustitución mediante & puede producir expresiones o destinos que el análisis estático no determina.

### 2.1 Áreas de trabajo, alias y búsqueda

En el siguiente ejemplo se presupone una tabla sintética ITEMS.DBF con CODE de tipo C(6), LABEL de tipo C y una etiqueta de índice CODE previamente creada sobre el campo CODE. Se ejecutaría únicamente en una copia de laboratorio.

```foxpro
SELECT 0
USE items ALIAS itemset
SET ORDER TO TAG code
SET EXACT ON
SET DELETED ON
SEEK "000001"
IF FOUND()
    ? itemset.label
ELSE
    ? "No match"
ENDIF
```

SELECT de área no equivale a SELECT de SQL. Una búsqueda indexada depende de su expresión de clave y de su orden; no se debe sustituir una búsqueda por "el registro más próximo". Diferenciar búsqueda exitosa, posición del puntero, registro borrado y duplicado. El ejemplo no prueba todos esos casos: contiene sólo el camino simple (V). La nota Q124880 documenta un problema de FIND numérico en 2.6a [6]; la corrección hacia SEEK tampoco autoriza a prescindir de pruebas de colación y tipos. Q119898 muestra que una expresión de filtro puede depender de una variable que ya no está disponible [7].

Para SET RELATION, registrar área padre, expresión, alias hijo, índice hijo, posicionamiento, cardinalidad real y cualquier SET SKIP. Una relación de navegación no equivale automáticamente a una llave foránea relacional. Una llamada puede cambiar el área activa. Al unir dos caminos de análisis que no coinciden, conservar el estado como desconocido y revisar, no escoger el primero.

### 2.2 Memoria y escritura

SCATTER y GATHER son familias que relacionan valores de registro con almacenamiento de memoria; sus variantes, selección de campos y cláusulas deben identificarse. Separar tres momentos: carga de valores, edición y persistencia. m.nombre señala una variable de memoria; alias.campo designa un campo. Nunca inferir de una variable homónima que siempre coincide con la columna. PRIVATE y PUBLIC afectan disponibilidad; investigar los parámetros, errores, callbacks y llamadas indirectas.

Para pruebas futuras medir qué se guarda si el usuario cancela, si falla la segunda escritura de una secuencia o si otro operador modifica el registro entre lectura y confirmación. RLOCK/FLOCK y apertura compartida/exclusiva deben investigarse por circuito. No atribuir a una secuencia de APPEND/REPLACE atomicidad que no se ha demostrado.

## 3. Pantallas, menús, informes y Win16

El Screen Builder genera código de pantalla; las directivas de generación y READ participan en la ejecución [8]. No basta con recuperar las coordenadas de un formulario. Identificar setup, GET, WHEN, VALID, READ, rutinas de actualización y cleanup; probar teclado, pérdida de foco, cancelación y guardado. La nota Q129958 describe un comportamiento particular al ocultar ventanas en 2.6a [9]. Se trata de un ejemplo de por qué la versión importa.

| Archivos | Qué preservar |
|---|---|
| PRG / FXP | fuente y compilado |
| SCX / SCT; SPR / SPX | diseñador de pantalla, memos y programas generados |
| MNX / MNT; MPR / MPX | diseño y programas de menú |
| FRX / FRT | diseño de informes y textos/expresiones asociados |
| PJX / PJT; APP / EXE | proyecto, memos y artefactos construidos |

La referencia de extensiones históricas [3] cubre diversas versiones; comprobar extensión, contenido y dependencias en cada caso. Preservar diseño y generado por separado; no regenerar sobre una única copia, pues puede contener intervenciones manuales. Un botón llamado «Imprimir» puede incluir escrituras antes o después de REPORT FORM (P: buscar esas operaciones, no suponer que existen en toda aplicación).

La capa Windows de 16 bits puede incluir diálogos, impresión, acceso a archivos, bibliotecas y aplicaciones externas. Q131634 documenta RUN /N y llamadas a Windows con FOXTOOLS en 2.6a [10]; Q108429 documenta el puente a DLL de 16 bits y diferencia la solución posterior de Visual FoxPro [13]. Registrar argumentos, dependencias y contrato de cada integración, sin atribuir cada instrucción xBase a una función Win16 particular. NTVDM pertenece a Windows NT de 32 bits x86; Microsoft declara que no está disponible en x64/ARM [12]. Eso no equivale a decir que toda alternativa de virtualización sea imposible. La migración propuesta elimina esa dependencia, no replica el sistema operativo.

## 4. Almacenamiento e integridad

DBF conserva estructura y registros; FPT puede contener memos de la tabla; CDX/IDX representan índices. Un archivo de memo faltante no demuestra que los campos estén vacíos [11]. Q98743 describe campos estructurales del encabezado DBF [4]. En el perfil clásico señalado por esa referencia, los offsets cero-basados 4–7, 8–9 y 10–11 contienen respectivamente número declarado de registros, inicio de datos y ancho de registro. Interpretar los enteros little-endian y verificar versión, límites y terminador de descriptores; no adoptar una distribución de bytes de Visual FoxPro posterior sin identificar el dialecto.

El enfoque de conservación (P):

1. Capturar todos los archivos dependientes en un corte consistente con autorización, sin escritores concurrentes o mediante un mecanismo de respaldo verificado.
2. Registrar SHA-256, longitud, ruta relativa y procedencia. Conservar originales inmutables.
3. Parsear encabezado, descriptores, registros físicos, marca de borrado y bytes sobrantes; si difieren conteo declarado y físico, diagnosticar, nunca truncar para "arreglar".
4. Mantener tipos y valores originales hasta verificar codificación. Separar blanco, inválido, cero, falso y ausencia. Usar decimal exacto para valores monetarios.
5. Para memos, preservar punteros, tamaños y diagnósticos; validar bloques y longitudes con lectura acotada. No cargar archivos masivos enteros por rutina. No incluir todavía aquí un parser FPT completo: queda pendiente su perfil por versión.
6. Documentar expresiones TAG, filtros, orden y colación. Preservar índices originales; construir índices SQL nuevos a partir de reglas comprobadas, no copiar páginas físicas.
7. Comparar conteos, hashes, registros, referencias y valores. No ejecutar PACK, ZAP, REINDEX ni reparar cabeceras sobre la única copia.

## 5. Ejemplo ejecutado: contrato moderno de búsqueda exacta

Supongamos una aplicación ficticia cuyos códigos son cadenas ASCII de seis dígitos, y acepta ceros iniciales implícitos en la entrada. La regla de excluir 000000 es una decisión de este ejemplo, no de FoxPro. Este código Python representa un contrato de destino en memoria, no un lector DBF ni una emulación de SEEK, SET EXACT o SET NEAR.

```python
def lookup(code, records):
    if not isinstance(code, str) or not (1 <= len(code) <= 6) or not code.isascii() or not code.isdecimal():
        return "invalid", []
    key = code.zfill(6)
    if key == "000000":
        return "invalid", []
    active = [r for r in records if r["key"] == key and not r["deleted"]]
    return ("missing" if not active else "unique" if len(active) == 1 else "ambiguous"), active

records = [
    {"key": "000001", "deleted": False},
    {"key": "000002", "deleted": False},
    {"key": "000002", "deleted": False},
    {"key": "000003", "deleted": True},
]
for value, expected in [
    ("1", "unique"), ("000001", "unique"), ("2", "ambiguous"),
    ("3", "missing"), ("4", "missing"), ("0", "invalid"), ("1e2", "invalid"),
    ("1234567", "invalid"), ("-1", "invalid"), ("١", "invalid"), (1, "invalid")
]:
    assert lookup(value, records)[0] == expected, (value, expected)
print("11 synthetic assertions passed")
```

**T:** 11 aserciones ejecutadas con Python, todas aprobadas. Se prueban normalización, ausencia, duplicados, borrados y caracteres inválidos. El estado ambiguo no elige el primer resultado. No se ejecutó FoxPro para verificar equivalencia. En una base real se reemplazaría la búsqueda en memoria por una consulta parametrizada, con restricciones y permisos conforme al dominio.

## 6. Metodología de migración verificable

| Paso | Producto verificable |
|---|---|
| Preservar | manifest, snapshot y restauración de prueba |
| Inventariar | extensiones, hashes, fuentes y variantes |
| Interpretar | diccionario versionado, parser parcial y límites |
| Rastrear | grafo de llamadas, áreas, lecturas/escrituras candidatas |
| Reconstruir | reglas con referencias de archivo/línea y estados |
| Resolver | decisiones operativas y conflicto de evidencia |
| Modelar | esquema staging sin pérdida y modelo de dominio separado |
| Construir | transacciones, control de concurrencia, permisos y auditoría |
| Comparar | fixtures de origen, resultados, informes y efectos |
| Cortar | ensayo, respaldo, aprobación y reversión sin pérdida |

Un modelo de IA puede ayudar a detectar patrones y priorizar preguntas; nunca debe decidir arbitrariamente cuál de dos copias históricas es la vigente, inventar faltantes, ni declarar exitoso un ensayo que no ejecutó. La intervención humana establece qué comportamiento sigue siendo útil y cuáles defectos se corrigen deliberadamente. El resultado esperado es equivalencia funcional aprobada, no imitación de todos los errores.

Pruebas comparativas pendientes (V): variar SET DELETED/EXACT/NEAR/ORDER; duplicados y claves parciales; filtro dependiente de variables; contexto tras DO/READ; cancelación, fallo de escritura y concurrencia; salida con filtros y totales; restauración del snapshot. Registrar runtime, versión, configuración, fixture y resultado; un resultado sintético moderno nunca sustituye al oráculo del legado aislado. Para el corte final, detener escrituras antiguas, capturar, reconciliar, obtener aceptación y habilitar. Después de nuevas escrituras, cualquier retorno debe preservar y reconciliar esos cambios.

## 7. Límites de esta edición

Es una introducción y marco de ingeniería. No cubre todas las cláusulas, formatos binarios, diferencias por plataforma, compilados, errores, manejo completo de macros ni semántica de índices. Hace falta probar FoxPro 2.6a en un laboratorio autorizado. No se publican binarios de Microsoft, manuales propietarios, fuentes de clientes ni datos reales. Las licencias de publicaciones futuras se acordarán por separado.

## Referencias

1. Microsoft, KB Q109843, [FoxPro and FoxBASE version history](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/109843).
2. Microsoft, KB Q102893, [FoxPro 2.6a patch information](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/102893).
3. Microsoft, KB Q86907, [Fox database file extensions](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/86907).
4. Microsoft, KB Q98743, [DBF header structure](https://jeffpar.github.io/kbarchive/kb/098/Q98743/).
5. Microsoft, KB Q119902, [Work-area context in BROWSE; correction in 2.6a](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/119902).
6. Microsoft, KB Q124880, [FIND defect in FoxPro 2.6a](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/124880).
7. Microsoft, KB Q119898, [Filter expressions and variable lifetime](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/119898).
8. Microsoft, KB Q126938, [Screen Builder and generated READ](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/126938).
9. Microsoft, KB Q129958, [READ-level behavior when hiding a window](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/129958).
10. Microsoft, KB Q131634, [RUN /N and FOXTOOLS in 2.6a](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/131634).
11. Microsoft, KB Q105320, [Missing memo sidecar](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/105320).
12. Microsoft Learn, [NTVDM and 16-bit app support](https://learn.microsoft.com/en-us/windows/compatibility/ntvdm-and-16-bit-app-support).
13. Microsoft, KB Q108429, [FOXTOOLS and Windows DLL calls](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/108429).

