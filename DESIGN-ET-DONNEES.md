# Refonte du suivi commercial — 14 octobre 2026

## Référence et réalisation
Modèle fourni : [Sales Dashboard Design — Community](https://www.figma.com/design/wbgtk64WisoaJmFRQ2Ck7L/Sales-Dashboard-Design--Community-?node-id=8121-2). Cadre utilisé : `8121:62`, avec inspection des composants et de la capture Figma. Structure blanche, navigation violette, cartes arrondies, quatre indicateurs pastel, grille et police Poppins repris et adaptés à Devma et au français.
Les icônes SVG du modèle et les fontes sont livrées localement dans `web/assets/`. Aucun lien temporaire Figma ni chargement de fonte externe à l’ouverture. Licence Poppins dans `web/assets/OFL.txt` ; les conditions du modèle Figma restent celles de sa publication.

## Origine des informations
- Fiches, observations et sources publiques : base locale existante, conservée. La refonte ne constitue pas une nouvelle vérification commerciale de chaque entreprise.
- Emails vérifiés : présence d’une adresse, d’une source et d’une date de contrôle. Ce statut ne prouve ni la délivrabilité ni un accord de réception.
- Brouillons, journal SMTP, rendez-vous et devis : données effectivement enregistrées. Aucun revenu déduit d’un statut « Gagné ».
- Secteurs : métiers des fiches ; les trois métiers les plus représentés sont affichés et les autres regroupés.
- Hostinger : lecture des dossiers du compte contact@devma.fr le 14/10/2026 à 21:43, heure de Paris. Réception 25, non lus 13, Envoyés 1, Corbeille 2. Ce message du dossier Envoyés n’est pas attribué au CRM : son journal comporte zéro remise. Aucun contenu de message n’est importé dans le tableau de bord.
- Offres : prix proposés du dossier de lancement (790, 1 490 et 2 490 € HT), sans résultat commercial présumé.

Les compteurs de la base sont recalculés à chaque actualisation. L’instantané Hostinger conserve sa date jusqu’à une nouvelle lecture par le connecteur dans le chat.

## Contrôles effectués
66 tests automatisés passent : protections du serveur local, logique des envois, conservation des brouillons, suppressions des relances, sauvegarde et calcul des métriques. Les tests SMTP utilisent un faux transport et des adresses example.org.
Vérifications dans le navigateur : navigation des vues ; filtre des trois emails vérifiés ; fiche et brouillon enregistrés ; protection contre la fermeture d’un brouillon modifié ; sélection de cinq entreprises ; aperçu bloqué à 0/5 messages prêts ; écran des offres ; absence de devis inventé ; instantané mail daté ; paramètres et mot de passe masqué. Aucune remise SMTP déclenchée.
Mises en page contrôlées à 390, 768, 1280, 1440 et 1920 pixels. À 390 pixels, menu ouvrable et refermable, fiche dans la largeur de l’écran, tableau des prospects à défilement interne. Aucun débordement horizontal de page constaté. Toutes les images locales chargent. Captures dans `../preuves/`.

## À compléter pour l’utilisation
Identité professionnelle, signature et information sur les données ; fournisseur SMTP exact et authentification de la boîte ; qualification des adresses et preuve des demandes ou accords nécessaires. Le connecteur du chat et la connexion SMTP de l’application sont distincts. Les réponses doivent être vérifiées avant une relance.
La demande « Avec Codex » doit être collée dans le chat pour être traitée. Pas de synchronisation permanente des emails, d’agent facturé, ni d’envoi planifié. Le bouton d’envoi reste soumis aux contrôles réels du serveur.
Application locale sur ce Mac, non publiée. Démarrer par `Demarrer.command`. Aucune dépense, aucun contact et aucun déploiement public réalisés pendant cette refonte.

## Ajout et modification des prospects
Bouton « Ajouter une entreprise » dans la vue Prospects, formulaire de création et édition complète des informations d’entreprise. Nom obligatoire ; autres champs facultatifs ; identifiant attribué par le serveur ; site et sources HTTP/HTTPS validés. Aucun accord ni date de vérification inventé. Création et modification enregistrées dans SQLite, compteurs recalculés, notes et brouillons conservés. Possibilité d’annuler les changements non enregistrés.
Contrôles supplémentaires : création refusée sans nom ; création sur une copie isolée ; renommage et modification de l’offre ; persistance après rechargement ; notes conservées ; absence de consentement automatique ; annulation sans création supplémentaire. Formulaire vérifié à 1280 et 390 pixels, sans débordement horizontal, aucune erreur de console. Les entreprises de test ne figurent pas dans la base réelle. Captures `prospects-ajouter-ordinateur.png` et `prospects-ajouter-mobile.png` dans `../preuves/`.

## Simulateur et fichier de contact Brevo
Calculateur de fourchette HT selon un barème interne, avec sauvegarde dans les fiches sans création de devis ni revenu. Le bouton Contacter la sélection télécharge maintenant un fichier JSON de préparation pour le chat. Ce fichier ne déclenche aucun envoi. Contrôle du registre et de l’intégrité, nouvelles réponses et oppositions prises en compte à la relecture. Brevo reste à connecter ; les contacts collectés sur le web ne sont pas déclarés admissibles par défaut. Voir `BREVO-ET-SIMULATEUR.md`. Tests navigateur sur copie de la base et 46 tests automatisés ; captures `simulateur-fourchette-ordinateur.png` et `simulateur-fourchette-mobile.png`.

## Module Devis — 15 octobre 2026
Éditeur intégré au même style : création depuis une fiche ou depuis Devis, bases à 790 / 1 490 / 2 490 € HT et départ sur mesure, prestations modifiables, remises, options exclues, TVA confirmée, acompte et conditions adaptées. Les anciennes références manuelles sont présentées séparément. Les compteurs de devis émis utilisent les documents effectivement émis par le nouveau module.
Identité non prête : brouillons uniquement, sans inventer de données légales. Émission avec numéro unique, PDF et données figés, révision distincte et décision déclarée avec preuve à conserver. Aucune signature, recette commerciale ou transmission automatique. Cadre et limites : `DEVIS-MODE-EMPLOI-ET-CADRE.md`.
66 tests automatisés au total. Vérifications navigateur sur copie : création, saisie, sauvegarde, option, téléchargement réel, identité fictive, émission, révision, décision et blocage des modifications non enregistrées. Affichage à 1280 et 390 px, profil mobile dans la largeur, aucune erreur de console. Captures `devis-editeur-ordinateur.png` et `devis-editeur-mobile.png`. Exemple et PDF émis de test de trois pages, description longue de cinq pages : rendus et inspectés, pagination et texte extraits contrôlés. Aucun devis de QA ni identité fictive dans la base réelle.

## Conditions communes réutilisables
Onze champs remplis et modèle persistant accessible dans Devis. Conditions communes regroupées dans un volet, quatre champs de mission visibles séparément et préremplis pour les trois offres. Relecture du projet non présumée ; annexe RGPD à adapter. Réapplication explicite à un brouillon, aucun changement automatique d’un PDF émis. Contrôles à 1280 et 390 pixels, sauvegarde du modèle, conservation des documents, confirmation invalidée après modification ; aucune erreur de console. Captures `devis-conditions-communes-ordinateur.png` et `devis-conditions-communes-mobile.png`.

Le PDF d’exemple actualisé avec les conditions communes complètes comporte quatre pages, rendues et inspectées. Le traitement des données encore non qualifié est explicitement laissé en attente dans ce brouillon.

Politique de droits actualisée : **licence d’exploitation sans remise du code source privé**. Le texte se trouve dans Devis → Conditions communes → Destination et étendue des droits ; le PDF comporte « Licence d’exploitation et code source réservé ». Les livrables ne promettent plus une remise des sources privées. Les dispositions impératives, droits tiers et fichiers consultables dans le navigateur sont expressément réservés. Aucune protection technique n’a été mise en place par cette modification. Voir `LICENCE-EXPLOITATION-ET-CODE-PRIVE.md`.

## Navigation Clients → Prospects — 15 octobre 2026
L’entrée Prospects de la barre latérale est remplacée par Clients. La page Clients contient le bouton Ouvrir les prospects ; la page de prospection propose un retour vers le portefeuille clients. Les clients affichés correspondent aux fiches Gagné, sans création ou reclassement automatique. Les prospects et leurs historiques sont conservés.
Contrôles navigateur sur copie de la base à 1280 et 390 pixels : menu, accès et retour, état vide, absence de débordement horizontal de page, recherche globale et locale, absence de résultat, ouverture d’un client fictif et conservation du statut. Aucune erreur de console constatée. Captures `portefeuille-clients-ordinateur.png` et `portefeuille-clients-mobile.png`. Le client fictif n’a été créé que dans la base de QA. Aucun changement du serveur ni des données réelles pour cette navigation.


## Fiches clients et invitations — 15 octobre 2026
La vue Clients utilise désormais un registre indépendant, avec création manuelle, édition, version, corbeille et restauration. Les prospects Gagné sont repris de façon idempotente ; leur suppression côté clients ne les recrée pas automatiquement. Les devis, notes de prospect et envois restent distincts.
Le formulaire distant est préparé pour PHP sur l’hébergement Hostinger existant, avec stockage privé hors public_html, code de session séparé, durée de sept jours, réponse unique et validation manuelle. Le test local utilise le même formulaire public, sans exposer le CRM sur le réseau. Aucune publication ou prise de contact effectuée.
86 tests Python et 19 contrôles d’exécution PHP 8.3 passent. Le PHP est testé avec WordPress Playground temporaire, sans installation système ; le compte Hostinger reste à valider après autorisation. Guide complet : CLIENTS-ET-FORMULAIRE.md. Captures : clients-fiches-ordinateur.png, clients-fiches-mobile.png et formulaire-client-mobile.png (fiches fictives de QA uniquement).
