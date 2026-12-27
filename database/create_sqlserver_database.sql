-- Run once in SSMS using an account permitted to create a database.
-- No existing database or table is dropped or overwritten.
-- Change the name deliberately if StockWise already belongs to another project.
USE [master];
GO
IF DB_ID(N'StockWise') IS NULL
BEGIN
    CREATE DATABASE [StockWise];
END;
GO
USE [StockWise];
GO
SELECT DB_NAME() AS database_name, SERVERPROPERTY('ProductVersion') AS server_version;
GO
-- Do NOT pre-create the source tables: load_sqlserver.py imports transactionally
-- and checks every source value. Existing complete imports are only verified.
