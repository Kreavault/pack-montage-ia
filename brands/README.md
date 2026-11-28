# brands/

Un dossier par marque (compte, projet, client). Le moteur ne connaît aucune marque : tout ce qui
fait l'identité d'un montage est ici.

```
brands/
  _template/brand.md      gabarit à copier
  <ta-marque>/brand.md    ta marque
  <ta-marque>/assets/     logos (PNG fond transparent), fonts/, refs/
```

Créer une marque : le guide `/montage` le propose à l'étape 2 (cinq questions). À la main : copier
`_template/` en `<nom>/`, déposer les logos dans `assets/`, remplir `brand.md` (ou le faire
rédiger par Claude Code à partir de ton site et de tes logos — voir `README-install.md` §4).

Sans marque, le montage utilise le style par défaut `10-maison`. Un montage référence sa marque
dans le brief (`Marque : <nom>`), et Claude Code lit `brands/<nom>/brand.md` à l'intake.
