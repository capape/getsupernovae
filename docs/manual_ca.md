# GetSupernovae

## Introducció

GetSupernovae és un programa d’escriptori que t’avisa de les supernoves descobertes recentment i indica quines pots observar des del teu lloc d’observació.

Amb ell pots:

- Descarregar la llista més recent de supernoves i filtrar-la per magnitud i data.
- Calcular quan és visible cada supernova des dels teus llocs d’observació.
- Cercar galàxies adequades per a una nit d’observació, segons la data, el lloc, la durada, l’alçada mínima, la magnitud i la mida.
- Generar cartes celestes adaptades al camp de visió del teu equip.
- Exportar els resultats a un fitxer PDF.

## Requisits i instal·lació

Necessites un ordinador amb Python 3.10 o superior (es recomana la 3.11) i connexió a Internet per descarregar la llista de supernoves. La cerca de galàxies funciona sense connexió amb el catàleg inclòs.

Si has descarregat l’[executable de Windows](https://github.com/capape/getsupernovae/releases), n’hi haurà prou amb obrir-lo i podràs anar directament a «Primers passos». En cas contrari, instal·la el programa així:

1. Descarrega o clona el repositori `https://github.com/capape/getsupernovae` i obre un terminal dins la carpeta.
2. Crea un entorn virtual amb `python -m venv .venv`.
3. Activa’l. A Linux i macOS: `source .venv/bin/activate`. A Windows: `.venv\Scripts\activate`.
4. Instal·la les dependències amb `pip install -r requirements.txt`.
5. Inicia el programa amb `python getsupernovae.py`. A Linux també pots fer servir `./getsupernovae.sh`.

La propera vegada que el vulguis fer servir, activa de nou l’entorn virtual (pas 3) i executa el pas 5.

A la primera execució, el programa crea els fitxers de configuració a la carpeta de l’usuari (a Linux, `~/.config/getsupernovae/`). Inclouen un lloc d’observació predeterminat, Sabadell.

## Primers passos

En obrir el programa veuràs l’**Espai de descobriment**, amb tres zones:

- **Filtres** (a l’esquerra): aquí defineixes la teva nit d’observació i els criteris de cerca. Es poden ocultar amb el botó «Oculta els filtres».
- **Resultats** (al centre): la llista dels objectes trobats.
- **Detalls** (a la dreta): dades de l’objecte seleccionat, el seu gràfic de visibilitat i els botons d’acció. El botó «Mostra els detalls» alterna entre aquesta vista i la llista de resultats.

A la part superior tria què vols cercar: **Supernoves** o **Galàxies**. També hi ha els botons **Configuració** i **Mode fosc**.

![Main window](./img/supernova-home.png)

Per a la primera cerca:

1. A «Configuració d’observació», prem el selector de data i hora per triar la **Data d’observació** i l’**Hora d’inici**, i després indica les **Hores d’observació**. L’hora d’inici fa servir el format de 24 hores `HH:MM` (per exemple, `22:30`), amb minuts en increments de 5.
2. Tria el **Lloc**. Si el teu lloc no hi apareix, afegeix-lo tal com s’explica més avall.
3. Tria l’**Idioma** del programa (anglès, espanyol o català) si cal.
4. A «Criteris de supernoves» indica la **Magnitud màx.** i quants dies enrere vols cercar (**Cerca els n dies anteriors**).
5. Prem **Actualitza la cerca**.

El selector de data i hora s’inicia amb la data i l’hora locals actuals cada vegada que s’obre el programa. La llista es completa amb les supernoves trobades. Fes clic en una per veure’n les dades a la dreta.

## Guia de funcions

### Cercar supernoves

1. Selecciona **Supernoves** a la part superior.
2. Prem el selector de data i hora per triar la data i l’hora d’inici en format de 24 hores `HH:MM`. Ajusta la durada de l’observació en hores i tria el lloc.
3. Indica la **Magnitud màx.** (només es mostraran les supernoves més brillants que aquest valor) i els dies anteriors que vols consultar.
4. Opcionalment, omple **Latitud mín.** (alçada mínima sobre l’horitzó) i tria una **Finestra de visibilitat**.
5. Prem **Actualitza la cerca**.

![Supernova results](./img/supernova-results.png)

El programa desa les dades descarregades. Si vols obtenir les darreres novetats encara que ja tinguis dades recents, prem **Força la baixada**. La llista indica la data de l’última actualització.

Cada fila de resultats mostra el nom, el tipus, la magnitud, la data, l’hora d’observació, la galàxia amfitrió, la constel·lació i les coordenades (AR i Dec). Fes clic al títol d’una columna per ordenar-la.

### Veure els detalls d’una supernova

En seleccionar una fila, el panell de la dreta mostra el tipus, la magnitud, la galàxia amfitrió, la constel·lació i les coordenades. També indica si és visible durant la teva observació i l’alçada màxima, i dibuixa el gràfic de visibilitat.

![Supernova detail](./img/supernova-detail.png)

Des d’aquest panell (secció **Accions**) pots:

- **Obrir la imatge DSS**: obre al navegador una imatge del cel d’aquesta zona.
- **Generar una carta celeste**: crea un mapa d’estrelles al voltant de la supernova (vegeu més avall).
- **Ignorar la SN seleccionada**: l’afegeix a la llista de supernoves ignorades perquè no torni a aparèixer.
- **Editar les SN ignorades**: obre la llista de supernoves ignorades per corregir-la manualment.

### Cercar galàxies

1. Selecciona **Galàxies** a la part superior. Les dades de data, hora, lloc, durada, visibilitat i alçada mínima són les mateixes que fas servir per a les supernoves.
2. A «Criteris de galàxies» indica la magnitud V mínima i màxima, l’eix major mínim i màxim (en minuts d’arc) i la **Morfologia**: qualsevol, espiral, el·líptica o irregular.
3. Prem **Cerca galàxies**.

![Galaxy home](./img/galaxy-home.png)

Per defecte, es fa servir el catàleg OpenNGC inclòs al programa, que funciona sense connexió. Si marques **Cerca a SIMBAD en línia**, es consulta el servei SIMBAD. Els resultats dels dos serveis no es barregen.

Els resultats inclouen magnitud, distància, mida, morfologia, tipus de Hubble, constel·lació, alçada i hora de trànsit (quan l’objecte és més alt). Pots ordenar per distància, trànsit, constel·lació, alçada o nom.

![Galaxy results](./img/galaxy-results.png)

### Afegir o canviar el lloc d’observació

1. Prem el botó amb la icona d’edició que hi ha al costat del desplegable **Lloc**.
2. Escriu el nom del lloc, la seva latitud i longitud en graus, i l’alçada en metres. La latitud ha d’estar entre -90 i 90, i la longitud entre -180 i 180.
3. Prem **Afegir** o **Desar**. Per eliminar un lloc, selecciona’l i prem **Eliminar**.

![Location edit](./img/location-edit.png)

### Finestres de visibilitat

Una finestra de visibilitat limita la zona del cel que t’interessa, per exemple la que no tapen els edificis de la teva terrassa. Es defineix amb alçada mínima i màxima, i azimut mínim i màxim, tot en graus. Per crear-les, prem el botó d’edició al costat de **Finestra de visibilitat**. Cada finestra té un nom; si ja existeix, el programa pregunta si vols sobreescriure-la.

![Visibility window edit](./img/visibility-window-edit.png)

### Cartes celestes

La carta celeste és un mapa d’estrelles centrat en l’objecte, amb la mida del camp de visió del teu equip. Per generar-la:

1. Tria el **Perfil d’equip** (vegeu la secció següent).
2. Selecciona un resultat i prem **Genera la carta celeste**.
3. A la finestra de la carta pots apropar o allunyar amb els botons **+** i **-**, i tornar a la mida normal amb **100%**.

La carta fa servir estrelles del catàleg Gaia i necessita connexió a Internet. Si no es troba cap estrella per a aquest objecte, el programa ho indica.

![Sky Chart](./img/skychart.png)

### Configuració i perfils d’equip

El botó **Configuració** obre una finestra amb tres pestanyes:

- **Equipment** (equip): un perfil agrupa un telescopi i una càmera. Omple el nom del perfil, el nom i l’obertura (mm) i la distància focal (mm) del telescopi, i el nom, la mida de píxel (µm) i les dimensions del sensor (en píxels) de la càmera. El programa calcula i mostra el camp de visió (FOV). Fes servir **New**, **Add / Update profile** i **Delete profile** per gestionar-los.
- **PDF**: mida del camp de les cartes celestes incloses al PDF, en minuts d’arc (30 per defecte).
- **3rd Party APIs**: adreces dels serveis externs que consulta el programa. Normalment no cal tocar-les; el botó **Default** restaura el valor original.

Prem **Save** per desar els canvis o **Cancel** per descartar-los.

![Equipment profile configuration](./img/equipment-profile-configuration.png)

### Exportar resultats

Els botons de la part inferior de la llista de resultats permeten:

- **PDF**: genera un informe amb els resultats. Si marques **Amb carta celeste**, inclou una carta celeste per a cada supernova. En acabar, el programa ofereix obrir el fitxer.
- **TXT**: exporta el text dels resultats.
- **Gràfic de visibilitat**: mostra en una finestra la visibilitat de totes les supernoves de la llista.
- **Sortir**: tanca el programa.

#### Exemple PDF

![Example pdf](./img/pdf-example.png)

Pots descarregar aquest [exemple de PDF generat](./pdf-example.pdf)

#### Exemple de gràfic de visibilitat

![Visibility graph](./img/supernova-visibility.png)

### Idioma i mode fosc

El desplegable **Idioma** canvia l’idioma del programa (anglès, espanyol o català). El commutador **Mode fosc** canvia els colors de la interfície, útil per fer-lo servir de nit sense perdre la visió nocturna.

## Resolució de problemes

| Problema | Què fer |
| --- | --- |
| El programa no s’obre o falla en iniciar-se | Comprova que fas servir Python 3.10 o superior i que has activat l’entorn virtual i instal·lat les dependències amb `pip install -r requirements.txt`. El programa necessita una pantalla, així que no funciona en un servidor sense entorn gràfic. |
| Apareix «Sense resultats» | Augmenta la magnitud màxima, augmenta els dies anteriors, redueix l’alçada mínima o tria una finestra de visibilitat més àmplia. Comprova també que la supernova no estigui a la llista de supernoves ignorades. |
| Apareix «Cerca supernoves primer» | Prem **Actualitza la cerca** abans d’obrir el gràfic de visibilitat, el PDF o el TXT. |
| La llista no mostra novetats recents | Prem **Força la baixada** per obtenir novament les dades. |
| Error de baixada o de certificat SSL | Comprova la connexió a Internet. Si l’error continua, pot ser degut al servidor d’origen; torna-ho a provar més tard. |
| «La supernova seleccionada no té coordenades» | Aquest objecte no es pot mostrar a la imatge DSS ni a la carta celeste. Tria’n un altre. |
| «No s’han trobat fonts de Gaia per a aquesta supernova» | No s’ha pogut dibuixar la carta celeste d’aquest objecte. Prova amb un altre objecte o amb un perfil d’equip de camp diferent. |
| «No hi ha cap navegador disponible» | Instal·la o configura un navegador web a l’ordinador; la imatge DSS s’hi obrirà. |
| No trobo els meus llocs o les supernoves ignorades | Els fitxers `sites.json` i `old_supernovae.txt` són a la carpeta de configuració del programa (a Linux, `~/.config/getsupernovae/`). Si manquen, el programa els torna a crear amb els valors predeterminats. |

Si el problema no apareix aquí, obre una incidència a la pàgina del projecte: [github.com/capape/getsupernovae](https://github.com/capape/getsupernovae).

## Preguntes freqüents

**D’on surten les dades de les supernoves?** Es descarreguen del lloc Rochester Astronomy (rochesterastronomy.org), que recopila els descobriments recents.

**Puc cercar galàxies sense Internet?** Sí. El catàleg OpenNGC ve inclòs amb el programa. Només necessites connexió si actives la cerca a SIMBAD o si generes cartes celestes.

**Com es calcula la distància d’una galàxia?** S’utilitza el valor mesurat del catàleg quan existeix. Si no, s’estima a partir del desplaçament cap al vermell, amb una constant de Hubble de 70 km/s/Mpc. El panell de detalls indica quin dels dos casos és.

**Què significa que una supernova sigui «visible durant aquesta observació»?** Que, a la data, l’hora i la durada que has indicat, l’objecte està per damunt de l’alçada mínima i dins la finestra de visibilitat.

**Com deixo de veure una supernova que no m’interessa?** Selecciona-la i prem **Ignora la SN seleccionada**. Per desfer-ho, fes servir **Edita les SN ignorades** i elimina’n el nom de la llista.

**Puc fer servir el programa en un altre idioma?** Sí, des del desplegable **Idioma**: anglès, espanyol o català.

**Quina llicència té?** GetSupernovae és programari lliure sota la llicència GPL-3.0. Les dades del catàleg OpenNGC es distribueixen sota CC BY-SA 4.0.
