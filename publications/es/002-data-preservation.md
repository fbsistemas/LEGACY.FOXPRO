# FoxPro 2.6a: arquitectura de datos y preservación sin pérdida

**LEGACY.FOXPRO — Publicación 002 — Edición 0.1.0 — 22 de diciembre de 2026**

Facundo Barú (FBSistemas), proyecto e investigación con asistencia de IA.

[English edition](../en/002-data-preservation.md) · [Índice](README.md) · [Publicación 001](001-language-runtime-and-migration.md)

## Resumen

La unidad de migración de una aplicación xBase no es necesariamente un DBF aislado. Una tabla, sus memos, índices y código pueden formar un conjunto cuyo significado depende del instante de captura. Exportar únicamente las filas activas a CSV puede perder información irrecuperable: marcas de borrado, representaciones originales, punteros a memos y expresiones de índices. Esta publicación explica el perfil clásico y propone una capa de conservación antes de interpretar o transformar los datos.

**Evidencia:** D = documentación histórica; P = propuesta de ingeniería; T = experimento sintético ejecutado; V = pendiente de comprobar en FoxPro 2.6a real. No abarca todos los dialectos DBF, no es un lector de producción ni una especificación exhaustiva FPT/CDX.

## 1. La unidad lógica de conservación

| Artefacto | Contenido principal | Riesgo al separarlo |
|---|---|---|
| DBF | Estructura, registros físicos y referencias | Perder relaciones o interpretar erróneamente los datos |
| FPT | Contenido variable de memos y otros tipos | Punteros sin contenido o contenido de otro corte |
| CDX | Índices compuestos y etiquetas | Perder orden, expresiones o selección efectiva |
| IDX | Índice separado | Confundir comportamiento con CDX |
| PRG / SPR / MPR | Reglas que abren, consultan y modifican | Ignorar el contexto de uso |

No dar por saludable una copia porque su DBF abre. Un FPT puede pertenecer a una revisión distinta: un puntero aparentemente válido podría identificar otro contenido. Q105320 ilustra la dependencia de los memos al acceder desde otro programa [6]. Q114278 documenta que abrir nuevamente una tabla con IDX altera el orden en la primera instancia en una situación específica de 2.6/2.6a, no observada allí con CDX [4].

## 2. Anatomía de un DBF clásico

D: Q98743 explica la estructura de encabezados en FoxPro, incluyendo variantes clásicas [1]. La tabla siguiente identifica offsets de base cero relevantes para el perfil estudiado. No extenderla automáticamente a Visual FoxPro o dBASE.

| Offset hexadecimal | Bytes | Interpretación |
|---|---:|---|
| 00 | 1 | Identificador de formato (0x03 sin memo en varios dialectos; 0xF5 FoxPro con memo) |
| 01–03 | 3 | Componentes de fecha de modificación |
| 04–07 | 4 | Registros declarados, little-endian |
| 08–09 | 2 | Offset inicial de datos, little-endian |
| 0A–0B | 2 | Ancho de registro, little-endian |
| 1C | 1 | Indicador de índice estructural en el perfil documentado [1] |
| 20... | variable | Descriptores de campo, 32 bytes por descriptor |
| después de descriptores | 1 | Terminador 0x0D |

El registro físico comienza con un byte marcador: 0x20 activo, 0x2A marcado para borrado. Preservar ambos sin promover el borrado como registro operativo. No usar la cantidad visible con SET DELETED como recuento físico. La posición física no es una clave de negocio estable entre instantáneas. PACK puede eliminar y reorganizar registros; ZAP vacía la tabla. No ejecutar ninguno sobre originales [5].

Para el perfil clásico sin extensiones, la fórmula de comprobación es:

```text
fin_declarado = inicio_datos + cantidad_declarada * ancho_registro
registro_i = inicio_datos + (i - 1) * ancho_registro   # i desde 1
```

Comprobar límites antes de acceder. La presencia de bytes adicionales puede representar un terminador, extensiones o anomalías: no deducir automáticamente nuevos registros. Si el fin declarado excede el tamaño, crear diagnóstico. Nunca editar el contador para ocultar la discrepancia. Un hash igual acredita igualdad de bytes, no autenticidad, fecha común ni significado.

### 2.1 Descriptores y tipos

