# Modelo de datos

Motor: **PostgreSQL 16** en producción; **SQLite en memoria** en pruebas. ORM: SQLAlchemy 2
(estilo 2.0, `Mapped[]` / `mapped_column`), migraciones con Alembic. Reglas: `specs/business-rules.md`.
Las referencias `P-xx` remiten a la sección "Decisiones tomadas" de business-rules.md (P-01..P-18
del 2026-12-14; P-19..P-25 del 2026-12-15).

## Convenciones

- Tablas y columnas en español, `snake_case`, plural en tablas. Un modelo por archivo en
  `backend/app/models/<entidad>.py`.
- PK `id` entera autoincremental (`Integer`; `BigInteger` en `movimientos`). `inventario` usa PK
  compuesta.
- Fechas: `DateTime(timezone=True)` (`timestamptz`), siempre en **UTC**, con `server_default=now()`.
  En SQLite vuelven sin zona: los schemas las normalizan a UTC.
- Medidas en **metros**, pesos en **kg**, volúmenes en **m³**, tipo `Numeric` (Python `Decimal`).
- Cantidades (`inventario`, `movimientos`, `sugerencias_ubicacion`): **`NUMERIC(14,3)`** desde el
  inicio (decisión P-09), en la `unidad_medida` del producto (unidades, kg, litros, metros). Si
  `productos.permite_decimales = false`, el servicio rechaza cantidades con decimales (422). Nunca
  `float` en Python.
- Enumeraciones como `String` + `CHECK` (`sa.Enum(..., native_enum=False, create_constraint=True)`),
  portable entre PostgreSQL y SQLite.
- JSON: `JSON().with_variant(JSONB(), "postgresql")`.
- FK con `ON DELETE RESTRICT` salvo que se indique otra cosa: no se borra nada con historia.
- Elementos **solo PostgreSQL** (en la migración, con `if op.get_context().dialect.name == "postgresql"`):
  trigger de inmutabilidad de `movimientos`, índice GIN `pg_trgm` de búsqueda y rol de BD de solo
  lectura para MCP. Las pruebas en SQLite no los cubren (ver architecture.md, estrategia de pruebas).
- En SQLite de pruebas se activa `PRAGMA foreign_keys=ON` en cada conexión.

## Diagrama entidad-relación

