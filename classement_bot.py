"""Publie le classement de la semaine dans Discord (image + mention des 3 premiers)."""
import datetime
import io
import json
import os
import sys
import unicodedata
import urllib.error
import urllib.request
import uuid
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFilter, ImageFont

AGENT = "MussOptimizer (https://github.com/Muss-oul/Muss-Optimizer, 1.0)"
POLICES = "/usr/share/fonts/truetype/dejavu/"
OR, ARGENT, BRONZE = (255, 203, 69), (201, 206, 214), (217, 138, 78)
BLANC, GRIS, VIOLET = (244, 244, 248), (150, 150, 165), (139, 92, 246)


def secret(nom):
    valeur = os.environ.get(nom, "").strip()
    if not valeur:
        sys.exit(f"Secret manquant dans GitHub : {nom}")
    return valeur


def requete(url, data=None, entetes=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": AGENT, **(entetes or {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        # L'adresse n'est pas affichée : elle contient des secrets.
        sys.exit(f"Erreur {e.code} : {e.read(300).decode(errors='replace')}")


def police(taille, gras=True):
    return ImageFont.truetype(POLICES + ("DejaVuSans-Bold.ttf" if gras else "DejaVuSans.ttf"), taille)


def nom(joueur):
    """Pseudo affichable : les polices ne savent pas dessiner les emojis."""
    brut = unicodedata.normalize("NFKC", joueur["name"])
    propre = "".join(c for c in brut if ord(c) < 0x2500 and unicodedata.category(c)[0] != "C").strip()
    return propre or joueur.get("pseudo") or "Membre"


def duree(secondes):
    m = secondes // 60
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d}"


def ecrire(dessin, x, y, texte, f, couleur, largeur=None, ancre="mm"):
    if largeur and dessin.textlength(texte, font=f) > largeur:
        while texte and dessin.textlength(texte + "…", font=f) > largeur:
            texte = texte[:-1]
        texte += "…"
    dessin.text((x, y), texte, font=f, fill=couleur, anchor=ancre)


def avatar(joueur, taille):
    """Photo de profil ronde ; une initiale si elle ne se charge pas."""
    image = None
    if joueur["avatar"].startswith("https://cdn.discordapp.com/"):
        try:
            image = Image.open(io.BytesIO(requete(joueur["avatar"]))).convert("RGBA")
        except (SystemExit, OSError):
            image = None
    if image is None:
        image = Image.new("RGBA", (256, 256), (40, 32, 64, 255))
        ecrire(ImageDraw.Draw(image), 128, 128, nom(joueur)[0].upper(), police(120), BLANC)
    image = image.resize((taille, taille), Image.LANCZOS)
    masque = Image.new("L", (taille * 4, taille * 4), 0)
    ImageDraw.Draw(masque).ellipse((0, 0, taille * 4 - 1, taille * 4 - 1), fill=255)
    rond = Image.new("RGBA", (taille, taille))
    rond.paste(image, (0, 0), masque.resize((taille, taille), Image.LANCZOS))
    return rond


