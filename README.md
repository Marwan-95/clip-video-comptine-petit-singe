# clip-video-comptine-petit-singe
Comptines animées de la chaîne **La Folie des Petits** (YouTube et TikTok).

## Contenu

- `alphabet/`, `barnabe/`, `cnoel/`, `compte/`, `emile/`, `lola/`, `noel/`, `pingouin/` : script d'animation et minutage des paroles de chaque comptine.
- `production/` : scripts de production et sources de chaque clip (images, découpes, chanson, transcription, minutage).
  - `production/tools/mk_shorts.py` : fabrique les Shorts verticaux (1080x1920) et les versions TikTok avec l'écran de fin « Disponible sur YouTube ».
  - `production/tools/clip.py`, `asr*.py`, `secs*.py` : montage des clips, transcription et minutage des parties.
- `shorts/Publications_La_Folie_des_Petits.md` : titres, descriptions, hashtags et calendrier de publication.
- `Fredoka.ttf` : police des sous-titres.

Les vidéos rendues (`*.mp4`) ne sont pas dans le dépôt : elles se régénèrent avec les scripts.
