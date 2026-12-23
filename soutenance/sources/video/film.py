"""Tourne la vidéo de démonstration de Vigie : interface réelle + cartons + comparatif. Écrit film.mp4 et film_events.json."""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parent))
from screencast import Recorder  # noqa: E402

SCR = Path(__file__).parent
BASE = "http://127.0.0.1:8095"
SRC = Path(r"C:\Users\user\Desktop\Soutenance_Vigie\sources")
OUTDIR = SCR / "demo2" / "output"
F = json.loads((SRC / "facts.json").read_text(encoding="utf-8"))
UPLOAD = SCR / "upload" / "carrefour_4k.mp4"


def vid(n):
    return (OUTDIR / F["sessions"][str(n)] / "result_web.mp4").as_uri()


OVERLAY = """
(() => {
  const install = () => {
    if (document.getElementById('__cur')) return;
    const st = document.createElement('style');
    st.textContent = `#__cur{position:fixed;z-index:99999;width:24px;height:24px;margin:-12px 0 0 -12px;border-radius:50%;
      background:rgba(255,176,0,.35);border:2px solid #FFB000;pointer-events:none;transition:transform .12s}
      #__cur.down{transform:scale(.6);background:rgba(255,176,0,.85)}
      #__cap{position:fixed;z-index:99998;left:50%;bottom:26px;transform:translateX(-50%);max-width:1200px;
      background:rgba(14,16,19,.94);color:#F2F2F2;border:2px solid #FFB000;border-radius:8px;padding:14px 28px;
      font:500 25px/1.3 Oswald,Barlow,"Bahnschrift",sans-serif;letter-spacing:.02em;text-align:center;pointer-events:none;
      box-shadow:0 8px 30px rgba(0,0,0,.35);transition:opacity .25s}
      #__cap:empty{opacity:0;padding:0;border:0}`;
    document.head.appendChild(st);
    const c = document.createElement('div'); c.id = '__cur'; document.body.appendChild(c);
    const x = sessionStorage.getItem('__x'), y = sessionStorage.getItem('__y');
    if (x) { c.style.left = x + 'px'; c.style.top = y + 'px'; }
    const cap = document.createElement('div'); cap.id = '__cap'; cap.textContent = sessionStorage.getItem('__cap') || '';
    document.body.appendChild(cap);
    addEventListener('mousemove', e => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px';
      sessionStorage.setItem('__x', e.clientX); sessionStorage.setItem('__y', e.clientY); }, true);
    addEventListener('mousedown', () => c.classList.add('down'), true);
    addEventListener('mouseup', () => c.classList.remove('down'), true);
  };
  window.__caption = t => { sessionStorage.setItem('__cap', t); const el = document.getElementById('__cap'); if (el) el.textContent = t; };
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', install); else install();
})();
"""


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", args=["--autoplay-policy=no-user-gesture-required"])
        ctx = browser.new_context(viewport={"width": 1600, "height": 900}, device_scale_factor=1.2, color_scheme="light")
        ctx.add_init_script(OVERLAY)
        page = ctx.new_page()
        page.set_default_timeout(90000)
        page.goto((SRC / "studio.html").as_uri())
        page.evaluate("f => window.F = f", F)
        page.wait_for_timeout(800)
        rec = Recorder(page, str(SCR / "film.mp4"))
        W = page.wait_for_timeout

        # ------------------------------------------------------------ helpers
        def cap(text, wait=0):
            page.evaluate("t => window.__caption && window.__caption(t)", text)
            if text:
                rec.mark("pop")
            W(wait)

        def move_to(loc):
            loc.scroll_into_view_if_needed()
            b = loc.bounding_box()
            page.mouse.move(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2, steps=22)
            W(200)

        def click(loc, wait=900):
            move_to(loc)
            rec.mark("click")
            loc.click()
            W(wait)

        def type_into(loc, text):
            click(loc, 200)
            page.keyboard.press("Control+A")
            for ch in text:
                page.keyboard.type(ch)
                rec.mark("key")
                W(85)
            W(500)

        def scroll(dy, steps=14, wait=1200):
            for _ in range(steps):
                page.mouse.wheel(0, dy / steps)
                W(55)
            W(wait)

        def goto(path, wait=1500):
            page.evaluate("() => window.__caption && window.__caption('')")
            page.goto(BASE + path)
            W(wait)

        def studio(name, *args, wait=4000, flips=0, flip0=0.5, flip_step=0.12):
            if not page.url.startswith("file:"):
                page.goto((SRC / "studio.html").as_uri())
                page.evaluate("f => window.F = f", F)
            page.evaluate("([n, a]) => show(n, ...a)", [name, list(args)])
            rec.mark("whoosh")
            for i in range(flips):
                rec.events.append((round(rec.events[-1][0] + flip0 + i * flip_step, 3), "flip"))
            W(wait)

        def open_analysis(n, wait=2500):
            goto("/", 1200)
            click(page.locator(f"tr[aria-label^='Analyse {n},']"), wait)

        def svg_box():
            return page.locator(".canvas svg").bounding_box()

        def at(b, x, y):
            return b["x"] + x * b["width"], b["y"] + y * b["height"]

        def drag(b, a, z):
            page.mouse.move(*at(b, *a), steps=18)
            W(150)
            rec.mark("click")
            page.mouse.down()
            page.mouse.move(*at(b, *z), steps=45)
            page.mouse.up()
            W(700)

        def poly(b, pts):
            for x, y in pts:
                page.mouse.move(*at(b, x, y), steps=16)
                rec.mark("click")
                page.mouse.click(*at(b, x, y))
                W(350)
            page.keyboard.press("Enter")
            rec.mark("pop")
            W(900)

        rec.start()
        # ============================================================ INTRO
        studio("intro", wait=7500, flips=5)
        studio("chapter", "01", "L'application", "Le vrai logiciel, de bout en bout : une vidéo en entrée, des indicateurs de trafic en sortie.", wait=4200, flips=2, flip0=0.1, flip_step=0.12)

        # ============================================================ TABLEAU
        goto("/", 1800)
        cap("Le tableau des analyses : chaque analyse a un numéro, un statut et ses compteurs", 3500)
        for n in (8, 5, 2):
            move_to(page.locator(f"tr[aria-label^='Analyse {n},']"))
            W(700)
        cap("8 analyses de démonstration : 4 vidéos, chacune traitée par les deux méthodes", 3800)

        # ============================================================ ENVOI
        click(page.get_by_role("link", name="Nouvelle analyse").first, 1500)
        cap("Nouvelle analyse : on dépose une vidéo (MP4, AVI, MOV ou MKV)", 1500)
        move_to(page.locator("label.dropzone"))
        W(800)
        rec.mark("click")
        page.locator("label.dropzone input[type=file]").set_input_files(str(UPLOAD))
        cap("Envoi en direct d'une vidéo 4K de 137 Mo, filmée au carrefour de Shibuya", 0)
        page.get_by_text("Lignes de comptage").first.wait_for(timeout=120000)
        rec.mark("chime")
        W(1500)

        # ============================================================ EDITEUR
        cap("La première image de la vidéo sert de plan : on y dessine tout à la souris", 3200)
        b = svg_box()
        cap("Une ligne est proposée au centre : on la renomme", 800)
        type_into(page.get_by_label("Nom de la ligne").first, "Nord")
        W(600)
        cap("On trace une deuxième ligne en glissant la souris", 600)
        drag(b, (0.18, 0.76), (0.72, 0.76))
        type_into(page.get_by_label("Nom de la ligne").nth(1), "Sud")
        cap("La flèche indique le sens IN : un clic l'inverse", 700)
        click(page.get_by_role("button", name="Inverser le sens de Sud"), 1300)
        click(page.get_by_role("button", name="Inverser le sens de Sud"), 1000)
        cap("Sens autorisé : un passage dans l'autre sens déclenchera une alerte de contresens", 600)
        sel = page.get_by_label("Sens autorisé").nth(1)
        click(sel, 300)
        sel.select_option(index=1)
        W(1800)
        cap("Zone d'attente avant le feu : on pose les coins, Entrée pour fermer", 600)
        click(page.get_by_role("button", name="Zone d'attente"), 500)
        poly(b, [(0.12, 0.22), (0.33, 0.22), (0.33, 0.42), (0.12, 0.42)])
        type_into(page.get_by_label("Nom de la zone").first, "Feu ouest")
        cap("Zone analysée : on écarte le haut de l'image, sans route", 600)
        click(page.get_by_role("button", name="Zone analysée"), 500)
        poly(b, [(0.02, 0.17), (0.98, 0.17), (0.98, 0.97), (0.02, 0.97)])
        cap("La grille aimantée aligne les points ; on peut la désactiver", 600)
        grid = page.locator("label.check", has_text="Grille aimantée")
        click(grid, 900)
        click(grid, 900)
        cap("Réglages : la méthode de détection, au choix", 600)
        method = page.get_by_label("Méthode de détection")
        click(method, 400)
        method.select_option("classical")
        W(2600)
        method.select_option("yolo")
        W(1800)
        cap("Seuil de confiance et limite de vitesse pour les alertes", 600)
        slider = page.locator("input[type=range]")
        click(slider, 300)
        for k in ("ArrowRight", "ArrowRight", "ArrowLeft", "ArrowLeft"):
            page.keyboard.press(k)
            rec.mark("key")
            W(350)
        speed = page.locator("input[type=number]").first
        type_into(speed, "50")
        cap("Plaques et piétons floutés automatiquement : aucune donnée personnelle", 2600)
        cap("On lance : l'analyse part en arrière-plan", 500)
        rec.mark("chime")
        click(page.get_by_role("button", name="Lancer l'analyse"), 2500)
        cap("Chargement du modèle YOLOv8m…", 1500)
        rec.mark("cut_in")  # temps mort (chargement du modèle) retiré au montage
        for _ in range(240):
            live = json.loads(page.evaluate("fetch('/api/sessions').then(r => r.text())"))
            if any(x["status"] == "running" and x["frames_done"] > 3 for x in live):
                break
            W(500)
        W(3000)
        rec.mark("cut_out")

        # ============================================================ DIRECT
        cap("Suivi en direct : image annotée chaque seconde, compteurs à palettes, temps restant", 7000)
        cap("Chaque véhicule a un identifiant et un type ; la vitesse est estimée", 6500)
        cap("On peut fermer le navigateur : l'analyse continue sur le serveur", 4500)

        # ============================================================ FILE
        cap("Plusieurs analyses ? Elles attendent leur tour dans une file", 800)
        for video in ("autoroute.mp4", "pont_embouteille.mp4"):
            click(page.get_by_role("link", name="Nouvelle analyse").first, 1200)
            click(page.get_by_text(video).first, 1500)
            page.get_by_text("Lignes de comptage").first.wait_for()
            W(900)
            rec.mark("chime")
            click(page.get_by_role("button", name="Lancer l'analyse"), 2200)
        goto("/", 1500)
        cap("Une seule analyse tourne à la fois ; les suivantes sont en file", 3500)
        sessions = json.loads(page.evaluate("fetch('/api/sessions').then(r => r.text())"))
        last = max(s["number"] for s in sessions)
        click(page.locator(f"tr[aria-label^='Analyse {last},']"), 2000)
        cap("Une analyse en file peut être retirée avant de démarrer", 800)
        click(page.get_by_role("button", name="Retirer de la file"), 2500)
        goto("/", 1500)
        cap("Et l'analyse en cours peut être arrêtée : les résultats partiels sont gardés", 800)
        click(page.get_by_role("button", name="Arrêter l'analyse"), 4000)
        cap("La suivante démarre automatiquement", 4500)
        click(page.get_by_role("button", name="Arrêter l'analyse"), 3500)
        cap("", 0)

        # ============================================================ RESULTATS AUTOROUTE
        studio("chapter", "02", "Les résultats", "Autoroute, méthode YOLOv8m : tout ce que Vigie mesure.", wait=3800, flips=2, flip0=0.1)
        open_analysis(2, 2500)
        cap("En-tête : entrées, sorties, vitesse moyenne estimée, alertes", 3800)
        cap("Synthèse : passages par ligne et par type de véhicule", 3200)
        scroll(650, wait=600)
        cap("Passages dans le temps, densité du trafic seconde par seconde, vitesses", 4500)
        scroll(650, wait=3500)
        scroll(-1300, wait=600)
        click(page.get_by_role("tab", name="Événements"), 1500)
        cap("Événements : chaque passage, avec son instant, son sens, son type et sa vitesse", 3200)
        cap("Filtres : on ne garde que les camions", 500)
        sel = page.get_by_label("Type de véhicule")
        click(sel, 300)
        sel.select_option(label="Camion")
        W(1800)
        cap("Un clic relit la vidéo annotée à l'instant exact du passage", 500)
        click(page.locator("tr.link").first, 5500)
        cap("Les alertes : ici, deux excès de vitesse au-delà de 80 km/h", 500)
        click(page.get_by_role("button", name="Alertes (2)"), 3800)
        click(page.get_by_role("tab", name="Fichiers"), 1500)
        cap("Fichiers : rapport Excel de 7 feuilles, vidéo annotée, CSV, JSON, carte de chaleur", 3500)
        scroll(600, wait=3500)
        scroll(-600, wait=300)

        # ============================================================ JOUR
        open_analysis(6, 2500)
        cap("Carrefour de jour : bus, voitures et camion reconnus séparément", 3500)
        cap("Vidéo accélérée : ses vitesses n'ont pas de sens physique, les comptages si", 3500)
        click(page.get_by_role("tab", name="Trajets"), 1500)
        cap("Trajets : par quelle ligne chaque véhicule entre, par laquelle il sort", 4500)
        click(page.get_by_role("tab", name="Files d'attente"), 1500)
        cap("Files d'attente : véhicules arrêtés dans la zone, durée de chaque arrêt", 5000)

        # ============================================================ PONT
        open_analysis(8, 2500)
        cap("Pont embouteillé : 22 voitures et 2 camions comptés, trafic lent", 3500)
        scroll(650, wait=600)
        cap("La congestion est classée chaque seconde (fluide, dense, bouché) : ici « dense » presque tout du long", 5000)
        cap("Au-delà de 10 s « bouché » d'affilée, une alerte bouchon serait levée", 3500)
        scroll(-650, wait=300)

        # ============================================================ NUIT
        open_analysis(4, 2500)
        cap("Carrefour de nuit : les véhicules sont détectés malgré les lumières", 4500)

        # ============================================================ COMPARER
        goto("/comparer", 1500)
        cap("Comparer : deux analyses côte à côte. Autoroute, classique contre YOLO", 900)
        sels = page.locator("select")
        click(sels.nth(0), 300)
        sels.nth(0).select_option(label=f"N° 001 autoroute.mp4")
        W(700)
        click(sels.nth(1), 300)
        sels.nth(1).select_option(label=f"N° 002 autoroute.mp4")
        W(4500)
        scroll(600, wait=3500)
        scroll(-600, wait=300)

        # ============================================================ THEME
        cap("Un thème sombre, pour les salles de contrôle", 600)
        click(page.locator("button.theme-toggle"), 1500)
        goto("/", 2800)
        click(page.locator("button.theme-toggle"), 1200)
        cap("", 0)

        # ============================================================ COMPARATIF
        studio("chapter", "03", "Le comparatif", "Méthode classique du cahier des charges contre notre méthode : mêmes vidéos, mêmes lignes, mêmes réglages.", wait=4800, flips=2, flip0=0.1)
        studio("figure", "Comparatif · deux pipelines", "Seules la détection et le suivi changent", "svg/methodes.svg",
               "Classique : ce qui bouge par rapport au fond (MOG2). Notre méthode : ce qui ressemble à un véhicule (YOLOv8m), suivi par ByteTrack.", wait=8000)
        studio("caps", wait=12500)
        texts = {
            1: ("Comparatif · autoroute", "Scène simple, vérité terrain connue",
                "Les deux méthodes voient tous les véhicules. Mais MOG2 coupe parfois un véhicule et son ombre en deux contours : la méthode classique compte 39 passages pour 35 réels, notre méthode 35."),
            3: ("Comparatif · carrefour de nuit", "Les phares trompent la soustraction de fond",
                "La méthode classique ignore la plupart des véhicules (6 passages comptés). YOLOv8m détecte voitures et bus malgré les lumières (12 passages)."),
            5: ("Comparatif · carrefour de jour", "Foule, bus, façades animées",
                "Tout ce qui bouge devient un « véhicule » pour la méthode classique : piétons, écrans, foule (49 passages). Notre méthode ne suit que les véhicules, avec leur type (20 passages)."),
            7: ("Comparatif · pont embouteillé", "Caméra embarquée sur un drone en mouvement",
                "MOG2 suppose une caméra fixe : ici immeubles et arbres « bougent » et sont détectés. YOLOv8m reste sur les voitures et camions du pont. Cas hors hypothèse, montré comme limite."),
        }
        for n, (k, t, sub) in texts.items():
            studio("sidevid", k, t, sub, vid(n), vid(n + 1), wait=100)
            durs = page.evaluate("playAll()")
            d = max(durs)
            W(int(1000 * max(13, d if d < 20 else 16)))
        studio("truth", wait=8500)
        studio("results", wait=9500)
        studio("scenes", wait=11000)
        studio("verdict", wait=9500)
        studio("outro", wait=7000, flips=5, flip0=0.1)
        dur = rec.stop()
        (SCR / "film_events.json").write_text(json.dumps({"duration": dur, "events": rec.events}), encoding="utf-8")
        print("durée", dur, "événements", len(rec.events))
        browser.close()


main()