```mermaid
erDiagram
    USUARIOS {
        int id PK
        string username UK
        string nombre
        string password_hash
        string rol "admin|supervisor|operario|consulta"
        bool activo
        timestamptz creado_en
        timestamptz actualizado_en
    }
    ALMACEN {
        smallint id PK "siempre 1"
        string nombre
        numeric largo_m
        numeric ancho_m
        numeric alto_m
        numeric entrada_x
        numeric entrada_z
        timestamptz actualizado_en
    }
    CONFIGURACION {
        smallint id PK "siempre 1"
        numeric factor_reposicion "default 2, CHECK >= 1"
        numeric ancho_min_pasillo_m "default 2.5, CHECK > 0"
        smallint ventana_rotacion_dias "default 30, CHECK 1..365"
        timestamptz actualizado_en
        int actualizado_por FK
    }
    ZONAS {
        int id PK
        string codigo UK
        string nombre
        string descripcion
    }
    PASILLOS {
        int id PK
        int zona_id FK
        string codigo
        numeric ancho_m
    }
    ESTANTES {
        int id PK
        int pasillo_id FK
        string codigo
        numeric largo_m
        numeric fondo_m
        numeric alto_m
    }
    NIVELES {
        int id PK
        int estante_id FK
        smallint numero
        numeric alto_m
        numeric capacidad_kg
        numeric capacidad_m3
        bool activo
    }
    PRODUCTOS {
        int id PK
        string sku UK
        string nombre
        string categoria
        string unidad_medida
        numeric largo_m
        numeric ancho_m
        numeric alto_m
        numeric volumen_m3 "calculada"
        numeric peso_kg
        numeric stock_minimo "NUMERIC(14,3)"
        bool permite_decimales "default false"
        bool activo
    }
    INVENTARIO {
        int producto_id PK, FK
        int nivel_id PK, FK
        numeric cantidad "NUMERIC(14,3), CHECK >= 0"
        timestamptz actualizado_en
    }
    MOVIMIENTOS {
        bigint id PK
        string tipo "ENTRADA|SALIDA|TRASLADO|AJUSTE"
        int producto_id FK
        numeric cantidad "NUMERIC(14,3), CHECK > 0"
        int origen_nivel_id FK
        int destino_nivel_id FK
        int usuario_id FK
        timestamptz fecha
        bigint movimiento_ref_id FK, UK
        string motivo
        int sugerencia_id FK, UK
    }
    SUGERENCIAS_UBICACION {
        int id PK
        int producto_id FK
        numeric cantidad "NUMERIC(14,3), CHECK > 0"
        int origen_nivel_id FK
        int usuario_id FK
        string estado "pendiente|confirmada|ignorada"
        json propuestas
        string fuente "llm|determinista"
        int nivel_confirmado_id FK
        int confirmada_por FK
        int ia_consulta_id FK
        timestamptz creado_en
        timestamptz resuelta_en
    }
    IA_CONSULTAS {
        int id PK
        int usuario_id FK
        string tipo "chat|sugerencia|layout"
        string pregunta
        string respuesta
        json herramientas
        string proveedor
        string modelo
        string estado "ok|error|fallback"
        string resultado_sugerencia "pendiente|aceptada|ignorada, solo tipo sugerencia"
        int duracion_ms
        timestamptz creado_en
    }
    MODELOS_3D {
        int id PK
        int version UK
        string estado "borrador|publicado|archivado"
        json layout
        bool valido
        json errores
        json advertencias
        string origen "ia|determinista|manual"
        string estructura_hash "SHA-256 de zonas, pasillos, estantes y niveles, sin inventario"
        int ia_consulta_id FK
        int creado_por FK
        int publicado_por FK
        timestamptz creado_en
        timestamptz publicado_en
    }

    ZONAS ||--o{ PASILLOS : contiene
    PASILLOS ||--o{ ESTANTES : contiene
    ESTANTES ||--o{ NIVELES : contiene
    PRODUCTOS ||--o{ INVENTARIO : "se guarda en"
    NIVELES ||--o{ INVENTARIO : almacena
    PRODUCTOS ||--o{ MOVIMIENTOS : mueve
    USUARIOS ||--o{ MOVIMIENTOS : registra
    NIVELES |o--o{ MOVIMIENTOS : "origen"
    NIVELES |o--o{ MOVIMIENTOS : "destino"
    MOVIMIENTOS |o--o| MOVIMIENTOS : "AJUSTE corrige"
    SUGERENCIAS_UBICACION |o--o| MOVIMIENTOS : "se confirma en"
    PRODUCTOS ||--o{ SUGERENCIAS_UBICACION : "para"
    USUARIOS ||--o{ SUGERENCIAS_UBICACION : solicita
    NIVELES |o--o{ SUGERENCIAS_UBICACION : "nivel confirmado"
    USUARIOS ||--o{ IA_CONSULTAS : pregunta
    IA_CONSULTAS |o--o| SUGERENCIAS_UBICACION : origina
    IA_CONSULTAS |o--o| MODELOS_3D : genera
    USUARIOS ||--o{ MODELOS_3D : "crea / publica"
    USUARIOS |o--o{ CONFIGURACION : "actualiza"
```

