Nel tuo programma, il contatore “File con errore” aumenta solo quando, dentro process_files(), la chiamata a process_xml_file(...) solleva un’eccezione.

Quindi l’errore vero nasce in queste condizioni.

Quando viene generato un errore
1. Il backup non riesce

Se create_backup è attivo, il programma esegue:

### shutil.copy2(file_path, backup_path)

Qui può andare in errore se, per esempio:

il file non esiste più
non hai permessi sul file o sulla cartella
il file è bloccato da un altro processo
il disco è pieno
il percorso non è valido

In questo caso l’eccezione risale fino a process_files() e il file viene conteggiato come errore.

2. Il file non si riesce a leggere

### Dentro detect_file_encoding_and_bom(file_path) e poi nella decode(...), può andare in errore se:

il file non è accessibile
il file è corrotto
l’encoding rilevato non è corretto
il contenuto non è decodificabile con quell’encoding

Qui nel tuo codice hai anche un errore esplicito con messaggio:

raise Exception("Impossibile leggere il file con encoding ...")
3. Il file non si riesce a riscrivere

Dopo la sostituzione, se ci sono modifiche, il programma fa:

### new_raw = bom + new_text.encode(encoding)
### with open(file_path, "wb") as f:
###    f.write(new_raw)

Può andare in errore se:

il testo sostitutivo non è compatibile con l’encoding del file
non hai permessi di scrittura
il file è aperto o bloccato
il disco è pieno
il path non è più disponibile

Anche qui hai un errore esplicito nel caso di encode(...):

### raise Exception("Impossibile riscrivere il file con encoding ...")

5. Qualsiasi eccezione imprevista durante l’elaborazione del file

Dato che in process_files() hai:

### try:
###     replacements = process_xml_file(...)
###     except Exception as e:
###    error_files += 1
###   self.log("[ERRORE] " + file_path + " | " + str(e))

qualsiasi eccezione non gestita dentro process_xml_file() viene comunque registrata come errore file.

Quando non viene generato un errore

Questi casi non finiscono nel contatore errori:

1. Non ci sono tag <Nm> dentro <Dbtr>

In quel caso il file va in:

"[NESSUN <Nm> IN <Dbtr>]"

Quindi non è errore, semplicemente non viene modificato nulla.

2. Il testo sostitutivo è vuoto

Qui non viene generato errore file, ma solo blocco con messaggio:

### messagebox.showwarning(...)
3. Nessun file selezionato

Anche qui è solo un warning, non un errore conteggiato.

4. L’utente annulla una conferma

Se annulli la conferma sul nuovo testo sostitutivo:

non parte l’elaborazione
non viene contato come errore
5. XML formalmente malformato

Questo è importante: nel tuo codice non usi un parser XML, lavori in modo testuale con regex.

Quindi un XML malformato non genera errore di parsing.
Diventa errore solo se:

non si legge
non si decodifica
non si scrive
In pratica

Il file viene contato come errore solo se succede una di queste cose:

backup fallito
lettura fallita
decodifica fallita
scrittura fallita
eccezione imprevista durante l’elaborazione

Mentre questi non sono errori:

nessun <Nm> sotto <Dbtr>
nessun file selezionato
testo sostitutivo vuoto
conferma annullata dall’utente

Se vuoi, nel prossimo messaggio ti indico anche come migliorare il log distinguendo chiaramente:

WARNING
ERRORE
INFO
FILE NON MODIFICATO