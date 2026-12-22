-- Runs once as superuser on an empty cluster. Neither role can skip row-level security:
-- inbox_owner owns the tables and runs the migrations, inbox_app serves the requests.
\getenv owner_password INBOX_OWNER_PASSWORD
\getenv app_password INBOX_APP_PASSWORD

CREATE ROLE inbox_owner LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD :'owner_password';
CREATE ROLE inbox_app LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD :'app_password';

CREATE DATABASE inbox OWNER inbox_owner;
