# TinyInsta passe-t-elle à l'échelle ? — Benchmark 2026

Projet Données massives et cloud 
Manon KLEIN--POL
27/11/2026

## 1. Montage et dates

| Élément | Valeur |
|---|---|
| Région App Engine | `europe-west` |
| Application par défaut | version `20261013t135421` https://tinyinsta-2026.ew.r.appspot.com |
| Versions de mesure | `fixed1`, `fixed2`, `fixed4` `opt1` pour la Partie 3 |
| Client de charge | Locust 2.46.7, lancé depuis Cloud Shell (région europe-west1) |
| Outils | Python 3.12, google-cloud-datastore 2.19.0, Snakemake 9.27.2 |
| Version par défaut | déployée le 13/10/2026 |
| Partie 1 à 3 | du 21/11 au 27/11 |

## 2. Résultats

### 2.1 Partie 1

**Question** : De quoi dépend le temps de traitement d'une timeline ?

**Hypothèses**

- U (nb d'utilisateurs) : a un temps constant. Une timeline récupère un utilisateur par sa clé puis par un index avec ses posts triés, on ne parcourt donc pas toute la base. S'il y a 100 ou 10000 utilisateurs le temps d'accès ne change pas.
- P (nb de posts) : temps constant. La requête demande au plus 20 posts (limit=20). Elle lit les premières entrées de l'index de chaque auteur, quel que soit le nombre de ses posts.
- F (nb de comptes que l'utilisateur suit/de followees) : constant tant que F+1 ≤ 30, une seule requête IN suffit. Au delà l'appel IN est refusé, l'exception est avalée et le code de repli prend le relais avec une requête par auteur de manière séquentielle ce qui fait que le temps croît linéairement en F+1.
- Avec une requête IN, il y a 1 entité lue (l'utilisateur) + 20 (les posts renvoyés) = 21 entités lues. Avec le repli, c'est 1 + (F+1) × min(P, 20) : on fait F+1 requêtes, chacune lit au plus 20 posts, ou P si l'auteur en a moins (d'où le min).

**Figures** Valeurs tracées dans `figures/fig1a.csv` et `figures/fig1b.csv`. Tous les runs sont dans `figures/part1_runs.csv`.

![Fig. 1a](figures/fig1a.png)

![Fig. 1b](figures/fig1b.png)

**Résultats**

| Facteur | Temps serveur médian |
|---|---|
| U = 100 / 1 000 / 10 000 | 25,6 / 30,4 / 28,0 ms |
| P = 10 / 20 / 100 / 1 000 | 28,4 / 25,6 / 29,5 / 28,6 ms |
| F = 5 … 25 | 24,8 … 28,5 ms |
| F = 30 | 641,7 ms |
| F = 100 | 2 058,6 ms |

**Interprétation**

*Vos hypothèses sont-elles confirmées ? Sinon, qu'aviez-vous manqué ?*
Les hypothèses de départ sont bien confirmées. Pour U (×100), le temps varie de 25,6 à 30,4 ms (+19 %) sans tendance (le maximum est à U=1 000, pas à U=10 000). Pour P (×100), il varie de 25,6 à 29,5 ms (+15 %), sans tendance non plus. Ces écarts sont de l'ordre du bruit d'un seul run par point. Pour F, le temps reste de 24,8 à 28,5 ms jusqu'à F=25 (+0,2 ms par followee), puis saute à 642 ms dès F=30 (×23) et croît ensuite d'environ 20 ms par followee (environ 20 ms par requête du repli) jusqu'à 2 059 ms à F=100. Entre F=10 et F=100 (×10), le temps est multiplié par 83.

*Quelle part de la latence client est due au réseau ?*
La différence entre latence client et temps serveur vaut environ 20 à 23 ms pour F ≤ 25, puis 12 à 22 ms. Elle inclut aussi le routage App Engine, Flask et la sérialisation JSON : c'est une borne haute du réseau. Elle représente environ 43 % de la latence client à F=20, 2,8 % à F=30 et 1 % à F=100.

*Combien d'entités Datastore une timeline lit-elle, selon U, P et F ? Déduisez-en le coût de 1 million de timelines dans chaque cas (grille tarifaire de Datastore).*
U et P ont peu d'effet sur la latence contrairement à F. Le coût de 1 million de timelines vaut entités × 10 × p, où p est le prix de 100 000 lectures dans `eur3` (0,06 $). Les nombres d'entités sont ceux du modèle (non mesurés), sans les lectures d'index facturées par lot de 1 000 entrées.

| Cas | Entités lues | Coût de 1 M de timelines | avec p = 0,06 $ |
|---|---|---|---|
| F ≤ 29 | 21 | 210 × p | 12,6 $ |
| F = 30 | 621 | 6 210 × p | 373 $ |
| F = 100 | 2 021 | 20 210 × p | 1 213 $ |

### 2.2 Partie 2

**Question.** Combien de timelines par seconde une instance peut-elle servir, et le débit maximal est-il proportionnel au nombre d'instances ?

**Hypothèses**

- `deploy_fixed.sh` lance `gunicorn -b :$PORT main:app` sans aucune option. Les valeurs par défaut sont 1 worker synchrone, 1 thread. Une instance traite donc une seule requête à la fois, et sa capacité vaut 1 / temps de service.
- Avec 26 ms de temps serveur (Partie 1) + 2 à 4 ms hors de get_timeline (Flask, JSON, gunicorn) = ~30 ms par requête, soit 1/0,030. Grâce à ce calcul, je suppose qu'il y a un plateau d'environ 33 à 35 req/s par instance, atteint dès C=1 à 2.
- Selon la loi de Little (nombre de requêtes en cours = débit × temps de réponse moyen), chaque utilisateur Locust renvoie une requête dès qu'il reçoit la réponse (sans pause), il y a donc toujours C requêtes en cours, donc C = débit × latence moyenne. Elle doit rester vraie au-delà de la saturation, à condition de compter toutes les requêtes (y compris celles qui échouent).
- Les instances ne partagent rien et Datastore absorbe ce débit modeste, donc le débit maximal devrait être proportionnel à N (environ ×4 pour N=4) si le répartiteur est équitable.

**Figures** `figures/fig2a.csv`, `figures/fig2b.csv`, tous les runs dans `figures/part2_runs.csv`.

![Fig. 2a](figures/fig2a.png)

![Fig. 2b](figures/fig2b.png)

**Résultats**

| N | Débit max (req/s) | Atteint à C = | Rapport à N=1 | Efficacité (rapport / N) | C de saturation (≥ 90 % du max) |
|---|---|---|---|---|---|
| 1 | 21,3 | 8 | 1,00 | 1,00 | 1 |
| 2 | 36,0 | 32 | 1,69 | 0,85 | 4 |
| 4 | 80,2 | 32 | 3,76 | 0,94 | 32 |

À C = 64, latence moyenne mesurée contre prédiction de Little : N=1, 3 119 ms contre 3 117 ms, N=2, 1 813 ms contre 1 868 ms, N=4, 786 ms contre 799 ms. Sur les 21 runs, l'écart entre la latence moyenne et la prédiction reste inférieur à 4 %.

**Interprétation**

*Où se situe le point de saturation pour chaque N ?* Le premier C qui atteint 90 % du débit maximal est C=1 pour N=1, C=4 pour N=2 et C=32 pour N=4. Une instance sert environ 21 req/s (maximum 21,3), soit environ 47 ms par requête. Elle est saturée dès C=1, puis la latence croît comme C × 48 ms (3 101 ms à C=64 pour la médiane). Le worker gunicorn unique la limite car le worker traite une requête à la fois. Ma prédiction chiffrée (33 à 35 req/s) est donc fausse : le worker reste occupé environ 47 ms par requête alors que Server-Timing en mesure 27 à 30 ms (Partie 1, jeux `f20` et `base`), soit environ 17 à 20 ms de plus que get_timeline. Server-Timing ne couvre que get_timeline, donc l'origine de ces 17 à 20 ms (Flask, JSON, gunicorn) reste une hypothèse que je n'ai pas vérifiée.

*La loi de Little est-elle vérifiée au-delà de la saturation ?* Oui, pour la latence moyenne. C'est une identité en boucle fermée sans pause, qui ne dépend pas de la saturation. La médiane s'en écarte pour N=2 et N=4 à forte charge (N=4, C=64 : 503 ms contre 799 ms) : la distribution est asymétrique (une partie des requêtes tombe sur un worker libre, l'autre fait la queue). Little porte sur la moyenne, pas sur la médiane.

*Passer de 1 à 4 instances multiplie-t-il le débit maximal par 4 ? Sinon, où est le goulot ?* Passer de 1 à 4 instances multiplie le débit par 3,76, soit une efficacité de 0,94 (×1,69 pour 2 instances, efficacité 0,85). C'est proche de ×k sans l'atteindre. Les plateaux ont du bruit (un seul run de 75 s par point : pour N=2, le débit passe de 35,7 req/s à C=4 à 30,6 à C=8 puis remonte à 36,0 à C=32), donc le maximum sur les C surestime un peu le plateau. En moyennant les deux plus fortes charges (C=32 et C=64), on obtient 20,4 / 35,1 / 80,1 req/s, soit ×1,73 et ×3,94. Je n'ai donc pas trouvé de goulot net entre 1 et 4 instances : l'écart à ×k est de l'ordre du bruit entre runs. Le goulot est dans chaque instance (le worker), pas dans l'ajout d'instances. La loi d'Amdahl ne décrit pas ce cas, des requêtes indépendantes ne se partagent pas entre machines, les débits s'additionnent.

Avec 4 instances (1 worker chacune), je m'attendais à saturer vers C=4 à 8, le plateau n'apparaît qu'à C=32. À C=8, le débit n'atteint que 68 % du maximum (54,7 req/s), 85 % à C=16. Les parts de requêtes par instance restent proches de la répartition égale (N=2 : 50 à 54 % ; N=4 : 26 à 27 % jusqu'à C=16, puis 31 à 32 % à C=32 et C=64, soit environ 25 req/s pour l'instance la plus sollicitée, contre 21,3 req/s de plateau mesuré pour N=1 : les instances ne sont donc pas toutes aussi rapides ou aussi sollicitées). Mon hypothèse est que le routeur distribue les requêtes sans connaître l'état des workers, si bien qu'à faible C une instance peut être inactive pendant qu'une autre a une file.

### 2.3 Partie 3

**Goulot choisi** Le goulot de la partie 1 pour F ≥ 30, get_timeline retombe sur F+1 requêtes séquentielles (642 ms à F=30, 2 059 ms à F=100, 2 021 entités lues). Il y a aussi le goulot de la partie 2 (le worker gunicorn unique) que je n'ai pas traité.

**Correction** (`variants/paquets30/main.py`, générée à partir de `main.py` par `scripts/make_variant.py`). Le bloc `try/except` est remplacé par une requête `IN` (`limit` 20) par paquet de 30 auteurs, puis un tri en Python :

    posts = []
    for i in range(0, len(follows), 30):
        q = client.query(kind='Post')
        q.add_filter('author', 'IN', follows[i:i + 30])
        q.order = ['-created']
        posts.extend(q.fetch(limit=limit))
    timeline = sorted(posts, key=lambda p: p.get('created'), reverse=True)[:limit]

Les 20 messages les plus récents de l'union sont inclus dans l'union des 20 plus récents de chaque paquet.

**Hypothèse**

- F ≤ 29 : un seul paquet, donc même requête qu'avant, le temps reste inchangé.
- F ≥ 30 : le temps doit rester à peu près constant tant que le nombre de paquets ne change pas et augmenter d'environ 15 à 20 ms chaque fois qu'un paquet s'ajoute, c'est-à-dire à F=30 (2 paquets), F=60 (3 paquets) et F=90 (4 paquets). Soit ~45 ms pour F=30–55, ~65 ms pour F=60–85 et ~85 ms pour F=90–100, contre plusieurs centaines de ms à plus de 1 800 ms avant : un gain qui croît avec F, d'environ ×20 à F=100.
- Entités lues : 1 + 20 × ⌈(F+1)/30⌉, soit 81 à F=100 au lieu de 2 021.
- Le temps croît encore avec F, car les paquets restent séquentiels.

**Figure** `figures/fig3.csv`

![Fig. 3](figures/fig3.png)

**Résultats** (temps serveur médian, moyenne par palier)

| Paquets | Valeurs de F | Avant | Après | Gain |
|---|---|---|---|---|
| 1 | 5 à 25 | 26,1 ms | 28,2 ms | ×0,9 |
| 2 | 30 à 55 | 862 ms | 50,8 ms | ×17 |
| 3 | 60 à 85 | 1 414 ms | 71,5 ms | ×20 |
| 4 | 90 à 100 | 1 884 ms | 94,3 ms | ×20 |

À F=30, le temps passe de 642 ms à 48 ms (×13), à F=100, de 2 059 ms à 94 ms (×22).

**Interprétation** Le temps est quasi constant sur chaque palier (~51 ms pour F=30–55, ~72 ms pour F=60–85, ~94 ms pour F=90–100) et augmente de ~22 ms à chaque nouveau paquet, aux valeurs de F prévues (30, 60 et 90). Ces paliers sont un peu au-dessus de mes prévisions (~45 / 65 / 85 ms) : une requête `IN` sur 30 auteurs coûte environ 22 ms, soit un peu plus que mes 15 à 20 ms. Par rapport au code d'origine, le gain est de ×13 à F=30 et de ×22 à F=100, ce qui est conforme à l'hypothèse (×20). Pour F ≤ 25, le code exécute la même requête qu'avant : l'écart (+2,0 ms en moyenne, de +0,7 à +3,0 ms selon les points) est du même ordre que la variation d'une mesure à l'autre.

Le problème n'est pas supprimé : entre F=10 et F=100 (×10), le temps passe de 27,6 à 93,6 ms (×3,4), contre ×83 avant. Il croît encore par paliers, parce que les requêtes par paquet s'exécutent l'une après l'autre. Un temps constant demanderait de lancer les paquets en parallèle (threads) ou de matérialiser la timeline à l'écriture (fan-out on write) au prix d'une écriture plus lourde pour chaque post et d'une cohérence éventuelle.

**Ce que coûte la correction**

- **Complexité** : une dizaine de lignes remplacent le bloc try/except, équivalence vérifiée sur 12 timelines (`raw/check_variant.txt`).
- **Argent** : par modèle (non mesuré), 81 entités lues à F=100 au lieu de 2 021 (soit environ 25 fois moins). Le coût de 1 M de timelines est de 810 × p = 48,6 $ au lieu de 20 210 × p = 1 213 $ (p = 0,06 $). Aucune heure d'instance supplémentaire.
- **Cohérence** : elle reste inchangée. Les requêtes par paquet sont indépendantes et ne forment pas un instantané unique comme les requêtes par auteur du code d'origine.

## 3. Tableau des verdicts

| Dimension | Passe à l'échelle ? | Jusqu'où ? | Pourquoi (mécanisme) | Preuve |
|---|---|---|---|---|
| Utilisateurs (U) | Oui | Testé jusqu'à 10 000 : 25,6 à 28,0 ms (30,4 ms à U=1 000, sans tendance) | get par clé + requête sur un index trié avec limit = 20 : le temps ne dépend pas de la taille de la base | Fig. 1a |
| Posts par utilisateur (P) | Oui | Testé jusqu'à 1 000 : de 25,6 à 29,5 ms, sans tendance (dans le bruit) | limit 20 : seules les premières entrées de l'index de chaque auteur sont lues | Fig. 1a |
| Followees (F) | Oui jusqu'à F=29, non au-delà | 24,8 à 28,5 ms jusqu'à F=25, puis 642 ms à F=30 et 2 059 ms à F=100 (×83 de F=10 à F=100) | requête IN limitée à 30 valeurs. Au-delà, repli sur F+1 requêtes séquentielles. Après correction (paquets de 30) : ×3,4 de F=10 à F=100, atténué mais pas constant | Fig. 1b, Fig. 3 |
| Instances (N) | Oui, presque proportionnel | Testé jusqu'à N=4 : ×1,69 (N=2), ×3,76 (N=4) | Instances indépendantes. Chaque instance est limitée à ~21 req/s par le worker gunicorn unique | Fig. 2a |

Donc est-ce que *TinyInsta passe-t-elle à l'échelle ?* TinyInsta passe à l'échelle en U et en P, ainsi qu'en nombre d'instances jusqu'à 4 (×3,76 pour 4 instances, efficacité 0,94). Elle ne passe pas à l'échelle en F au-delà de 29 avec le code d'origine et chaque instance est peu efficace (une seule requête à la fois).

## 4. Validité

*Combien d'instances ont réellement servi chacune de mes mesures ? Est-ce celles que j'attendais ?*
J'ai compté les valeurs distinctes de l'en-tête X-Instance par run. Pour les parties 1 et 3, il y a une seule instance pour chacun des 26 et 20 runs, comme prévu. Pour la partie 2, le nombre observé vaut N pour les 21 runs y compris à C=1 (2 et 4 instances distinctes vues pour N=2 et N=4 alors qu'une seule requête est en vol : le routeur alterne entre les instances). Aucun run ne contredit les attentes (`figures/part2_runs.csv`, colonne `n_instances_observed`).

*Mes runs sont-ils indépendants ? L'ordre influence-t-il les résultats ?*
Pas entièrement. Concernant la partie 1 il y a un seul passage dans l'ordre croissant des jeux, sans passe inverse. Je n'ai donc pas pu tester l'effet de l'ordre. Chaque run interroge toujours le même utilisateur (`<jeu>_u00000`).
Pour la partie 2, l'ordre des C est un tirage aléatoire, fixé une fois puis repris à l'identique par le workflow, un échauffement de 20 s précède chaque version et une pause de 10 s sépare les runs, chaque version est déployée à froid puis arrêtée. L'ordre entre versions (`fixed1`, puis `fixed2`, puis `fixed4`) n'est pas permuté.
Et pour la partie 3, les 20 runs sont enchaînés dans l'ordre croissant de F (`f05` à `f100`), en un seul passage et sur une même instance `opt1`, chacun sur un jeu de données différent : ils ne se chevauchent pas, mais je n'ai pas testé l'effet de l'ordre (pas de passe inverse, et ordre et valeur de F sont liés).

*Quelle part de la latence est due au réseau ?* 12 à 23 ms (latence client moins temps serveur), borne haute puisqu'elle inclut le routage, Flask et le JSON. Voir 2.1 : 43 % à F=20, 1 % à F=100. ***

*Qu'ai-je compté comme un échec ? Quels codes HTTP ai-je observés ?* Un échec est une réponse dont le statut n'est pas 200, ou une erreur réseau (STATUS = 0). Parties 1 et 3 : 0 échec (vérifié sur les 46 fichiers entiers). Partie 2 : 82 échecs au total, sur 56 348 requêtes (44 849 après l'échauffement de 15 s), apparus à partir de C=8 (un cas à C=8 pour N=1, 2 et 4, puis 6 à 14 par run pour C ≥ 16) et tous dans les 15 premières secondes des runs (0 échec après l'échauffement). Ce sont tous des erreurs réseau côté client : 30 ConnectionRefusedError et 52 gaierror (résolution de nom), sans code HTTP associé : je n'ai observé que le code 200, aucun 4xx ni 5xx. Je suppose que c'est dû à l'ouverture simultanée des connexions au démarrage d'un run depuis Cloud Shell. Ces échecs ne faussent pas le débit mesuré après l'échauffement. La génération des données a aussi connu des échecs (DeadlineExceeded, ServiceUnavailable : `raw/seed.log`).

*Ai-je vérifié que ma mesure exerce bien le chemin de code que je crois ?* En partie, et de façon indirecte. get_timeline ne journalise pas le chemin emprunté (except Exception: pass). `raw/diag_path.txt` montre que le chemin GQL est inutilisable et que IN refuse plus de 30 valeurs, la rupture de la Fig. 1b tombe exactement entre F=25 et F=30, et celles de la Fig. 3 aux changements de paquet, les réponses de contrôle renvoient "count":20. Pour la Partie 3, `raw/check_variant.txt` établit l'équivalence des résultats. Mon code ne permet pas de confirmer le chemin emprunté à chaque requête.

*Autres points* Le jeu u10000 a produit 203 500 posts au lieu de 200 000 (réécritures de lots après des DeadlineExceeded), je l'ai remplacé par u10k.

## 5. Coût de la campagne

**Tarifs** (page de tarification de Firestore en mode Datastore, emplacement Europe 3) : lectures 0,06 $ pour 100 000, écritures 0,18 $, suppressions 0,02 $, opérations mineures gratuites, transfert sortant gratuit jusqu'à 10 Gio par mois.

**Estimation**

**Estimation pour les mesures retenues** (Parties 1 à 3), avant déduction du quota gratuit quotidien et des crédits.

| Poste | Quantité | Coût brut |
|---|---|---|
| Mise en place : écritures | 920 500 (génération des jeux de données, essais refaits compris / valeur facturée) | 1,62 $ |
| Mise en place : suppressions | 386 202 (reset de la base et purges / valeur facturée) | 0,07 $ |
| Mesures retenues : lectures | ~2,6 M (Partie 1 ~0,8 M, Partie 2 ~1,2 M, Partie 3 ~0,55 M) / modèle (nombre de requêtes × entités lues), sans les lectures d'index ni les contrôles | ~1,55 $ |
| Mesures retenues : heures d'instance (B1) | ~4,4 h (~2,4 h de fonctionnement + ~2,0 h de facturation après arrêt, 8 instances × 15 min), à +20 % | 0 $ (sous le quota gratuit de 9 h par jour) |
| Total | | ~3,2 $ |

**Coût facturé** :
Coût brut de 3,91 $  
Détail par SKU : lectures d'entités 3 750 288 pour 2,19 $ , écritures 920 500 pour 1,62 $ , suppressions 386 202 pour 0,07 $, stockage Artifact Registry 0,02 $ . Les heures d'instance (4,34 h de Backend Instances B1) sont à 0,00 $ sous le quota gratuit.

## Organisation du dépôt

- **Régénérer toutes les figures et tous les CSV** à partir de `raw/` : `snakemake --cores 1 --forceall`. Les mesures ne se lancent qu'avec `--config confirm_measure=1` (`workflow/measure.smk` pour les Parties 1 et 2, `workflow/part3.smk` pour la Partie 3).
- `bench/`, `deploy_fixed.sh`, `main.py`, `app.yaml` : outils et application fournis (plus `bench/seed_exact_u10k.py` et `bench/diag_path.py` : scripts de génération et de vérification)
- `raw/` : journaux bruts de Locust (`p1_*`, `p2_*`, `p3_*`) et preuves (`diag_path.txt` et journaux de génération `seed*.log`)
- `logs/` : journaux de la relance (`campagne_part12.log`, `deploy_fixed1.log`, `deploy_fixed2.log`, `deploy_fixed4.log`), de la Partie 3 (`part3.log`, `deploy_opt1.log`) et de l'analyse (`analyse_finale.log`)
- `Snakefile` : analyse et génération des figures
- `workflow/` : mesures pour la partie 1, 2 et 3 (`measure.smk`, `part3.smk`)
- `scripts/` : analyse des mesures et génération des figures
- `figures/` : les `fig1a` à `fig3` (`.png` et `.csv`), `part1_runs.csv`, `part2_runs.csv`
- `variants/paquets30/main.py` : partie 3
- `README.md`