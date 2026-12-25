<img src="packaging/icon.png" width="96" alt="">

# Beatreel

Trasforma il video di un beat in reel verticali per Instagram. Incolli il link di YouTube (o scegli il file originale), il programma ascolta il pezzo e propone i 5 momenti migliori, sempre tagliati a tempo. Esporti i reel già pronti, senza watermark e senza limiti.

**[Scarica per Windows](https://github.com/albertomercurio/beatreel/releases/latest/download/BeatreelSetup.exe)** · **[Scarica per Mac](https://github.com/albertomercurio/beatreel/releases/latest/download/Beatreel-Mac.dmg)** (solo chip Apple, da M1 in poi)

## Installazione

Non serve installare altro: è tutto dentro il programma.

### Windows 10 e 11

1. Scarica `BeatreelSetup.exe` e aprilo.
2. Windows può mostrare **"PC protetto da Windows"**. Succede perché il programma non ha una firma digitale, che è a pagamento. Clicca **Ulteriori informazioni** e poi **Esegui comunque**.
3. Alla fine trovi l'icona di Beatreel sul desktop.

Per aggiornarlo scarica il nuovo `BeatreelSetup.exe` e aprilo: le impostazioni restano.

### Mac

1. Apri `Beatreel-Mac.dmg` e trascina Beatreel nella cartella Applicazioni.
2. Apri Beatreel. Il Mac dirà che non può verificarlo: clicca **Fine**.
3. Vai in **Impostazioni di Sistema → Privacy e sicurezza**, scorri in basso e clicca **Apri comunque**. Serve solo la prima volta.

## Come si usa

1. La prima volta scrivi il tuo profilo Instagram e il nome da producer. Finiscono sui video e nel testo del post.
2. Incolla il link del video, oppure trascina il file nella finestra. Il file originale dà una qualità migliore.
3. Dopo pochi secondi vedi i momenti consigliati. Cliccane uno per ascoltarlo.
4. Se vuoi, sistema il reel:
   - le frecce lo spostano di una barra alla volta, oppure trascina la zona colorata sulla forma d'onda;
   - puoi scegliere 4, 8, 12 o 16 barre;
   - **Video intero** mostra tutta l'immagine su uno sfondo sfocato, **Pieno schermo** la ritaglia in verticale;
   - titolo, sottotitolo e firma si possono cambiare.
5. **Esporta i 2 migliori** crea subito due reel. **Esporta questo reel** crea solo quello scelto.

I reel vanno nella cartella **Beatreel** dentro **Video** (su Mac **Filmati**), insieme a un file con il testo da incollare su Instagram.

## Se qualcosa non va

- **YouTube non scarica il video.** YouTube cambia spesso e Beatreel aggiorna da solo la parte che scarica. Riprova più tardi, oppure usa il file originale.
- **I tagli non sono a tempo.** Clicca sul valore BPM in alto e correggilo.
- **La prima volta è più lento.** Con il primo link scarica un componente di circa 20-40 MB.

Usa Beatreel con video tuoi o che hai il permesso di usare.

## Come sceglie i momenti

Una piccola rete neurale ([beat-this](https://github.com/CPJKU/beat_this)) trova le battute. Da lì in poi è tutto calcolo: per ogni gruppo di barre misura energia, bassi, ripetizioni, cambi di sezione e drop, dà un punteggio e scarta i momenti troppo simili tra loro. Tutto avviene sul tuo computer. Si collega a internet solo per scaricare il video da YouTube e per aggiornare yt-dlp.

## Per chi sviluppa

Motore in Python (`engine/`), interfaccia in React (`ui/`), finestra con pywebview. Servono [uv](https://docs.astral.sh/uv/) e Node 22.

```bash
uv sync --group build
uv run python packaging/fetch_model.py
npm --prefix ui ci && npm --prefix ui run build
uv run python -m beatreel.main
```

`uv run pytest` esegue i test. Un tag `v*` costruisce, prova e pubblica gli installer.

Licenza [MIT](LICENSE). Componenti di terze parti: [LICENZE-TERZE-PARTI.md](LICENZE-TERZE-PARTI.md).
