# Gestrivo — première livraison du moteur métier

Gestrivo est conçu par Devma Digital Studio. Cette livraison adapte réellement les dossiers et leur traitement, sans installer une application différente pour chaque profession.

## Ce qui fonctionne

Le profil en haut du tableau de bord et l’entrée Paramètres ouvrent `/account`. Les rubriques séparent le profil personnel, l’entreprise et son métier, l’équipe, les modules, la sécurité et les espaces. Le nom personnel, le téléphone et le fuseau horaire sont persistants. Le nom personnel suit le compte dans ses différents espaces ; les paramètres métier appartiennent à une seule entreprise. L’email de connexion n’est pas modifiable sans un futur parcours de validation d’adresse.

Un propriétaire ouvre **Mon entreprise et mon métier → Configurer mon activité**. Les nouveaux propriétaires sont dirigés vers cet assistant après l’inscription. Les entreprises existantes ne sont pas reconfigurées automatiquement.

L’assistant comporte sept étapes : identité, activité, organisation, fonctionnement commercial, outils/personnalisation, aperçu et validation. Les informations facultatives peuvent rester vides. **Enregistrer et reprendre plus tard** conserve un brouillon versionné. L’aperçu indique les modules ajoutés ou masqués, les champs ajoutés et les données conservées. Appliquer exige une relecture explicite. Le propriétaire peut revenir sur les recommandations avant application.

Le catalogue est recherchable, filtrable par secteur, utilisable au clavier et compatible avec des alias et des suggestions proches. Il contient **571 choix au total**, dont **16 profils représentatifs** : généraliste, plombier, électricien, peintre, paysagiste, nettoyage, garage, agence web, consultant, photographe, coiffure/beauté, formateur, événementiel, commerce, location et association. Les autres choix sont identifiés comme **socles de famille à personnaliser**. Leur présence ne signifie pas que toutes leurs fonctions spécialisées sont développées.

Les identifiants des professions sont indépendants de leur libellé. Le catalogue source est stocké dans `professions_catalog.json` ; les familles et les profils représentatifs sont définis dans `profiles.py`. Une profession peut combiner plusieurs familles. Les données de catalogue ne créent aucun client, vente, tarif ni opération dans une entreprise.

## Des adaptations concrètes

- **Plombier / électricien** : interventions, adresse, contact sur place, accès et équipement, avec un processus de qualification, planification administrative, réalisation et clôture. Le catalogue propose des modèles de main-d’œuvre, fournitures et déplacement, sans prix.
- **Peintre / paysagiste** : interventions et champs de surface, support ou matériaux ; modèles de catalogue adaptés avec unités, sans tarifs inventés.
- **Garage** : réparations, véhicule ou équipement, immatriculation, marque, modèle, kilométrage, symptôme technique, diagnostic et pièces ; processus de réception, diagnostic, accord, pièces, réparation, contrôle et restitution. Un indicateur compte les réparations en attente de pièces. Aucun stock n’est simulé.
- **Agence web** : projets, périmètre, livrables, jalons, contenus attendus et temps déclaré ; modèles de catalogue site, développement et maintenance. Pas de champs de chantier imposés.
- **Consultant / photographe / événementiel** : dossiers ou projets avec les champs de mission, événements, lieux et échéances pertinents. Les profils restent personnalisables.
- **Coiffure / beauté** : durée, professionnel, prestation et date/heure souhaitées. Il s’agit de suivi administratif, sans réservation de créneau ni contrôle de disponibilité.
- **Formation** : sessions, intervenant, capacité, participants déclarés, dates et programme. Pas de conformité de formation, certification ou présence automatisée annoncée.
- **Commerce** : commandes administratives et produits de catalogue avec prix, unité et variante ; aucun mouvement de stock, paiement ou caisse.
- **Location** : dossiers avec bien, période souhaitée, état au départ/retour et caution suivie. Aucun encaissement ni garantie de disponibilité.
- **Association** : adhérents, adhésions, période, activité, bénévole et cotisation suivie ; aucune cotisation débitée automatiquement.

Les professions de santé et les professions juridiques/financières du catalogue sont des **profils administratifs**. Aucun dossier médical, champ clinique ou collecte de données de santé n’est créé par défaut. Aucune conformité à une réglementation spécialisée n’est annoncée.

