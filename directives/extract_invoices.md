# Direttiva: Estrazione Dati Fatture PDF

## Obiettivo
Estrarre i dati principali da tutte le fatture PDF presenti in una cartella ed esportarli in un singolo file CSV.

## Input
- **Cartella sorgente**: percorso alla cartella contenente i PDF delle fatture (default: `~/Desktop/FATTURE`)
- **File output**: percorso del file CSV di output (default: `~/Desktop/FATTURE/fatture_estratte.csv`)

## Output
Un file CSV con le seguenti colonne:
- `file`: nome del file PDF sorgente
- `numero_fattura`: numero identificativo della fattura
- `data`: data della fattura (formato DD/MM/YYYY)
- `cliente`: nome del cliente/destinatario
- `descrizione`: descrizione dei servizi/prodotti
- `importo`: importo totale (netto a pagare)

## Strumento di Esecuzione
`execution/extract_invoices.py`

## Formati Fattura Riconosciuti

### Formato 1 — Fatture emesse (vecchio template)
- Intestazione: `Fattura` seguita da `N/ANNO DD/MM/YYYY`
- Cliente sotto "Destinatario:"
- Tabella con "Descrizione | Importo"
- Totale sotto "Totale:"

### Formato 2 — Fatture emesse (template TCPDF)
- Intestazione: `fattura n. XX/001 del DD/MM/YYYY`
- Cliente dopo "Spett."
- Tabella con "DESCRIZIONE | IMPORTO"
- Totale sotto "Netto a pagare"

### Formato 3 — Fatture ricevute (hotel, fornitori)
- Campi strutturati: "Tipo Documento", "Data Documento", "Numero Documento"
- Cliente/fornitore nell'intestazione
- Importo in "Totale Documento" o "NETTO A PAGARE"

## Casi Limite
- Se un campo non è estraibile, inserire "N/D" nel CSV
- I file che non sono fatture valide vengono comunque registrati nel CSV con i campi mancanti
- L'importo viene normalizzato: punto come separatore decimale, niente simbolo €
- Le descrizioni vengono pulite da newline e spazi multipli

## Dipendenze Python
- `pdfplumber` (per estrazione testo da PDF)
- `csv` (standard library)
- `re` (standard library)
- `os` (standard library)
