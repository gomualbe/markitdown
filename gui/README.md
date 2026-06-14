# MarkItDown Desktop

Una GUI semplice per **[MarkItDown](https://github.com/microsoft/markitdown)**: converte
PDF, Word, Excel, PowerPoint, immagini, audio, HTML, CSV/JSON/XML, ZIP, EPub e altro in
**Markdown**, in locale e gratuitamente. Pensata per essere distribuita come app pronta
all'uso — i tuoi amici **non devono installare Python**.

![Schermata](assets/icon.png)

## Cosa fa

- Aggiungi più file con un clic e convertili in un colpo solo.
- Scegli dove salvare: accanto all'originale o in una cartella a parte.
- Opzione per **unire tutto in un unico file** Markdown.
- Anteprima del risultato, con **Copia** e **Salva con nome…**.

---

## 1. Provare l'app dal codice sorgente

Richiede Python 3.10+ con il modulo `tkinter` disponibile
(su macOS con Homebrew: `brew install python-tk`).

```bash
# dalla cartella del repository
python -m venv .venv && source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install "packages/markitdown[pptx,docx,xlsx,xls,pdf,outlook,audio-transcription,youtube-transcription]"
pip install -r gui/requirements.txt
python gui/run.py
```

---

## 2. Creare l'installer

### macOS  →  `MarkItDown-<versione>.dmg`

```bash
bash gui/build_macos.sh
```

Lo script installa `tkinter` se manca, compila l'app con PyInstaller e crea un `.dmg`
con il classico "trascina in Applicazioni". Trovi tutto in `gui/dist/`.

### Windows  →  `MarkItDown-Setup-<versione>.exe`

Su un PC Windows (con [Python](https://www.python.org/downloads/) e
[Inno Setup 6](https://jrsoftware.org/isdl.php) installati):

```powershell
.\gui\build_windows.ps1
```

Crea l'installer (senza permessi di amministratore) e, in alternativa, uno ZIP portatile.

---

## 3. Build automatica per entrambi i sistemi (consigliato)

Non hai un Mac **e** un PC Windows? Usa GitHub Actions: builda entrambi gli installer
nel cloud e te li scarichi.

1. Fai il push di questo repository sul tuo fork GitHub.
2. Vai su **Actions → "Build GUI installers" → Run workflow**.
3. Al termine scarica gli artefatti **MarkItDown-macOS** e **MarkItDown-Windows**.

Creando un tag `gui-v*` (es. `git tag gui-v0.1.6 && git push --tags`) gli installer
vengono anche allegati automaticamente a una Release.

Il workflow è in [`.github/workflows/build-gui.yml`](../.github/workflows/build-gui.yml).

---

## 4. Inviare l'app agli amici

- **Mac:** manda il file `MarkItDown-<versione>.dmg`. Si apre con doppio clic, poi si
  trascina l'icona in *Applicazioni*.
- **Windows:** manda `MarkItDown-Setup-<versione>.exe`. Doppio clic e *Avanti*.

> **Nota — primo avvio.** L'app non è firmata con un certificato a pagamento, quindi al
> primo avvio:
> - su **macOS** clic destro sull'app → *Apri* → *Apri* (oppure *Impostazioni di Sistema →
>   Privacy e sicurezza → Apri comunque*);
> - su **Windows** *Ulteriori informazioni* → *Esegui comunque* nella schermata SmartScreen.
>
> Per evitarlo del tutto servono certificati di firma (Apple Developer / code-signing
> Windows), a pagamento e non inclusi qui.

---

## Note tecniche

- **Formati offline.** Sono inclusi i convertitori locali. I convertitori cloud Azure
  (Document Intelligence / Content Understanding) **non** sono inclusi per tenere
  l'installer leggero.
- **Audio.** I metadati audio funzionano offline; la *trascrizione vocale* completa richiede
  `ffmpeg` installato e una connessione internet (usa l'API gratuita di SpeechRecognition).
- **Dimensione.** Il bundle include `magika` (riconoscimento del tipo di file basato su un
  modello ONNX) e i motori PDF/Office, quindi pesa alcune centinaia di MB: è normale per
  un'app Python autocontenuta.
