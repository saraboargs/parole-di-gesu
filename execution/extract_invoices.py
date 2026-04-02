#!/usr/bin/env python3
"""
extract_invoices.py — Estrae dati da fatture PDF e li salva in CSV.

Supporta 3 formati principali di fattura:
  1. Template vecchio (Fattura X/ANNO DD/MM/YYYY)
  2. Template TCPDF  (fattura n. XX/001 del DD/MM/YYYY)
  3. Fatture ricevute (Tipo Documento / Data Documento / Numero Documento)

Uso:
  python3 extract_invoices.py [cartella_fatture] [file_output.csv]

Default:
  cartella_fatture = ~/Desktop/FATTURE
  file_output      = ~/Desktop/FATTURE/fatture_estratte.csv
"""

import csv
import os
import re
import sys

import pdfplumber


# ---------------------------------------------------------------------------
# Utilità
# ---------------------------------------------------------------------------

def clean_text(text: str) -> str:
    """Rimuove newline multipli e spazi in eccesso da una stringa."""
    if not text:
        return "N/D"
    text = re.sub(r"\s+", " ", text).strip()
    return text if text else "N/D"


def normalize_amount(raw: str) -> str:
    """
    Converte un importo testuale in formato numerico pulito.
    '1.400,00 €'  -> '1400.00'
    '157,00'      -> '157.00'
    '5.151,50'    -> '5151.50'
    """
    if not raw:
        return "N/D"
    # Rimuovi simbolo €, spazi, e 'EUR'
    raw = raw.replace("€", "").replace("EUR", "").strip()
    # Gestisci il formato italiano: 1.234,56 -> 1234.56
    if "," in raw:
        # Rimuovi i punti delle migliaia
        raw = raw.replace(".", "")
        # Sostituisci la virgola decimale con il punto
        raw = raw.replace(",", ".")
    try:
        return f"{float(raw):.2f}"
    except ValueError:
        return raw.strip()


# ---------------------------------------------------------------------------
# Parser per i diversi formati
# ---------------------------------------------------------------------------

def parse_format_old(text: str) -> dict | None:
    """
    Formato 1 — Template vecchio.
    Esempio:
        Fattura
        1/2022 03/01/2022
        ...
        Destinatario:
        ...Nome Cliente...
        Descrizione Importo
        ...testo descrizione... 150,00 €
        Totale prestazioni: 150,00 €
        ...
        Totale: 152,00 €
    """
    # Cerca "Fattura\nN/ANNO DD/MM/YYYY"
    m = re.search(r"Fattura\s*\n\s*(\S+)\s+(\d{2}/\d{2}/\d{4})", text)
    if not m:
        return None

    numero = m.group(1)
    data = m.group(2)

    # Cliente: dopo "Destinatario:" fino alla prossima riga che contiene
    # VIA/P.IVA o altra info strutturale
    cliente = "N/D"
    m_cli = re.search(r"Destinatario:\s*\n\s*(.+?)(?:\n)", text)
    if m_cli:
        # Potrebbe essere sulla stessa riga o la successiva
        candidate = m_cli.group(1).strip()
        # A volte c'è un indirizzo sulla stessa riga — prendi solo il nome
        if candidate and not re.match(r"^(Via|VIA|P\.IVA|C\.F)", candidate):
            cliente = candidate
        else:
            # Prova la riga successiva dopo "Destinatario:"
            lines = text.split("\n")
            for i, line in enumerate(lines):
                if "Destinatario:" in line:
                    # Prendi la prima riga non vuota dopo Destinatario
                    for j in range(i + 1, min(i + 5, len(lines))):
                        cand = lines[j].strip()
                        if cand and not re.match(r"^(Via|VIA|P\.IVA|C\.F|P\.Iva|\d)", cand):
                            cliente = cand
                            break
                    break

    # Descrizione: tra "Descrizione Importo" e "Totale prestazioni:"
    descrizione = "N/D"
    m_desc = re.search(
        r"Descrizione\s+Importo\s*\n(.+?)(?:Totale prestazioni|Totale:)",
        text,
        re.DOTALL,
    )
    if m_desc:
        raw_desc = m_desc.group(1).strip()
        # Rimuovi l'importo alla fine di ogni riga
        lines = raw_desc.split("\n")
        desc_parts = []
        for line in lines:
            # Rimuovi importi tipo "150,00 €" alla fine
            cleaned = re.sub(r"\s*[\d.,]+\s*€?\s*$", "", line).strip()
            if cleaned:
                desc_parts.append(cleaned)
        descrizione = clean_text(" ".join(desc_parts))

    # Importo totale: "Totale: X €" (incluso bollo)
    importo = "N/D"
    m_tot = re.search(r"Totale:\s*([\d.,]+)\s*€", text)
    if m_tot:
        importo = normalize_amount(m_tot.group(1))
    else:
        # Fallback: "Totale prestazioni:"
        m_prest = re.search(r"Totale prestazioni:\s*([\d.,]+)\s*€", text)
        if m_prest:
            importo = normalize_amount(m_prest.group(1))

    return {
        "numero_fattura": numero,
        "data": data,
        "cliente": clean_text(cliente),
        "descrizione": descrizione,
        "importo": importo,
    }


