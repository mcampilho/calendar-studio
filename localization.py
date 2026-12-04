import ctypes
import locale
import os

LANGUAGE_CODES = dict(zip(("pt","en","es","fr","de","it"),
                          ("Português","English","Español","Français","Deutsch","Italiano")))

_ROWS = """
Estúdio de Calendários|calendar-studio|calendar-studio|calendar-studio|calendar-studio|calendar-studio
Cores do calendário|Calendar colours|Colores del calendario|Couleurs du calendrier|Kalenderfarben|Colori del calendario
Cores dos meses|Month colours|Colores de los meses|Couleurs des mois|Monatsfarben|Colori dei mesi
Estilo|Style|Estilo|Style|Stil|Stile
Usar imagens da coleção nos meses sem imagem própria|Use collection images in months without a custom image|Usar imágenes de la colección en meses sin imagen propia|Utiliser les images de la collection pour les mois sans image personnalisée|Sammlungsbilder für Monate ohne eigenes Bild verwenden|Usa le immagini della raccolta per i mesi senza immagine personalizzata
Importar 12 imagens por ordem do nome…|Import 12 images in filename order…|Importar 12 imágenes por orden de nombre…|Importer 12 images par ordre de nom…|12 Bilder nach Dateiname importieren…|Importa 12 immagini in ordine di nome…
Selecione exatamente 12 imagens.|Select exactly 12 images.|Selecciona exactamente 12 imágenes.|Sélectionnez exactement 12 images.|Wählen Sie genau 12 Bilder aus.|Seleziona esattamente 12 immagini.
Escolher imagem…|Choose image…|Elegir imagen…|Choisir une image…|Bild auswählen…|Scegli immagine…
Remover imagem|Remove image|Quitar imagen|Retirer l’image|Bild entfernen|Rimuovi immagine
As imagens e o foco são guardados com o tema.|Images and focal points are saved with the theme.|Las imágenes y los puntos focales se guardan con el tema.|Les images et les points focaux sont enregistrés avec le thème.|Bilder und Fokuspunkte werden mit dem Thema gespeichert.|Le immagini e i punti focali vengono salvati con il tema.
Ponto de foco|Focal point|Punto focal|Point focal|Fokuspunkt|Punto focale
Clique na parte da imagem que quer manter visível.|Click the part of the image you want to keep visible.|Haz clic en la parte de la imagen que quieres mantener visible.|Cliquez sur la partie de l’image à garder visible.|Klicken Sie auf den Bildbereich, der sichtbar bleiben soll.|Fai clic sulla parte dell’immagine da mantenere visibile.
Repor foco|Reset focus|Restablecer foco|Réinitialiser le point focal|Fokus zurücksetzen|Ripristina punto focale
Sem imagem para ajustar.|No image to adjust.|No hay imagen para ajustar.|Aucune image à ajuster.|Kein Bild zum Anpassen.|Nessuna immagine da regolare.
Modo claro|Light mode|Modo claro|Mode clair|Heller Modus|Modalità chiara
Modo escuro|Dark mode|Modo oscuro|Mode sombre|Dunkler Modus|Modalità scura
Mostrar feriados|Show holidays|Mostrar festivos|Afficher les jours fériés|Feiertage anzeigen|Mostra festività
Fases da Lua|Moon phases|Fases de la Luna|Phases de la Lune|Mondphasen|Fasi lunari
Início das estações|Start of seasons|Inicio de las estaciones|Début des saisons|Jahreszeitenbeginn|Inizio delle stagioni
Página de detalhes|Details page|Página de detalles|Page récapitulative|Detailseite|Pagina di riepilogo
Formato da lista de eventos|Event list format|Formato de la lista de eventos|Format de la liste des événements|Format der Ereignisliste|Formato dell’elenco eventi
Lista cronológica|Chronological list|Lista cronológica|Liste chronologique|Chronologische Liste|Elenco cronologico
Listas por categoria|Separate by category|Listas por categoría|Listes par catégorie|Listen nach Kategorie|Elenchi per categoria
Datas e eventos|Dates and events|Fechas y eventos|Dates et événements|Termine und Ereignisse|Date ed eventi
Evento|Event|Evento|Événement|Ereignis|Evento
Data|Date|Fecha|Date|Datum|Data
Hora (UTC)|Time (UTC)|Hora (UTC)|Heure (UTC)|Uhrzeit (UTC)|Ora (UTC)
Dados astronómicos disponíveis de 1700 a 2200.|Astronomical data are available from 1700 to 2200.|Datos astronómicos disponibles de 1700 a 2200.|Données astronomiques disponibles de 1700 à 2200.|Astronomische Daten verfügbar von 1700 bis 2200.|Dati astronomici disponibili dal 1700 al 2200.
Lua nova|New moon|Luna nueva|Nouvelle lune|Neumond|Luna nuova
Quarto crescente|First quarter|Cuarto creciente|Premier quartier|Erstes Viertel|Primo quarto
Lua cheia|Full moon|Luna llena|Pleine lune|Vollmond|Luna piena
Quarto minguante|Last quarter|Cuarto menguante|Dernier quartier|Letztes Viertel|Ultimo quarto
Equinócio de março|March equinox|Equinoccio de marzo|Équinoxe de mars|März-Tagundnachtgleiche|Equinozio di marzo
Solstício de junho|June solstice|Solsticio de junio|Solstice de juin|Junisonnenwende|Solstizio di giugno
Equinócio de setembro|September equinox|Equinoccio de septiembre|Équinoxe de septembre|September-Tagundnachtgleiche|Equinozio di settembre
Solstício de dezembro|December solstice|Solsticio de diciembre|Solstice de décembre|Dezembersonnenwende|Solstizio di dicembre
Ano|Year|Año|Année|Jahr|Anno
Idioma|Language|Idioma|Langue|Sprache|Lingua
País ou território|Country or territory|País o territorio|Pays ou territoire|Land oder Gebiet|Paese o territorio
Região|Region|Región|Région|Region|Regione
Açores|Azores|Azores|Açores|Azoren|Azzorre
Modelo|Layout|Diseño|Mise en page|Layout|Layout
Tema|Theme|Tema|Thème|Thema|Tema
Papel|Paper|Papel|Papier|Papier|Carta
Primeiro dia|Week starts on|Inicio de semana|Début de semaine|Wochenbeginn|Inizio settimana
Orientação|Orientation|Orientación|Orientation|Ausrichtung|Orientamento
Título personalizado|Custom title|Título personalizado|Titre personnalisé|Eigener Titel|Titolo personalizzato
Incluir dias de substituição|Include substitute days|Incluir festivos trasladados|Inclure les jours de remplacement|Ersatzfeiertage einbeziehen|Includi festività sostitutive
Imagem de capa…|Cover image…|Imagen de portada…|Image de couverture…|Titelbild…|Immagine di copertina…
Imagens dos meses…|Month images…|Imágenes de los meses…|Images des mois…|Monatsbilder…|Immagini dei mesi…
Feriados CSV…|Holidays CSV…|Festivos CSV…|Jours fériés CSV…|Feiertage CSV…|Festività CSV…
Limpar importações|Clear imported files|Quitar archivos importados|Effacer les fichiers importés|Importierte Dateien entfernen|Rimuovi file importati
Tipo de ficheiro|File type|Tipo de archivo|Type de fichier|Dateityp|Tipo di file
Exportar calendário…|Export calendar…|Exportar calendario…|Exporter le calendrier…|Kalender exportieren…|Esporta calendario…
Pré-visualização|Preview|Vista previa|Aperçu|Vorschau|Anteprima
Composições prontas|Presets|Preajustes|Préréglages|Vorlagen|Preimpostazioni
Escolher composição…|Choose a preset…|Elegir un preajuste…|Choisir un préréglage…|Vorlage auswählen…|Scegli una preimpostazione…
Editar tema…|Edit theme…|Editar tema…|Modifier le thème…|Thema bearbeiten…|Modifica tema…
Fonte|Typeface|Tipografía|Police|Schriftart|Carattere
Forma dos meses|Month shape|Forma de los meses|Forme des mois|Monatsform|Forma dei mesi
Fundo da página|Page background|Fondo de página|Fond de page|Seitenhintergrund|Sfondo pagina
Texto dos dias|Date text|Texto de fechas|Texte des dates|Datumstext|Testo delle date
Título do calendário|Calendar title|Título del calendario|Titre du calendrier|Kalendertitel|Titolo del calendario
Títulos dos meses|Month titles|Títulos de los meses|Titres des mois|Monatstitel|Titoli dei mesi
Contorno|Outline|Contorno|Contour|Kontur|Contorno
Feriados|Holidays|Festivos|Jours fériés|Feiertage|Festività
Cor do mês|Month colour|Color del mes|Couleur du mois|Monatsfarbe|Colore del mese
Aplicar|Apply|Aplicar|Appliquer|Anwenden|Applica
Apagar tema…|Delete theme…|Eliminar tema…|Supprimer le thème…|Thema löschen…|Elimina tema…
Repor tema original…|Restore original theme…|Restaurar tema original…|Rétablir le thème d’origine…|Originalthema wiederherstellen…|Ripristina tema originale…
Apagar o tema personalizado «{name}»?|Delete the custom theme “{name}”?|¿Eliminar el tema personalizado «{name}»?|Supprimer le thème personnalisé « {name} » ?|Benutzerdefiniertes Thema „{name}“ löschen?|Eliminare il tema personalizzato «{name}»?
Repor o tema original «{name}»? As alterações guardadas serão removidas.|Restore the original theme “{name}”? Saved changes will be removed.|¿Restaurar el tema original «{name}»? Se eliminarán los cambios guardados.|Rétablir le thème d’origine « {name} » ? Les modifications enregistrées seront supprimées.|Originalthema „{name}“ wiederherstellen? Gespeicherte Änderungen werden entfernt.|Ripristinare il tema originale «{name}»? Le modifiche salvate saranno rimosse.
Guardar no tema|Save to theme|Guardar en el tema|Enregistrer dans le thème|Im Thema speichern|Salva nel tema
Guardar como novo…|Save as new…|Guardar como nuevo…|Enregistrer sous…|Als neues Thema speichern…|Salva come nuovo…
Nome do tema|Theme name|Nombre del tema|Nom du thème|Name des Themas|Nome del tema
Fechar|Close|Cerrar|Fermer|Schließen|Chiudi
Escolher…|Choose…|Elegir…|Choisir…|Auswählen…|Scegli…
Retirar|Remove|Quitar|Retirer|Entfernen|Rimuovi
Imagens dos meses|Month images|Imágenes de los meses|Images des mois|Monatsbilder|Immagini dei mesi
Dados do calendário|Calendar settings|Datos del calendario|Paramètres du calendrier|Kalendereinstellungen|Impostazioni calendario
Exportação|Export|Exportación|Exportation|Export|Esportazione
A exportar…|Exporting…|Exportando…|Exportation…|Wird exportiert…|Esportazione…
Exportação concluída|Export complete|Exportación completada|Exportation terminée|Export abgeschlossen|Esportazione completata
Abrir o ficheiro?|Open the file?|¿Abrir el archivo?|Ouvrir le fichier ?|Datei öffnen?|Aprire il file?
Abrir ficheiro|Open file|Abrir archivo|Ouvrir le fichier|Datei öffnen|Apri file
Introduza um ano entre 1 e 9999.|Enter a year from 1 to 9999.|Introduce un año de 1 a 9999.|Saisissez une année de 1 à 9999.|Geben Sie ein Jahr von 1 bis 9999 ein.|Inserisci un anno da 1 a 9999.
Datas assinaladas no ano|Marked dates in the year|Fechas marcadas en el año|Dates signalées dans l’année|Markierte Tage im Jahr|Date evidenziate nell’anno
Segunda|Monday|Lunes|Lundi|Montag|Lunedì
Domingo|Sunday|Domingo|Dimanche|Sonntag|Domenica
Vertical|Portrait|Vertical|Portrait|Hochformat|Verticale
Horizontal|Landscape|Horizontal|Paysage|Querformat|Orizzontale
Anual · 3 colunas|Year · 3 columns|Anual · 3 columnas|Annuel · 3 colonnes|Jahr · 3 Spalten|Annuale · 3 colonne
Anual · 4 colunas|Year · 4 columns|Anual · 4 columnas|Annuel · 4 colonnes|Jahr · 4 Spalten|Annuale · 4 colonne
Trimestral|Quarterly|Trimestral|Trimestriel|Quartal|Trimestrale
Mensal|Monthly|Mensual|Mensuel|Monat|Mensile
Cartões para recortar|Cut-out cards|Tarjetas recortables|Cartes à découper|Karten zum Ausschneiden|Schede da ritagliare
Cartaz com capa|Cover poster|Póster con portada|Affiche avec couverture|Poster mit Titelbild|Poster con copertina
Tiras ilustradas|Illustrated strips|Tiras ilustradas|Bandes illustrées|Illustrierte Streifen|Strisce illustrate
Etiquetas ilustradas|Illustrated tags|Etiquetas ilustradas|Étiquettes illustrées|Illustrierte Anhänger|Etichette illustrate
Moldura fotográfica|Photo frame|Marco fotográfico|Cadre photo|Fotorahmen|Cornice fotografica
Arredondado|Rounded|Redondeado|Arrondi|Abgerundet|Arrotondato
Retângulo|Rectangle|Rectángulo|Rectangle|Rechteck|Rettangolo
Linha dupla|Double line|Línea doble|Double ligne|Doppellinie|Linea doppia
Linha grossa|Thick line|Línea gruesa|Trait épais|Dicke Linie|Linea spessa
Círculo|Circle|Círculo|Cercle|Kreis|Cerchio
Hexágono|Hexagon|Hexágono|Hexagone|Sechseck|Esagono
Bosque|Woodland|Bosque|Forêt|Wald|Bosco
Pastel|Pastel|Pastel|Pastel|Pastell|Pastello
Costa|Coast|Costa|Côte|Küste|Costa
Minimalista|Minimalist|Minimalista|Minimaliste|Minimalistisch|Minimalista
Banda desenhada|Comics|Cómic|Bande dessinée|Comics|Fumetti
Animação em plasticina|Clay animation|Animación con plastilina|Animation en pâte à modeler|Knetanimation|Animazione con plastilina
Cinema de aventura|Adventure films|Cine de aventuras|Cinéma d’aventure|Abenteuerfilme|Cinema d’avventura
Herbário|Herbarium|Herbario|Herbier|Herbarium|Erbario
Contos fantásticos|Fantasy tales|Cuentos fantásticos|Contes fantastiques|Fantastische Geschichten|Racconti fantastici
Desenhos animados retro|Retro cartoons|Dibujos animados retro|Dessins animés rétro|Retro-Zeichentrick|Cartoni animati rétro
Arte clássica|Classical art|Arte clásico|Art classique|Klassische Kunst|Arte classica
Arte abstrata|Abstract art|Arte abstracto|Art abstrait|Abstrakte Kunst|Arte astratta
Pintura a óleo|Oil painting|Pintura al óleo|Peinture à l’huile|Ölmalerei|Pittura a olio
Lápis de pastel|Pastel pencil|Lápices pastel|Crayons pastel|Pastellstifte|Matite pastello
Desenho a carvão|Charcoal drawing|Dibujo al carboncillo|Dessin au fusain|Kohlezeichnung|Disegno a carboncino
Arte barroca|Baroque art|Arte barroco|Art baroque|Barockkunst|Arte barocca
Surrealismo|Surrealism|Surrealismo|Surréalisme|Surrealismus|Surrealismo
Vitrais|Stained glass|Vidrieras|Vitraux|Glasmalerei|Vetrate artistiche
Romantismo|Romanticism|Romanticismo|Romantisme|Romantik|Romanticismo
Arte e arquitetura rococó|Rococo art and architecture|Arte y arquitectura rococó|Art et architecture rococo|Rokokokunst und -architektur|Arte e architettura rococò
Arte e arquitetura Bauhaus|Bauhaus art and architecture|Arte y arquitectura Bauhaus|Art et architecture du Bauhaus|Bauhaus-Kunst und -Architektur|Arte e architettura del Bauhaus
Arte pop|Pop art|Arte pop|Pop art|Pop-Art|Pop art
Arte em mosaico|Mosaic art|Arte en mosaico|Art de la mosaïque|Mosaikkunst|Arte musiva
Arte chinesa|Chinese art|Arte chino|Art chinois|Chinesische Kunst|Arte cinese
Arte japonesa|Japanese art|Arte japonés|Art japonais|Japanische Kunst|Arte giapponese
Arte islâmica|Islamic art|Arte islámico|Art islamique|Islamische Kunst|Arte islamica
Impressionismo|Impressionism|Impresionismo|Impressionnisme|Impressionismus|Impressionismo
Arte do graffiti|Graffiti art|Arte del grafiti|Art du graffiti|Graffitikunst|Arte dei graffiti
Arte popular|Folk art|Arte popular|Art populaire|Volkskunst|Arte popolare
Expressionismo|Expressionism|Expresionismo|Expressionnisme|Expressionismus|Espressionismo
Cubismo|Cubism|Cubismo|Cubisme|Kubismus|Cubismo
Arte nova|Art Nouveau|Modernismo|Art nouveau|Jugendstil|Stile Liberty
Arte e arquitetura Art Déco|Art Deco art and architecture|Arte y arquitectura art déco|Art et architecture Art déco|Art-déco-Kunst und -Architektur|Arte e architettura Art Déco
Página de banda desenhada|Comic book page|Página de cómic|Page de bande dessinée|Comicseite|Pagina a fumetti
Cartaz de cinema|Movie poster|Cartel de cine|Affiche de cinéma|Filmplakat|Locandina cinematografica
Etiquetas de plasticina|Clay animation tags|Etiquetas de plastilina|Étiquettes en pâte à modeler|Knetfiguren-Anhänger|Etichette in plastilina
Anuário de desenhos animados|Cartoon yearbook|Anuario de dibujos animados|Calendrier de dessins animés|Zeichentrick-Jahreskalender|Calendario di cartoni animati
Moldura de conto de fadas|Fairy tale frame|Marco de cuento de hadas|Cadre de conte de fées|Märchenrahmen|Cornice fiabesca
Herbário mensal|Monthly herbarium|Herbario mensual|Herbier mensuel|Monatliches Herbarium|Erbario mensile
Calendário do bosque|Woodland calendar|Calendario del bosque|Calendrier de la forêt|Waldkalender|Calendario del bosco
Sem cobertura automática. Pode importar os feriados por CSV.|No automatic coverage. Import holidays as CSV.|Sin cobertura automática. Importa los festivos por CSV.|Aucune couverture automatique. Importez les jours fériés par CSV.|Keine automatische Abdeckung. Feiertage per CSV importieren.|Copertura automatica assente. Importa le festività da CSV.
Sem feriados automáticos disponíveis para este ano.|No automatic holidays available for this year.|No hay festivos automáticos para este año.|Aucun jour férié automatique pour cette année.|Keine automatischen Feiertage für dieses Jahr verfügbar.|Nessuna festività automatica disponibile per quest’anno.
A biblioteca não conseguiu calcular os feriados deste ano.|The library could not calculate holidays for this year.|La biblioteca no pudo calcular los festivos de este año.|La bibliothèque n’a pas pu calculer les jours fériés de cette année.|Die Bibliothek konnte die Feiertage dieses Jahres nicht berechnen.|La libreria non ha potuto calcolare le festività dell’anno.
"""
TABLE = {parts[0]: parts for line in _ROWS.strip().splitlines() if (parts := line.split("|"))}


def ui_code(value=None):
    if value is None:
        value = next((os.environ[k] for k in ("LC_ALL", "LC_MESSAGES", "LANG")
                      if os.environ.get(k)), None)
        if os.name == "nt" and not value:
            value = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage())
        if not value:
            value = locale.getlocale()[0]
    prefix = (value or "en").replace("-", "_").split("_")[0].lower()
    return prefix if prefix in LANGUAGE_CODES else "en"


def translate(code, text):
    return TABLE[text][list(LANGUAGE_CODES).index(code)] if text in TABLE else text

