DROP TABLE IF EXISTS payment_entity;
CREATE TABLE payment_entity (
  id VARCHAR NOT NULL PRIMARY KEY,
  amount INTEGER NOT NULL,
  created TIMESTAMP,
  payment_method VARCHAR,
  status VARCHAR,
  transaction_id VARCHAR
);
DROP TABLE IF EXISTS credit_request_entity;
CREATE TABLE credit_request_entity (
  id VARCHAR NOT NULL PRIMARY KEY,
  bank_id VARCHAR,
  created TIMESTAMP,
  status VARCHAR
);
DROP TABLE IF EXISTS order_entity;
CREATE TABLE order_entity (
  id VARCHAR NOT NULL PRIMARY KEY,
  created TIMESTAMP,
  credit_id VARCHAR,
  payment_id VARCHAR
);
