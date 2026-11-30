DROP TABLE IF EXISTS payment_entity;
CREATE TABLE payment_entity (
  id VARCHAR(255) PRIMARY KEY,
  amount INTEGER NOT NULL,
  created TIMESTAMP,
  payment_method VARCHAR(255),
  status VARCHAR(255),
  transaction_id VARCHAR(255)
);
DROP TABLE IF EXISTS credit_request_entity;
CREATE TABLE credit_request_entity (
  id VARCHAR(255) PRIMARY KEY,
  bank_id VARCHAR(255),
  created TIMESTAMP,
  status VARCHAR(255)
);
DROP TABLE IF EXISTS order_entity;
CREATE TABLE order_entity (
  id VARCHAR(255) PRIMARY KEY,
  created TIMESTAMP,
  credit_id VARCHAR(255),
  payment_id VARCHAR(255)
);