def parse_format_tcpdf(text: str) -> dict | None:
    """
    Formato 2 — Template TCPDF (fatture emesse dal 2023 in poi).
    Esempio:
        BORGHI SARA
        Spett.
        ARSENALIA DIGITAL S.r.l.
        ...
        fattura n. 16/001 del 13/03/2025
        ...
        DESCRIZIONE IMPORTO
        > SEO Practice LEAD ... 1.400,00
        ...
        Netto a pagare € 1.400,00
    """
    m = re.search(r"fattura\s+n\.\s*(\S+)\s+del\s+(\d{2}/\d{2}/\d{4})", text, re.IGNORECASE)
    if not m:
        return None

    numero = m.group(1)
    data = m.group(2)

    # Cliente: dopo "Spett." e prima del prossimo blocco con indirizzo
    cliente = "N/D"
    m_cli = re.search(r"Spett\.\s*\n\s*(.+?)(?:\n)", text)
    if m_cli:
        cliente = m_cli.group(1).strip()

    # Descrizione: dopo "DESCRIZIONE IMPORTO" fino a "Totale imponibile"
    descrizione = "N/D"
    m_desc = re.search(
        r"DESCRIZIONE\s+IMPORTO\s*\n(.+?)(?:Totale imponibile)",
        text,
        re.DOTALL,
    )
    if m_desc:
        raw = m_desc.group(1).strip()
        lines = raw.split("\n")
        desc_parts = []
        for line in lines:
            # Rimuovi il marker ">" e gli importi alla fine
            cleaned = re.sub(r"^\s*>\s*", "", line)
            cleaned = re.sub(r"\s*[\d.,]+\s*$", "", cleaned).strip()
            if cleaned:
                desc_parts.append(cleaned)
        descrizione = clean_text(" ".join(desc_parts))

    # Importo: "Netto a pagare € X"
    importo = "N/D"
    m_tot = re.search(r"Netto a pagare\s*€?\s*([\d.,]+)", text)
    if m_tot:
        importo = normalize_amount(m_tot.group(1))
    else:
        m_tot2 = re.search(r"Totale\s*€?\s*([\d.,]+)", text)
        if m_tot2:
            importo = normalize_amount(m_tot2.group(1))

    return {
        "numero_fattura": numero,
        "data": data,
        "cliente": clean_text(cliente),
        "descrizione": descrizione,
        "importo": importo,
    }


