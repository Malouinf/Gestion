# Devis Devma — utilisation et cadre

Version contrôlée le 15 octobre 2026. Module local pour des prestations de création de sites et d’applications à des clients professionnels, dans le cadre B2B ordinaire en France métropolitaine. Il prépare des documents personnalisés et contrôle les champs ; il ne certifie pas juridiquement chaque mission.

## Accéder au module

Fermer l’ancienne session du serveur avec Ctrl+C si elle est encore ouverte, puis double-cliquer sur `Demarrer.command`. Dans le tableau de bord, ouvrir **Devis → Nouveau devis**. Depuis une fiche Prospect, utiliser **Créer un devis sur mesure**.

Choisir une entreprise existante ou saisir un client manuellement. Trois bases commerciales sont disponibles : Présence artisan à 790 € HT, Vitrine devis à 1 490 € HT et Vitrine autonome à 2 490 € HT. Le choix **Sur mesure** démarre avec une prestation à chiffrer. Tous les montants et périmètres sont modifiables. La fourchette du simulateur reste indicative ; elle ne devient pas automatiquement un prix ferme.

## Conditions communes déjà remplies

Les onze champs communs sont renseignés : exclusions, démarrage, retours, recette, destination/territoire/durée/rémunération des droits, éléments tiers, maintenance et conditions supplémentaires. Les textes complets sont dans **[CONDITIONS-COMMUNES-DEVMA.md](CONDITIONS-COMMUNES-DEVMA.md)**.

**Devis → Conditions communes** permet de changer ce modèle une seule fois pour les futurs devis. Un changement ne réécrit pas les documents existants. Dans un brouillon, le volet **Conditions communes Devma — déjà remplies** permet de les relire ou de négocier une exception. **Réappliquer mes conditions communes** remplace uniquement ces onze champs dans le brouillon affiché ; il faut ensuite relire et enregistrer.

Les quatre champs propres au projet restent visibles séparément. Les offres artisan, vitrine et CMS les préremplissent selon leurs périmètres et délais de lancement ; un projet sur mesure exige son propre cadrage. La confirmation de relecture du projet n’est pas précochée ; toute modification du périmètre, des livrables, du délai, des créations ou des lignes la remet à zéro. La qualification RGPD reste propre à la mission.

## Préparer un vrai périmètre

1. Vérifier le nom légal et l’adresse de facturation du client, son interlocuteur et son email. Une fiche de prospection ne fournit pas automatiquement une adresse légale vérifiée.
2. Qualifier le client, les protections possibles et les circonstances réelles de conclusion du contrat. Ne pas cocher la confirmation sans examen.
3. Détailler chaque prestation : désignation, livrable, quantité, unité, prix unitaire HT, remise éventuelle. Ajouter ou retirer des lignes. Les options sont séparées et exclues du total ; leur réalisation nécessite un accord chiffré distinct.
4. Choisir le régime de TVA réellement applicable, la remise générale, le pourcentage d’acompte, le délai de paiement et la date de validité. Le régime doit correspondre au profil professionnel.
5. Adapter le périmètre, les livrables remis, exclusions, délai précis, conditions de démarrage, retours et recette. Une formule « délai à convenir » empêche l’émission.
6. Décrire les créations originales concernées et la portée de la licence : usages, territoire, durée, rémunération. Ne promettre que les droits effectivement détenus ; distinguer composants, contenus client, licences et éléments générés avec l’IA.
7. Définir maintenance et support. Par défaut, aucun abonnement n’est inclus. Si une période de maintenance est chiffrée, préciser sa durée, les interventions et limites, puis adapter l’échéancier. Ce module n’organise pas une facturation récurrente.
8. Qualifier le traitement des données. Un formulaire recevant de vraies données, l’accès à une base client ou la maintenance d’un service avec données personnelles demandent une analyse adaptée. Le choix « données fictives / anonymisées uniquement » doit correspondre réellement à la mission.

Enregistrer le brouillon avant téléchargement ou émission. Les modifications non enregistrées bloquent ces actions et la sortie de la vue ; **Annuler les modifications** recharge la dernière version enregistrée. Une modification concurrente est refusée pour éviter d’écraser une autre version.

## Tant que l’entreprise n’est pas prête

Les informations légales ne sont pas inventées. Dans **Identité et TVA**, les données peuvent être enregistrées partiellement. L’émission reste bloquée sans identité complète et confirmation du statut et du régime fiscal. Tu peux créer, modifier, enregistrer et télécharger tes brouillons dès maintenant.

Le PDF brouillon porte un bandeau et un filigrane sur chaque page, sans numéro définitif. Si la TVA est inconnue, le TTC, l’acompte et le solde sont indiqués « À confirmer », sans présumer une exonération. Le fichier `output/pdf/devma-devis-brouillon-exemple.pdf` est un exemple avec un client explicitement fictif ; il n’est pas destiné à un prospect réel.

