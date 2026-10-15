# Gestrivo — version pilote multi-entreprises

**Gestrivo** est conçu par **Devma Digital Studio** pour le domaine `gestrivo.devma.fr`. Voir [HOSTINGER.md](HOSTINGER.md) pour la préparation de cet hébergement.

Cette version ajoute des comptes et des espaces entreprises au CRM existant. Elle est destinée à une validation pilote avant lancement commercial. Le mode local historique reste disponible avec `Demarrer.command`.

## Essayer sur ce Mac

Double-cliquer sur **Demarrer-SaaS.command**. Le premier démarrage prépare un environnement Python et installe les dépendances depuis PyPI. Le serveur reste limité à ce Mac. Ouvrir http://127.0.0.1:8767/login puis créer son compte. Aucun compte, mot de passe ou jeu de clients n’est fourni par défaut. Fermer le terminal arrête le service.

Alternative :

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
SAAS_REGISTRATION=open .venv/bin/python saas_wsgi.py
```

Les comptes sont stockés dans `data/saas/accounts.sqlite3`. Chaque entreprise possède une base `data/saas/tenants/<identifiant aléatoire>/crm.sqlite3`. Les prospects historiques de `prospects.json` et la base locale d’origine ne sont pas importés. Une entreprise neuve commence vide et utilise son propre nom et son propre email.

## Configuration par métier

Voir **[METIERS.md](METIERS.md)** pour le moteur de profils, les champs, processus, activités secondaires, paramètres personnels et limites de cette livraison. Le profil en haut ouvre désormais les paramètres du compte.

## Fonctionnement

- Comptes : mots de passe dérivés avec scrypt et sel aléatoire ; sessions aléatoires conservées sous forme de condensat, durée maximale de douze heures ; cookies HttpOnly et SameSite=Lax, Secure sous HTTPS ; protection CSRF et contrôle strict de l’origine et de l’hôte.
- Équipe : propriétaire, collaborateur, lecteur. Invitations limitées à une adresse email, valables sept jours et utilisables une seule fois. Le code est à transmettre personnellement : aucun email automatique n’est envoyé. Un compte existant peut accepter une invitation puis basculer entre ses espaces.
- Propriétaire : identité, paramètres, SMTP, export complet, équipe, modules et catalogue/dépenses. Le propriétaire ne peut pas supprimer ou rétrograder son propre rôle.
- Collaborateur : clients, prospects, devis, campagnes, projets et tâches. Les changements d’identité/conditions communes et les exports complets sont refusés côté serveur. Le téléchargement d’un devis reste possible.
- Lecteur : consultation, calcul indicatif et téléchargement des devis ; les modifications et les exports complets sont refusés côté serveur.
- Changer son mot de passe révoque toutes ses sessions. Retirer un membre ou changer son rôle révoque ses sessions dans l’espace concerné.
- Modules : projets, tâches, dépenses, catalogue, campagnes, simulateur, devis et messagerie. Le propriétaire les active dans **Mon entreprise et mon compte**. Les clients et prospects constituent le socle. Désactiver conserve les données et bloque les actions du module ; ce réglage ne constitue pas une nouvelle frontière de confidentialité à l’intérieur de l’équipe.

## Outils de pilotage

La navigation **Projets, tâches et prestations** ouvre `/operations`.

- Projets : intitulé, description, client associé sous forme de texte, responsable, échéance, budget HT et état.
- Tâches : description, responsable, échéance et progression. Le nombre de tâches en retard provient des dates enregistrées ; aucun rappel n’est envoyé.
- Dépenses : montant EUR TTC saisi au centime, catégorie, référence du justificatif, date et état payé/à régler. Aucun paiement, récupération de TVA, rapprochement bancaire ou écriture comptable n’est effectué.
- Prestations : catalogue propre à chaque entreprise, prix HT et archivage. Il remplace les trois offres Devma dans **Mes offres** en mode SaaS. Reporter les lignes choisies dans un devis sur mesure : le catalogue ne crée pas de devis automatiquement.

Ces fiches sont persistantes, recherchables, filtrables et modifiables. Une version évite d’écraser silencieusement le travail d’un autre utilisateur. Après un conflit, actualiser puis rouvrir la fiche. La suppression d’une fiche de pilotage est définitive et demande une confirmation dans l’interface.

## Déployer un pilote privé

Le point d’entrée de déploiement est **saas_wsgi.py avec Waitress**, et non le serveur HTTP de développement `saas.py`. Un seul processus d’application est pris en charge : les mots de passe SMTP et les travailleurs de campagne sont conservés en mémoire. Ne pas multiplier les instances ou travailleurs de processus.

Le dossier fournit Dockerfile, compose.yaml et Caddyfile. Docker n’étant pas installé dans l’environnement de développement, la construction et le déploiement Docker n’ont pas été exécutés. Le routage WSGI est couvert par les tests ; Waitress est également contrôlé localement.

1. Préparer un serveur Linux avec Docker Compose et un domaine pointant vers son IP.
2. Copier `.env.example` en `.env`. Renseigner `SAAS_DOMAIN` et `SAAS_ORIGIN` avec la même adresse. Utiliser une origine HTTPS sans slash final. Garder `SAAS_REGISTRATION=closed` pour un pilote sur invitation.
3. Exécuter `docker compose up -d --build`. Le proxy publie uniquement 80/443 ; le service applicatif est sur un réseau privé. Caddy prend en charge HTTPS. La plage privée du fichier Compose peut être adaptée en cas de conflit, en mettant à jour l’adresse du proxy de confiance.
4. Créer le premier propriétaire : `docker compose exec app python saas_admin.py create-owner vous@exemple.fr "Votre entreprise"`. Le mot de passe est demandé dans le terminal et n’est pas un argument de commande.
5. Vérifier depuis un autre appareil : HTTPS, connexion, espace vide, création d’une fiche, invitation d’un autre email, lecteur bloqué en écriture, export et déconnexion.
6. Tester l’envoi réel avec une boîte et un destinataire de test autorisé avant tout usage commercial. Aucun envoi n’a été déclenché pendant le développement.

Pour ouvrir volontairement les inscriptions à de nouvelles entreprises : `SAAS_REGISTRATION=open`, puis recréer le service. Sans SMTP transactionnel de validation des comptes ni récupération automatique, privilégier un pilote privé. Le déploiement public n’a pas été effectué par cette modification.

Les options du serveur et des proxys sont documentées par [Waitress](https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html). Le code refuse de faire confiance à tous les proxys (`*`).

## Sauvegarder et restaurer

**Sauvegarder** dans le CRM télécharge la base de l’entreprise connectée, y compris ses fiches de pilotage et ses devis ; il n’inclut pas le registre de comptes. Réservé au propriétaire.

Pour une sauvegarde complète de l’installation, arrêter le service applicatif et copier tout le volume `saas_data` : registre des comptes, modules et toutes les bases entreprises. Chiffrer les archives, limiter leur accès et conserver une copie hors serveur. Une copie brute d’un volume en cours de modification ne suffit pas pour garantir la cohérence de toutes les bases. La fréquence et la rétention des sauvegardes restent à configurer sur l’hébergement choisi.

Pour restaurer, arrêter le service, conserver une copie du volume actuel, restaurer le volume complet, puis redémarrer. Vérifier les comptes, données et PDF sur une restauration de test. Les sessions présentes dans le registre restauré peuvent être encore valides jusqu’à leur expiration ; révoquer les sessions si la restauration suit un incident.

Une récupération de mot de passe est disponible uniquement pour l’administrateur de l’hébergement : `docker compose exec app python saas_admin.py reset-password utilisateur@exemple.fr`. Vérifier l’identité du demandeur par un canal connu avant cette opération. Toutes ses sessions sont révoquées. Aucun secret ne doit être collé dans le chat ou ajouté au dépôt.

## Limites avant commercialisation

Les comptes, équipes, espaces isolés, modules et outils de pilotage sont implémentés. Cela ne signifie pas que tous les services d’un SaaS commercial sont finalisés :

- Abonnements payants, essai commercial, facturation de l’abonnement et portail de résiliation : non implémentés. Aucun tarif ni compte Stripe n’a été inventé et aucun client ne peut être débité par cette version.
- La facturation des clients des entrepreneurs, les avoirs, paiements, rapprochements bancaires, déclarations et facturation électronique ne sont pas implémentés. Le module existant produit des devis, pas des factures.
- Le simulateur SaaS est généraliste et les conditions des nouveaux devis sont séparées par métier. La préparation de brouillons pour particuliers est disponible ; l’émission conserve les restrictions du module existant. TVA, annexes B2C et cas sectoriels ne sont pas universels : voir METIERS.md.
- Le portail client historique est bloqué en mode SaaS : ses URLs locales, son identité et son déploiement Hostinger ne conviennent pas à plusieurs entreprises. Il faut un portail public avec routage des entreprises et ses propres contrôles avant activation.
- L’export Brevo reste un dossier de données à vérifier, pas un connecteur ni une liste directement importable. La lecture de la boîte se fait dans le webmail du fournisseur ; Gestrivo gère l’envoi SMTP et son journal. Aucun assistant ou traitement par conversation n’est intégré.
- Pas de validation automatique d’email, récupération de mot de passe par email, MFA, politique de rétention automatisée, journal d’administration complet ni supervision de disponibilité. Configurer le support, les mentions, les contrats et les traitements de données du service avant lancement commercial.
- Pas de migration de données privées du Mac vers un hébergement ni de restauration dans un autre espace par le navigateur. Une migration réelle nécessite la base source et une procédure contrôlée de correspondance avec l’entreprise destinataire.
- SQLite et une instance conviennent à un pilote ; la montée en charge, les tâches distribuées et un stockage documentaire externe restent à concevoir et tester avant déploiement à grande échelle.

## Vérification réalisée

Commande : `.venv/bin/python -m unittest discover -s tests -q`. **116 tests passent**, dont isolation entre entreprises, lecture et écriture HTTP, rôles, invitations, sessions, révocation, conflits, montants au centime, passerelle WSGI, modules désactivés et régressions du CRM/devis existant. Les tests n’envoient aucun email réel et utilisent des bases temporaires.

Contrôles navigateur sur une base fictive séparée : inscription, tableau de bord initial vide, création persistante d’un projet, page équipe/modules, absence d’erreurs console relevées et page de compte à 390 px sans débordement horizontal. Les captures locales dans `output/qa` sont exclues du dépôt et ne contiennent que des données fictives.
