-- SQL Server reference DDL. The preferred installer is load_sqlserver.py.
-- Do not run both manual schema creation and a new automatic import.


CREATE TABLE dbo.calendar (
	date DATE NOT NULL, 
	event_name_he NVARCHAR(250) NULL, 
	event_type NVARCHAR(250) NULL, 
	is_official_holiday INTEGER NOT NULL, 
	is_saturday INTEGER NOT NULL, 
	is_friday INTEGER NOT NULL, 
	PRIMARY KEY (date)
)

;
GO


CREATE TABLE dbo.stores (
	store_id VARCHAR(30) NOT NULL, 
	city_he NVARCHAR(250) NOT NULL, 
	region_he NVARCHAR(250) NOT NULL, 
	demand_multiplier FLOAT NOT NULL, 
	store_type NVARCHAR(250) NOT NULL, 
	currency NVARCHAR(250) NOT NULL, 
	PRIMARY KEY (store_id)
)

;
GO


CREATE TABLE dbo.suppliers (
	supplier_id VARCHAR(30) NOT NULL, 
	supplier_name_he NVARCHAR(250) NOT NULL, 
	nominal_lead_time_days INTEGER NOT NULL, 
	lead_time_std_days INTEGER NOT NULL, 
	on_time_probability FLOAT NOT NULL, 
	currency NVARCHAR(250) NOT NULL, 
	PRIMARY KEY (supplier_id)
)

;
GO


CREATE TABLE dbo.orders (
	purchase_order_id VARCHAR(30) NOT NULL, 
	order_date DATE NOT NULL, 
	store_id VARCHAR(30) NOT NULL, 
	supplier_id VARCHAR(30) NOT NULL, 
	expected_delivery_date DATE NOT NULL, 
	actual_delivery_date DATE NULL, 
	status NVARCHAR(250) NOT NULL, 
	order_value_ils FLOAT NOT NULL, 
	currency NVARCHAR(250) NOT NULL, 
	PRIMARY KEY (purchase_order_id), 
	FOREIGN KEY(store_id) REFERENCES dbo.stores (store_id), 
	FOREIGN KEY(supplier_id) REFERENCES dbo.suppliers (supplier_id)
)

;
GO


CREATE TABLE dbo.products (
	product_id VARCHAR(30) NOT NULL, 
	product_name_he NVARCHAR(250) NOT NULL, 
	category_he NVARCHAR(250) NOT NULL, 
	primary_supplier_id VARCHAR(30) NOT NULL, 
	shelf_life_days INTEGER NOT NULL, 
	list_price_ils FLOAT NOT NULL, 
	unit_cost_ils FLOAT NOT NULL, 
	order_pack_size INTEGER NOT NULL, 
	is_perishable INTEGER NOT NULL, 
	currency NVARCHAR(250) NOT NULL, 
	PRIMARY KEY (product_id), 
	FOREIGN KEY(primary_supplier_id) REFERENCES dbo.suppliers (supplier_id)
)

;
GO


CREATE TABLE dbo.holdout (
	date DATE NOT NULL, 
	store_id VARCHAR(30) NOT NULL, 
	product_id VARCHAR(30) NOT NULL, 
	predicted_units_sold FLOAT NULL, 
	PRIMARY KEY (date, store_id, product_id), 
	CONSTRAINT ck_forecast_nonnegative CHECK ([predicted_units_sold] IS NULL OR [predicted_units_sold] >= 0), 
	FOREIGN KEY(product_id) REFERENCES dbo.products (product_id), 
	FOREIGN KEY(date) REFERENCES dbo.calendar (date), 
	FOREIGN KEY(store_id) REFERENCES dbo.stores (store_id)
)

;
GO