Cada descriptor clásico contiene nombre, código de tipo y dimensiones; consultar [1] para el tratamiento de anchuras según tipo. En este perfil, M(10) contiene una referencia, no el texto. La compatibilidad con anchos mayores, tipos General/Picture y otras extensiones debe tratarse explícitamente.

| Tipo | Política de destino propuesta |
|---|---|
| C | Preservar bytes, espacios, código de página confirmado y valor decodificado |
| N | Decimal exacto con escala; distinguir vacío, cero, inválido y desbordamiento |
| D | Fecha y representación original; no fabricar una fecha para blanco/inválido |
| L | Conservar byte y estado interpretado; desconocido no equivale a falso |
| M | Preservar referencia y estado de resolución; bytes de memo separados |

No convertir códigos C en enteros por comodidad. Un código "000012" podría ser una identidad con ancho significativo. No asumir codificación por el sistema operativo del equipo que abre la copia. Probar acentos y caracteres especiales con valores autorizados.

## 3. FPT: punteros, bloques y contenido

La nota histórica de Microsoft [2] distingue encabezados de memo FoxPro de los dBASE IV en un defecto de conversión de 2.6, corregido en 2.6a. Las notas comunitarias de formato [3] describen una cabecera FPT de 512 bytes y una organización de bloques para FoxPro 2.x. Su descripción debe contrastarse con archivos de cada versión.

| Posición | Perfil FPT estudiado |
|---|---|
| 0–3 | Referencia al siguiente bloque libre |
| 6–7 | Tamaño del bloque en bytes |
| bloque indicado por puntero | cabecera de contenido: tipo (4 bytes), longitud (4 bytes), cuerpo |

Los enteros binarios de este perfil FPT se interpretan big-endian, a diferencia de los campos de geometría DBF antes descritos. El offset se obtiene multiplicando número de bloque por tamaño del bloque, no sumando 512 por segunda vez. El encabezado del archivo ocupa 512 bytes; el primer bloque utilizable depende de la dimensión. En el experimento sólo se admite bloque de 512 bytes y tipo 1 de texto. Otros tamaños y contenidos deben tratarse como no soportados hasta verificarlos; no son automáticamente corruptos.

La referencia ASCII M(10) de la tabla sintética se interpreta como entero decimal no negativo. La ausencia de referencia se distingue de un memo presente de longitud cero. Nunca confundir FPT con DBT ni reutilizar un puntero antiguo después de compactar. Conservar la longitud declarada y el tipo aunque la interpretación falle.

### 3.1 Estados de resolución (P)

| Estado | Significado |
|---|---|
| no_pointer | El perfil reconoce ausencia de referencia |
| resolved | Contenido obtenido, incluso cuerpo de longitud cero |
| missing_sidecar | Falta el archivo asociado |
| invalid_pointer | Representación no reconocida por el perfil |
| out_of_bounds | El bloque no tiene cabecera completa dentro del archivo |
| truncated_memo | Longitud declarada excede los bytes disponibles |
| unsupported_fpt / unsupported_type | Variante no implementada |
| size_limit | Límite del ejemplo, no necesariamente error de la fuente |

Un archivo pesado se inspecciona con lecturas acotadas por offset y longitud, usando metadatos de sistema, no mediante lectura total sin límite. El modelo de demostración usa bytes en memoria **sólo porque sus archivos son sintéticos y diminutos**. Para un migrador real: distribución de bloques, referencias compartidas, solapamientos, asignación y punteros huérfanos requieren diagnóstico adicional. No ejecutar ni renderizar objetos desconocidos.

## 4. CDX e IDX: reconstruir significado, no páginas

CDX almacena etiquetas de índice; IDX representa un índice separado. Q98743 describe un indicador de CDX estructural [1], y Q114278 advierte sobre diferencias operativas específicas [4]. Este artículo no decodifica nodos CDX.

Para cada índice, recuperar de fuentes, metadata autorizada o ejecución aislada:

- nombre de etiqueta, expresión de clave y tipo de resultado;
- orden ascendente/descendente y colación;
- filtro de inclusión, reglas de duplicados y borrados;
- condiciones de SET ORDER, SET EXACT/NEAR, relación de áreas y SEEK;
- pruebas de existencia, igualdad, orden y cardinalidad.

