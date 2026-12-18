CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS dhara_area_queries (
  id BIGSERIAL PRIMARY KEY,
  city_id TEXT NOT NULL,
  run_id TEXT NOT NULL,
  spatial_support TEXT NOT NULL,
  valid_px INTEGER NOT NULL,
  median_vel_mmyr DOUBLE PRECISION,
  geom geometry(Geometry, 4326) NOT NULL,
  summary_json JSONB NOT NULL,
  queried_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS dhara_area_queries_geom_idx
  ON dhara_area_queries USING GIST (geom);

CREATE INDEX IF NOT EXISTS dhara_area_queries_city_idx
  ON dhara_area_queries (city_id, queried_utc DESC);
