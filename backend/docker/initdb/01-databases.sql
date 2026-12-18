-- Separate databases for the two environments. Never point a demo API at rova_live or the reverse:
-- the API stamps each database with its mode on first start and refuses to run against the other one.
CREATE DATABASE rova_demo;
CREATE DATABASE rova_live;
