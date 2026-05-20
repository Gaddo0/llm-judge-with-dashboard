CREATE DATABASE IF NOT EXISTS users_db;
USE users_db;

-- 1. Tabella principale per le risorse web cercate o acquisite
CREATE TABLE IF NOT EXISTS web_resources (
    id INT AUTO_INCREMENT PRIMARY KEY,
    url VARCHAR(512) UNIQUE NOT NULL,
    domain VARCHAR(255) NOT NULL,
    title VARCHAR(255),
    html_text LONGTEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Tabella per i relativi Gold Standard
CREATE TABLE IF NOT EXISTS gold_standard (
    id INT AUTO_INCREMENT PRIMARY KEY,
    resource_id INT UNIQUE NOT NULL, -- UNIQUE assicura la relazione 1-a-1 con la risorsa
    gold_text LONGTEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (resource_id) REFERENCES web_resources(id) ON DELETE CASCADE
);

-- 3. Tabella aggiuntiva per storicizzare i risultati delle valutazioni
CREATE TABLE IF NOT EXISTS evaluations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    resource_id INT NOT NULL,
    precision_val DECIMAL(5,4) NOT NULL,
    recall_val DECIMAL(5,4) NOT NULL,
    f1_val DECIMAL(5,4) NOT NULL,
    llm_score INT NOT NULL, -- Voto da 1 a 5 assegnato dal giudice Ollama
    llm_feedback TEXT,      -- Testo delle motivazioni del giudice
    evaluated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (resource_id) REFERENCES web_resources(id) ON DELETE CASCADE
);