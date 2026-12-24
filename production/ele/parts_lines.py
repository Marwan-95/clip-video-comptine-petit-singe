LINES = []
def add(bar, text, sec, n=2): LINES.append(dict(bar=bar, n=n, text=text, sec=sec))
add(0, "Voici Émile !", "intro"); add(2, "Le plus gentil des éléphants !", "intro")
c1 = ["Émile est un grand éléphant,", "Avec des oreilles comme des cerfs-volants,", "Il marche doucement dans les prés,",
      "Mais ses gros pieds font trembler !", "Il prend de l'eau avec sa trompe,", "Et sur ses amis il la balance,",
      "Tout le monde crie : « Oh non, Émile ! »", "Mais lui rigole et recommence !"]
for i, t in enumerate(c1): add(4 + 2 * i, t, "c1")
ref = ["É-mi-le, É-mi-le,", "Tape du pied et remue la trompe !", "É-mi-le, É-mi-le,", "Fais un gros bruit et puis tu pompes !",
       "Bou-bou-boum, bou-bou-boum,", "Ses gros pieds font boum boum boum !", "É-mi-le, É-mi-le,", "Le roi des éléphants rigolos !"]
for i, t in enumerate(ref): add(20 + 2 * i, t, "ref")
c2 = ["Il veut danser sur un tabouret,", "Mais le tabouret n'a pas tenu,", "Il tombe dans un tas de coussins,", "Et rit jusqu'au lendemain !"]
for i, t in enumerate(c2): add(36 + 2 * i, t, "c2")
fin = ["É-mi-le, É-mi-le,", "Tape du pied et remue la trompe !", "Bou-bou-boum, bou-bou-boum,", "On danse tous comme des éléphants !"]
for i, t in enumerate(fin): add(44 + 2 * i, t, "fin")
add(52, "À demain Émile !", "outro", 3)
END_BAR = 55