## Compléter l’identité puis émettre

Renseigner le nom légal, le statut, l’adresse professionnelle, l’immatriculation applicable, le SIREN/SIRET, les coordonnées et le régime fiscal. Pour une société, compléter la forme et le capital ; en cas de TVA facturée, ajouter le numéro de TVA. Le PDF d’un entrepreneur individuel porte la mention EI.

L’application contrôle les formats, la clé de contrôle des identifiants et certaines cohérences. Elle ne consulte pas un registre officiel et ne confirme ni l’existence de l’entreprise, ni l’éligibilité à la franchise, ni la validité réelle d’un numéro de TVA. Le régime micro n’entraîne pas automatiquement une franchise de TVA. Vérifier les informations avant de cocher les confirmations.

Quand les champs et le contexte pris en charge sont complets, **Émettre et figer le devis** attribue une référence annuelle, par exemple `DEV-2026-0001`. Le prestataire, le client, les prix, les conditions et les octets du PDF sont conservés ensemble dans SQLite. Une erreur de génération annule l’opération sans consommer de numéro ; un double clic ne crée pas deux émissions.

Une identité ou un tarif modifié ultérieurement ne réécrit pas le PDF émis. Télécharger à nouveau restitue le même document. L’émission ne signifie ni envoi au client, ni acceptation, ni signature. Elle n’enregistre pas de chiffre d’affaires ni de paiement.

**Créer une nouvelle version** ouvre une proposition distincte en brouillon et conserve la précédente. Ce bouton ne révoque pas une offre déjà transmise. Le remplacement d’un engagement nécessite l’accord approprié. Pour un devis accepté, la révision automatique est désactivée : préparer un avenant adapté.

## Consigner la décision du client

Après un accord, refus ou retrait effectivement intervenu, renseigner la date, le signataire si nécessaire et la référence de la preuve conservée dans ton dossier client. L’application enregistre une déclaration ; elle ne vérifie pas la preuve, ne stocke pas le fichier signé et ne réalise aucune signature électronique. Conserver séparément le PDF signé et les échanges nécessaires.

Un retrait enregistré n’annule pas à lui seul les obligations légales ou contractuelles. Le bouton ne permet pas de résilier un devis accepté. Une acceptation hors validité demande de préparer une nouvelle proposition plutôt que d’antidater le document.

Les anciennes références saisies manuellement dans les prospects restent visibles à part. Elles ne sont pas présentées comme des devis émis par ce module. Le statut commercial du prospect ne change pas automatiquement après une décision sur un devis.

## Ce que les contrôles couvrent et leurs limites

Le cadre est limité aux prestations web B2B ordinaires en France métropolitaine, avec TVA française au taux normal de 20 % ou franchise effectivement applicable. Les consommateurs, petits professionnels susceptibles de protection, contrats hors établissement et situations internationales/ultramarines sont bloqués avant émission. Ils peuvent être préparés en brouillon, mais exigent des documents et une analyse distincts.

Les conditions comprennent paiement, acompte, retours, recette sans acceptation tacite automatique, droits, composants tiers, transmission, confidentialité, maintenance, responsabilité, fin de mission et litiges. Leur adéquation dépend du projet. La vérification de champs ne détecte pas toutes les contradictions ou clauses inadaptées ajoutées par l’utilisateur.

Pour un traitement pour le compte du client, une annexe RGPD adaptée est nécessaire. L’application exige un texte développé sans mentions à compléter ; ce contrôle de longueur et de présence ne valide pas son fond. Définir notamment objet/durée, finalités, catégories de données et personnes, instructions, confidentialité, sécurité, sous-traitants ultérieurs, transferts, droits, incidents, assistance, audits et fin du traitement. Préparer cette annexe selon la mission avec la référence CNIL et faire revoir les cas sensibles.

Ce sont des devis, pas des factures, factures d’acompte, avoirs ou documents de facturation électronique. Aucun paiement, relance, envoi d’email ou signature n’a été ajouté au module Devis. Aucun service payant ni publication n’est nécessaire pour préparer les documents localement.

## Calcul et conservation

Calculs en décimal côté serveur : quantité × prix unitaire, remise ligne puis remise générale, arrondi de chaque ligne au centime, TVA par ligne et somme des lignes retenues. Les options sont exclues. L’acompte est un pourcentage du TTC arrondi au centime ; le solde est la différence. Une remise générale s’applique aussi au chiffrage indicatif des options.

Conserver les devis et preuves dans un dossier client organisé. **Sauvegarder** exporte une copie SQLite cohérente incluant profils, brouillons, documents émis, PDF figés et journal. L’export JSON ne remplace pas cette sauvegarde pour restaurer les PDF. Garder ces fichiers privés. Une restauration ancienne peut perdre des émissions et leur séquence : ne jamais réutiliser un numéro déjà communiqué ; conserver une sauvegarde après chaque émission et réconcilier les documents avant reprise après incident.