## Clients, particuliers et organismes

Les fiches distinguent particulier, entreprise, association, organisme public et autre structure. La relation peut être client, bénéficiaire, adhérent, participant/apprenant ou partenaire. Les identifiants SIREN, SIRET, TVA et nom commercial ne sont pas imposés à une personne ; les champs correspondants sont masqués pour un particulier. La liste peut être filtrée par type de contact.

Les prospects peuvent eux aussi être des particuliers ou organismes. Les anciens identifiants et liens restent inchangés. Un prospect gagné conserve son type lors de sa reprise dans les clients.

## Champs, processus et activités mixtes

Les champs supportent texte court/long, nombre, montant, date, heure, durée, liste, sélection multiple, case à cocher, adresse, téléphone, email, URL, référence et relation vers un autre dossier du même espace. Le stockage des valeurs spécifiques est typé dans `operation_values` ; les nombres sont conservés en représentation décimale exacte. Les relations sont contrôlées dans la base de l’entreprise.

L’éditeur permet de choisir libellé, type, aide, choix de liste, obligation et accès réservé au propriétaire. Le modèle de définition gère aussi valeurs par défaut, bornes, ordre, visibilité, recherche et droits de lecture/écriture. Ces propriétés sont validées côté serveur ; toutes ne disposent pas encore d’un réglage visuel séparé. Pas de champ fichier sans stockage sécurisé. Maximum : trente champs par profil et vingt étapes par processus.

Les étapes ont des identifiants stables et une correspondance avec les états système à traiter/en cours/terminé/annulé. Le propriétaire peut changer les libellés et les transitions. Lors d’une modification, le serveur refuse une étape inaccessible depuis l’état courant, même si une requête est fabriquée directement. Les états des documents émis ne sont pas modifiés par ce processus.

Un métier personnalisé peut choisir une famille, son vocabulaire, ses champs, ses étapes, ses unités et ses modules, sans IA externe. Jusqu’à six activités secondaires peuvent être ajoutées sans remplacer le métier principal. Chaque nouveau dossier choisit son activité ; les listes se filtrent par activité, étape, état et recherche.

## Changement de métier et conservation

Chaque dossier créé après configuration conserve un instantané de ses définitions, de son vocabulaire, de son processus, de ses droits de champs et de la version de configuration. Les anciennes fiches restent consultables et modifiables dans leur propre schéma. Le choix d’un nouveau métier s’applique aux futurs dossiers, sans convertir ni supprimer les anciens. Les dossiers antérieurs au moteur conservent leurs états existants.

Les personnalisations de l’entreprise ont priorité sur les recommandations du registre. Les activités secondaires n’écrasent pas les personnalisations principales. L’historique permet de restaurer une configuration précédente, sous une nouvelle version ; il ne restaure ni ne remplace les données métier. Les brouillons et l’application des configurations détectent les modifications concurrentes.

Les valeurs protégées et leurs valeurs par défaut ne sont pas exposées aux autres rôles dans les réponses API, les fiches ou les fiches PDF internes. Les droits définis dans un dossier historique sont conservés avec son schéma ; changer un profil n’est pas une modification rétroactive de toutes les autorisations de champs existantes. Les droits de l’équipe restent contrôlés à chaque requête.

## Catalogue, simulateur et documents

Le catalogue accepte prestation, produit, temps, forfait, location ou abonnement comme **type de tarif**, avec prix par unité et variante. Les modèles fournis ne comportent pas de prix. L’utilisateur doit renseigner son tarif, y compris zéro s’il est volontaire. Les unités couvrent heure, jour, forfait, mètre, m², m³, kilogramme, litre, participant, séance, nuit, déplacement, équipement, période et mois ; elles sont personnalisables.

Le simulateur SaaS utilise désormais les temps minimum/maximum, taux horaire, quantités, prix unitaire, coûts directs et majoration saisis par l’utilisateur. Le montant récurrent reste séparé. Il ne s’agit ni d’un prix de marché, ni d’un calcul de marge réelle, ni d’un encaissement. L’ancien calcul web reste compatible côté serveur pour conserver les estimations historiques et le mode local.

Chaque dossier permet de télécharger une **fiche interne PDF**, avec ses champs lisibles et son processus historique. Cette fiche ne vaut ni contrat, ni facture, ni signature.

