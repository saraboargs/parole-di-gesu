# Direttiva: Parole di Gesù — Web App di Ricerca Biblica

## Obiettivo
Web app che permette all'utente di cercare un argomento e ottenere le parole di Gesù Cristo su quel tema, con citazioni precise dai testi biblici.

## Fonti Bibliche
- **Vangeli**: Matteo, Marco, Luca, Giovanni
- **Atti degli Apostoli**
- **Apocalisse** (parole di Gesù glorificato)
- **Traduzione**: CEI (Conferenza Episcopale Italiana)
- **Lingua risposte**: Italiano

## Stack Tecnologico
- **Backend**: FastAPI (Python) → `execution/server.py`
- **Database**: SQLite → `execution/database.py`
- **Frontend**: HTML/CSS/JS → `execution/static/`
- **AI**: Claude API (Anthropic) per analisi e ricerca versetti
- **Deploy**: Render.com

## Flusso Operativo
1. L'utente inserisce un argomento nel box di ricerca
2. Il frontend invia POST a `/api/search` con l'argomento
3. Il backend costruisce un prompt specializzato e chiama Claude API
4. Claude restituisce le citazioni di Gesù in formato JSON strutturato
5. Il backend salva la ricerca nel database SQLite
6. Il frontend renderizza i risultati come card eleganti

## Prompt Engineering
Il prompt per Claude deve:
- Specificare di cercare SOLO le parole dette direttamente da Gesù
- Includere il riferimento preciso (libro, capitolo, versetti)
- Fornire il testo della citazione in italiano (CEI)
- Aggiungere un breve contesto per ogni citazione
- Strutturare l'output in JSON valido

## Funzionalità
- Ricerca per argomento
- Storico ricerche (max 50, salvate in SQLite)
- Condivisione risultati (copia testo/link)
- Design tema chiaro elegante

## Variabili d'Ambiente
- `ANTHROPIC_API_KEY` — Chiave API Claude (in .env)

## Endpoint API
| Metodo | Path | Descrizione |
|--------|------|-------------|
| GET | `/` | Serve il frontend |
| POST | `/api/search` | Ricerca argomento |
| GET | `/api/history` | Storico ricerche |
| DELETE | `/api/history/{id}` | Elimina ricerca |

## Casi Limite
- Argomento vuoto → errore 400
- Argomento non biblicamente rilevante → Claude risponde con messaggio appropriato
- Errore API Claude → retry 1x, poi errore utente
- Rate limiting → messaggio "attendi qualche secondo"
