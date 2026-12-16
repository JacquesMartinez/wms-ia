-- Rol de solo lectura para el servidor MCP (ADR-03). Ejecutar UNA vez como superusuario/propietario:
--
--   psql -U wms -d wms -v clave="'<contraseña>'" -f backend/scripts/crear_rol_wms_lectura.sql
--
-- La contraseña NO va en el repositorio: se pasa con -v y luego se usa en MCP_DATABASE_URL, p. ej.
--   MCP_DATABASE_URL=postgresql+psycopg://wms_lectura:<contraseña>@db:5432/wms
-- Cambia "wms" por el nombre real de la base si es distinto.

SELECT format('CREATE ROLE wms_lectura LOGIN PASSWORD %L', :clave)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'wms_lectura') \gexec

ALTER ROLE wms_lectura PASSWORD :clave;
ALTER ROLE wms_lectura SET default_transaction_read_only = on;

GRANT CONNECT ON DATABASE wms TO wms_lectura;
GRANT USAGE ON SCHEMA public TO wms_lectura;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO wms_lectura;
-- Tablas que cree el propietario más adelante (migraciones nuevas)
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO wms_lectura;