def parse_format_received(text: str) -> dict | None:
    """
    Formato 3 — Fatture ricevute (hotel, fornitori).
    Struttura variabile, cerca campi specifici.
    """
    # Numero fattura: "Numero Documento\nXXXX" oppure "Numero\nXXX/YYYY"
    numero = "N/D"
    data = "N/D"

    # Pattern per "NUMERO DOCUMENTO ... DATA DOCUMENTO"
    m_num = re.search(r"(?:NUMERO\s*DOCUMENTO|Numero)\s*[:\s]*\n?\s*(\S+)", text, re.IGNORECASE)
    if m_num:
        numero = m_num.group(1).strip()

    # Prova anche il pattern tabellare: "Fattura DD/MM/YYYY NUMERO"
    m_tab = re.search(r"Fattura\s+(\d{2}/\d{2}/\d{4})\s+(\S+)", text)
    if m_tab:
        data = m_tab.group(1)
        if numero == "N/D":
            numero = m_tab.group(2)

    # Data: "DATA DOCUMENTO\nDD/MM/YYYY" o "Del\nDD/MM/YYYY"
    if data == "N/D":
        m_data = re.search(r"(?:DATA\s*DOCUMENTO|Del)\s*[:\s]*\n?\s*(\d{2}/\d{2}/\d{4})", text, re.IGNORECASE)
        if m_data:
            data = m_data.group(1)

    # Se non abbiamo trovato né numero né data con i pattern ricevuti, non è questo formato
    if numero == "N/D" and data == "N/D":
        return None

    # Anche cerchiamo il pattern "N/ANNO" per il numero nel formato "782/2018"
    if numero == "N/D":
        m_num2 = re.search(r"Numero\s*\n\s*(\d+/\d{4})", text)
        if m_num2:
            numero = m_num2.group(1)

    # Data dal pattern "Del\n... DD/MM/YYYY"
    if data == "N/D":
        m_data2 = re.search(r"Del\s*\n\s*.*?(\d{2}/\d{2}/\d{4})", text)
        if m_data2:
            data = m_data2.group(1)

    # Cliente/fornitore: di solito è la ragione sociale in cima
    cliente = "N/D"
    lines = text.strip().split("\n")
    # Per le fatture ricevute, il fornitore è solitamente la prima riga significativa
    for line in lines[:5]:
        cand = line.strip()
        if cand and len(cand) > 3 and not re.match(r"^(Fattura|FATTURA|Tipo|TIPO|DATA|NUMERO|P\.IVA|C\.F)", cand):
            cliente = cand
            break

    # Descrizione: cerchiamo la riga dopo "DESCRIZIONE" o "Descrizione"
    descrizione = "N/D"
    m_desc = re.search(
        r"(?:DESCRIZIONE|Descrizione)\b.*?\n(.+?)(?:CONTRIBUTO|Note|Totale\s+Merce|TOTALE\s+IMPOSTA|Riepilogo|IVA\s+IMPONIBILE)",
        text,
        re.DOTALL | re.IGNORECASE,
    )
    if m_desc:
        raw = m_desc.group(1).strip()
        # Pulisci: rimuovi codici articolo, UM, quantità, prezzi finali
        lines_desc = raw.split("\n")
        desc_parts = []
        for line in lines_desc:
            # Rimuovi righe che sono solo numeri/codici
            cleaned = line.strip()
            if cleaned and not re.match(r"^[\d.,€%\s]+$", cleaned):
                # Rimuovi importi e quantità alla fine
                cleaned = re.sub(r"\s+\d+[.,]?\d*\s+\d+[.,]?\d*\s*$", "", cleaned)
                cleaned = re.sub(r"\s+(NR|A\.C|GG)\s+.*$", "", cleaned)
                cleaned = cleaned.strip()
                if cleaned and len(cleaned) > 2:
                    desc_parts.append(cleaned)
        descrizione = clean_text(" ".join(desc_parts))

    # Importo: "NETTO A PAGARE" o "Totale da Pagare" o "Totale Documento"
    importo = "N/D"
    for pattern in [
        r"NETTO\s+A\s+PAGARE\s*[:\s]*€?\s*([\d.,]+)",
        r"Netto\s+a\s+pagare\s*€?\s*([\d.,]+)",
        r"Totale\s+da\s+Pagare\s*€?\s*([\d.,]+)",
        r"Totale\s+Documento\s*€?\s*([\d.,]+)",
        r"TOTALE\s+DOCUMENTO\s*\n\s*[\d.,]+\s+[\d.,]+\s+([\d.,]+)",
    ]:
        m_tot = re.search(pattern, text, re.IGNORECASE)
        if m_tot:
            importo = normalize_amount(m_tot.group(1))
            break

    return {
        "numero_fattura": numero,
        "data": data,
        "cliente": clean_text(cliente),
        "descrizione": descrizione,
        "importo": importo,
    }


