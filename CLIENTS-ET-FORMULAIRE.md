# Fiches clients et formulaire personnel — Devma

Version du 15 octobre 2026. Développement et tests locaux terminés. Aucune publication Hostinger, aucun email, aucun achat effectués.

## Utiliser les fiches sur ce Mac

Redémarrer le serveur après cette mise à jour : Ctrl+C dans son terminal, puis double-clic sur `Demarrer.command`. Ouvrir `http://127.0.0.1:8766/`, puis **Clients**.

- **Ajouter un client** : renseigner au minimum son nom. La fiche peut ensuite être modifiée, sans créer de prospect ou de vente fictive.
- **Modifier** : coordonnées, interlocuteur, facturation, SIREN/SIRET/TVA et notes internes. Les identifiants sont vérifiés sur leur format et leur cohérence, sans recherche au registre officiel.
- **Supprimer** : déplace la fiche dans la corbeille et révoque les invitations actives. Si Hostinger est inaccessible, la suppression attend une révocation réussie. **Restaurer** récupère la fiche sans réactiver les liens.
- **Ouvrir les prospects** : conserve le portefeuille de prospection et ses fonctions. Un prospect passé à Gagné est repris une seule fois dans le registre clients. Modifier la fiche client ne réécrit pas le prospect ni les devis existants.
- La suppression est réversible et ne constitue pas un effacement RGPD de tous les documents : devis, historiques, réponses et sauvegardes sont aussi à examiner selon les obligations applicables.

Les modifications non enregistrées empêchent une fermeture accidentelle. Une version de fiche empêche qu’une ancienne fenêtre écrase une modification plus récente.

## Lien et code de session

Dans une ligne client, **Lien et code** propose deux modes :

1. **Créer un test sur ce Mac** : essai local uniquement, inutilisable depuis l’ordinateur d’un client. Ne pas l’envoyer comme lien distant.
2. **Créer le lien client Hostinger** : disponible après installation et test de connexion du formulaire distant.

Chaque invitation comporte un identifiant aléatoire dans le fragment du lien et un code de 12 caractères. Le code est affiché une seule fois ; seul son condensat salé est conservé. Deux boutons copient séparément le lien et le code. Transmettre le code par un autre canal que le lien, après vérification du destinataire. L’application n’envoie aucun de ces éléments.

L’invitation expire après sept jours et accepte une seule réponse. Une nouvelle invitation révoque l’ancienne. Cinq codes incorrects bloquent l’invitation pendant quinze minutes ; le portail limite également les essais par adresse IP à trente sur quinze minutes. Ces règles réduisent les soumissions indésirables ; elles ne prouvent pas l’identité de la personne et ne garantissent pas une protection contre toute attaque ou surcharge.

Le formulaire ne montre pas la fiche existante ni les notes internes. Il ne permet ni fichier joint, ni devis, ni paiement, ni création libre de clients sans invitation. Aucun mot de passe ou renseignement bancaire n’est demandé.

## Recevoir et vérifier

Le formulaire public dépose la réponse sur Hostinger ; il ne se connecte pas à votre Mac. **Récupérer les réponses Hostinger** la copie dans le suivi privé. Après confirmation de sa sauvegarde locale, le portail supprime le contenu récupéré. Une interruption peut être suivie d’une nouvelle récupération sans doublon.

Une réponse reste **à vérifier**. **Vérifier la réponse** compare les valeurs actuelles et reçues. **Valider et intégrer** met à jour la fiche ; les champs reçus vides conservent les anciennes valeurs. **Refuser cette réponse** conserve la fiche actuelle. Aucune réponse ne change automatiquement un devis, un statut commercial ou une autorisation de prospection.

Les réponses distantes non récupérées de plus de trente jours sont purgées à chaque accès au portail. Pour que la purge se fasse aussi en période d’inactivité, activer la tâche quotidienne décrite ci-dessous. Le suivi local, les réponses acceptées/refusées, exports et sauvegardes ne sont pas purgés automatiquement : leur conservation relève de votre politique de gestion et des documents à conserver.

## Préparer l’installation Hostinger