CREATE TABLE dbo.inventory (
	date DATE NOT NULL, 
	store_id VARCHAR(30) NOT NULL, 
	product_id VARCHAR(30) NOT NULL, 
	opening_stock_units INTEGER NOT NULL, 
	received_units INTEGER NOT NULL, 
	waste_units INTEGER NOT NULL, 
	sold_units INTEGER NOT NULL, 
	returned_units INTEGER NOT NULL, 
	closing_stock_units INTEGER NOT NULL, 
	in_transit_units INTEGER NOT NULL, 
	reorder_point_units INTEGER NOT NULL, 
	estimated_days_of_supply FLOAT NOT NULL, 
	data_origin NVARCHAR(250) NOT NULL, 
	PRIMARY KEY (date, store_id, product_id), 
	CONSTRAINT ck_inventory_received_units CHECK ([received_units] >= 0), 
	CONSTRAINT ck_inventory_balance CHECK ([closing_stock_units] = [opening_stock_units] + [received_units] - [waste_units] - [sold_units] + [returned_units]), 
	CONSTRAINT ck_inventory_closing_stock_units CHECK ([closing_stock_units] >= 0), 
	FOREIGN KEY(date) REFERENCES dbo.calendar (date), 
	CONSTRAINT ck_inventory_waste_units CHECK ([waste_units] >= 0), 
	CONSTRAINT ck_inventory_sold_units CHECK ([sold_units] >= 0), 
	CONSTRAINT ck_inventory_returned_units CHECK ([returned_units] >= 0), 
	FOREIGN KEY(product_id) REFERENCES dbo.products (product_id), 
	CONSTRAINT ck_inventory_in_transit_units CHECK ([in_transit_units] >= 0), 
	FOREIGN KEY(store_id) REFERENCES dbo.stores (store_id), 
	CONSTRAINT ck_inventory_opening_stock_units CHECK ([opening_stock_units] >= 0)
)

;
GO

CREATE INDEX ix_inventory_series_date ON dbo.inventory (store_id, product_id, date);
GO


CREATE TABLE dbo.movements (
	movement_id VARCHAR(30) NOT NULL, 
	date DATE NOT NULL, 
	store_id VARCHAR(30) NOT NULL, 
	product_id VARCHAR(30) NOT NULL, 
	movement_type NVARCHAR(250) NOT NULL, 
	quantity_delta INTEGER NOT NULL, 
	reason NVARCHAR(250) NOT NULL, 
	PRIMARY KEY (movement_id), 
	FOREIGN KEY(store_id) REFERENCES dbo.stores (store_id), 
	FOREIGN KEY(date) REFERENCES dbo.calendar (date), 
	FOREIGN KEY(product_id) REFERENCES dbo.products (product_id)
)

;
GO

CREATE INDEX ix_movements_series_date ON dbo.movements (store_id, product_id, date);
GO


CREATE TABLE dbo.order_lines (
	line_id VARCHAR(30) NOT NULL, 
	purchase_order_id VARCHAR(30) NOT NULL, 
	product_id VARCHAR(30) NOT NULL, 
	ordered_units INTEGER NOT NULL, 
	unit_cost_ils FLOAT NOT NULL, 
	line_total_ils FLOAT NOT NULL, 
	PRIMARY KEY (line_id), 
	FOREIGN KEY(product_id) REFERENCES dbo.products (product_id), 
	FOREIGN KEY(purchase_order_id) REFERENCES dbo.orders (purchase_order_id)
)

;
GO


CREATE TABLE dbo.promotions (
	promotion_id VARCHAR(30) NOT NULL, 
	product_id VARCHAR(30) NOT NULL, 
	start_date DATE NOT NULL, 
	end_date DATE NOT NULL, 
	discount_percent INTEGER NOT NULL, 
	promotion_type NVARCHAR(250) NOT NULL, 
	data_origin NVARCHAR(250) NOT NULL, 
	PRIMARY KEY (promotion_id), 
	FOREIGN KEY(product_id) REFERENCES dbo.products (product_id)
)

;
GO


CREATE TABLE dbo.sales (
	date DATE NOT NULL, 
	store_id VARCHAR(30) NOT NULL, 
	product_id VARCHAR(30) NOT NULL, 
	units_sold INTEGER NOT NULL, 
	unit_price_ils FLOAT NOT NULL, 
	discount_percent INTEGER NOT NULL, 
	revenue_ils FLOAT NOT NULL, 
	zero_sales_flag INTEGER NOT NULL, 
	stockout_end_flag INTEGER NOT NULL, 
	data_origin NVARCHAR(250) NOT NULL, 
	PRIMARY KEY (date, store_id, product_id), 
	CONSTRAINT ck_sales_units_sold CHECK ([units_sold] >= 0), 
	FOREIGN KEY(product_id) REFERENCES dbo.products (product_id), 
	FOREIGN KEY(date) REFERENCES dbo.calendar (date), 
	FOREIGN KEY(store_id) REFERENCES dbo.stores (store_id)
)

;
GO

CREATE INDEX ix_sales_series_date ON dbo.sales (store_id, product_id, date);
GO
