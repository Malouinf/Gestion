# Gestrivo sur Hostinger

**Produit : Gestrivo**  
**Conçu par : Devma Digital Studio**  
**Domaine cible : https://gestrivo.devma.fr**

## État vérifié le 15 octobre 2026

Le panneau Hostinger liste déjà le sous-domaine `gestrivo.devma.fr`, associé à un dossier `public_html/gestrivo` sur l’hébergement web existant. La page VPS ne liste aucun serveur configuré. Aucun achat, publication, transfert de données, changement de DNS ou remplacement de fichier distant n’a été effectué.

Le service actuel utilise Python, Waitress et des bases SQLite persistantes. Hostinger réserve l’hébergement Python aux VPS : [technologies prises en charge](https://www.hostinger.com/support/which-programming-languages-and-frameworks-are-supported-at-hostinger/). Déposer les fichiers Python dans le dossier du sous-domaine ne suffit pas à lancer cette application.

## Configuration prête

Le fichier `.env.example` contient :

```dotenv
SAAS_DOMAIN=gestrivo.devma.fr
SAAS_ORIGIN=https://gestrivo.devma.fr
SAAS_REGISTRATION=closed
```

La configuration Compose publie HTTPS par Caddy et conserve les données dans le volume privé `saas_data`. Le port applicatif n’est pas exposé publiquement. Le mode pilote prévoit un propriétaire créé par l’administrateur, puis des invitations ; les inscriptions ne sont pas ouvertes automatiquement.

## Après disponibilité du VPS

1. Vérifier que le serveur dispose de Docker Compose, d’un stockage persistant et des ports 80/443 disponibles. Ne pas réinstaller un serveur contenant d’autres services pour obtenir Docker. [Guide Hostinger Docker](https://www.hostinger.com/support/12040815-how-to-deploy-your-first-container-with-hostinger-docker-manager/).
2. Installer les sources de la branche `codex/saas-multi-entreprises`. Copier `.env.example` en `.env` sans y ajouter de mots de passe du compte Hostinger.
3. Contrôler les enregistrements DNS existants de **gestrivo uniquement**, puis pointer ce sous-domaine vers l’IP réelle du VPS. Si un enregistrement AAAA existe, il doit lui aussi correspondre au serveur cible. Préserver le domaine principal et les enregistrements de messagerie.
4. Démarrer avec `docker compose up -d --build` et vérifier le certificat de `gestrivo.devma.fr`. Le déploiement Docker reste à exécuter et à tester sur le serveur choisi.
5. Créer le propriétaire avec `docker compose exec app python saas_admin.py create-owner votre-email@example.fr "Votre entreprise"`. Saisir le mot de passe dans le terminal, jamais dans le dépôt ou le chat.
6. Vérifier les comptes, droits, espaces entreprises, fiches, PDF et sauvegarde/restauration avant d’inviter de vrais utilisateurs.

Les sauvegardes, paramètres SMTP et limites du pilote sont détaillés dans [SAAS.md](SAAS.md). Les abonnements payants, la facturation et la récupération par email restent à finaliser avant commercialisation. Le logiciel ne contient plus d’interface ou de service de demandes à Codex ; les anciennes commandes du CRM local sont conservées pour l’historique du projet et ne sont pas accessibles par les routes SaaS.