def extract_invoice_data(filepath: str) -> dict:
    """
    Apre un file PDF e tenta di estrarre i dati della fattura
    provando tutti i parser disponibili in ordine.
    """
    filename = os.path.basename(filepath)
    result = {
        "file": filename,
        "numero_fattura": "N/D",
        "data": "N/D",
        "cliente": "N/D",
        "descrizione": "N/D",
        "importo": "N/D",
    }

    try:
        with pdfplumber.open(filepath) as pdf:
            full_text = "\n".join(
                page.extract_text() or "" for page in pdf.pages
            )
    except Exception as e:
        print(f"  [ERRORE] Impossibile leggere {filename}: {e}")
        return result

    if not full_text.strip():
        print(f"  [AVVISO] Nessun testo estraibile da {filename} (potrebbe essere un PDF scansionato)")
        return result

    # Prova i parser in ordine di specificità
    # 1. Template vecchio (Fattura\nN/ANNO DD/MM/YYYY)
    parsed = parse_format_old(full_text)
    if parsed:
        result.update(parsed)
        return result

    # 2. Template TCPDF (fattura n. XX/001 del DD/MM/YYYY)
    parsed = parse_format_tcpdf(full_text)
    if parsed:
        result.update(parsed)
        return result

    # 3. Fatture ricevute (Tipo Documento / Numero / Data)
    parsed = parse_format_received(full_text)
    if parsed:
        result.update(parsed)
        return result

    print(f"  [AVVISO] Nessun formato riconosciuto per {filename}")
    return result


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    # Percorsi di default
    input_dir = os.path.expanduser("~/Desktop/FATTURE")
    output_file = os.path.expanduser("~/Desktop/FATTURE/fatture_estratte.csv")

    # Override da riga di comando
    if len(sys.argv) >= 2:
        input_dir = sys.argv[1]
    if len(sys.argv) >= 3:
        output_file = sys.argv[2]

    if not os.path.isdir(input_dir):
        print(f"[ERRORE] La cartella '{input_dir}' non esiste.")
        sys.exit(1)

    # Trova tutti i PDF
    pdf_files = sorted(
        f for f in os.listdir(input_dir) if f.lower().endswith(".pdf")
    )

    if not pdf_files:
        print(f"[ERRORE] Nessun file PDF trovato in '{input_dir}'.")
        sys.exit(1)

    print(f"Trovati {len(pdf_files)} file PDF in '{input_dir}'")
    print(f"Output: {output_file}\n")

    # Estrai i dati da ogni fattura
    fieldnames = ["file", "numero_fattura", "data", "cliente", "descrizione", "importo"]
    results = []

    for i, pdf_name in enumerate(pdf_files, 1):
        filepath = os.path.join(input_dir, pdf_name)
        print(f"[{i}/{len(pdf_files)}] {pdf_name}...")
        data = extract_invoice_data(filepath)
        results.append(data)

    # Scrivi il CSV
    with open(output_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        writer.writerows(results)

    # Riepilogo
    success = sum(1 for r in results if r["numero_fattura"] != "N/D")
    partial = sum(1 for r in results if r["numero_fattura"] == "N/D" and r["importo"] != "N/D")
    failed = sum(1 for r in results if r["numero_fattura"] == "N/D" and r["importo"] == "N/D")

    print(f"\n{'=' * 50}")
    print(f"RIEPILOGO")
    print(f"{'=' * 50}")
    print(f"Totale fatture elaborate:  {len(results)}")
    print(f"Estratte con successo:     {success}")
    print(f"Parzialmente estratte:     {partial}")
    print(f"Non riconosciute:          {failed}")
    print(f"File CSV salvato in:       {output_file}")


if __name__ == "__main__":
    main()
