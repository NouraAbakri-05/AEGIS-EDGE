# AEGIS-EDGE — Acquisition réelle (mise en service)

Cette version désactive les scénarios et refuse les messages SIMULATED dans Node2, Node3 et le collecteur. Le dashboard lit REAL dans une nouvelle base SQLite. Le modèle TinyML est inchangé.

## Limites et sécurité
- Node3 reste verrouillé (`HARDWARE_OUTPUTS_ENABLED 0`) : commandes logiques uniquement. Ne pas alimenter le circuit de puissance avant validation du câblage, des niveaux logiques et des relais. Le XL6009 boost standard ne peut pas abaisser 6 V à 5 V : remplacer par un buck-boost adapté avant mise en service solaire.
- Deux INA226 : batterie SDA32/SCL33 adresse 0x41 ; solaire SDA25/SCL26 adresse 0x40. Vérifier les adresses par scanner I2C, la résistance shunt réelle (configuration 0,1 ohm), la polarité (courant batterie positif en charge), et comparer au multimètre. Ne jamais court-circuiter la batterie. Si capteur invalide, les valeurs correspondantes restent nulles.
- SoC = estimation OCV approximative + comptage de coulombs ; courbe non calibrée. Puissance des charges estimée à partir des commandes (LED1 220 ohms, LED2 1 kohm selon dernier montage), non mesurée. Les états relais/LED ne constituent pas un retour physique.
- La puissance solaire disponible n'est pas mesurable à partir de la puissance délivrée seule. Le gestionnaire existant conserve donc la voie solaire automatique inhibée lorsque cette donnée est invalide. Une mesure sous charge contrôlée ou un capteur/contrôleur approprié est nécessaire avant validation du basculement solaire. Ne pas remplacer cette donnée par une valeur fictive.
- Aucun test matériel ni compilation Arduino effectués dans cet environnement. Python : vérification syntaxique des trois fichiers modifiés.

## Démarrage
1. Vérifier les trois config.h (SSID, mot de passe, adresse IPv4 du broker). Les paramètres de la dernière version sont conservés. Ne pas publier ces fichiers contenant les identifiants.
2. Tester les INA226 séparément, puis téléverser les trois sketches avec Arduino IDE (moniteur 115200). Laisser la puissance déconnectée pendant les tests.
3. Démarrer Mosquitto. Dans deux terminaux ouverts dans 08-Dashboard : `python -u mqtt_collector.py` et `python -m streamlit run dashboard.py`.
4. Vérifier `aegis/node1/telemetry` : data_source REAL, acquisition_mode INA226_REAL, battery_valid et solar_valid. Comparer tension et courant au multimètre. Vérifier les décisions et le feedback logique de Node3.
5. Après validation matérielle complète seulement, revoir le verrouillage Node3 et les règles de disponibilité solaire avec les mesures réelles. Cette archive n'est pas une autorisation de mise sous tension du circuit de puissance.
