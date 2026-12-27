CREATE SCHEMA raw;
CREATE SCHEMA staging;
CREATE SCHEMA core;
CREATE SCHEMA mart;
CREATE SCHEMA meta;

CREATE TABLE core.dim_source (
    source VARCHAR PRIMARY KEY,
    name   VARCHAR NOT NULL,
    url    VARCHAR
);
CREATE TABLE core.dim_unit (unit VARCHAR PRIMARY KEY);
CREATE TABLE core.dim_obs_status (
    obs_status VARCHAR PRIMARY KEY,
    name_pl    VARCHAR NOT NULL
);

-- Jeden wiersz na okres; time_id ma format Eurostatu: 2025, 2025-Q1, 2025-01.
CREATE TABLE core.dim_time (
    time_id    VARCHAR PRIMARY KEY,
    grain      VARCHAR NOT NULL CHECK (grain IN ('D','M','Q','Y')),
    date_start DATE NOT NULL,
    date_end   DATE NOT NULL,
    year       INTEGER NOT NULL,
    quarter    INTEGER,
    month      INTEGER,
    month_id   VARCHAR,
    quarter_id VARCHAR,
    year_id    VARCHAR NOT NULL,
    label_pl   VARCHAR NOT NULL
);

CREATE TABLE core.dim_geo (
    geo_id        VARCHAR PRIMARY KEY,
    geo_level     VARCHAR NOT NULL CHECK (geo_level IN ('ue','kraj','wojewodztwo','podregion')),
    parent_geo_id VARCHAR,  -- bez FK: DuckDB źle znosi klucze wskazujące na tę samą tabelę
    iso_code      VARCHAR,
    nuts_code     VARCHAR,
    teryt         VARCHAR,
    name_pl       VARCHAR NOT NULL,
    name_en       VARCHAR NOT NULL,
    is_eu27       BOOLEAN NOT NULL,
    is_poland     BOOLEAN NOT NULL,
    valid_from    DATE,
    valid_to      DATE
);

CREATE TABLE core.geo_crosswalk (
    geo_id      VARCHAR NOT NULL REFERENCES core.dim_geo (geo_id),
    source      VARCHAR NOT NULL CHECK (source IN ('eurostat','bdl','teryt','iso')),
    source_code VARCHAR NOT NULL,
    PRIMARY KEY (source, source_code)
);

CREATE TABLE core.dim_indicator (
    indicator_id       VARCHAR PRIMARY KEY,
    area               VARCHAR NOT NULL,
    name_pl            VARCHAR NOT NULL,
    description_lay    VARCHAR NOT NULL,
    unit               VARCHAR NOT NULL REFERENCES core.dim_unit (unit),
    source             VARCHAR NOT NULL REFERENCES core.dim_source (source),
    dataset            VARCHAR NOT NULL,
    filters            JSON NOT NULL,
    native_freq        VARCHAR NOT NULL CHECK (native_freq IN ('M','Q','Y')),
    time_levels        VARCHAR NOT NULL,
    geo_levels         VARCHAR NOT NULL,
    agg_method         VARCHAR NOT NULL CHECK (agg_method IN ('avg','sum','end_of_period')),
    direction          VARCHAR NOT NULL CHECK (direction IN ('up_good','down_good','neutral')),
    priority           VARCHAR NOT NULL CHECK (priority IN ('P1','P2','P3')),
    api_status         VARCHAR NOT NULL CHECK (api_status IN ('auto','ręczne','brak')),
    history_start_pl   VARCHAR,
    history_start_eu27 VARCHAR,
    dataset_y          VARCHAR,
    filters_y          JSON,
    regional_source    VARCHAR,
    regional_dataset   VARCHAR,
    regional_filters   JSON,
    test_status        VARCHAR,
    notes              VARCHAR
);

CREATE TABLE core.fact_observation (
    indicator_id VARCHAR NOT NULL REFERENCES core.dim_indicator (indicator_id),
    geo_id       VARCHAR NOT NULL REFERENCES core.dim_geo (geo_id),
    time_id      VARCHAR NOT NULL REFERENCES core.dim_time (time_id),
    value        DOUBLE NOT NULL,
    obs_status   VARCHAR NOT NULL DEFAULT 'final' REFERENCES core.dim_obs_status (obs_status),
    loaded_at    TIMESTAMP NOT NULL,
    PRIMARY KEY (indicator_id, geo_id, time_id)
);

CREATE TABLE core.fact_population_age (
    geo_id     VARCHAR NOT NULL REFERENCES core.dim_geo (geo_id),
    time_id    VARCHAR NOT NULL REFERENCES core.dim_time (time_id),
    sex        VARCHAR NOT NULL CHECK (sex IN ('M','F')),
    age        VARCHAR NOT NULL,
    value      DOUBLE NOT NULL,
    obs_status VARCHAR NOT NULL DEFAULT 'final' REFERENCES core.dim_obs_status (obs_status),
    loaded_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (geo_id, time_id, sex, age)
);

CREATE TABLE meta.etl_log (
    run_id        VARCHAR NOT NULL,
    indicator_id  VARCHAR,
    step          VARCHAR NOT NULL,
    status        VARCHAR NOT NULL CHECK (status IN ('ok','error','stale')),
    rows_loaded   INTEGER,
    rows_revised  INTEGER,
    latest_period VARCHAR,
    message       VARCHAR,
    started_at    TIMESTAMP NOT NULL,
    finished_at   TIMESTAMP
);
