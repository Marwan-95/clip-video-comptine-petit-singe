import sys,subprocess
from PIL import Image,ImageDraw,ImageFont,ImageFilter
F="/home/user/clip/Fredoka.ttf"; E="/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
C=[("01_Petit_Singe","Le_Petit_Singe_720p.mp4",46.3,79.8,"Hop hop hop,|petit singe !","🐒","Une comptine pour danser",(255,140,0)),
("02_Grenouille","La_Grenouille_720p.mp4",45.0,75.3,"Croa croa,|disco disco !","🐸","La grenouille fait la fête",(0,170,80)),
("03_Emile","Emile_l_elephant_720p.mp4",42.2,77.3,"Émile|l'éléphant","🐘","Une comptine pour danser",(90,120,230)),
("04_Lola","Lola_la_girafe_720p.mp4",45.3,77.2,"Lola|la girafe","🦒","Tourne, tourne ton cou !",(240,150,0)),
("05_Barnabe","Barnabe_et_le_miel_720p.mp4",44.2,78.6,"Barnabé|et le miel","🐻","Miam miam miam !",(200,110,30)),
("06_Pingouin","Petit_pingouin_720p.mp4",44.4,73.6,"Glisse glisse,|petit pingouin !","🐧","Une comptine qui glisse",(30,140,230)),
("07_Magie_de_Noel","La_Magie_de_Noel_720p.mp4",52.2,84.8,"La Magie|de Noël","🎅","Ho ho ho, le voilà !",(220,30,50)),
("08_Cest_Noel","Cest_Noel_cest_Noel_720p.mp4",52.3,90.8,"C'est Noël,|c'est Noël !","🎄","Chante avec nous !",(0,150,70)),
("09_Compte_avec_moi","Compte_avec_moi_720p.mp4",29.0,62.8,"Compte|avec moi !","🔢","J'apprends à compter",(120,70,220)),
("10_Alphabet","Leti_Alphabet_720p.mp4",17.6,55.0,"L'alphabet|de A à H","🔤","J'apprends les lettres",(230,40,130)),
("11_Magie_de_Noel_rennes","La_Magie_de_Noel_720p.mp4",18.3,51.0,"Les rennes|du Père Noël","🦌","Ding ding ding, les grelots !",(200,30,60)),
("12_Cest_Noel_etoiles","Cest_Noel_cest_Noel_720p.mp4",11.0,41.8,"Des étoiles|à ma fenêtre","⭐","La magie de Noël revient !",(0,130,90)),
("13_Magie_de_Noel_amis","La_Magie_de_Noel_720p.mp4",84.0,116.6,"Qui attend|le Père Noël ?","🎁","Milo, Gaston, Lola…",(200,30,60)),
("14_Cest_Noel_neige","Cest_Noel_cest_Noel_720p.mp4",89.8,117.0,"Les rues|s'illuminent","❄️","Je sens que ça vient !",(0,130,90)),
("15_Alphabet_I_P","Leti_Alphabet_720p.mp4",58.4,95.8,"L'alphabet|de I à P","🔤","Igloo, jouet, koala…",(230,40,130)),
("16_Compte_ballons","Compte_part62_720p.mp4",0.3,38.9,"Cinq, six,|sept, huit…","⭐","Compte avec Zigo !",(120,70,220)),
("17_Alphabet_Q_Z","Leti_Alphabet_720p.mp4",97.4,136.4,"L'alphabet|de Q à Z","🔤","Jusqu'à la lettre Z !",(230,40,130)),
("18_Compte_bravo","Compte_part62_720p.mp4",39.8,66.6,"Et dix !|Bravo !","🎉","Tu sais compter jusqu'à 10",(120,70,220)),
("19_Grenouille_mare","La_Grenouille_720p.mp4",15.8,45.6,"Dans la mare,|c'est la fête !","🐸","La grenouille met le son !",(0,170,80)),
("20_Grenouille_canard","La_Grenouille_720p.mp4",74.7,108.0,"Le canard|arrive !","🦆","Tout le monde danse !",(0,170,80)),
("21_Emile_voici","Emile_l_elephant_720p.mp4",2.3,41.9,"Voici|Émile !","🐘","Un grand éléphant rigolo",(90,120,230)),
("22_Emile_tabouret","Emile_l_elephant_720p.mp4",60.5,88.6,"Émile danse|sur un tabouret","🐘","Attention, ça penche !",(90,120,230)),
("23_Lola_cou","Lola_la_girafe_720p.mp4",13.4,44.6,"Lola a un|très long cou !","🦒","Qui voit-on tout là-haut ?",(240,150,0)),
("24_Lola_zebre","Lola_la_girafe_720p.mp4",79.0,111.2,"Le zèbre|vient danser !","🦓","Tourne, tourne ton cou !",(240,150,0)),
("25_Barnabe_chut","Barnabe_et_le_miel_720p.mp4",2.5,42.9,"Chut… vous|entendez ?","🐻","Barnabé a faim !",(200,110,30)),
("26_Barnabe_lapin","Barnabe_et_le_miel_720p.mp4",78.8,119.5,"Le lapin|vient goûter !","🐰","Burp… pardon !",(200,110,30)),
("27_Pingouin_banquise","Petit_pingouin_720p.mp4",15.2,43.8,"Petit pingouin|sur la banquise","🐧","On glisse sur la glace !",(30,140,230)),
("28_Pingouin_phoque","Petit_pingouin_720p.mp4",73.4,107.2,"Le phoque|veut essayer !","🦭","Oups, ça glisse !",(30,140,230)),
("29_Petit_Singe_dodo","Le_Petit_Singe_720p.mp4",80.6,101.0,"Toute la jungle|danse !","🐒","Un dernier saut… au dodo !",(255,140,0))]
def emoji(ch,sz):
    f=ImageFont.truetype(E,109); im=Image.new("RGBA",(160,160)); ImageDraw.Draw(im).text((10,10),ch,font=f,embedded_color=True)
    return im.crop(im.getbbox()).resize((sz,sz),Image.LANCZOS)
