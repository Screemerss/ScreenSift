# ScreenSift

**Riordina da solo i tuoi screenshot leggendo il testo che contengono.**
Di **screemerssoftware**.

ScreenSift controlla la cartella degli screenshot di Windows. Ogni volta che ne fai uno nuovo, legge il testo con l'OCR e lo sposta nella cartella giusta.

## Cosa fa

- Controlla `Immagini\Screenshots` e sposta gli screenshot in `Documenti\SmartScreenshots`.
- Li divide in categorie in base alle parole che trova:
  - **Finanza**: euro, pagamento, fattura, scontrino, PayPal…
  - **Codice**: python, import, error, console…
  - **Social**: Instagram, WhatsApp, Telegram, chat…
  - **Lavoro**: meeting, Teams, Zoom, cliente, report…
  - quelli che non riconosce finiscono in **Unsorted**.
- Se esiste già un file con lo stesso nome, non lo sovrascrive.
- Resta nell'area di notifica e può partire da solo all'avvio di Windows.

## Installazione

1. Scarica `ScreenSift_Setup_v1.exe` dalle [Release](https://github.com/Screemerss/ScreenSift/releases/latest).
2. Installa **Tesseract OCR** per Windows nel percorso predefinito `C:\Program Files\Tesseract-OCR`. Puoi scaricarlo da [UB Mannheim](https://github.com/UB-Mannheim/tesseract/wiki).
3. Avvia ScreenSift e premi **AVVIA MONITORAGGIO**.

## Dai sorgenti

```powershell
pip install PySide6 pillow pytesseract watchdog
python main.py
```

Puoi aggiungere categorie o parole chiave modificando il dizionario `CATEGORIES` in `main.py`.

## ☕ Sostieni il progetto

[![Sostienimi su Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/screemerss)

## Licenza

[MIT](LICENSE)

---
**English:** ScreenSift watches your Windows Screenshots folder, reads each new screenshot with OCR (Tesseract) and files it into Finance, Code, Social, Work or Unsorted folders automatically. Download the installer from Releases (Tesseract OCR required).