El índice moderno debe derivarse de la regla comprobada. Una expresión compuesta requiere pruebas antes de traducirse a una función SQL. No confundir UNIQUE de un índice histórico con una restricción de unicidad de dominio. Un índice puede omitir registros sin que éstos deban eliminarse.

## 5. Experimento reproducible (T)

El archivo [preservation_demo.py](../../examples/002/preservation_demo.py) crea en memoria un perfil artificial compatible con los offsets estudiados. No requiere FoxPro ni archivos externos. El experimentador debe usar Python 3 y ejecutar:

```sh
python examples/002/preservation_demo.py
```

| Propiedad sintética | Valor |
|---|---:|
| Campos | 2 (CODE C(6), NOTE M(10)) |
| Encabezado DBF | 97 bytes |
| Ancho de registro | 17 bytes |
| Registros físicos | 5 |
| Activos / borrados | 4 / 1 |
| Tamaño DBF | 183 bytes |
| Tamaño FPT | 1536 bytes |

La primera fila y la borrada apuntan al mismo memo. Una fila no tiene referencia, otra contiene un puntero fuera de rango y otra apunta a un cuerpo de longitud cero. El test conserva las cinco filas y recompone el DBF byte por byte, verificando SHA-256. Las 14 pruebas se ejecutaron con éxito: incluyen truncamiento, discrepancia del contador, marcador desconocido, tamaño de bloque no soportado, tipo de memo no soportado y ausencia del FPT. Se publicó únicamente el generador sintético, no una base de datos real.

**Límite importante:** los archivos se construyeron por código, no por FoxPro 2.6a. Un test de ida y vuelta confirma el funcionamiento de nuestra geometría y contrato, no certifica interoperabilidad con el runtime. El programa rechaza otras geometrías y no es un importador general ni un reparador. No reconstruye FPT/CDX completos.

## 6. Arquitectura de migración propuesta (P)

Dividir las capas:

1. **Original:** archivos inmutables, manifest con hash, ruta, tamaño y snapshot consistente.
2. **Staging físico:** header, descriptores, registros, recno de la instantánea, marcador, trailer, bytes y punteros.
3. **Resolución:** interpretación de campos, memos, candidatos, códigos repetidos y vínculos no resueltos.
4. **Dominio:** entidades normalizadas, claves independientes, restricciones verificadas, relaciones, auditoría.
5. **Conciliación:** comparar conteos, hashes, valores, vínculos, informes y efectos; investigar toda excepción.

Cada valor promovido debe conservar trazabilidad hacia snapshot, archivo, número de registro, campo y versión del mapping. Una tabla de incidencias no es una papelera: preservar el motivo e impedir promociones no autorizadas.

Para captura operativa: acordar ventana de mantenimiento o mecanismo consistente, detener escritores cuando corresponda, verificar copias y restauración antes de continuar. No sincronizar ambas bases de forma bidireccional improvisada. Si ya se admitieron escrituras en destino, un retorno requiere conservar y reconciliar el delta.

## 7. Próximas verificaciones (V)

Generar tablas en FoxPro real con variantes de tamaños de bloque, texto vacío, contenido largo, marcas de borrado, índices estructurales y separados, claves duplicadas, reindexación y PACK en copias. Comparar bytes y comportamiento de navegación. Investigar colación, formatos no soportados y lectura acotada de FPT reales en laboratorio autorizado. La prueba sintética no reemplaza estas verificaciones.

## Referencias

1. Microsoft, [KB Q98743 — DBF header structure](https://jeffpar.github.io/kbarchive/kb/098/Q98743/), applicable to FoxPro 2.x and specified Visual FoxPro versions. Consult the dialect-specific caveats.
2. Microsoft, [KB Q114146 — Memo block size conversion defect](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/114146), 2.6 and correction in 2.6a.
3. [Xbase File Format Description](https://unpkg.com/dbffile@1.12.0/doc/xbase-file-format-description.html), community historical format notes, FPT section. Secondary source; verify variants independently.
4. Microsoft, [KB Q114278 — Table loses order when used again](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/114278), 2.6/2.6a, IDX versus CDX.
5. Microsoft, [KB Q135616 — Record removal commands](https://ftp.zx.net.nz/pub/Patches/ftp.microsoft.com/MISC/KB/en-us/135/616.HTM), historical archive; do not run its destructive examples on originals.
6. Microsoft, [KB Q105320 — Missing memo file](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/105320), historical ODBC case.
