"""
database.py — Modulo database SQLite per Parole di Gesù
Gestisce lo storico delle ricerche dell'utente.
"""

import sqlite3
import json
import os
from datetime import datetime

# Path del database nella directory .tmp (file intermedio, rigenerabile)
DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".tmp")
DB_PATH = os.path.join(DB_DIR, "parole_di_gesu.db")

MAX_HISTORY = 50


def get_connection():
    """Crea e restituisce una connessione al database SQLite."""
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Inizializza il database creando la tabella searches se non esiste."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS searches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            result_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        )
    """)
    conn.commit()
    conn.close()


def save_search(topic: str, result: dict) -> int:
    """
    Salva una ricerca nel database.
    Mantiene al massimo MAX_HISTORY ricerche, eliminando le più vecchie.
    
    Args:
        topic: L'argomento cercato dall'utente
        result: Il risultato della ricerca (dict serializzabile in JSON)
    
    Returns:
        L'ID della ricerca appena salvata
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    # Inserisci la nuova ricerca
    cursor.execute(
        "INSERT INTO searches (topic, result_json, created_at) VALUES (?, ?, ?)",
        (topic, json.dumps(result, ensure_ascii=False), datetime.now().isoformat())
    )
    search_id = cursor.lastrowid
    
    # Mantieni solo le ultime MAX_HISTORY ricerche
    cursor.execute("""
        DELETE FROM searches WHERE id NOT IN (
            SELECT id FROM searches ORDER BY created_at DESC LIMIT ?
        )
    """, (MAX_HISTORY,))
    
    conn.commit()
    conn.close()
    return search_id


def get_history() -> list:
    """
    Restituisce lo storico delle ricerche, ordinate dalla più recente.
    
    Returns:
        Lista di dict con id, topic, result, created_at
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM searches ORDER BY created_at DESC LIMIT ?", (MAX_HISTORY,))
    rows = cursor.fetchall()
    conn.close()
    
    return [
        {
            "id": row["id"],
            "topic": row["topic"],
            "result": json.loads(row["result_json"]),
            "created_at": row["created_at"]
        }
        for row in rows
    ]


def get_search_by_id(search_id: int) -> dict | None:
    """
    Restituisce una singola ricerca per ID.
    
    Args:
        search_id: L'ID della ricerca
    
    Returns:
        Dict con i dati della ricerca, o None se non trovata
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM searches WHERE id = ?", (search_id,))
    row = cursor.fetchone()
    conn.close()
    
    if row is None:
        return None
    
    return {
        "id": row["id"],
        "topic": row["topic"],
        "result": json.loads(row["result_json"]),
        "created_at": row["created_at"]
    }


def delete_search(search_id: int) -> bool:
    """
    Elimina una ricerca dallo storico.
    
    Args:
        search_id: L'ID della ricerca da eliminare
    
    Returns:
        True se la ricerca è stata eliminata, False se non trovata
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM searches WHERE id = ?", (search_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


# Inizializza il database all'import del modulo
init_db()
