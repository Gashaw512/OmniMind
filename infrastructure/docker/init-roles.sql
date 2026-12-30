\getenv migration_password OMNIMIND_MIGRATION_PASSWORD
\getenv runtime_password OMNIMIND_RUNTIME_PASSWORD
\getenv bootstrap_password OMNIMIND_BOOTSTRAP_DB_PASSWORD
\getenv test_password OMNIMIND_TEST_DB_PASSWORD

SELECT format('CREATE ROLE omnimind_migrator LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS', :'migration_password') \gexec
SELECT format('CREATE ROLE omnimind_runtime LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS', :'runtime_password') \gexec
SELECT format('CREATE ROLE omnimind_bootstrap LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS', :'bootstrap_password') \gexec
SELECT format('CREATE ROLE omnimind_test LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS', :'test_password') \gexec

ALTER SCHEMA public OWNER TO omnimind_migrator;
GRANT USAGE, CREATE ON SCHEMA public TO omnimind_migrator;
GRANT CONNECT ON DATABASE omnimind TO omnimind_migrator, omnimind_runtime, omnimind_bootstrap, omnimind_test;

CREATE DATABASE omnimind_test OWNER omnimind_migrator;
\connect omnimind_test
GRANT CONNECT ON DATABASE omnimind_test TO omnimind_migrator, omnimind_runtime, omnimind_bootstrap, omnimind_test;
ALTER SCHEMA public OWNER TO omnimind_migrator;
GRANT USAGE, CREATE ON SCHEMA public TO omnimind_migrator;