`ALMACEN` es una tabla de una sola fila (alcance: un solo almacén); no tiene FK hacia zonas porque
no hay más de un almacén (HU-33 Won't). `CONFIGURACION` también es de una sola fila (P-20) y no se
relaciona con otras tablas salvo `actualizado_por`.

## Tablas

### usuarios

| columna | tipo | nulo | default | notas |
|---|---|---|---|---|
| id | integer | no | serial | PK |
| username | varchar(50) | no | | UNIQUE (`ux_usuarios_username`); se guarda en minúsculas |
| nombre | varchar(120) | no | | nombre para mostrar |
| password_hash | varchar(255) | no | | bcrypt (passlib); nunca se devuelve en la API |
| rol | varchar(20) | no | | CHECK `rol IN ('admin','supervisor','operario','consulta')` |
| activo | boolean | no | true | un usuario inactivo no puede iniciar sesión ni usar su token |
| creado_en | timestamptz | no | now() | |
| actualizado_en | timestamptz | sí | | |

No se borran usuarios (tienen movimientos): se desactivan. Índices: el UNIQUE de `username`.

### almacen

| columna | tipo | nulo | default | notas |
|---|---|---|---|---|
| id | smallint | no | 1 | PK, `CHECK (id = 1)`: una sola fila |
| nombre | varchar(100) | no | | |
| largo_m | numeric(8,2) | no | | `CHECK > 0`; eje x |
| ancho_m | numeric(8,2) | no | | `CHECK > 0`; eje z |
| alto_m | numeric(6,2) | no | | `CHECK > 0`; eje y |
| entrada_x | numeric(8,2) | no | 0 | `CHECK (entrada_x BETWEEN 0 AND largo_m)` |
| entrada_z | numeric(8,2) | no | 0 | `CHECK (entrada_z BETWEEN 0 AND ancho_m)` |
| actualizado_en | timestamptz | sí | | |
| actualizado_por | integer | sí | | FK `usuarios.id` |

La crea la migración 0002 con 40 × 25 × 8 m y entrada en (0, 12) (los mismos valores del seed, que no la duplica), así que existe aunque no se corra el seed; `PUT /almacen` la edita y, si faltara, la vuelve a crear. Origen de coordenadas (0,0) en la esquina de la entrada (skill escena-3d-almacen).
El admin registra aquí las medidas y la entrada (P-13); las posiciones de zonas, pasillos y
estantes las propone la IA en el layout. Los parámetros configurables (factor de reposición, ancho
mínimo de pasillo, ventana de rotación) **no** viven aquí: están en `configuracion` (P-20).

### configuracion (parámetros del sistema, una sola fila)

| columna | tipo | nulo | default | notas |
|---|---|---|---|---|
| id | smallint | no | 1 | PK, `CHECK (id = 1)`: una sola fila (`ck_configuracion_una_fila`) |
| factor_reposicion | numeric(5,2) | no | 2 | `CHECK (factor_reposicion >= 1)` (RN-06, AC-56, P-10) |
| ancho_min_pasillo_m | numeric(4,2) | no | 2.50 | `CHECK (ancho_min_pasillo_m > 0)`; umbral de la advertencia `PASILLO_ANGOSTO` del layout (P-15; p. ej. 1,2 m en retail) |
| ventana_rotacion_dias | smallint | no | 30 | `CHECK (ventana_rotacion_dias BETWEEN 1 AND 365)`; ventana de la clasificación ABC (P-16) |
| actualizado_en | timestamptz | sí | | |
| actualizado_por | integer | sí | | FK `usuarios.id` (siempre un admin) |

La crea la migración con los valores por defecto (`INSERT ... (id) VALUES (1)`), así existe aunque
no se corra el seed. Solo el admin la lee y la cambia por la API (`GET/PUT /configuracion`); los
servicios internos (`alerta_service`/`reporte_service`, `layout_service`, rotación ABC y las
herramientas MCP) leen la fila directamente con `configuracion_service.obtener_configuracion(db)`
(alias `obtener`; si la fila faltara, la repone con los valores por defecto). No se borra ni
se inserta otra fila. El rol `wms_lectura` (MCP) tiene `SELECT` sobre esta tabla.

### zonas

| columna | tipo | nulo | default | notas |
|---|---|---|---|---|
| id | integer | no | serial | PK |
| codigo | varchar(10) | no | | UNIQUE (`ux_zonas_codigo`), p. ej. "A" |
| nombre | varchar(80) | no | | |
| descripcion | text | sí | | p. ej. "Alta rotación" |

### pasillos

| columna | tipo | nulo | default | notas |
|---|---|---|---|---|
| id | integer | no | serial | PK |
| zona_id | integer | no | | FK `zonas.id` RESTRICT |
| codigo | varchar(10) | no | | UNIQUE `(zona_id, codigo)` |
| ancho_m | numeric(5,2) | no | 3.00 | `CHECK > 0` |

Índice: `ix_pasillos_zona_id`.

### estantes

| columna | tipo | nulo | default | notas |
|---|---|---|---|---|
| id | integer | no | serial | PK |
| pasillo_id | integer | no | | FK `pasillos.id` RESTRICT |
| codigo | varchar(10) | no | | UNIQUE `(pasillo_id, codigo)`, p. ej. "E3" |
| largo_m | numeric(6,2) | no | | `CHECK > 0` |
| fondo_m | numeric(6,2) | no | | `CHECK > 0` |
| alto_m | numeric(6,2) | no | | `CHECK > 0` |

Índice: `ix_estantes_pasillo_id`. Las posiciones (x, z, rotación) **no** viven aquí: la IA las
propone en el borrador del layout y el admin las revisa o edita antes de publicar (decisión P-13).

### niveles

| columna | tipo | nulo | default | notas |
|---|---|---|---|---|
| id | integer | no | serial | PK; es el `nivel_id` del layout |
| estante_id | integer | no | | FK `estantes.id` RESTRICT |
| numero | smallint | no | | `CHECK (numero >= 1)`; UNIQUE `(estante_id, numero)`; 1 = abajo |
| alto_m | numeric(6,2) | no | | `CHECK > 0` |
| capacidad_kg | numeric(10,2) | no | | `CHECK > 0` (AC-10, RN-03) |
| capacidad_m3 | numeric(10,3) | no | | `CHECK > 0` (AC-10, RN-03) |
| activo | boolean | no | true | un nivel inactivo no recibe mercancía ni cuenta para RN-10 |

Índice: `ix_niveles_estante_id`. La "ruta" legible (`Zona A › Pasillo 1 › Estante E3 › Nivel 2`)
se arma por JOIN; no se guarda. Un nivel solo se desactiva si su inventario es 0; solo se borra si
nunca tuvo movimientos (FK RESTRICT -> 409).

### productos

| columna | tipo | nulo | default | notas |
|---|---|---|---|---|
| id | integer | no | serial | PK |
| sku | varchar(40) | no | | UNIQUE (`ux_productos_sku`), se guarda en mayúsculas (AC-08) |
| nombre | varchar(150) | no | | |
| categoria | varchar(60) | no | | texto libre (sin tabla de categorías en el MVP) |
| unidad_medida | varchar(20) | no | 'unidad' | p. ej. unidad, caja, litro |
| largo_m | numeric(8,4) | no | | `CHECK > 0` (AC-08) |
| ancho_m | numeric(8,4) | no | | `CHECK > 0` |
| alto_m | numeric(8,4) | no | | `CHECK > 0` |
| volumen_m3 | numeric(14,6) | no | | columna calculada `GENERATED ALWAYS AS (largo_m*ancho_m*alto_m) STORED` (`Computed`, PG y SQLite) |
| peso_kg | numeric(10,3) | no | | `CHECK > 0` (AC-08) |
| stock_minimo | numeric(14,3) | no | 0 | `CHECK >= 0` (AC-08, RN-06); mismo tipo que las cantidades |
| permite_decimales | boolean | no | false | si es false, cantidades y `stock_minimo` deben ser enteros (422 `"Este producto solo admite cantidades enteras"`, P-09) |
| activo | boolean | no | true | baja lógica; solo si el stock total es 0 |
| creado_en | timestamptz | no | now() | |
| actualizado_en | timestamptz | sí | | |

La migración 0004 crea la tabla (sin el índice GIN, que crea la 0005 solo en PostgreSQL; el modelo lo declara con `postgresql_using="gin"`) porque `inventario` la referencia por FK y la ocupación necesita `peso_kg` y `volumen_m3`.

Índices: `ux_productos_sku`, `ix_productos_categoria`; en PostgreSQL además
`ix_productos_nombre_trgm` y `ix_productos_sku_trgm` GIN (`gin_trgm_ops`) para `ILIKE '%texto%'` (AC-29, búsqueda < 2 s;
con 1000 productos basta un escaneo, el índice es para crecer). La rotación no se guarda: se calcula
(P-16) como clase ABC por cantidad de salidas en los últimos `configuracion.ventana_rotacion_dias` días
(A = 20 % superior, B = 30 % siguiente, C = resto; sin historial = C). Cambiar `peso_kg` o medidas
de un producto con stock que dejaría un nivel excedido se rechaza con 409 (P-12).

### inventario (stock por nivel)

Proyección materializada del saldo: es la **única** tabla de stock por ubicación y solo la modifica
`movimiento_service` en la misma transacción que inserta el movimiento.

| columna | tipo | nulo | default | notas |
|---|---|---|---|---|
| producto_id | integer | no | | PK compuesta, FK `productos.id` RESTRICT |
| nivel_id | integer | no | | PK compuesta, FK `niveles.id` RESTRICT |
| cantidad | numeric(14,3) | no | 0 | `CHECK (cantidad >= 0)` (RN-01) |
| actualizado_en | timestamptz | no | now() | |

Índices: PK `(producto_id, nivel_id)`; `ix_inventario_nivel_id` (ocupación por nivel, RN-03/RN-11).
Las filas que llegan a 0 se conservan (no hay borrados concurrentes); las consultas de stock filtran
`cantidad > 0` (AC-29 "sin stock").

**Invariante (AC-23).** Para cada (producto, nivel):
`cantidad = Σ cantidad de movimientos con destino = nivel - Σ cantidad de movimientos con origen = nivel`.
Se verifica en `tests/test_inventario_consistencia.py` y con el comando
`python -m app.verificar_inventario` (solo lectura, lista diferencias).

### movimientos (inmutable)

| columna | tipo | nulo | default | notas |
|---|---|---|---|---|
| id | bigint | no | identity | PK |
| tipo | varchar(10) | no | | CHECK `IN ('ENTRADA','SALIDA','TRASLADO','AJUSTE')` |
| producto_id | integer | no | | FK `productos.id` |
| cantidad | numeric(14,3) | no | | `CHECK (cantidad > 0)` |
| origen_nivel_id | integer | sí | | FK `niveles.id` |
| destino_nivel_id | integer | sí | | FK `niveles.id` |
| usuario_id | integer | no | | FK `usuarios.id` (RN-05) |
| fecha | timestamptz | no | now() | UTC, la pone el servidor (RN-05) |
| movimiento_ref_id | bigint | sí | | FK `movimientos.id`; UNIQUE (un AJUSTE por original, P-08) |
| motivo | text | sí | | obligatorio en AJUSTE |
| sugerencia_id | integer | sí | | FK `sugerencias_ubicacion.id`; UNIQUE (RN-07). La migración 0006 crea la columna y el UNIQUE sin la FK; la migración 0008 (módulo de IA) crea `sugerencias_ubicacion` y agrega la FK |

Restricciones CHECK (RN-02, RN-05, RN-12):

```sql
CONSTRAINT ck_mov_entrada  CHECK (tipo <> 'ENTRADA'  OR (origen_nivel_id IS NULL AND destino_nivel_id IS NOT NULL)),
CONSTRAINT ck_mov_salida   CHECK (tipo <> 'SALIDA'   OR (origen_nivel_id IS NOT NULL AND destino_nivel_id IS NULL)),
CONSTRAINT ck_mov_traslado CHECK (tipo <> 'TRASLADO' OR (origen_nivel_id IS NOT NULL AND destino_nivel_id IS NOT NULL
                                                          AND origen_nivel_id <> destino_nivel_id)),
CONSTRAINT ck_mov_ajuste   CHECK (tipo <> 'AJUSTE'   OR (movimiento_ref_id IS NOT NULL
                                                          AND motivo IS NOT NULL AND length(trim(motivo)) > 0
                                                          AND (origen_nivel_id IS NOT NULL OR destino_nivel_id IS NOT NULL)
                                                          AND (origen_nivel_id IS NULL OR destino_nivel_id IS NULL
                                                               OR origen_nivel_id <> destino_nivel_id))),
CONSTRAINT ck_mov_ref_solo_ajuste CHECK (tipo = 'AJUSTE' OR movimiento_ref_id IS NULL)
```

Índices (historial filtrable, AC-22, y dashboard, AC-25):
`ix_mov_fecha (fecha DESC)`, `ix_mov_producto_fecha (producto_id, fecha DESC)`,
`ix_mov_usuario_fecha (usuario_id, fecha DESC)`, `ix_mov_origen_fecha (origen_nivel_id, fecha DESC)`,
`ix_mov_destino_fecha (destino_nivel_id, fecha DESC)`, `ix_mov_tipo_fecha (tipo, fecha DESC)`,
más los UNIQUE de `movimiento_ref_id` y `sugerencia_id` (en ambos motores los NULL no chocan).

Inmutabilidad (RN-04), solo PostgreSQL:

```sql
CREATE FUNCTION fn_movimientos_inmutables() RETURNS trigger AS $$
BEGIN
  RAISE EXCEPTION 'Los movimientos no se pueden modificar ni eliminar';
END; $$ LANGUAGE plpgsql;
CREATE TRIGGER movimientos_inmutables BEFORE UPDATE OR DELETE ON movimientos
  FOR EACH ROW EXECUTE FUNCTION fn_movimientos_inmutables();
```

Además, listeners ORM `before_update`/`before_delete` en `Movimiento` (cubre SQLite). En la API,
PUT/PATCH/DELETE sobre `/movimientos/{id}` responden 405 (`tests/test_movimientos.py`, P-19).

### sugerencias_ubicacion

| columna | tipo | nulo | default | notas |
|---|---|---|---|---|
| id | integer | no | serial | PK |
| producto_id | integer | no | | FK `productos.id` |
| cantidad | numeric(14,3) | no | | `CHECK > 0` |
| origen_nivel_id | integer | sí | | FK `niveles.id`; si se informa, al confirmar se crea TRASLADO; si no, ENTRADA |
| usuario_id | integer | no | | FK `usuarios.id`, quien solicita |
| estado | varchar(12) | no | 'pendiente' | CHECK `IN ('pendiente','confirmada','ignorada')` (`ignorada` = el usuario la ignoró, HU-22, P-25) |
| propuestas | json/jsonb | no | | `[{"nivel_id", "ruta", "orden", "justificacion", "ocupacion_resultante_pct"}]`; puede ser `[]` (AC-37) |
| fuente | varchar(12) | no | | CHECK `IN ('llm','determinista')` (determinista = respaldo si el LLM falla) |
| nivel_confirmado_id | integer | sí | | FK `niveles.id` |
| confirmada_por | integer | sí | | FK `usuarios.id` |
| ia_consulta_id | integer | sí | | FK `ia_consultas.id`; `sugerencia_service` siempre crea la fila de `ia_consultas` (también con `fuente = determinista`, `estado = fallback`), así que en la práctica no queda nulo |
| creado_en | timestamptz | no | now() | |
| resuelta_en | timestamptz | sí | | al confirmar o ignorar |

CHECK `ck_sug_confirmada`: `estado <> 'confirmada' OR (nivel_confirmado_id IS NOT NULL AND confirmada_por IS NOT NULL AND resuelta_en IS NOT NULL)`.
Índices: `ix_sug_usuario_creado (usuario_id, creado_en DESC)`, `ix_sug_estado`.
El movimiento resultante se enlaza desde `movimientos.sugerencia_id` (trazabilidad RN-07).
Migración 0008. `propuestas` guarda hasta 3 elementos ya validados contra los candidatos (nunca niveles inventados).
Al confirmar (`estado = confirmada`) o ignorar (`estado = ignorada`), el servicio actualiza en la
misma transacción `ia_consultas.resultado_sugerencia` (`aceptada` / `ignorada`) de la consulta
enlazada (P-25).

### ia_consultas (auditoría de IA)

| columna | tipo | nulo | default | notas |
|---|---|---|---|---|
| id | integer | no | serial | PK |
| usuario_id | integer | no | | FK `usuarios.id` |
| tipo | varchar(12) | no | | CHECK `IN ('chat','sugerencia','layout')` |
| pregunta | text | no | | texto del usuario o descripción de la tarea |
| respuesta | text | sí | | |
| herramientas | json/jsonb | no | `[]` | `[{"nombre", "argumentos", "ok", "duracion_ms"}]` (AC-38: al menos una llamada MCP); si `ok = false` se añade `"error"` con el detalle técnico (máx. 500 caracteres), que **no** se reenvía al LLM |
| proveedor | varchar(20) | no | | `openrouter` o `mock` |
| modelo | varchar(100) | sí | | valor de `LLM_MODEL` |
| estado | varchar(10) | no | | CHECK `IN ('ok','error','fallback')` |
| resultado_sugerencia | varchar(10) | sí | | CHECK `IN ('pendiente','aceptada','ignorada')`; solo para `tipo = 'sugerencia'` (se crea `pendiente`; `aceptada` al confirmar el movimiento, `ignorada` con `POST /ia/sugerencias/{id}/ignorar`; HU-22, P-25) |
| error | text | sí | | mensaje técnico (sin secretos) |
| duracion_ms | integer | sí | | |
| tokens_entrada | integer | sí | | |
| tokens_salida | integer | sí | | |
| creado_en | timestamptz | no | now() | |

CHECK `ck_iac_resultado_sugerencia`:
`(tipo = 'sugerencia' AND resultado_sugerencia IS NOT NULL) OR (tipo <> 'sugerencia' AND resultado_sugerencia IS NULL)`.
Índices: `ix_iac_usuario_creado (usuario_id, creado_en DESC)`, `ix_iac_tipo_creado (tipo, creado_en DESC)`.
Es auditoría escrita por el sistema (P-05). Nunca guarda la API key ni cabeceras. Solo
`resultado_sugerencia`, `respuesta` y las métricas se completan después del INSERT; el resto no
se modifica.

### modelos_3d (layouts versionados)

| columna | tipo | nulo | default | notas |
|---|---|---|---|---|
| id | integer | no | serial | PK |
| version | integer | no | | UNIQUE; `max(version) + 1` al crear el borrador (no cambia al editar ni al publicar; un borrador descartado libera su número) |
| estado | varchar(10) | no | 'borrador' | CHECK `IN ('borrador','publicado','archivado')`; `archivado` es solo lectura y solo lo ve el admin; no se restaura (P-04) |
| layout | json/jsonb | no | | esquema de la skill escena-3d-almacen (`app/schemas/layout.py`) |
| valido | boolean | no | false | resultado de `validar_layout()` (RN-10) |
| errores | json/jsonb | no | `[]` | errores RN-10 bloqueantes: lista de `ProblemaLayout {codigo, mensaje, nivel_id, estante_id, pasillo_id, zona_id}` (specs/almacen-3d.md, sección 4) |
| advertencias | json/jsonb | no | `[]` | reglas no bloqueantes (P-15), mismo formato |
| origen | varchar(12) | no | | CHECK `IN ('ia','determinista','manual')` |
| estructura_hash | varchar(64) | no | | SHA-256 de la estructura al generar, sobre un JSON canónico (claves ordenadas, ids ascendentes): zonas (id, código), pasillos (id, zona, ancho), estantes (id, pasillo, medidas), niveles activos (id, estante, número, alto, capacidades), más medidas y entrada del almacén. **No** incluye inventario ni `configuracion` (AC-55, P-17, P-22). Se calcula al proponer y se recalcula al editar el borrador y al publicar; forma canónica y algoritmo en specs/almacen-3d.md, sección 5. Si no coincide con el hash de la estructura actual, el admin ve `"Layout desactualizado: genera uno nuevo"` |
| ia_consulta_id | integer | sí | | FK `ia_consultas.id` |
| creado_por | integer | no | | FK `usuarios.id` |
| creado_en | timestamptz | no | now() | |
| actualizado_en | timestamptz | sí | | edición manual del borrador |
| publicado_por | integer | sí | | FK `usuarios.id`, siempre un admin |
| publicado_en | timestamptz | sí | | |

Restricciones (RN-09):

```sql
CREATE UNIQUE INDEX ux_modelos_3d_un_publicado ON modelos_3d (estado) WHERE estado = 'publicado';
CREATE UNIQUE INDEX ux_modelos_3d_un_borrador  ON modelos_3d (estado) WHERE estado = 'borrador';
ALTER TABLE modelos_3d ADD CONSTRAINT ck_m3d_publicado_valido
  CHECK (estado <> 'publicado' OR valido);
ALTER TABLE modelos_3d ADD CONSTRAINT ck_m3d_datos_publicacion
  CHECK (estado = 'borrador' OR (publicado_por IS NOT NULL AND publicado_en IS NOT NULL));
```

Los índices parciales funcionan en PostgreSQL y SQLite (SQLAlchemy:
`Index(..., unique=True, postgresql_where=..., sqlite_where=...)`). Descartar un borrador lo borra
(es la única tabla, junto con las de catálogo, donde se permite DELETE; no tiene historia).

## Cómo el modelo soporta cada regla

| RN | Soporte en el modelo |
|---|---|
| RN-01 | `inventario.cantidad NUMERIC(14,3) CHECK >= 0`; PK `(producto_id, nivel_id)` permite `SELECT ... FOR UPDATE` de una fila exacta. |
| RN-02 | `ck_mov_traslado` (y la condición equivalente en `ck_mov_ajuste`). |
| RN-03 | `niveles.capacidad_kg/m3 CHECK > 0`; `productos.peso_kg` y `volumen_m3` (calculada) para obtener la carga con `ix_inventario_nivel_id`. La comparación contra la capacidad es del servicio (no se puede expresar como CHECK de fila). |
| RN-04 | Trigger `movimientos_inmutables` (PG) + listeners ORM; `inventario` separa el saldo mutable del historial inmutable. |
| RN-05 | `usuario_id` y `fecha` NOT NULL con `server_default now()` (timestamptz UTC); CHECK por tipo. |
| RN-06 | `productos.stock_minimo CHECK >= 0` + agregación sobre `inventario`; `configuracion.factor_reposicion CHECK >= 1` para la cantidad sugerida (AC-56, P-10, P-20). Sin tabla de alertas: se calculan siempre. |
| RN-07 | `sugerencias_ubicacion` separada de `movimientos`; el vínculo `movimientos.sugerencia_id` UNIQUE solo existe tras confirmar; `estado` evita doble confirmación. |
| RN-08 | `usuarios.rol CHECK`; el control es de la API (no del modelo). |
| RN-09 | Índices únicos parciales "como máximo un publicado" y "como máximo un borrador" (P-03); `ck_m3d_datos_publicacion`; `estado archivado` para el historial (P-04). |
| RN-10 | `niveles.id` = `nivel_id` del layout; `niveles.activo` define el conjunto que debe aparecer; `almacen.largo/ancho/alto` son los límites; `valido`/`errores` guardan el resultado; `advertencias` con umbral `configuracion.ancho_min_pasillo_m` (P-15, P-20); `estructura_hash` para AC-55 (P-17); `ck_m3d_publicado_valido`. |
| RN-11 | Datos para `ocupacion = max(kg, m³)`: capacidades en `niveles` y carga desde `inventario` × `productos`. El color no se guarda. |
| RN-12 | `ck_mov_ajuste` (referencia + motivo), `ck_mov_ref_solo_ajuste`, UNIQUE `movimiento_ref_id` (un AJUSTE por original). |

## Datos semilla (`python -m app.seed`)

Implementado en `backend/app/seed.py` (+ `seed_catalogo.py`, `seed_plan.py`). Idempotente: cada fila
se busca por su clave natural (username, código, SKU) y solo se crea si falta; nunca modifica ni
borra lo existente. Un usuario demo que ya exista (p. ej. un `admin` creado a mano) se respeta
(clave incluida) y la salida lo avisa.

- Fila `almacen` (40 × 25 × 8 m, entrada en (0, 12)) y `configuracion`: las crea la migración; el
  seed solo las crea si faltan.
- **Usuarios demo** (contraseñas públicas de demostración, no son secretos; en producción
  cámbielas o no corra el seed):

  | username | rol | contraseña |
  |---|---|---|
  | `admin` | admin | `Admin-demo-2026` |
  | `supervisor` | supervisor | `Supervisor-demo-2026` |
  | `operario` | operario | `Operario-demo-2026` |
  | `consulta` | consulta | `Consulta-demo-2026` |

- **Estructura**: 3 zonas (A autopartes, B lubricantes/neumáticos/accesorios, C retail y
  herramientas), 2 pasillos por zona (`P1`, `P2`, 3 m), 3 estantes por pasillo (`E1..E3`, 3,5 × 1,0
  × 3,0 m) y 3 niveles por estante (alto 1 m): 3 / 6 / 18 / 54. Capacidad por nivel: A 1200 kg,
  B 900 kg, C 600 kg, todas 3 m³. Las coordenadas no se guardan en estas tablas (no hay
  columnas): las calcula el generador determinista del layout (specs/almacen-3d.md, sección 6.4;
  reemplaza a la geometría provisional `geometria_demo()`).
- **60 productos** (SKU `AUT-`, `LUB-`, `NEU-`, `ACC-`, `HER-`, `RET-`) con unidad, dimensiones,
  peso y stock mínimo; 4 con `permite_decimales` (a granel por litro, kg o metro).
- **~520 movimientos** de los últimos 30 días (ENTRADA, SALIDA y TRASLADO), creados con
  `movimiento_service.crear(..., fecha=...)`, es decir con RN-01, RN-03 y RN-05. El parámetro
  `fecha` es de uso interno del seed: los esquemas de la API siguen rechazando `fecha` (RN-05) y los
  routers nunca la pasan. Las entradas/salidas las firma `operario`, los traslados `supervisor`.
  Cada motivo lleva su índice en el plan (`Seed demo #00012: despacho`): si una corrida se
  interrumpe, la siguiente retoma los que faltan; si los existentes no son un prefijo del plan, falla
  con un mensaje claro. Antes de escribir, el seed aborta (código 2, sin tocar nada) si las zonas
  A/B/C ya existen con estructura, medidas, capacidades o stock que no creó, o si un SKU demo
  existe inactivo o con otros datos.
- Reparto de ocupación (RN-11): 36 niveles verdes, 12 amarillos y 6 rojos; 8 productos quedan
  bajo su stock mínimo (RN-06). Los niveles rojos no se mueven tras la carga inicial.
- **Layout publicado** (PR 13): al final, si no hay layout publicado ni borrador, el seed genera el
  layout con el generador determinista y lo publica con las funciones de `layout_service`
  (`version = 1`, `origen = determinista`, válido y sin advertencias, publicado por el admin demo);
  si ya hay uno publicado no hace nada. Detalle en specs/almacen-3d.md, sección 8.
- `--volumen [ESCALA]` añade, además del demo, datos de rendimiento: 5000 productos `VOL-xxxxx`,
  50 000 movimientos (`Seed volumen`) y ~1980 niveles en las zonas `V1..V3` (capacidad 2000 kg y
  6 m³), AC-29, AC-33, AC-44, AC-48 y AC-49. `ESCALA` multiplica esas cifras (por defecto 1; las
  pruebas usan 0,01). **Solo para una BD de rendimiento**: esos niveles no caben en el almacén de 40 × 25 m, así que
  no se podrá publicar un layout válido (RN-10) con ellos; el seed lo avisa en la salida. No lo
  use en la BD del demo.
