# Pourquoi bâtir son CV de cette façon?

On peut écrire son CV dans Word, le dessiner dans Canva ou remplir un modèle sur un site. Bien des gens décrochent des entrevues comme ça. Alors pourquoi le construire comme un petit programme? Cette page répond franchement, y compris sur les cas où Word fait très bien l'affaire.

## Ce qui cloche souvent dans un CV ordinaire

Voici le même CV deux fois. À gauche, une mise en page typique de Word avec une colonne bleue sur le côté. À droite, les mêmes faits construits avec vitae.

![Avant et après : le même CV en mise en page typique de Word, puis construit avec vitae](assets/listing/00-before-after-fr.webp)

Celui de gauche a l'air correct pour une personne. Un logiciel de tri, lui, voit autre chose :

- **Un lien se brise en fin de ligne.** L'adresse LinkedIn est trop longue pour la colonne étroite, alors elle se coupe. Le logiciel le relit sans son trait d'union (« examplecgauthier »), et le lien ne mène plus au bon profil.
- **Le bas de la page est vide (environ un sixième).** Le contenu n'a rien de mauvais, mais la page paraît inachevée, et personne n'a décidé qu'elle devait l'être. C'est juste ce qui restait.
- **Les barres de compétences ne disent rien aux logiciels.** Une barre « remplie à 80 % » est un dessin. Un recruteur ne sait pas ce que 80 % veut dire, et un programme n'y voit aucun texte. Des mots simples (« Python, SQL, avancé ») transmettent l'information.

D'autres pépins possibles, qu'on ne voit pas sur l'image :

