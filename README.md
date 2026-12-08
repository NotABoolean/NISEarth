# NISEarth

[![Demo de NISEarth](docs/images/nisearth-demo.gif)](https://nisearth.notaboolean.workers.dev)

**Aplicación:** [Abrir NISEarth](https://nisearth.notaboolean.workers.dev)

## Reto

NISEarth nace de la necesidad de presentar una solución para NASA SPACE APPS CHALLENGE 2026. En lo que junto a un equipo de 4 intentamos resolver el reto conjunto de Dancing With the SARs, en la que utilizamos los datos de NISAR, un radar de apertura sintética para observar cambios en la superficie terrestre.

Para resolver el reto se decidió hacer una transformación de los datos de APIs libres y todos los recursos que se nos dieron para transformarlo en unos pocos casos de muestra con los que los expertos, políticos o científicos responsables puedan analizar casos de desastres naturales y poder analizar el impacto que han tenido estos.

## Stack tecnológico

Python como lenguaje de scraping y extracción de datos con la API. 
TypeScript para poder ofrecer un frontend rígido y seguro en tiempo de compilacion. 
Cloudflare Workers Static Assets para el despliegue. Al no ser una pagina dinamica y tener una generosa cantidad de espacio en la nube. 

## Cambios posteriores

La versión original sin modificar con la que se entregó es la de [VJlanT/dancing_with_sars](https://github.com/VJlanT/dancing_with_sars). Pero posteriormente hice un fork en el que tomé decisiones:

- Optimizar la carga de la página web.
- Reescribí un código mantenible y más legible.
- Añadir un buscador para facilitar al usuario encontrar más casos.
- Añadir tests.

### Enlace al repo original

[VJlanT/dancing_with_sars](https://github.com/VJlanT/dancing_with_sars) 
