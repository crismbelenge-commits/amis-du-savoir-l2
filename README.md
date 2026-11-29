# Amis du Savoir L2

Projet Django multi-pages pour une communauté d'étudiants L2 : cours, exercices, TP,
emploi du temps, annonces, discussions, messages privés et caisse.

## Prérequis
- Python 3.11+ (Python 3.12 recommandé)
- MySQL 8+ ou MariaDB compatible
- Un environnement virtuel Python

## Installation locale (Windows PowerShell)
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Ouvrir .env et renseigner les paramètres MySQL avant de lancer les migrations.
```

Créer une base et un utilisateur MySQL (dans MySQL):
```sql
CREATE DATABASE amis_savoir CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'amis_user'@'%' IDENTIFIED BY 'change-this-password';
GRANT ALL PRIVILEGES ON amis_savoir.* TO 'amis_user'@'%';
FLUSH PRIVILEGES;
```
Renseigner les valeurs MySQL dans `.env`. Ne jamais publier `.env`.

Puis:
```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
Site: http://127.0.0.1:8000/
Administration: http://127.0.0.1:8000/admin/

## Rôles
- ETUDIANT : consulter le contenu, discuter, voir ses propres opérations de caisse.
- TRESORIER : consulter/enregistrer cotisations et dépenses.
- ADMIN : gestion complète via le site et l'administration Django.

Le rôle est attribué dans le profil par un administrateur. Les comptes ne peuvent pas s'attribuer un rôle privilégié eux-mêmes.

## Render + MySQL persistant
Render n'héberge pas nativement un service MySQL managé. Utiliser un fournisseur MySQL externe qui garantit la persistance, les sauvegardes et les connexions TLS. Dans Render, définir `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `SECRET_KEY`, `ALLOWED_HOSTS`, `DEBUG=False`.
Ne pas utiliser SQLite sur le disque éphémère de Render pour les données de production.
Pour MySQL distant, vérifier les règles réseau et activer TLS selon le fournisseur. La configuration de ce projet utilise PyMySQL; les paramètres TLS spécifiques au fournisseur peuvent être ajoutés dans `config/settings.py`.

## Fichiers média
Les médias ne doivent pas être conservés sur le disque éphémère de Render. En production, connecter un stockage objet (S3 compatible) ou un service média persistant. En local, `media/` fonctionne normalement.

## Sauvegardes
Configurer des sauvegardes automatiques MySQL chez le fournisseur et tester périodiquement une restauration. Une base persistante n'est pas à elle seule une sauvegarde.

## Important
Ce projet est une base complète fonctionnelle à configurer avant production. Renseigner les secrets, la base distante, le domaine et le stockage média. Tester les permissions et les workflows financiers avant de l'utiliser pour de l'argent réel.
