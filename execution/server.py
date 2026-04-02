"""
server.py — Server FastAPI per Parole di Gesù
Gestisce le API di ricerca biblica e serve il frontend statico.
"""

import os
import json
import sys

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from dotenv import load_dotenv
import anthropic

# Carica variabili d'ambiente dal file .env nella root del progetto
env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
load_dotenv(env_path)

# Importa il modulo database (stesso package)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from database import save_search, get_history, get_search_by_id, delete_search

# Inizializza il client Anthropic
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
if not ANTHROPIC_API_KEY:
    raise RuntimeError("ANTHROPIC_API_KEY non trovata nel file .env.")

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

# Inizializza FastAPI
app = FastAPI(
    title="Parole di Gesù",
    description="Cerca cosa ha detto Gesù su qualsiasi argomento",
    version="1.0.0"
)

# Directory dei file statici (frontend)
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


# ─── Modelli Pydantic ───────────────────────────────────────────────────────────

class SearchRequest(BaseModel):
    topic: str


# ─── Prompt di sistema per Claude ───────────────────────────────────────────────

SYSTEM_PROMPT = """Sei un esperto biblista e teologo specializzato nei testi del Nuovo Testamento. 
Il tuo compito è trovare e riportare ESCLUSIVAMENTE le parole dette direttamente da Gesù Cristo 
su un determinato argomento.

FONTI AMMESSE (solo queste):
- Vangelo secondo Matteo
- Vangelo secondo Marco  
- Vangelo secondo Luca
- Vangelo secondo Giovanni
- Atti degli Apostoli (solo le parole di Gesù, es. apparizioni, visioni)
- Apocalisse (solo le parole di Gesù glorificato)

REGOLE:
1. Riporta SOLO le parole pronunciate direttamente da Gesù, non descrizioni o narrazioni degli evangelisti
2. Usa la traduzione italiana CEI (Conferenza Episcopale Italiana)
3. Per ogni citazione fornisci il riferimento biblico preciso (Libro Capitolo,Versetti)
4. Aggiungi un breve contesto che spiega la situazione in cui Gesù ha pronunciato quelle parole
5. Se l'argomento non ha citazioni dirette di Gesù, dillo chiaramente
6. Ordina le citazioni per rilevanza rispetto all'argomento cercato

FORMATO DI RISPOSTA (JSON rigoroso):
{
  "topic": "argomento cercato",
  "summary": "Breve sintesi (2-3 frasi) di cosa Gesù ha insegnato su questo tema",
  "citations": [
    {
      "reference": "Libro Capitolo,Versetti (es. Mt 5,3-12)",
      "text": "Il testo esatto delle parole di Gesù in italiano CEI",
      "context": "Breve spiegazione del contesto (1-2 frasi)",
      "book": "Nome completo del libro (es. Vangelo secondo Matteo)"
    }
  ],
  "found": true
}

Se non ci sono parole dirette di Gesù sull'argomento:
{
  "topic": "argomento cercato",
  "summary": "Spiegazione del perché non ci sono citazioni dirette",
  "citations": [],
  "found": false
}

IMPORTANTE: Rispondi SOLO con il JSON, senza testo aggiuntivo prima o dopo."""


# ─── Endpoint API ────────────────────────────────────────────────────────────────

@app.post("/api/search")
async def search_topic(request: SearchRequest):
    """
    Cerca cosa ha detto Gesù su un determinato argomento.
    Chiama Claude API con un prompt specializzato e salva il risultato.
    """
    topic = request.topic.strip()
    
    if not topic:
        raise HTTPException(status_code=400, detail="L'argomento non può essere vuoto")
    
    if len(topic) > 200:
        raise HTTPException(status_code=400, detail="L'argomento è troppo lungo (max 200 caratteri)")
    
    try:
        # Chiama Claude API (Haiku)
        message = client.messages.create(
            model="claude-3-haiku-20240307",
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": f"Trova tutte le parole di Gesù sull'argomento: {topic}"
                }
            ]
        )
        
        # Estrai e parsa la risposta JSON
        response_text = message.content[0].text.strip()
        
        # Rimuovi eventuali markdown code blocks
        if response_text.startswith("```"):
            response_text = response_text.split("\n", 1)[1]
            if response_text.endswith("```"):
                response_text = response_text[:-3].strip()
        
        result = json.loads(response_text)
        
        # Salva nel database
        search_id = save_search(topic, result)
        result["id"] = search_id
        
        return JSONResponse(content=result)
    
    except json.JSONDecodeError as e:
        # Se Claude non restituisce JSON valido, restituisci comunque il testo
        fallback_result = {
            "topic": topic,
            "summary": response_text,
            "citations": [],
            "found": False,
            "error": "Risposta non strutturata"
        }
        search_id = save_search(topic, fallback_result)
        fallback_result["id"] = search_id
        return JSONResponse(content=fallback_result)
    
    except anthropic.APIError as e:
        raise HTTPException(
            status_code=503,
            detail=f"Errore nella comunicazione con Claude: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Errore interno del server: {str(e)}"
        )


@app.get("/api/history")
async def get_search_history():
    """Restituisce lo storico delle ricerche."""
    history = get_history()
    return JSONResponse(content={"history": history})


@app.get("/api/history/{search_id}")
async def get_single_search(search_id: int):
    """Restituisce una singola ricerca per ID."""
    result = get_search_by_id(search_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Ricerca non trovata")
    return JSONResponse(content=result)


@app.delete("/api/history/{search_id}")
async def delete_search_entry(search_id: int):
    """Elimina una ricerca dallo storico."""
    deleted = delete_search(search_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Ricerca non trovata")
    return JSONResponse(content={"message": "Ricerca eliminata", "id": search_id})


# ─── Serve Frontend (file statici) ──────────────────────────────────────────────

# Monta i file statici
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
async def serve_frontend():
    """Serve la pagina principale del frontend."""
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


# ─── Avvio ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
