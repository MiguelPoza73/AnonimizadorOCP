"""Listas de apoyo para los informes: nombres de pila y lugares. Todo en minúsculas y sin tildes."""
from __future__ import annotations

_NOMBRES = """
aaron abel abigail abraham ada adela adelaida adolfo adrian adriana agata agustin agustina
aida aitana aitor alba albert alberto alejandra alejandro alex alexandra alexis alfonso alfredo
alicia alma alonso alvaro amador amalia amaya amelia amparo ana anabel anastasia andrea andres
angel angela angeles angelica angelina anibal antonia antonio araceli arantxa arantza ariadna ariel
armando arnau arturo asier asuncion aurelio aurora axel azucena barbara bartolome beatriz begona
belen benito benjamin bernardo berta blanca borja bruno camila camilo candela carina carla carles
carlos carmela carmelo carmen carolina casimiro catalina cayetana cayetano cecilia celia cesar
charo chloe cristian cristina cristobal clara claudia claudio clemente concepcion consuelo cristobal
custodio daniel daniela dario david debora diana diego dolores domingo dominga eduardo elena eliana
elias elisa elizabeth eloisa elsa elvira emilia emiliano emilio encarnacion enric enrique enriqueta
ernesto esperanza esteban estefania estela ester esther eugenia eugenio eusebio eva evaristo
fabian fabiola fatima federico felipe felisa felix fermin fernanda fernando fidel filomena flor
florencio francesc francisca francisco gabriel gabriela gaspar gema gemma genoveva gerard gerardo
german gilberto gines gisela gloria gonzalo gorka graciela gregorio guadalupe guillermo gustavo
hector helena hernan herminia higinio hilario hipolito horacio hugo humberto ignacio igor ines
ingrid inmaculada irene iris isaac isabel isidoro isidro ismael ivan jacinto jacobo jaime jan
javier jesus jesica joan joaquim joaquin joel jon jonathan jordi jorge jose josefa josefina josep
juan juana julia julian juliana julio justo karina karla laia lara laura lazaro leandro leire leo
leon leonardo leonor leopoldo leticia lidia lluis lola lorena lorenzo lourdes lucas lucia luciano
lucio luis luisa lydia macarena magdalena manuel manuela marc marcelino marcelo marcial marco
marcos margarita maria mariano marina mario marisa marta martin martina mateo matias maximiliano
maximino mercedes miguel milagros miriam mohamed moises monica montserrat natalia nazaret nerea
nicolas noelia nora norberto nuria octavio olga oliver olivia omar oriol oscar pablo paloma pascual
patricia patricio paula paulino pedro pilar piedad pol purificacion rafael raimundo ramiro ramon
raquel raul rebeca regina remedios renata ricardo roberto rocio rodolfo rodrigo rogelio rolando
roman romina ronald rosa rosalia rosana rosario ruben rufino ruth sabina salome salvador samanta
samuel sandra santiago sara sebastian sergi sergio severiano silvia silvio simon sofia soledad
sonia susana tamara tania teodoro teresa tomas trinidad ulises valentin valentina valeria vanesa
vanessa vicenta vicente victor victoria vidal virginia xavier xavi ximena yolanda zoe zoraida
abdul ahmed ali alain alessandro alexander andrew anna anne antoine boris brian catherine charles
christian christine christopher claude daniele david dmitri elizabeth emma eric federica francesco
francois frank frederic george giovanni giuseppe hans helmut ivan jacques james jan jean jennifer
john joseph juergen karl klaus laurent lorenzo luca marco maria mark martin matteo maurice michael
michel mikhail natalia nicola olga oleg patrick paul peter philippe pierre richard robert sergei
stefan stephen thomas vladimir walter william wolfgang yuri
"""

NOMBRES_PILA: frozenset[str] = frozenset(_NOMBRES.split())