def dessiner(top, periode):
    autres = top[3:10]
    L, H = 1200, 855 + (len(autres) * 86 + 30 if autres else 0)
    fond = Image.new("RGBA", (L, H), (9, 8, 14, 255))
    halo = Image.new("RGBA", (L, H))
    h = ImageDraw.Draw(halo)
    h.ellipse((250, -320, 950, 330), fill=(110, 60, 220, 120))
    h.ellipse((-250, H - 250, 350, H + 250), fill=(90, 40, 180, 80))
    fond.alpha_composite(halo.filter(ImageFilter.GaussianBlur(120)))
    d = ImageDraw.Draw(fond)
    d.rectangle((0, 0, L, 8), fill=VIOLET)
    ecrire(d, L / 2, 78, "CLASSEMENT MUSS", police(64), BLANC)
    ecrire(d, L / 2, 140, periode, police(28, False), GRIS)

    # Podium : 2e, 1er, 3e
    base = 815
    for rang, x, couleur, marche, taille in ((2, 230, ARGENT, 190, 170), (1, 600, OR, 250, 220), (3, 970, BRONZE, 150, 160)):
        haut = base - marche
        degrade = Image.new("RGBA", (330, marche))
        g = ImageDraw.Draw(degrade)
        for y in range(marche):
            g.line((0, y, 330, y), fill=couleur + (int(110 * (1 - y / marche)) + 14,))
        fond.alpha_composite(degrade, (x - 165, haut))
        d.rectangle((x - 165, haut, x + 165, haut + 6), fill=couleur)
        ecrire(d, x, haut + 62, str(rang), police(72), couleur)
        if len(top) < rang:
            ecrire(d, x, haut - 44, "Place libre", police(30), GRIS)
            continue
        joueur = top[rang - 1]
        ecrire(d, x, haut + 125, duree(joueur["secondes"]), police(36), BLANC)
        ecrire(d, x, haut - 36, nom(joueur), police(36 if rang == 1 else 31), BLANC, 320)
        cy = haut - 76 - taille // 2
        r = taille // 2 + 8
        d.ellipse((x - r, cy - r, x + r, cy + r), fill=couleur)
        fond.alpha_composite(avatar(joueur, taille), (x - taille // 2, cy - taille // 2))
        if rang == 1:  # couronne
            y = cy - r - 6
            d.polygon([(x - 46, y), (x - 56, y - 50), (x - 24, y - 26), (x, y - 62), (x + 24, y - 26), (x + 56, y - 50), (x + 46, y)], fill=OR)

    meilleur = top[0]["secondes"] or 1
    for i, joueur in enumerate(autres):
        y = base + 30 + i * 86
        d.rounded_rectangle((60, y, L - 60, y + 72), 14, fill=(20, 18, 30, 255), outline=(55, 45, 85, 255), width=2)
        ecrire(d, 125, y + 36, f"#{i + 4}", police(30), GRIS)
        fond.alpha_composite(avatar(joueur, 54), (190, y + 9))
        ecrire(d, 268, y + 36, nom(joueur), police(30), BLANC, 420, "lm")
        d.rounded_rectangle((720, y + 32, 940, y + 42), 5, fill=(45, 40, 65, 255))
        d.rounded_rectangle((720, y + 32, 720 + max(10, 220 * joueur["secondes"] // meilleur), y + 42), 5, fill=VIOLET)
        ecrire(d, L - 90, y + 36, duree(joueur["secondes"]), police(30), (196, 181, 253), ancre="rm")

    sortie = io.BytesIO()
    fond.convert("RGB").save(sortie, "PNG", optimize=True)
    return sortie.getvalue()


def message(top, test):
    lignes = ["🧪 **Test : semaine en cours**" if test else "🏆 **Classement de la semaine !**"]
    gagnants = []
    for medaille, joueur in zip("🥇🥈🥉", top):
        if joueur["id"].isdigit():
            lignes.append(f"{medaille} <@{joueur['id']}> : **{duree(joueur['secondes'])}**")
            gagnants.append(joueur["id"])
    if not test:
        lignes.append("Le compteur repart à zéro, à vous de jouer !")
    # Seuls les 3 premiers sont notifiés, et personne pendant un test.
    return {
        "content": "\n".join(lignes),
        "allowed_mentions": {"parse": [], "users": [] if test else gagnants},
        "attachments": [{"id": 0, "filename": "classement.png"}],
    }


def envoyer(webhook, corps, image):
    limite = uuid.uuid4().hex
    data = b"".join([
        f'--{limite}\r\nContent-Disposition: form-data; name="payload_json"\r\nContent-Type: application/json\r\n\r\n'.encode(),
        json.dumps(corps).encode(),
        f'\r\n--{limite}\r\nContent-Disposition: form-data; name="files[0]"; filename="classement.png"\r\nContent-Type: image/png\r\n\r\n'.encode(),
        image,
        f"\r\n--{limite}--\r\n".encode(),
    ])
    requete(webhook + "?wait=true", data, {"Content-Type": f"multipart/form-data; boundary={limite}"})


def main():
    base = secret("CLASSEMENT_URL").rstrip("/").removesuffix("/classement")
    cle, webhook = secret("CLASSEMENT_CLE"), secret("DISCORD_WEBHOOK")
    test = os.environ.get("EN_COURS") == "true"
    bilan = json.loads(requete(base + "/bilan" + ("?en_cours=1" if test else ""), entetes={"X-Cle": cle}))
    top = bilan["top"]
    if not top:
        print("Personne au classement pour cette semaine : rien à publier.")
        return
    jour = lambda ms: datetime.datetime.fromtimestamp(ms / 1000, ZoneInfo("Europe/Paris")).strftime("%d/%m")
    image = dessiner(top, f"Semaine du {jour(bilan['debut'])} au {jour(bilan['fin'])}")
    envoyer(webhook, message(top, test), image)
    print("Classement publié.")


if __name__ == "__main__":
    main()