## Moteur PDF et coût

Le site utilise Python et SQLite. Les polices sont locales. La génération utilise ReportLab disponible dans le Python courant ou, sur ce Mac, dans le runtime fourni avec Codex. Si aucun moteur n’est trouvé, elle renvoie une erreur explicite et bloque l’émission. Pour un autre ordinateur, installer les dépendances de `requirements.txt` dans un environnement Python adapté. Aucun abonnement ou API facturée n’est requis. Le serveur reste limité à cet ordinateur ; aucun accès multiappareil ni hébergement public n’est fourni.

## Sources officielles vérifiées

- [Documents commerciaux d’une entreprise individuelle — Service Public](https://entreprendre.service-public.gouv.fr/vosdroits/F37370) : identité et mentions EI ; contrôler les mentions selon le statut effectivement retenu. La fiche distingue devis, conditions et factures.
- [Devis — Service Public](https://entreprendre.service-public.gouv.fr/vosdroits/F31144) : rôle et contenu des devis ; les obligations propres à certains secteurs ne sont pas transposées automatiquement aux prestations web.
- [Paiements B2B — Service Public](https://entreprendre.service-public.gouv.fr/vosdroits/F23211) : plafonds, pénalités et indemnité de 40 €. Le modèle retient 15 jours, modifiables dans la limite de 60 jours à compter de la facture, et trois fois le taux d’intérêt légal applicable ; aucun taux annuel périssable n’est figé.
- [Acompte et arrhes — DGCCRF](https://www.economie.gouv.fr/dgccrf/les-fiches-pratiques/acompte-arrhes-avoir) : distinguer ces engagements. Le modèle prévoit expressément un acompte.
- [Article L. 223-3 du CIBS — Légifrance](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053107172) et [TVA et micro-entreprise — Impôts](https://www.impots.gouv.fr/professionnel/questions/en-tant-que-micro-entrepreneur-puis-je-etre-redevable-de-la-tva) : référence de franchise depuis le 1er septembre 2026. Le modèle utilise cette nouvelle référence ; le régime réel demeure à confirmer. La page Impôts a aussi été consultée via son extrait officiel, son ouverture renvoyant une maintenance lors du dernier contrôle.
- [Article L. 131-3 du CPI — Légifrance](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000006278958) : délimitation des droits et de leur exploitation.
- [Application aux petits professionnels, décision sur une création de site — Cour de cassation / Légifrance](https://www.legifrance.gouv.fr/juri/id/JURITEXT000037424982/) : vérifier les protections selon les circonstances réelles, notamment les contrats hors établissement ; ne pas présumer un cadre ordinaire à partir du seul SIREN du client.
- [Clauses de sous-traitance — CNIL](https://www.cnil.fr/fr/sous-traitance-exemple-de-clauses) et [article 28 du RGPD — CNIL](https://www.cnil.fr/fr/reglement-europeen-protection-donnees/chapitre4) : adapter l’accord de traitement aux opérations effectives.

## Vérifications de cette livraison

66 tests automatisés passent, dont arrondis, remises/options, TVA inconnue ou confirmée, identité absente, numéro unique concurrent, double émission, rollback si PDF impossible, conservation du PDF, édition concurrente, révision et preuve de décision. Les transports email de test restent fictifs.

Parcours navigateur sur copie isolée : création et sauvegarde, option exclue, protection des modifications, téléchargement réel, profil fictif, émission numérotée, nouvelle version et décision de test. Éditeur contrôlé à 1280 et 390 pixels, fenêtre de profil mobile sans débordement, aucune erreur de console constatée. PDF de trois pages et cas de description longue de cinq pages rendus et inspectés. Les identités et devis de QA ne figurent pas dans la base réelle.

Complément de contrôle des conditions communes : sauvegarde et persistance du modèle, conservation des devis existants et des PDF émis, refus d’une édition concurrente, confirmation propre au projet, réapplication dans un brouillon et fenêtres à 1280 et 390 pixels. Le brouillon réel présent a reçu seulement les champs communs encore vierges ou identiques aux anciennes valeurs par défaut ; ses données de projet ont été conservées, avec sauvegarde préalable dans `data/backups/`.

Le PDF d’exemple actualisé avec les conditions communes complètes comporte quatre pages, rendues et inspectées. Le traitement des données encore non qualifié est explicitement laissé en attente dans ce brouillon.

Politique de droits actualisée : **licence d’exploitation sans remise du code source privé**. Le texte se trouve dans Devis → Conditions communes → Destination et étendue des droits ; le PDF comporte « Licence d’exploitation et code source réservé ». Les livrables ne promettent plus une remise des sources privées. Les dispositions impératives, droits tiers et fichiers consultables dans le navigateur sont expressément réservés. Aucune protection technique n’a été mise en place par cette modification. Voir `LICENCE-EXPLOITATION-ET-CODE-PRIVE.md`.
