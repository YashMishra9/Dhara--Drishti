\getenv password AUDIT_PASSWORD
CREATE ROLE audit LOGIN PASSWORD :'password';
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO audit;
GRANT INSERT ON dhara_area_queries TO audit;
GRANT USAGE ON SEQUENCE dhara_area_queries_id_seq TO audit;