def pill(d,box,fill,r=40): d.rounded_rectangle(box,r,fill=fill)
def overlay(c,path):
    name,_,_,_,title,em,sub,col=c
    im=Image.new("RGBA",(1080,1920)); d=ImageDraw.Draw(im)
    f1=ImageFont.truetype(F,46); f2=ImageFont.truetype(F,118); f3=ImageFont.truetype(F,52); f4=ImageFont.truetype(F,44)
    # channel pill
    t="La Folie des Petits"; w=d.textlength(t,font=f1); pill(d,(540-w/2-40,110,540+w/2+40,190),(255,255,255,235)); d.text((540,150),t,font=f1,fill=(230,40,130),anchor="mm")
    # title with outline
    y=300
    for ln in title.split("|"):
        d.text((540,y),ln,font=f2,fill=(255,255,255),anchor="mm",stroke_width=10,stroke_fill=col); y+=128
    e=emoji(em,130); im.alpha_composite(e,(540-65,y-40))
    # subtitle under video
    w=d.textlength(sub,font=f3); pill(d,(540-w/2-45,1260,540+w/2+45,1350),col+(240,)); d.text((540,1305),sub,font=f3,fill=(255,255,255),anchor="mm")
    t="La comptine en entier sur YouTube"; w=d.textlength(t,font=f4)+50; pill(d,(540-w/2-40,1420,540+w/2+40,1500),(255,255,255,230)); x0=540-w/2; d.polygon([(x0,1442),(x0,1478),(x0+30,1460)],fill=(230,30,40)); d.text((x0+50,1460),t,font=f4,fill=(40,40,60),anchor="lm")
    im.save(path)