**Clients → Configurer le formulaire** prépare un ZIP confidentiel. Il faut d’abord renseigner votre identité légale réelle comme responsable des données. Cette identité n’a pas été inventée et reste à compléter. Le SIRET et le régime de TVA du profil devis restent également à renseigner avant émission des devis ; ce module ne lève pas leurs blocages.

L’adresse proposée est `https://devma.fr/fiche-client`. HTTPS et PHP 8.1 minimum sont requis. Utiliser une version PHP encore maintenue proposée par hPanel. Le code n’exige ni achat de service supplémentaire, ni base SQL sur Hostinger. Il utilise un petit stockage JSON privé, verrouillé et borné, prévu pour le démarrage de l’activité : 2 000 invitations conservées, 500 réponses distantes en attente, récupération par lots de 100, stockage maximal de 12 Mo. Au-delà, le portail refuse de nouvelles opérations ; récupérer les réponses et réévaluer le stockage avant d’augmenter l’activité.

La formule Hostinger, les ressources disponibles, la version PHP, la région de traitement et les tâches planifiées réellement disponibles dans votre compte restent à vérifier sur l’hébergement. Aucun abonnement gratuit ou quota fournisseur n’est supposé. La solution utilise votre hébergement existant et ses limites.

Le ZIP généré comprend :

```text
public_html/
  fiche-client/
    index.html
    form.css
    form.js
    api.php
    .htaccess
devma-client-private/
  config.php      # clé et identité, générées par votre dashboard
  purge.php       # tâche de nettoyage, exécution PHP en ligne de commande
INSTALLATION.txt
```

**Ne jamais téléverser le CRM, sa base SQLite, ses sauvegardes ou le ZIP confidentiel dans public_html.**

Le ZIP est une archive de transport à conserver en privé : il contient la clé d’administration du formulaire. Cette clé reste aussi sur le Mac dans `data/client-portal-secret.json`, avec droits 600. Elle n’est incluse ni dans l’état JSON, ni dans l’export, ni dans la sauvegarde SQLite, ni dans le ZIP de distribution du CRM. Sauvegarder ce fichier séparément dans un emplacement privé : restaurer uniquement SQLite ne reconnecte pas un nouveau Mac au portail.

## Déposer les fichiers — après autorisation explicite

1. Dans hPanel, sélectionner le site devma.fr et son gestionnaire de fichiers. Relever le chemin réel de son `public_html`. Ne pas remplacer l’index ou les réglages du site existant.
2. Créer uniquement le sous-dossier `fiche-client` dans ce `public_html` et y déposer les cinq fichiers publics, y compris `.htaccess`.
3. Créer `devma-client-private` **à côté de public_html**, au même niveau, et y déposer `config.php` et `purge.php`. Il ne doit être accessible par aucun domaine, alias ou autre racine publique du compte. Si cet emplacement n’est pas accessible en écriture avec le PHP de votre formule, interrompre l’installation et adapter le stockage privé ; ne pas déplacer la configuration dans le dossier public.
4. Limiter le dossier privé à son utilisateur d’hébergement (700) et les fichiers privés à cet utilisateur (600), sous réserve de compatibilité avec le compte. Le stockage et son verrou sont créés par PHP avec des droits restreints.
5. Dans le dashboard, **Tester la connexion après installation** effectue un appel HTTPS authentifié, sans email. Le transport refuse les redirections afin de ne pas transmettre la clé à une autre adresse. Une réussite active le bouton des invitations distantes.
6. Créer une invitation de contrôle pour une fiche fictive, vérifier sur téléphone externe le mauvais code, le bon code, l’envoi unique, la récupération et la validation. Aucun essai ne doit utiliser une identité ou un email réel d’un client sans raison.
7. Vérifier que le fichier privé et les fichiers de données ne sont pas téléchargeables, et que les règles existantes du site ne remplacent pas le formulaire par une page HTML. Vérifier la transmission de l’en-tête Authorization par l’hébergement ; en cas d’échec, corriger la configuration sans rendre l’API d’administration publique.
8. Dans les tâches Cron de hPanel, choisir PHP et le **chemin absolu réel** de `devma-client-private/purge.php`, une fois par jour. Tester le script avant planification et vérifier sa sortie. Ne pas utiliser un chemin d’exemple comme s’il s’agissait du chemin de votre compte.