- Une colonne de côté lue après le reste : selon la façon dont le fichier est construit, vos coordonnées peuvent ressortir au milieu de votre expérience (c'est le cas dans la version anglaise de cet exemple).
- Une page qui déborde de trois lignes sur une deuxième page.
- Une section qui commence au bas de la page 1 et finit à la page 2.
- Du texte caché ou minuscule, glissé par un modèle pour y entasser des mots-clés. Si quelqu'un le découvre, ça passe pour de la triche.
- Le même modèle populaire que des milliers d'autres candidats.

Rien de tout ça n'est votre faute. Word et Canva laissent tout placer n'importe où, et ne préviennent jamais quand une page a mal tourné.

## Pourquoi un CV écrit comme du code aide

L'idée est simple. Votre CV est du texte brut dans un fichier, et un programme transforme ce fichier en PDF. Ce programme, ici, est [Typst](https://typst.app). Il joue le même rôle que LaTeX, que les universitaires utilisent depuis des décennies.

Vous n'avez pas besoin d'apprendre l'un ou l'autre. L'agent IA écrit le fichier pour vous, et vous gardez la source modifiable.

Ce que ça donne :

- **Le contenu et l'apparence sont séparés.** Vos faits sont au même endroit. Vous changez de design sans rien retaper.
- **Un seul jeu de faits, plusieurs CV.** Les mêmes faits donnent une version d'une page, une version de deux pages, et une version adaptée à chaque offre d'emploi.
- **Des sauts de page fiables.** La mise en page est calculée, pas ajustée à la main. Le nombre de pages est exact, et le même fichier donne toujours la même mise en page.
- **Un texte propre sous le design.** Le texte du PDF sort dans l'ordre de lecture : votre nom, puis vos coordonnées, puis votre expérience.
- **Un suivi des changements.** C'est un fichier texte : vous voyez exactement ce qui a changé entre deux versions de votre CV, et vous pouvez revenir à une version plus ancienne.
- **Gratuit, libre, et sur votre ordinateur.** Les outils n'exigent aucun compte, et votre CV n'est pas téléversé sur un site de design. (L'agent IA que vous utilisez envoie quand même votre texte à son fournisseur de modèle, comme pour toute autre tâche.)

**Typst ou LaTeX?** Même principe : vous décrivez le document, le programme le met en page. Typst produit un PDF en une fraction de seconde, sa syntaxe se lit plus facilement et ses messages d'erreur disent ce qui ne va pas. Si vous connaissez déjà LaTeX, rien ne vous empêche de l'utiliser. Pour la plupart des gens, Typst est le choix le plus léger.

## Ce que vitae ajoute

Un outil qui transforme seulement du texte en PDF vous laisse quand même la possibilité de rater votre CV. Vitae ajoute la vérification et le jugement :

- **Chaque génération est vérifiée sur le PDF final.** Le nombre de pages est-il bon? La page est-elle bien remplie, pas à moitié vide? Une section est-elle coupée entre deux pages? Le texte sort-il dans l'ordre? Y a-t-il du texte caché ou trop petit pour être lu? Le contraste est-il suffisant? Le fichier est-il accessible?
- **Rien n'est inventé.** Vos faits sont la seule source. S'il manque quelque chose, vitae vous pose la question au lieu d'inventer un chiffre ou une compétence.
- **Des évaluateurs simulés.** Plusieurs recruteurs et gestionnaires simulés critiquent le CV. Un commentaire n'est retenu que s'il tient la route, et vous voyez ce qui a été retenu ou rejeté.
- **Les usages locaux.** Format de papier, photo ou non, titres de sections, façon d'écrire les dates : tout varie selon le pays. Le Québec, la France, les États-Unis et bien d'autres sont couverts.
- **14 familles de design**, pour que votre CV ne ressemble pas à celui des autres.
- **Il peut partir du CV que vous avez déjà.** Donnez-lui un PDF ou un fichier Word : il peut l'évaluer, ou le mettre à jour pour une nouvelle offre sans repartir de zéro.

Les vérifications de lecture du texte sont mesurées, pas devinées. 51 PDF construits avec vitae ont été relus par sept moteurs d'extraction de texte du genre de ceux qu'utilisent les logiciels de recrutement. Les moteurs qui lisent le texte dans son ordre normal n'ont perdu aucune coordonnée et n'ont collé aucun mot. Méthode et résultats : [docs/extractors.md](extractors.md) (en anglais).

## Quand Word suffit

Soyons honnêtes. Vitae n'est pas la seule voie vers un bon CV.

- Un fichier simple, sur une seule colonne, est la forme la plus sûre pour tout logiciel, peu importe l'outil qui l'a produit. Ce sont les colonnes de côté, les zones de texte, les tableaux et les barres de compétences qui posent problème d'habitude, pas Word en soi.
- Certains employeurs demandent un fichier `.docx`. Vitae peut produire une copie `.docx` ou `.odt`, dérivée du PDF. Il faut avoir LibreOffice installé, et la copie est sobre par conception.
- **Ce qu'on a mesuré, et ce qu'on n'a pas mesuré.** Nous avons comparé des PDF de Typst, de Word, de Google Docs, de Canva et de LaTeX. Un fichier Word ou Google Docs simple, à une colonne, se lit à peu près aussi bien que les nôtres. Ce sont les colonnes, les tableaux et les zones de texte qui mélangent le texte, peu importe l'outil. Nous avions peu de fichiers Word à colonnes et seulement huit vrais fichiers Canva : voyez-y un indice, pas une règle. Détails : [docs/extractors.md](extractors.md).
- Un CV mieux construit ne garantit pas une entrevue. Il retire des raisons évitables d'être écarté. Votre expérience et l'adéquation avec l'offre décident toujours.

Si vous avez déjà un CV Word propre sur une colonne et que vous en êtes content, gardez-le. Si vous vous battez avec un modèle, que vos pages ne tombent jamais juste, ou qu'il vous faut plusieurs versions du même CV, cette méthode va vous faire gagner du temps.

## À vous d'essayer

Les étapes d'installation sont dans le [README](../README.fr.md#installation). Pour voir à quoi ressemblent les designs, ouvrez la [galerie](../GALLERY.md).
