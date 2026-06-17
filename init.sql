CREATE DATABASE IF NOT EXISTS users_db;
USE users_db;

-- 1. Tabella principale per le risorse web cercate o acquisite (OBBLIGATORIA)
CREATE TABLE IF NOT EXISTS web_resources (
    url VARCHAR(512) PRIMARY KEY,
    domain VARCHAR(255) NOT NULL,
    title VARCHAR(255),
    html_text LONGTEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Tabella per i relativi Gold Standard (OBBLIGATORIA)
CREATE TABLE IF NOT EXISTS gold_standard (
    url VARCHAR(512) PRIMARY KEY,
    gold_text LONGTEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (url) REFERENCES web_resources(url) ON DELETE CASCADE
);

-- 3. Tabella aggiuntiva per storicizzare i risultati delle valutazioni (LIBERA)
CREATE TABLE IF NOT EXISTS evaluations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    resource_url VARCHAR(512) NOT NULL,
    precision_val DECIMAL(5,4) NOT NULL,
    recall_val DECIMAL(5,4) NOT NULL,
    f1_val DECIMAL(5,4) NOT NULL,
    llm_score INT NOT NULL,  -- Voto da 1 a 5 assegnato dal giudice Ollama
    llm_feedback TEXT,    -- Testo delle motivazioni del giudice
    evaluated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (resource_url) REFERENCES web_resources(url) ON DELETE CASCADE
);