def render(c):
    name,src,t0,t1=c[:4]; ov=f"ov_{name}.png"; overlay(c,ov); dur=t1-t0
    fc=(f"[0:v]split[a][b];[a]scale=-2:1920,crop=1080:1920,boxblur=24:2,eq=brightness=-0.06:saturation=1.2[bg];"
        f"[b]scale=1080:-2:flags=lanczos[fg];[bg][fg]overlay=0:620[v1];[v1][1:v]overlay=0:0,fade=in:st=0:d=0.4,fade=out:st={dur-0.6:.2f}:d=0.6,format=yuv420p[v];"
        f"[0:a]afade=in:st=0:d=0.3,afade=out:st={dur-1:.2f}:d=1[au]")
    subprocess.run(["ffmpeg","-y","-v","error","-ss",str(t0),"-t",f"{dur:.2f}","-i",f"/home/user/clip/{src}","-loop","1","-i",ov,
        "-filter_complex",fc,"-map","[v]","-map","[au]","-t",f"{dur:.2f}","-r","25","-c:v","libx264","-crf","24","-preset","medium",
        "-c:a","aac","-b:a","128k","-movflags","+faststart",f"/home/user/clip/shorts/Short_{name}.mp4"],check=True)
if __name__=="__main__":
    if sys.argv[1]=="ov": overlay(C[int(sys.argv[2])],"test_ov.png")
    elif sys.argv[1]=="tt": pass
    else:
        for i in map(int,sys.argv[1:]): render(C[i])

def endcard(path):
    im=Image.new("RGBA",(1080,1920),(20,10,40,170)); d=ImageDraw.Draw(im)
    fT=ImageFont.truetype(F,64); fB=ImageFont.truetype(F,96); fS=ImageFont.truetype(F,52)
    d.rounded_rectangle((90,560,990,1360),60,fill=(255,255,255,245))
    d.rounded_rectangle((390,620,690,830),60,fill=(235,30,40))
    d.polygon([(500,665),(500,785),(600,725)],fill=(255,255,255))
    d.text((540,920),"Disponible sur",font=fT,fill=(40,40,60),anchor="mm")
    d.text((540,1030),"YouTube",font=fB,fill=(235,30,40),anchor="mm",stroke_width=3,stroke_fill=(235,30,40))
    d.text((540,1150),"La comptine en entier",font=fS,fill=(230,40,130),anchor="mm")
    d.text((540,1240),"@lafoliedespetits",font=fS,fill=(90,90,110),anchor="mm")
    t="La Folie des Petits"; f1=ImageFont.truetype(F,56); w=d.textlength(t,font=f1); pill(d,(540-w/2-45,1440,540+w/2+45,1540),(230,40,130,255)); d.text((540,1490),t,font=f1,fill=(255,255,255),anchor="mm")
    im.save(path)
def render_tt(c):
    name,src,t0,t1=c[:4]; ov=f"ov_{name}.png"; overlay(c,ov); endcard("endcard.png"); dur=t1-t0; e0=dur-3.2
    fc=(f"[0:v]split[a][b];[a]scale=-2:1920,crop=1080:1920,boxblur=24:2,eq=brightness=-0.06:saturation=1.2[bg];"
        f"[b]scale=1080:-2:flags=lanczos[fg];[bg][fg]overlay=0:620[v1];[v1][1:v]overlay=0:0[v2];"
        f"[2:v]format=rgba,fade=in:st={e0:.2f}:d=0.5:alpha=1[ec];[v2][ec]overlay=0:0,fade=in:st=0:d=0.4,format=yuv420p[v];"
        f"[0:a]afade=in:st=0:d=0.3,afade=out:st={dur-1.5:.2f}:d=1.5[au]")
    subprocess.run(["ffmpeg","-y","-v","error","-ss",str(t0),"-t",f"{dur:.2f}","-i",f"/home/user/clip/{src}","-loop","1","-i",ov,"-loop","1","-i","endcard.png",
        "-filter_complex",fc,"-map","[v]","-map","[au]","-t",f"{dur:.2f}","-r","25","-c:v","libx264","-crf","24","-preset","medium",
        "-c:a","aac","-b:a","128k","-movflags","+faststart",f"/home/user/clip/shorts/TikTok_{name}.mp4"],check=True)
if __name__=="__main__" and sys.argv[1]=="tt":
    for i in map(int,sys.argv[2:]): render_tt(C[i])