# Países, territorios y regiones (nombre completo, en minúsculas sin tildes). No se incluye España:
# es el marco de casi todas las operaciones y taparla no protege a nadie.
_LUGARES = """
afganistan|albania|alemania|andorra|angola|anguila|antigua y barbuda|arabia saudi|arabia saudita|argelia|
argentina|armenia|aruba|australia|austria|azerbaiyan|bahamas|bahrein|bangladesh|barbados|belgica|belice|
benin|bermudas|bielorrusia|birmania|bolivia|bosnia|botsuana|brasil|brunei|bulgaria|cabo verde|camboya|
camerun|canada|catar|chad|chequia|chile|china|chipre|colombia|corea del sur|corea del norte|costa de marfil|
costa rica|croacia|cuba|curazao|dinamarca|dominica|ecuador|egipto|el salvador|emiratos arabes unidos|
eslovaquia|eslovenia|estados unidos|estonia|etiopia|filipinas|finlandia|francia|gabon|gambia|georgia|ghana|
gibraltar|granada|grecia|groenlandia|guatemala|guernsey|guinea|guinea ecuatorial|guyana|haiti|honduras|
hong kong|hungria|india|indonesia|irak|iran|irlanda|isla de man|islandia|islas caiman|islas virgenes|
islas virgenes britanicas|islas marshall|islas cook|israel|italia|jamaica|japon|jersey|jordania|kazajistan|
kenia|kuwait|letonia|libano|liberia|libia|liechtenstein|lituania|luxemburgo|macao|macedonia|madagascar|
malasia|maldivas|mali|malta|marruecos|mauritania|mexico|moldavia|monaco|mongolia|montenegro|
mozambique|namibia|nepal|nicaragua|niger|nigeria|noruega|nueva zelanda|oman|paises bajos|holanda|pakistan|
palestina|panama|paraguay|peru|polonia|portugal|puerto rico|reino unido|inglaterra|escocia|gales|
republica checa|republica dominicana|rumania|rumania|rusia|samoa|san marino|senegal|serbia|seychelles|
singapur|siria|somalia|sri lanka|sudafrica|sudan|suecia|suiza|surinam|tailandia|taiwan|tanzania|tunez|
turquia|ucrania|uganda|uruguay|uzbekistan|vanuatu|venezuela|vietnam|yemen|zambia|zimbabue|
andalucia|aragon|asturias|principado de asturias|baleares|islas baleares|illes balears|canarias|
islas canarias|cantabria|castilla y leon|castilla-la mancha|castilla la mancha|cataluna|catalunya|
comunidad valenciana|comunitat valenciana|extremadura|galicia|comunidad de madrid|region de murcia|
navarra|comunidad foral de navarra|pais vasco|euskadi|la rioja|ceuta|melilla|
alava|albacete|alicante|almeria|avila|badajoz|barcelona|bilbao|burgos|caceres|cadiz|castellon|
ciudad real|cordoba|cuenca|gerona|girona|guadalajara|guipuzcoa|huelva|huesca|jaen|la coruna|a coruna|
las palmas|leon|lerida|lleida|logrono|lugo|madrid|malaga|marbella|murcia|orense|ourense|oviedo|palencia|
palma de mallorca|pamplona|pontevedra|salamanca|san sebastian|santa cruz de tenerife|santander|segovia|
sevilla|soria|tarragona|tenerife|teruel|toledo|valencia|valladolid|vigo|vitoria|vizcaya|zamora|zaragoza|
gijon|ibiza|mallorca|menorca|lanzarote|fuerteventura|gran canaria|
amsterdam|atenas|berlin|bogota|bruselas|buenos aires|caracas|dubai|frankfurt|francfort|ginebra|hamburgo|
la habana|lima|lisboa|londres|los angeles|miami|milan|moscu|munich|nueva york|paris|pekin|quito|roma|
santiago de chile|sao paulo|shanghai|tokio|viena|zurich|montevideo|ciudad de mexico|panama city
"""

LUGARES: frozenset[str] = frozenset(l.strip() for l in _LUGARES.replace("\n", "").split("|") if l.strip())