Vous avez autorisé le 15 octobre 2026 la publication du seul formulaire. La connexion hPanel a ensuite été reportée par votre réponse « Je le ferai plus tard » : aucun dépôt n’a été effectué. Le dashboard reste sur le Mac. Le nom fourni est « Devma », sans identité légale complète recoupée à ce stade. Voir ETAT-PUBLICATION-FORMULAIRE.md pour reprendre sans redemander l’accord déjà reçu. Les capacités de l’hébergement restent à inspecter et à valider par un test de connexion.

## Données et information des clients

Le formulaire affiche l’identité du responsable renseignée, le contact `contact@devma.fr`, la finalité de gestion de la relation professionnelle, les bases envisagées, les destinataires, le fonctionnement de la conservation, les champs obligatoires, les droits et la possibilité de saisir la CNIL. Il n’utilise ni suivi publicitaire ni scripts externes, et n’inscrit pas le code dans le lien ou le stockage du navigateur.

Avant ouverture réelle, vérifier cette information dans votre situation : nom réel, coordonnées utiles, base légale selon la relation, durées du suivi local et des documents, mentions légales du site, configuration et conditions de sous-traitance de l’hébergeur. Le générateur fournit une trame adaptée au fonctionnement technique ; il ne peut certifier des éléments que vous n’avez pas encore fournis.

## Vérifications réalisées

- 86 tests Python passent, dont création/modification persistantes, versions, corbeille, restauration, import idempotent d’un prospect gagné, secret absent des exports, contrôle de session et origine, mauvais code, expiration, révocation, limitation des essais et réponse unique entre deux connexions SQLite.
- 21 contrôles PHP passent avec PHP 8.3 dans le moteur temporaire WordPress Playground : configuration privée, authentification d’administration, HTTPS, origine, code, champs interdits, taille Unicode, usage unique, récupération, acquittement, révocation et plafonds d’essais. Ce test exécute le fichier PHP ; il ne valide pas à lui seul Apache/LiteSpeed, les droits du compte Hostinger ou sa configuration réelle.
- Parcours navigateur sur copie de la base réelle : ajout, modification, code incorrect/correct, réponse, comparaison, validation, suppression, restauration. Affichage ordinateur et téléphone, sans fiche fictive dans la base réelle. Les captures de preuve montrent explicitement une fiche TEST.

Tests reproductibles : `python3 -m unittest discover -s tests -v`. Le contrôle PHP supplémentaire est `tests/test_portal_php.mjs` ; fournir `@php-wasm/node` et `@php-wasm/universal` 3.1.58 dans un environnement de test et, si nécessaire, indiquer leur dossier node_modules avec `DEVMA_PHP_MODULES`. Aucune dépendance Node/PHP supplémentaire n’est nécessaire au CRM Python en production.

## Sources officielles consultées le 15 octobre 2026

- [Hostinger — gestionnaire de fichiers et dossier public_html](https://www.hostinger.com/support/4548688-basic-actions-in-the-file-manager-in-hostinger/).
- [Hostinger — bases de données des offres Web et Cloud](https://www.hostinger.com/support/1583226-which-database-management-system-is-used-at-hostinger/) : MariaDB documenté ; le formulaire proposé ne dépend pas de SQLite sur cet hébergement.
- [Hostinger — configuration des tâches Cron](https://www.hostinger.com/support/1583465-how-to-set-up-a-cron-job-at-hostinger/).
- [Hostinger — paramètres et limites selon la formule](https://support.hostinger.com/en/articles/6976044-parameters-and-limits-of-hosting-plans).
- [CNIL — information à adapter dans les formulaires](https://www.cnil.fr/fr/exemples-de-formulaire-de-collecte-de-donnees-caractere-personnel) et [premières étapes du RGPD](https://www.cnil.fr/fr/passer-laction/rgpd-les-premieres-etapes).
- [WordPress — moteur PHP en Node.js utilisé pour les tests](https://developer.wordpress.org/playground/developers/local-development/php-wasm-node/).
