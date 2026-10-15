# Mise à jour du 15 octobre 2026

Le module Devis sur mesure est maintenant disponible : PDF, numérotation et documents figés, révisions et décisions déclarées. Voir `DEVIS-MODE-EMPLOI-ET-CADRE.md`. Les suggestions ci-dessous restent une liste d’évolutions ; comparaison visuelle des versions, signature électronique, facturation et paiements ne sont pas implémentés.

# 50 idées pour faire évoluer le dashboard Devma

Propositions du 14 octobre 2026. Ces fonctions sont des pistes à développer, pas des fonctions déjà disponibles. Le dashboard existant conserve sa création et modification d’entreprises, sa sélection de destinataires, ses brouillons, ses aperçus contrôlés et son journal SMTP. Aucune modification de l’application ni aucun envoi n’a été déclenché pour établir cette liste.

## Les six améliorations à réaliser en premier

1. Vue « À faire aujourd’hui » : transformer les dates et tâches en une liste d’actions concrètes.
2. Tableau Kanban : visualiser la progression des entreprises et leurs blocages.
3. Import CSV avec prévisualisation et détection des doublons : alimenter le suivi sans ressaisie.
4. Historique des conversations : retrouver les messages et décisions dans chaque fiche.
5. Commandes pour Codex : préparer des actions depuis le dashboard, avec aperçu des changements.
6. Devis PDF : produire un document à partir de l’entreprise et de l’offre sélectionnées.

Les trois premières peuvent être réalisées dans l’application locale sans nouvel abonnement. La lecture des conversations demande une connexion dédiée à la boîte. Une commande saisie dans le site ne peut pas appeler directement ce chat par magie : il faut prévoir un pont local explicite ou continuer à transmettre la demande au chat. Un service IA externe peut avoir un coût ; aucune option payante n’est supposée activée.

## Travailler chaque jour

1. **À faire aujourd’hui** — regrouper appels, rendez-vous, vérifications, devis et suivis arrivés à échéance.
2. **Vue Kanban** — déplacer les entreprises entre les étapes et voir depuis combien de temps elles y restent.
3. **Vues enregistrées** — retrouver « artisans du 78 », « devis en attente » ou « à qualifier cette semaine ».
4. **Modifications groupées** — ajouter une étiquette, une priorité ou une date à plusieurs entreprises.
5. **Recherche dans tout le suivi** — chercher aussi dans les contacts, notes, échanges et devis.

## Mieux gérer les prospects

6. **Import CSV guidé** — associer les colonnes, voir les erreurs et approuver les lignes avant import.
7. **Doublons et fusion** — rapprocher nom, site, téléphone et email ; conserver les notes et oppositions lors d’une fusion choisie.
8. **Plusieurs contacts par entreprise** — distinguer dirigeant, secrétariat et interlocuteur du projet.
9. **Étiquettes personnalisées** — classer par secteur, département, origine, besoin ou campagne.
10. **Archivage réversible** — retirer une fiche du travail courant, puis la restaurer si nécessaire.

## Travailler avec Codex

11. **Zone de commandes** — écrire « prépare les messages de ces cinq entreprises » et examiner les changements proposés.
12. **Résumé de fiche** — obtenir les faits connus, les échanges, les informations manquantes et la prochaine action.
13. **Mini-audit de site** — enregistrer des constats vérifiés avec URL, date et preuve ; distinguer observation et suggestion.
14. **Offre conseillée et expliquée** — proposer un périmètre à partir du besoin renseigné, avec validation humaine.
15. **Prochaine action suggérée** — expliquer pourquoi appeler, demander une précision ou attendre, à partir du dossier réel.

## Retrouver les emails

16. **Conversations dans les fiches** — rattacher les messages entrants et sortants à la bonne entreprise.
17. **Tri des réponses assisté** — suggérer « intéressé », « question », « plus tard » ou « refus », avec confirmation en cas d’ambiguïté.
18. **Bibliothèque de messages** — conserver plusieurs modèles par métier, offre et situation, avec champs variables visibles.
19. **Email de test vers soi** — contrôler la présentation et la signature avant une campagne, uniquement sur clic explicite.
20. **Pièces jointes choisies** — ajouter une présentation ou un devis et vérifier les fichiers avant l’envoi.

## Préparer les relances

