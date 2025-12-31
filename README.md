📺 Stalker Dashboard CLI

Un client IPTV moderno, veloce e minimale per portali Stalker, basato su terminale.

Stalker Dashboard è un'applicazione TUI (Terminal User Interface) scritta in Python con il framework Textual. Permette di navigare tra canali Live, contenuti VOD e Serie TV direttamente dal tuo terminale, utilizzando mpv come motore di riproduzione.
✨ Caratteristiche

    🚀 Interfaccia Ultra-Veloce: Navigazione fluida grazie alla gestione asincrona delle richieste.

    📺 Supporto Multi-Categoria: Gestione completa di Live TV, Film (VOD) e Serie TV.

    🔍 Global Search: Cerca istantaneamente tra centinaia di contenuti grazie al sistema di caching locale.

    📂 Gestione Serie: Navigazione strutturata per stagioni ed episodi.

    🎬 Integrazione MPV: Riproduzione ad alta qualità con supporto nativo per User-Agent personalizzati.

    ⌨️ Keyboard-Centric: Progettato per essere usato interamente senza mouse.

🛠 Requisiti

Prima di iniziare, assicurati di avere installato:

    Python 3.8+

    MPV Player: Il player multimediale utilizzato per lo streaming.

        Linux: sudo apt install mpv

        macOS: brew install mpv

        Windows: Scarica l'eseguibile dal sito ufficiale e aggiungilo al PATH.

🚀 Installazione

    Clona il repository:
    Bash

git clone https://github.com/tuo-username/stalker-dashboard.git
cd stalker-dashboard

Installa le dipendenze:
Bash

pip install textual requests

Avvia l'applicazione:
Bash

    python main.py

⌨️ Scorciatoie da Tastiera
Tasto	Azione
T	Passa alla modalità Live TV
V	Passa alla modalità VOD (Film)
S	Passa alla modalità Serie TV
/	Focus immediato sulla Ricerca
Invio	Seleziona categoria / Conferma contenuto
P	Avvia la riproduzione (o doppio invio)
Q	Esci dall'applicazione
⚙️ Configurazione

Al primo avvio, l'applicazione mostrerà una schermata di login. Inserisci:

    URL del Portale: L'indirizzo del server Stalker (es. http://esempio.com:80/).

    MAC Address: Il tuo indirizzo MAC abilitato sul portale (formato 00:1A:79:XX:XX:XX).

    Nota: Come da tua configurazione predefinita, le categorie "All" o "Tutto" vengono filtrate automaticamente per una navigazione più pulita, mostrando direttamente la prima categoria disponibile.

🛠 Architettura Tecnica

L'app è divisa in due componenti principali:

    Backend (StalkerBackend): Gestisce l'handshake, i token di autorizzazione, il parsing dei link e la comunicazione con le API del portale.

    UI (StalkerDashboard): Gestisce lo stato reattivo della dashboard, il rendering dei componenti Textual e l'invocazione di processi esterni (MPV).

🤝 Contribuire

Le pull request sono benvenute! Se trovi un bug o hai un'idea per una nuova funzionalità, apri un'issue.

Sviluppato con ❤️ per gli amanti del terminale.