Un devis peut être préparé depuis un client ou un prospect. Un particulier est identifié comme consommateur dans le brouillon ; une association ou un organisme demande une qualification explicite du contexte. Les nouveaux devis des métiers autres qu’agence web ne recopient pas les conditions du développement web. Les conditions sont stockées séparément par métier. Les champs génériques à compléter empêchent l’émission tant qu’ils ne sont pas adaptés. Les PDF déjà émis restent inchangés, vérifiés par comparaison exacte dans les tests.

**Limite documentaire importante :** la préparation et le PDF brouillon fonctionnent pour les particuliers, mais l’émission B2C reste bloquée par le module de devis existant, ainsi que les cas protégés, hors établissement et hors de son périmètre fiscal. Il reste à implémenter les annexes, garanties et contrôles adaptés avant d’autoriser ces émissions. Le choix d’un métier n’est pas une certification des documents. Les obligations varient selon l’activité et le contexte : [DGCCRF — devis](https://www.economie.gouv.fr/dgccrf/les-fiches-pratiques/devis), [informations précontractuelles](https://www.economie.gouv.fr/dgccrf/les-fiches-pratiques/les-informations-precontractuelles).

## Indicateurs et automatisation disponible

Le tableau de bord utilise les dossiers en cours/en retard, les tâches ouvertes, les dépenses enregistrées et les devis acceptés. Le garage dispose aussi du comptage des réparations en attente de pièces. Un montant de devis accepté n’est jamais appelé chiffre d’affaires encaissé. Les échéances des dossiers utilisent le fuseau de l’entreprise ; l’affichage des dates du tableau de bord utilise celui du profil personnel.

Une première automatisation est opérationnelle : création d’une checklist à l’ouverture d’un dossier. Elle doit être activée par le propriétaire et nécessite le module Tâches. Les titres de tâches sont modifiables. La création du dossier, des tâches et du journal s’effectue dans une transaction ; une erreur annule l’opération. La règle est exécutée une fois par dossier, sans recréer les tâches lors d’une simple modification. Le journal des exécutions est conservé et accessible à l’API propriétaire ; son écran dédié reste à développer. Aucune notification, aucun rappel ni email externe n’est envoyé.

Un moteur général de déclencheurs, des rappels planifiés, des récurrences et un journal visuel complet des automatisations restent à développer.

## Fonctions encore indisponibles

Cette livraison ne met pas en service : planning partagé, rendez-vous avec ressources exclusives, détection des doubles réservations, récurrences planifiées, pointage des heures, stockage de fichiers/logo, stock, facturation/avoirs, paiement, signature, contrats juridiques, portail client public, réservation en ligne, langues autres que français ou devises autres que EUR.

Les emplacements, périodes souhaitées, responsables et durées peuvent être renseignés dans les dossiers. Ils ne constituent pas un calendrier de disponibilité. Aucun connecteur externe n’est requis pour le fonctionnement livré. L’hébergement Hostinger et sa mise en ligne restent décrits dans `HOSTINGER.md` ; aucun DNS ni serveur distant n’a été modifié pour cette livraison.

## Vérifications

Commande : `.venv/bin/python -m unittest discover -s tests -q`.

**116 tests passent**, soit les régressions existantes et dix-huit tests métier supplémentaires. Les nouveaux tests portent sur recherche/alias, profils représentatifs, champs et bornes, processus et transitions, permissions, défauts de champs privés, métier personnalisé, activités secondaires, migrations, conservation des personnalisations, restauration, concurrence, automatisation sans doublon, contacts particuliers/organismes, séparation des conditions par métier, conservation exacte des PDF émis, estimateur générique, isolation des entreprises, modules masqués et persistance après reconnexion.

Contrôles navigateur sur une base explicitement fictive et séparée : inscription vers l’assistant, choix Plombier, enregistrement/reprise du brouillon, aperçu, application, fiche d’intervention avec adresse et équipement, transition vers Qualifiée, trois tâches de checklist sans doublon, tableau de bord métier et ouverture des paramètres depuis le profil. Vérifications mobiles du compte et des dossiers à 390 px, sans débordement de page. Les captures de contrôle restent locales dans `output/qa`.