21. **Séquences visuelles** — afficher premier contact, relance 1 et relance 2 sur une frise avec les délais choisis.
22. **Arrêt lié aux réponses** — bloquer les prochains messages dès qu’une réponse ou une opposition a été détectée et traitée.
23. **Programmation d’un lot validé** — choisir une date pour un envoi précis, avec possibilité de l’annuler.
24. **File « À valider »** — préparer les suivis à l’avance et laisser les messages en attente d’approbation.
25. **Délai propre à chaque prospect** — respecter une date demandée, par exemple « recontactez-moi le mois prochain ».

Une détection fiable des réponses doit précéder les relances automatiques. Dans une réalisation purement locale, les tâches programmées exigent que le Mac et le serveur soient allumés. Leur statut doit indiquer clairement une exécution manquée, sans rattrapage silencieux.

## Préparer les rendez-vous et appels

26. **Agenda visuel** — afficher les rendez-vous et tâches dans une vue semaine ou mois.
27. **Fiche de préparation** — réunir besoin, interlocuteurs, budget évoqué et questions avant chaque rendez-vous.
28. **Bouton d’appel** — ouvrir le numéro dans l’application d’appel choisie, puis proposer de consigner le résultat.
29. **Résultat d’appel rapide** — enregistrer « pas de réponse », « rappeler », « rendez-vous » ou « refus ».
30. **Compte rendu vers actions** — proposer des tâches et dates à partir des notes, puis les faire valider.

## Faire avancer les devis

31. **Génération de devis PDF** — reprendre identité, client, périmètre, prix et conditions depuis les données renseignées ; bloquer un document incomplet.
32. **Versions de devis** — conserver chaque proposition et comparer ce qui a changé.
33. **Composition de l’offre** — choisir une prestation, des options et une maintenance, puis vérifier le total.
34. **Checklist avant proposition** — vérifier contenu attendu, responsabilités, délais et exclusions avant de générer le document.
35. **Échéances de devis** — suivre validité, prochaine action et décision du client, sans prétendre savoir si le PDF a été lu.

Les mentions, numérotations et modèles contractuels devront être vérifiés auprès de sources officielles au moment de leur mise en œuvre, selon le statut réel de Devma.

## Mesurer les résultats réels

36. **Temps passé par dossier** — distinguer prospection, rendez-vous, devis, réalisation et maintenance.
37. **Rentabilité par projet** — rapprocher temps réel, coûts renseignés et montants effectivement reçus.
38. **Suivi des paiements renseignés** — distinguer devis proposé, devis accepté, facture émise et somme encaissée.
39. **Conversion par étape** — calculer contacts, réponses, rendez-vous et devis sur une période et un groupe clairement définis.
40. **Raisons de perte** — analyser les motifs réellement consignés : budget, calendrier, absence de besoin ou autre prestataire.

Les prévisions éventuelles restent séparées des encaissements. Un email accepté par SMTP n’est pas un email lu ; une absence de réponse n’est pas un refus.

## Passer du prospect au client

41. **Conversion en client** — ouvrir un dossier projet en conservant tout l’historique commercial.
42. **Jalons du projet** — suivre cadrage, contenus, maquette, développement, validation et livraison.
43. **Checklist de livraison** — contrôler mobile, formulaires, liens, sauvegardes et transmission des documents.
44. **Transmission des accès** — suivre les accès à remettre, à qui et quand, avec une méthode sécurisée ; éviter les mots de passe en clair dans les notes.
45. **Calendrier de maintenance** — retrouver les engagements, interventions prévues et renouvellements réellement convenus.

## Gagner en confort et en fiabilité

46. **Colonnes personnalisables** — choisir les informations visibles et une présentation compacte sur ordinateur.
47. **Sauvegarde de saisie en cours** — retrouver un formulaire interrompu sans appliquer les changements à la fiche avant validation.
48. **Historique des modifications** — voir les anciennes valeurs et restaurer une modification enregistrée par erreur.
49. **Sauvegardes locales automatiques** — conserver plusieurs copies et proposer une restauration guidée avec contrôle préalable.
50. **Accueil personnalisable** — choisir les indicateurs et raccourcis utiles, et masquer les blocs secondaires.

## Périmètre et ordre de réalisation

Commencer par les vues de travail et la qualité des données, puis les conversations, les devis et le suivi des projets. Ajouter l’exécution programmée après vérification du fonctionnement de la messagerie et des règles d’arrêt. Les fonctions de lecture de boîte et d’IA exigent leurs propres connexions ; les accès du connecteur du chat ne sont pas automatiquement utilisables par le site local.

Aucun service payant, abonnement ou fournisseur supplémentaire n’est recommandé dans cette liste. L’accès multiappareil, un portail client public ou un fonctionnement permanent demanderaient une étude distincte de l’hébergement, de l’authentification, des sauvegardes et des coûts.
