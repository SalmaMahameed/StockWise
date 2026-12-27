-- SQL Server reference DDL. The preferred installer is load_sqlserver.py.
-- Do not run both manual schema creation and a new automatic import.


CREATE TABLE dbo.app_users (
	id INTEGER NOT NULL IDENTITY, 
	email VARCHAR(254) NOT NULL, 
	name NVARCHAR(160) NOT NULL, 
	salt VARBINARY(16) NOT NULL, 
	password_hash VARBINARY(32) NOT NULL, 
	created_at BIGINT NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (email)
)

;
GO


CREATE TABLE dbo.app_sessions (
	token_hash VARCHAR(64) NOT NULL, 
	user_id INTEGER NOT NULL, 
	created_at BIGINT NOT NULL, 
	last_seen BIGINT NOT NULL, 
	expires_at BIGINT NOT NULL, 
	PRIMARY KEY (token_hash), 
	FOREIGN KEY(user_id) REFERENCES dbo.app_users (id) ON DELETE CASCADE
)

;
GO

CREATE INDEX ix_app_sessions_user ON dbo.app_sessions (user_id);
GO
